# Arquitectura del Backend

## 1. Descripción general del sistema

El backend implementa la API REST y la orquestación de señalización para un sistema de **comunicación privada de voz entre portería (administradores) y residentes** en un edificio residencial.

El sistema permite que los usuarios se autentiquen mediante sesiones persistidas en PostgreSQL y realicen llamadas de voz privadas en tiempo real sin conocer ni intercambiar números telefónicos personales. La comunicación multimedia se realiza mediante **WebRTC** a través de **LiveKit Cloud**, mientras que **FastAPI** y **PostgreSQL** actúan como plano de control, autorización, persistencia y máquina de estados.

---

## 2. Tecnologías utilizadas y responsabilidades

| Tecnología | Rol en la arquitectura | Uso concreto en el proyecto |
| :--- | :--- | :--- |
| **FastAPI** | Framework web y validación | Exposición de endpoints REST (`/auth`, `/users`, `/calls`, `/health`), inyección de dependencias (`Depends`) y serialización automática. |
| **Pydantic v2** | Validación y contratos | Esquemas de entrada con `extra="forbid"`, normalización de `email` y `name`, y esquemas de salida (`from_attributes=True`). |
| **SQLAlchemy 2.x** | ORM y transacciones | Modelos declarativos (`User`, `UserSession`, `Call`), consultas tipadas, bloqueos pesimistas (`with_for_update()`) y manejo de sesiones (`SessionLocal`). |
| **PostgreSQL 16** | Base de datos relacional | Persistencia transaccional en contenedor Docker (`postgres:16-alpine`), integridad referencial, `CheckConstraint`s y tipos `ENUM` nativos. |
| **Alembic** | Migraciones de esquema | Versionado del esquema inicial (`33095bec52c6_create_initial_database_schema.py`). |
| **pwdlib (Argon2)** | Hashing de contraseñas | `PasswordHash.recommended()` (Argon2id) para almacenar contraseñas de forma resistente a fuerza bruta por GPU/ASIC. |
| **LiveKit Cloud / `livekit-api`** | Servidor multimedia WebRTC (SFU) | Creación y cierre explícito de salas (`Twirp`), consulta de participantes activos y firma de tokens JWT efímeros de solo audio. |

---

## 3. Arquitectura modular

El código fuente dentro de `backend/app/` sigue una separación clara en capas:

- **`main.py`**: Instancia FastAPI, registra routers, define el manejador global sanitizado de `RequestValidationError` y expone `/health`.
- **`core/`**: Infraestructura transversal:
  - `config.py`: Variables de entorno, cookies, `ALLOWED_ORIGINS`, `LIVEKIT_URL` y timeouts (`CALL_RING_TIMEOUT_SECONDS = 60`, `CALL_CONNECTION_DEADLINE_SECONDS = 120`).
  - `database.py`: `engine` con `pool_pre_ping=True`, `SessionLocal` (`autoflush=False`, `expire_on_commit=False`), `Base` y generador `get_db()`.
  - `security.py`: Primitivas criptográficas (`hash_password`, `verify_password`, `generate_session_token`, `hash_session_token`).
  - `dependencies.py`: Dependencias FastAPI (`get_current_user`, `require_trusted_origin`, `require_admin`).
- **`models/`**: Modelos ORM (`User`, `UserSession`, `Call`) y enums (`UserRole`, `CallStatus`).
- **`schemas/`**: Contratos Pydantic de entrada y salida (`auth.py`, `user.py`, `call.py`).
- **`services/`**: Lógica de negocio, transacciones, bloqueos y comunicación externa (`auth_service.py`, `user_service.py`, `call_service.py`, `livekit_service.py`).
- **`routers/`**: Capa de transporte HTTP que traduce excepciones de dominio a códigos HTTP (`auth.py`, `users.py`, `calls.py`).
- **`scripts/`**: Utilidad CLI `create_admin.py` para aprovisionar el administrador inicial.

```mermaid
flowchart LR
    Client["Cliente Web / Navegador"] -->|"HTTP + Cookie HttpOnly + Origin"| Routers["Routers FastAPI (auth, users, calls)"]
    Client <-->|"WebRTC Audio (JWT)"| LiveKit["LiveKit Cloud (SFU)"]
    Routers --> Deps["Dependencies (CSRF, Auth, RBAC)"]
    Deps --> Services["Services (auth, user, call, livekit)"]
    Routers --> Services
    Services -->|"SQLAlchemy ORM + FOR UPDATE"| DB[("PostgreSQL 16")]
    Services -->|"Twirp API + JWT"| LiveKit
```

---

## 4. Modelo de datos (Diagrama Entidad-Relación)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : "posee"
    USERS ||--o{ CALLS : "origina (caller_id)"
    USERS ||--o{ CALLS : "recibe (receiver_id)"

    USERS {
        uuid id PK
        varchar name
        varchar email UK
        varchar password_hash
        user_role role "admin | user"
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    SESSIONS {
        uuid id PK
        uuid user_id FK "ON DELETE CASCADE"
        varchar token_hash UK "SHA-256 hex (64)"
        timestamptz created_at
        timestamptz expires_at
        timestamptz revoked_at "nullable"
    }

    CALLS {
        uuid id PK
        uuid caller_id FK "ON DELETE RESTRICT"
        uuid receiver_id FK "ON DELETE RESTRICT"
        varchar room_name UK
        call_status status "8 estados"
        timestamptz requested_at
        timestamptz started_at "nullable"
        timestamptz ended_at "nullable"
        integer duration_seconds "nullable, >= 0"
    }
```

### Restricciones de integridad en PostgreSQL (`calls`)
- `ck_calls_different_participants`: `caller_id <> receiver_id`
- `ck_calls_positive_duration`: `duration_seconds >= 0`
- `ck_calls_valid_start`: `started_at >= requested_at`
- `ck_calls_valid_end`: `ended_at >= requested_at`
- `ck_calls_valid_time_range`: `ended_at >= started_at`

---

## 5. Flujo de autenticación y sesiones

1. El cliente envía `POST /auth/login` con `email` y `password` y cabecera `Origin` válida.
2. `authenticate_user()` busca el usuario por `email.lower()`. Si no existe, ejecuta `verify_password()` contra `DUMMY_PASSWORD_HASH` para reducir diferencias de tiempo observables.
3. Si las credenciales son válidas y `is_active` es `True`, `create_session()` genera un token aleatorio de 256 bits (`secrets.token_urlsafe(32)`), almacena únicamente su hash SHA-256 en `sessions` con expiración absoluta a 8 horas y devuelve el token en claro.
4. El router fija la cookie `session_token` con `HttpOnly=True`, `SameSite=Strict`, `Secure=COOKIE_SECURE` y `Cache-Control: no-store`.
5. En cada petición protegida, `get_current_user()` hashea el token de la cookie con SHA-256 y verifica en PostgreSQL que `revoked_at IS NULL`, `expires_at > now()` y `User.is_active IS TRUE`.
6. Al hacer `POST /auth/logout` o al desactivar un residente (`PATCH /users/{id}` con `is_active=False`), se actualiza `revoked_at` en `sessions`, invalidando la sesión de inmediato.

---

## 6. Flujo de creación, aceptación y sincronización de llamadas

```mermaid
sequenceDiagram
    participant Caller as Emisor (Portería/Residente)
    participant API as FastAPI (call_service)
    participant DB as PostgreSQL
    participant LK as LiveKit Cloud
    participant Receiver as Receptor

    Caller->>API: POST /calls {receiver_id}
    API->>DB: Expirar RINGING vencidas + SELECT users FOR UPDATE (ordenados por id)
    API->>LK: Reconciliar llamadas activas previas (si existen)
    API->>DB: Verificar disponibilidad + INSERT Call (status=ringing)
    API-->>Caller: 201 CallResponse (ringing)

    Receiver->>API: GET /calls/incoming
    API-->>Receiver: [CallResponse (ringing)]

    Receiver->>API: POST /calls/{id}/accept
    API->>DB: SELECT Call FOR UPDATE
    API->>LK: create_room(room_name, max_participants=2)
    API->>DB: UPDATE status=connecting + COMMIT
    API-->>Receiver: 200 CallResponse (connecting)

    Caller->>API: POST /calls/{id}/token
    Receiver->>API: POST /calls/{id}/token
    API-->>Caller: JWT (ttl=2m, room_create=False, solo micrófono)
    API-->>Receiver: JWT (ttl=2m, room_create=False, solo micrófono)

    Caller->>LK: Conexión WebRTC
    Receiver->>LK: Conexión WebRTC

    Caller->>API: POST /calls/{id}/sync (polling)
    API->>LK: list_participants(room_name)
    API->>DB: Si ambos ACTIVE -> status=in_progress, started_at=now()
    API-->>Caller: 200 CallResponse (in_progress)
```

---

## 7. Máquina de estados de llamadas

```mermaid
stateDiagram-v2
    [*] --> RINGING: "POST /calls"
    RINGING --> CONNECTING: "accept_call() [receptor] + create_room()"
    RINGING --> REJECTED: "reject_call() [receptor]"
    RINGING --> CANCELED: "cancel_call() [emisor]"
    RINGING --> MISSED: "expire_unanswered_calls() [> 60s]"

    CONNECTING --> IN_PROGRESS: "sync_call() [ambos ACTIVE en LiveKit]"
    CONNECTING --> FAILED: "reconcile_call() [>= 120s desde requested_at]"
    CONNECTING --> CANCELED: "end_call() [sin started_at]"

    IN_PROGRESS --> COMPLETED: "end_call() o reconcile_call() [falta participante]"
```

| Estado | Tipo | Significado | Quién / Qué lo provoca | Campos temporales actualizados |
| :--- | :--- | :--- | :--- | :--- |
| `ringing` | Activo | Llamada iniciada esperando respuesta | `create_call()` | `requested_at` |
| `connecting` | Activo | Receptor aceptó y la sala LiveKit existe; esperando enlace WebRTC | `accept_call()` (solo `receiver`) | — |
| `in_progress` | Activo | Ambos participantes están `ACTIVE` en LiveKit | `reconcile_call()` vía `sync_call()` o `reconcile_active_calls()` | `started_at` |
| `completed` | Terminal | Llamada establecida que finalizó normalmente o por desconexión | `end_call()` o `reconcile_call()` | `ended_at`, `duration_seconds >= 0` |
| `rejected` | Terminal | Receptor rechazó la llamada mientras sonaba | `reject_call()` (solo `receiver`) | `ended_at`, `duration_seconds = 0` |
| `canceled` | Terminal | Emisor canceló en `ringing`, o alguien colgó en `connecting` antes de conectar ambos | `cancel_call()` o `end_call()` sin `started_at` | `ended_at`, `duration_seconds = 0` |
| `missed` | Terminal | Nadie contestó en 60 segundos (`CALL_RING_TIMEOUT_SECONDS`) | `expire_unanswered_calls()` (perezoso) | `ended_at`, `duration_seconds = 0` |
| `failed` | Terminal | Se aceptó, pero no conectaron ambos en 120s desde `requested_at` | `reconcile_call()` (cierra sala LiveKit) | `ended_at`, `duration_seconds = 0` |

---

## 8. Integración con LiveKit y privacidad

- **Privacidad sin teléfonos**: La identidad en LiveKit es el `UUID` del usuario (`str(user.id)`), y la sala es `call-<uuid>`. No se exponen números telefónicos ni correos en los contactos (`CallContactResponse`) ni en los tokens multimedia.
- **Mínimo privilegio en JWT**: `generate_token()` firma tokens con TTL de 2 minutos, `room_join=True`, `room=call.room_name`, `room_create=False`, `room_admin=False`, `can_publish_data=False` y `can_publish_sources=["microphone"]` (solo audio).
- **Control de salas**: El backend crea explícitamente la sala con `max_participants=2`, `empty_timeout=120` y `departure_timeout=20`. Al cerrar la sala (`delete_room`), los participantes son desconectados y no pueden reingresar ni recrear la sala porque `room_create=False`.
- **Diferencia con revocación criptográfica**: Eliminar la sala impide el acceso efectivo a esa sala, aunque el JWT siga siendo criptográficamente válido hasta agotar sus 2 minutos de TTL.

---

## 9. Gestión de concurrencia

- **Bloqueos pesimistas (`with_for_update()`)**: Usados en `update_user()`, `create_call()`, `get_call_by_id(..., lock=True)` y `reconcile_active_calls()`.
- **Prevención de deadlocks**: Tanto en `create_call()` (`order_by(User.id)`) como en `reconcile_active_calls()` (`order_by(Call.id)`), los registros se bloquean en orden determinista ascendente de UUID.
- **`populate_existing=True`**: Fuerza a SQLAlchemy a refrescar los atributos en memoria desde la fila recién bloqueada en PostgreSQL, evitando leer datos obsoletos de la identity map tras commits previos (como `expire_unanswered_calls()`).
- **`flush()` vs `commit()`**: `reconcile_active_calls()` usa `db.flush()` para enviar cambios a PostgreSQL dentro de la transacción de `create_call()` sin liberar los bloqueos sobre `users` antes de comprobar `busy_statement` e insertar la nueva llamada.

---

## 10. Limitaciones técnicas reales del diseño actual

1. **Polling en lugar de Webhooks**: Las transiciones `connecting -> in_progress` y `in_progress -> completed` por desconexión dependen de que el cliente llame a `POST /calls/{id}/sync` o de una nueva llamada que dispare `reconcile_active_calls()`. Por ello, `started_at`, `ended_at` y `duration_seconds` tienen una precisión limitada a la frecuencia de verificación del backend.
2. **Operaciones externas dentro de transacciones bloqueadas**: `create_room()`, `close_room()` y `list_participants()` se ejecutan mediante `asyncio.run()` mientras se mantienen bloqueos de fila en PostgreSQL (hasta 5 segundos de timeout por operación LiveKit).
3. **Consistencia eventual ante fallos parciales**: Si LiveKit ejecuta `create_room()` o `close_room()` con éxito pero `db.commit()` falla después, puede quedar una sala huérfana (mitigada por `empty_timeout=120`) o un estado pendiente que `reconcile_call()` corregirá luego.
4. **Expiración absoluta de sesión**: Las sesiones duran 8 horas fijas desde `created_at` sin renovación deslizante.
5. **Protección CSRF estricta en `Origin`**: Exige que `Origin` esté en `APP_ALLOWED_ORIGINS`; peticiones sin cabecera `Origin` (incluyendo clientes no navegador si no la envían) reciben HTTP 403.
6. **Dependencias en `requirements.txt`**: El archivo lista las dependencias principales de FastAPI y LiveKit, pero en el entorno actual paquetes usados por el código como `sqlalchemy`, `psycopg`, `pwdlib` y `alembic` no figuran explícitamente en `requirements.txt`.
7. **Cifrado**: Se utiliza el cifrado estándar de transporte WebRTC (DTLS-SRTP) y TLS hacia LiveKit Cloud; no hay implementado cifrado de extremo a extremo (E2EE) personalizado en la aplicación.
