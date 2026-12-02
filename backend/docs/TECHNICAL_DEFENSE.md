# Guía de Sustentación Técnica (Backend)

Este documento reúne **38 preguntas técnicas exigentes** organizadas por categoría y respondidas exclusivamente con base en la implementación real del backend.

---

## Arquitectura

### 1. ¿Cómo está estructurado el backend y qué patrón arquitectónico sigue?
Sigue una **arquitectura en capas** dentro de `backend/app/`:
- **Transporte (`routers/`)**: Endpoints FastAPI, inyección de dependencias y traducción de excepciones de dominio a códigos HTTP.
- **Lógica de negocio (`services/`)**: Reglas de negocio, transacciones, bloqueos pesimistas e integración con LiveKit.
- **Persistencia (`models/`)**: Modelos ORM SQLAlchemy (`User`, `UserSession`, `Call`) y restricciones de integridad.
- **Contratos (`schemas/`)**: Validación estricta con Pydantic v2 (`extra="forbid"`).
- **Núcleo (`core/`)**: Configuración, conexión a BD, primitivas criptográficas y dependencias de seguridad.

### 2. ¿Por qué separar `routers/` de `services/` en lugar de escribir la lógica en los endpoints?
Porque desacopla el protocolo HTTP (códigos de estado, cookies, cabeceras) de las reglas de negocio y transacciones. Así, una misma regla (como `accept_call` o `create_call`) es más fácil de mantener, probar y razonar sin depender de `Request` o `Response`, y el router se limita a validar entrada y mapear excepciones de dominio mediante helpers como `execute_call_action()`.

### 3. ¿Por qué la API expone un endpoint `/health` y un manejador personalizado de `RequestValidationError`?
`/health` permite a balanceadores, Docker o scripts de monitoreo comprobar que el servidor ASGI está vivo sin tocar la base de datos. El manejador global de `RequestValidationError` en `main.py` devuelve únicamente `loc` y `type`, evitando reflejar el valor de entrada (`input`) o mensajes detallados que podrían exponer contraseñas o estructura interna en logs o respuestas 422.

---

## Python y FastAPI

### 4. ¿Por qué utilizaste FastAPI?
Por tres razones técnicas concretas visibles en el proyecto:
1. **Validación declarativa con Pydantic v2**: Garantiza tipos estrictos, `extra="forbid"`, normalización (`email.lower()`, `name.strip()`) y serialización limpia (`from_attributes=True`).
2. **Sistema de inyección de dependencias (`Depends`)**: Permite componer seguridad transversal (`get_db`, `get_current_user`, `require_admin`, `require_trusted_origin`) a nivel de router o endpoint sin repetir código.
3. **Documentación OpenAPI automática y alto rendimiento sobre Starlette/Uvicorn**.

### 5. ¿Por qué los endpoints de llamadas son síncronos (`def`) si `livekit_service.py` usa funciones `async def`?
En FastAPI, los endpoints síncronos (`def`) se ejecutan automáticamente en el *threadpool* de AnyIO para no bloquear el *event loop* principal cuando usan un driver síncrono de SQLAlchemy (`Session`). Como ese hilo trabajador no tiene un *event loop* corriendo, `call_service.py` puede invocar corrutinas de `livekit_service.py` con `asyncio.run()`.

### 6. ¿Qué implica usar `asyncio.run()` en cada llamada a LiveKit?
`asyncio.run()` crea un nuevo *event loop* en el hilo trabajador, ejecuta la corrutina (con `asyncio.wait_for(..., timeout=5)`) y cierra el *loop* al terminar. Es sencillo y seguro desde funciones síncronas, pero tiene un pequeño costo de creación/cierre de *loop* y `LiveKitAPI()` por petición; en un sistema de muy alta concurrencia convendría migrar a SQLAlchemy asíncrono (`AsyncSession`) para usar `await` nativo.

---

## PostgreSQL y SQLAlchemy

### 7. ¿Por qué elegiste PostgreSQL?
Porque el dominio requiere **consistencia transaccional ACID**, integridad referencial fuerte (`FOREIGN KEY` con `RESTRICT` y `CASCADE`), tipos `UUID` y `ENUM` nativos, marcas temporales con zona horaria (`TIMESTAMPTZ`), `CheckConstraint`s a nivel de motor y **bloqueos pesimistas de fila (`SELECT ... FOR UPDATE`)** para evitar condiciones de carrera en llamadas simultáneas.

### 8. ¿Qué hacen `pool_pre_ping=True`, `autoflush=False` y `expire_on_commit=False` en `database.py`?
- `pool_pre_ping=True`: Prueba la conexión del pool antes de usarla, recuperándose si PostgreSQL cerró una conexión inactiva.
- `autoflush=False`: Evita que SQLAlchemy envíe cambios pendientes a PostgreSQL implícitamente antes de una consulta `SELECT`, dando control explícito de cuándo se ejecuta `flush()` o `commit()`.
- `expire_on_commit=False`: Permite seguir leyendo atributos de los objetos ORM (como `user.id` o `call.status`) después de `db.commit()` sin disparar consultas adicionales tras cerrar la transacción.

### 9. ¿Cómo funciona el ciclo de vida de una sesión de base de datos con `get_db()`?
`get_db()` es un generador que instancia `SessionLocal()`, entrega la sesión al endpoint mediante `yield db` y garantiza `db.close()` en el bloque `finally`, asegurando que la conexión regrese al pool incluso si ocurre una excepción.

### 10. ¿Por qué las fechas usan `DateTime(timezone=True)` y `datetime.now(timezone.utc)`?
Para almacenar todas las marcas temporales en UTC (`TIMESTAMPTZ` en PostgreSQL) y evitar errores de comparación entre fechas *naive* y *aware* o desfases por zona horaria del servidor al calcular expiraciones (`CALL_RING_TIMEOUT_SECONDS`) y duraciones (`duration_seconds`).

### 11. ¿Por qué `calls` usa `ondelete="RESTRICT"` en sus claves foráneas y `sessions` usa `ondelete="CASCADE"`?
En `sessions`, si se elimina un usuario, sus sesiones pierden sentido y deben borrarse en cascada (`CASCADE`). En `calls`, el historial de llamadas es un registro de auditoría del edificio; `RESTRICT` impide borrar físicamente un usuario que haya participado en llamadas (por eso el sistema desactiva usuarios con `is_active=False`).

### 12. ¿Para qué sirven Alembic y los `CheckConstraint` si ya validamos en Python?
Alembic versiona de forma reproducible los cambios de esquema en PostgreSQL. Los `CheckConstraint` (`caller_id <> receiver_id`, `duration_seconds >= 0`, orden válido entre `requested_at`, `started_at` y `ended_at`) protegen las invariantes en la propia base de datos frente a bugs de aplicación o escrituras directas en SQL.

---

## Autenticación

### 13. ¿Por qué utilizaste sesiones persistidas y cookies `HttpOnly` en lugar de almacenar JWT en `localStorage`?
1. **Protección contra XSS**: Una cookie `HttpOnly` no es accesible desde JavaScript (`document.cookie`), mientras que `localStorage` sí puede ser leído por cualquier script inyectado.
2. **Revocación inmediata**: Un JWT stateless en `localStorage` sigue siendo válido hasta expirar. Con sesiones en PostgreSQL (`sessions`), `POST /auth/logout` o la desactivación de un residente (`PATCH /users/{id}`) revoca el acceso de inmediato mediante `revoked_at`.

### 14. ¿Por qué utilizas Argon2 para contraseñas y SHA-256 para tokens de sesión?
- **Contraseñas (Argon2id vía `pwdlib`)**: Las contraseñas humanas tienen baja entropía y pueden repetirse; Argon2 es lento y intensivo en memoria para frenar ataques de fuerza bruta offline si la base de datos se filtra.
- **Tokens de sesión (SHA-256)**: `secrets.token_urlsafe(32)` genera 256 bits de entropía criptográfica aleatoria (impracticable de adivinar). Usar SHA-256 protege el token en reposo dentro de la tabla `sessions` sin pagar el costo de Argon2 en cada petición HTTP autenticada.

### 15. ¿Qué función cumple `DUMMY_PASSWORD_HASH` en `auth_service.py`?
Cuando alguien intenta iniciar sesión con un correo que no existe (`user is None`), `authenticate_user()` ejecuta igualmente `verify_password(password, DUMMY_PASSWORD_HASH)` con Argon2. Esto reduce la diferencia de tiempo de respuesta entre correos existentes e inexistentes, dificultando la enumeración de usuarios por *timing attacks*.

### 16. ¿Cómo funciona la expiración de sesiones? ¿Existe renovación deslizante?
Cada sesión expira exactamente `SESSION_DURATION_HOURS = 8` horas después de `created_at` (`expires_at = now + timedelta(hours=8)`). **No hay renovación deslizante** (*sliding expiration*): `get_authenticated_user()` solo valida `expires_at > now` sin extender `expires_at`.

---

## Seguridad

### 17. ¿Cómo protegen las cookies `HttpOnly`, `SameSite=Strict` y `COOKIE_SECURE`?
- `HttpOnly=True`: Impide que JavaScript lea la cookie (mitiga robo de sesión vía XSS).
- `SameSite="strict"`: El navegador no envía la cookie en peticiones iniciadas desde sitios externos (mitiga CSRF).
- `Secure=COOKIE_SECURE` (`True` por defecto): Obliga a que la cookie viaje únicamente por HTTPS.

### 18. ¿Cómo funciona la protección CSRF con `require_trusted_origin` y qué limitación tiene?
En endpoints mutables (`POST`, `PATCH`), `require_trusted_origin()` verifica que `request.headers.get("origin")` pertenezca a `ALLOWED_ORIGINS` (cargado de `APP_ALLOWED_ORIGINS`). Bloquea peticiones desde orígenes maliciosos, pero su limitación es que rechaza con `403` cualquier petición que no envíe cabecera `Origin` (por ejemplo, clientes CLI o algunas peticiones *same-origin* si no la incluyen).

### 19. ¿Cómo evitas vulnerabilidades IDOR en las llamadas?
En `get_call_by_id()`, la consulta filtra obligatoriamente por `Call.id == call_id` **y** `or_(Call.caller_id == user.id, Call.receiver_id == user.id)`. Si un usuario intenta consultar o manipular una llamada ajena, la consulta devuelve `None` y el sistema responde `404 Call not found.`, sin confirmar siquiera si ese `call_id` existe.

### 20. ¿Qué ocurre con las sesiones activas si un administrador desactiva a un residente?
En `update_user()`, cuando `data.is_active is False`, dentro de la **misma transacción** se ejecuta un `UPDATE` sobre `UserSession` fijando `revoked_at = now` en todas sus sesiones no revocadas. Además, `get_authenticated_user()` también filtra `User.is_active.is_(True)`.

---

## Roles y Autorización

### 21. ¿Qué diferencia existe entre autenticación y autorización?
- **Autenticación** (`get_current_user`): Responde *"¿quién eres?"* validando la cookie `session_token` contra la tabla `sessions`.
- **Autorización** (`require_admin`, reglas de participante): Responde *"¿qué puedes hacer?"* validando si el usuario tiene rol `ADMIN` para gestionar usuarios o si es `caller_id`/`receiver_id` para operar una llamada.

### 22. ¿Cómo funciona RBAC en este proyecto?
El modelo `User` define `UserRole.ADMIN` (portería/administración) y `UserRole.USER` (residente). El router `/users` exige globalmente `Depends(require_admin)`. En `/calls`, la autorización combina RBAC (solo se permiten llamadas cruzadas entre `ADMIN` y `USER`, nunca entre dos `ADMIN` ni dos `USER`) con autorización a nivel de recurso (solo `receiver` acepta/rechaza; solo `caller` cancela en `ringing`).

---

## Concurrencia y Transacciones

### 23. ¿Qué sucede si dos usuarios intentan crear llamadas simultáneamente?
`create_call()` adquiere bloqueos pesimistas (`with_for_update()`) sobre las filas de ambos participantes en `users`, **ordenadas por `User.id`**. Si A intenta llamar a B al mismo tiempo que B llama a A (o C llama a B), la segunda transacción queda esperando en PostgreSQL hasta que la primera haga `commit()` o `rollback()`, y luego verá la llamada recién creada en `busy_statement`, recibiendo `409 UserBusyError`.

### 24. ¿Qué es un bloqueo pesimista y qué hace `with_for_update()`?
Un bloqueo pesimista asume que habrá contención y bloquea las filas desde su lectura para que otras transacciones no puedan modificarlas ni bloquearlas hasta el final de la transacción. `with_for_update()` traduce la consulta a `SELECT ... FOR UPDATE` en PostgreSQL.

### 25. ¿Por qué bloqueas usuarios y llamadas en un orden determinado (`order_by(User.id)`, `order_by(Call.id)`)?
Para **prevenir deadlocks**. Si la transacción 1 bloquea primero al usuario A y luego al B, y la transacción 2 bloquea primero al B y luego al A, ambas quedarían esperando indefinidamente. Ordenar siempre por UUID ascendente garantiza un orden global único de adquisición de bloqueos.

### 26. ¿Qué diferencia existe entre `flush()` y `commit()`?
- `flush()`: Envía las sentencias SQL pendientes (`INSERT`, `UPDATE`) a PostgreSQL dentro de la transacción actual para que sean visibles en consultas posteriores de la misma sesión (como `busy_statement` en `create_call()`), **manteniendo los bloqueos abiertos** y pudiendo revertirse con `rollback()`.
- `commit()`: Confirma definitivamente la transacción en PostgreSQL y libera todos los bloqueos `FOR UPDATE`.

### 27. ¿Qué significa `.execution_options(populate_existing=True)`?
Le indica a SQLAlchemy que, aunque el objeto ya exista en la *identity map* (caché de primer nivel de la sesión), sobrescriba sus atributos con los datos frescos leídos de PostgreSQL. Es fundamental tras `with_for_update()` o después de un `commit()` previo (como `expire_unanswered_calls()`) para no decidir sobre estado en memoria obsoleto.

### 28. ¿Qué sucede si falla una transacción?
En `user_service.py` y `routers/calls.py` (`execute_call_action`), ante cualquier excepción se ejecuta `db.rollback()`, revirtiendo cambios no confirmados y liberando inmediatamente los bloqueos de fila en PostgreSQL.

---

## WebRTC y LiveKit

### 29. ¿Por qué LiveKit en lugar de implementar WebRTC desde cero?
Implementar WebRTC desde cero requiere construir señalización propia (SDP/ICE), servidores STUN/TURN para atravesar NAT/firewalls, manejo de reconexiones y un SFU (*Selective Forwarding Unit*). LiveKit Cloud resuelve toda la infraestructura multimedia y de red, permitiendo que el backend se concentre en autenticación, permisos, estado de llamadas y emisión de tokens JWT.

### 30. ¿Cómo consigues privacidad sin utilizar números telefónicos?
Los contactos (`CallContactResponse`) solo exponen `id` (UUID), `name` y `role`. Al generar el token de LiveKit (`generate_token`), la identidad del participante es `str(user.id)` y la sala es `call-<uuid>`. Ninguna parte conoce ni transmite números telefónicos ni correos electrónicos en el canal multimedia.

### 31. ¿Cómo impides que terceros ingresen a una llamada?
Por tres capas combinadas:
1. El backend solo emite tokens en `POST /calls/{id}/token` si el usuario autenticado es `caller_id` o `receiver_id`.
2. El JWT restringe `room=call.room_name` y `room_create=False` con un TTL de 2 minutos.
3. La sala se crea explícitamente con `max_participants=2`, por lo que LiveKit rechaza cualquier tercer participante.

### 32. ¿Por qué desactivaste la creación automática de salas (`room_create=False`) y qué pasa si alguien reutiliza un token anterior?
Con `room_create=False`, solo el backend puede crear salas vía API Twirp al aceptar la llamada (`accept_call`). Cuando una llamada termina o falla, `close_room()` elimina la sala en LiveKit. Si alguien intenta reutilizar un JWT anterior (aún dentro de sus 2 minutos de validez), LiveKit rechazará la conexión porque la sala no existe y el token no tiene permiso para recrearla. Esto impide el reingreso, aunque no revoca criptográficamente el JWT.

### 33. ¿Qué ocurre cuando un token multimedia expira?
El token tiene un TTL de 2 minutos (`timedelta(minutes=2)`). Si expira antes de que el cliente se conecte a LiveKit, LiveKit rechaza el handshake y el cliente debe solicitar un nuevo token a `POST /calls/{id}/token` (si la llamada sigue en `connecting` o `in_progress`). Una vez conectado a la sala, la sesión WebRTC activa no depende de que el token inicial siga sin expirar para mantenerse abierta.

---

## Máquina de estados y Sincronización

### 34. ¿Por qué una llamada aceptada pasa a `connecting` y no inmediatamente a `in_progress`?
Porque pulsar "Aceptar" (`accept_call`) solo confirma la intención del receptor y crea la sala en LiveKit; en ese instante ninguno de los dos clientes ha establecido aún el flujo WebRTC de audio. La llamada pasa a `in_progress` (y fija `started_at`) solo cuando `reconcile_call()` confirma que **ambos** participantes están en estado `ParticipantInfo.ACTIVE` en LiveKit.

### 35. ¿Qué ocurre cuando nadie contesta, o cuando se acepta pero no logran conectarse?
- **Nadie contesta**: `expire_unanswered_calls()` marca como `missed` (duración 0) toda llamada en `ringing` cuya antigüedad supere `CALL_RING_TIMEOUT_SECONDS` (60s).
- **Aceptada sin conexión completa**: Si en `connecting` transcurren `CALL_CONNECTION_DEADLINE_SECONDS` (120s) desde `requested_at` sin que ambos estén `ACTIVE`, `reconcile_call()` cierra la sala en LiveKit y marca la llamada como `failed` (duración 0).

### 36. ¿Qué sucede si ambos participantes cierran el navegador y cómo se recuperan las llamadas abandonadas?
La llamada queda temporalmente en `connecting` o `in_progress` en PostgreSQL mientras en LiveKit expira por `empty_timeout=120` o `departure_timeout=20`. Cuando cualquiera de los dos usuarios vuelve a consultar o intenta iniciar una nueva llamada, `create_call()` ejecuta `reconcile_active_calls()` (o el cliente llama a `POST /calls/{id}/sync`), detecta que no están ambos presentes en LiveKit, cierra la sala si aún existe y transiciona la llamada a `failed` o `completed`, liberando a los usuarios para nuevas llamadas.

### 37. ¿Cómo calculas la duración de una llamada y qué diferencia hay entre polling y webhooks?
La duración se calcula en el backend como `max(0, int((now - call.started_at).total_seconds()))` en `end_call()` o `reconcile_call()`.
Como el sistema usa **polling** (`POST /calls/{id}/sync`) y reconciliación perezosa en lugar de **webhooks** automáticos de LiveKit (`participant_joined`, `participant_left`, `room_finished`), `started_at` y `ended_at` reflejan el instante en que el backend consulta a LiveKit, no el milisegundo exacto del evento multimedia.

---

## Manejo de errores, Consistencia y Escalabilidad

### 38. ¿Qué ocurre si LiveKit deja de responder, o si LiveKit ejecuta una operación pero PostgreSQL falla después? ¿Qué mejorarías para miles de usuarios?
- **Si LiveKit no responde**: `livekit_service.py` aplica un timeout de 5 segundos y lanza `LiveKitServiceError`, que los routers traducen a HTTP `503` haciendo `db.rollback()`.
- **Si LiveKit tiene éxito pero `db.commit()` falla después**: Puede quedar una sala huérfana en LiveKit (mitigada por `empty_timeout=120`) o una llamada en PostgreSQL que aún figura activa aunque la sala ya fue cerrada (corregida luego por `reconcile_call()`).
- **Mejoras para miles de usuarios**:
  1. Integrar **webhooks firmados de LiveKit** para transiciones en tiempo real y duración exacta sin polling.
  2. Migrar a **SQLAlchemy asíncrono (`AsyncSession`)** para eliminar `asyncio.run()`.
  3. Sacar las llamadas HTTP a LiveKit fuera de las transacciones con `FOR UPDATE` (patrón *outbox* o compensación).
  4. Añadir un **worker periódico** para expirar/reconciliar llamadas sin depender de la siguiente petición HTTP, y notificación *push*/WebSocket para llamadas entrantes.
