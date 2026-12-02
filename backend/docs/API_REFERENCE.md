# Referencia de API (Backend)

Todas las rutas protegidas autentican mediante la cookie `HttpOnly` llamada `session_token`.
Las rutas que modifican estado (`POST`, `PATCH`) exigen además la cabecera `Origin` incluida en `APP_ALLOWED_ORIGINS` (protección CSRF; de lo contrario responden `403`).

---

## Salud del servicio

### `GET /health`
- **Autorización**: Pública.
- **Respuesta (`200 OK`)**:
```json
{
  "status": "ok"
}
```

---

## Autenticación (`/auth`)

### `POST /auth/login`
Autentica al usuario y emite la cookie de sesión `session_token` (`HttpOnly`, `SameSite=Strict`, `Max-Age=28800`, `Cache-Control: no-store`).

- **Autorización**: Pública + `require_trusted_origin`.
- **Request Body (`LoginRequest`)**:
```json
{
  "email": "porteria@edificio.com",
  "password": "PasswordSegura123"
}
```
- **Response Body (`200 OK` - `UserResponse`)**:
```json
{
  "id": "11111111-1111-1111-1111-111111111111",
  "name": "Portería Principal",
  "email": "porteria@edificio.com",
  "role": "admin",
  "is_active": true,
  "created_at": "2026-12-01T20:00:00Z",
  "updated_at": "2026-12-01T20:00:00Z"
}
```
- **Códigos HTTP**: `200`, `401` (credenciales inválidas o usuario inactivo), `403` (origen no confiable), `422` (validación).
- **Reglas de negocio**: El correo se normaliza a minúsculas. Siempre se ejecuta verificación Argon2 (con `DUMMY_PASSWORD_HASH` si el usuario no existe) para mitigar enumeración por tiempo.

### `POST /auth/logout`
Revoca la sesión actual en PostgreSQL (`revoked_at`) y elimina la cookie del navegador.

- **Autorización**: Cookie opcional + `require_trusted_origin`.
- **Request Body**: Ninguno.
- **Códigos HTTP**: `204 No Content`, `403` (origen no confiable).

### `GET /auth/me`
Retorna el perfil del usuario autenticado con `Cache-Control: no-store`.

- **Autorización**: Usuario autenticado (`get_current_user`).
- **Response Body (`200 OK`)**: `UserResponse`.
- **Códigos HTTP**: `200`, `401` (sin cookie, sesión expirada/revocada o usuario inactivo).

---

## Usuarios (`/users`)

Todo el grupo `/users` requiere rol `admin` (`require_admin`).

### `POST /users`
Crea una nueva cuenta de usuario (`admin` o `user`).

- **Autorización**: `admin` + `require_trusted_origin`.
- **Request Body (`UserCreate`)**:
```json
{
  "name": "Apartamento 402",
  "email": "apto402@edificio.com",
  "password": "ClaveResidente2026",
  "role": "user"
}
```
- **Response Body (`201 Created`)**: `UserResponse`.
- **Códigos HTTP**: `201`, `401`, `403` (no admin o CSRF), `409` (correo duplicado), `422`.
- **Reglas de negocio**: `name` se recorta con `.strip()` (mínimo 2, máximo 100 caracteres); `password` entre 8 y 128 caracteres; `email` en minúsculas.

### `GET /users`
Lista usuarios paginados ordenados por `created_at DESC, id ASC`.

- **Autorización**: `admin`.
- **Query Params**: `offset` (int >= 0, default `0`), `limit` (int 1..100, default `100`).
- **Response Body (`200 OK`)**: `list[UserResponse]`.
- **Códigos HTTP**: `200`, `401`, `403`, `422`.

### `GET /users/{user_id}`
Obtiene el detalle de un usuario por UUID.

- **Autorización**: `admin`.
- **Path Params**: `user_id` (`uuid.UUID`).
- **Response Body (`200 OK`)**: `UserResponse`.
- **Códigos HTTP**: `200`, `401`, `403`, `404` (usuario no encontrado), `422`.

### `PATCH /users/{user_id}`
Actualiza parcialmente `name` y/o `is_active` de un usuario.

- **Autorización**: `admin` + `require_trusted_origin`.
- **Path Params**: `user_id` (`uuid.UUID`).
- **Request Body (`UserUpdate`)**:
```json
{
  "name": "Apartamento 402 - Familia Pérez",
  "is_active": false
}
```
- **Response Body (`200 OK`)**: `UserResponse`.
- **Códigos HTTP**: `200`, `401`, `403` (no admin, CSRF o intento de desactivar un `admin`), `404`, `422` (cuerpo vacío o campos `null`).
- **Reglas de negocio**: Usa bloqueo pesimista (`FOR UPDATE`). Si `is_active` pasa a `false`, revoca todas las sesiones activas del usuario en la misma transacción.

---

## Llamadas (`/calls`)

Todas las rutas requieren usuario autenticado (`get_current_user`).

### `POST /calls`
Inicia una llamada en estado `ringing`.

- **Autorización**: Usuario autenticado + `require_trusted_origin`.
- **Request Body (`CallCreate`)**:
```json
{
  "receiver_id": "22222222-2222-2222-2222-222222222222"
}
```
- **Response Body (`201 Created` - `CallResponse`)**:
```json
{
  "id": "33333333-3333-3333-3333-333333333333",
  "caller_id": "11111111-1111-1111-1111-111111111111",
  "receiver_id": "22222222-2222-2222-2222-222222222222",
  "status": "ringing",
  "requested_at": "2026-12-01T21:00:00Z",
  "started_at": null,
  "ended_at": null,
  "duration_seconds": null
}
```
- **Códigos HTTP**: `201`, `400` (autollamada o mismo rol), `401`, `403` (CSRF), `404` (participante no existe o inactivo), `409` (algún participante ocupado), `422`, `503` (si falla LiveKit al reconciliar llamadas previas).
- **Reglas de negocio**: Solo se permiten llamadas entre `admin` y `user`. Expira llamadas vencidas, bloquea ambos usuarios por `id`, reconcilia llamadas activas previas y verifica que ninguno tenga llamadas en `ringing`, `connecting` o `in_progress`.

### `GET /calls/incoming`
Lista llamadas entrantes vigentes en estado `ringing` para el usuario actual.

- **Autorización**: Usuario autenticado.
- **Response Body (`200 OK`)**: `list[CallResponse]`.
- **Códigos HTTP**: `200`, `401`.

### `GET /calls/contacts`
Lista contactos activos del rol contrario (portería ve residentes; residente ve portería).

- **Autorización**: Usuario autenticado.
- **Response Body (`200 OK` - `list[CallContactResponse]`)**:
```json
[
  {
    "id": "22222222-2222-2222-2222-222222222222",
    "name": "Apartamento 402",
    "role": "user"
  }
]
```
- **Códigos HTTP**: `200`, `401`.

### `GET /calls`
Lista el historial paginado de llamadas donde el usuario es emisor o receptor.

- **Autorización**: Usuario autenticado.
- **Query Params**: `offset` (int >= 0, default `0`), `limit` (int 1..100, default `100`).
- **Response Body (`200 OK`)**: `list[CallResponse]`.
- **Códigos HTTP**: `200`, `401`, `422`.

### `GET /calls/{call_id}`
Obtiene el detalle de una llamada si el usuario es participante (`caller_id` o `receiver_id`).

- **Autorización**: Participante de la llamada.
- **Response Body (`200 OK`)**: `CallResponse`.
- **Códigos HTTP**: `200`, `401`, `404` (no existe o no es participante), `422`.

### `POST /calls/{call_id}/accept`
Acepta una llamada `ringing`, crea la sala en LiveKit (`max_participants=2`) y cambia a `connecting`.

- **Autorización**: `receiver_id` de la llamada + `require_trusted_origin`.
- **Response Body (`200 OK`)**: `CallResponse`.
- **Códigos HTTP**: `200`, `401`, `403` (no es el receptor o CSRF), `404`, `409` (no está en `ringing`), `503` (fallo al crear sala LiveKit).

### `POST /calls/{call_id}/reject`
Rechaza una llamada `ringing` (`rejected`, duración `0`).

- **Autorización**: `receiver_id` de la llamada + `require_trusted_origin`.
- **Response Body (`200 OK`)**: `CallResponse`.
- **Códigos HTTP**: `200`, `401`, `403`, `404`, `409`.

### `POST /calls/{call_id}/cancel`
Cancela una llamada `ringing` (`canceled`, duración `0`).

- **Autorización**: `caller_id` de la llamada + `require_trusted_origin`.
- **Response Body (`200 OK`)**: `CallResponse`.
- **Códigos HTTP**: `200`, `401`, `403`, `404`, `409`.

### `POST /calls/{call_id}/token`
Genera un JWT efímero de LiveKit (TTL 2 minutos, solo micrófono) para unirse a la sala.

- **Autorización**: Participante de la llamada + `require_trusted_origin`.
- **Response Body (`200 OK` - `CallTokenResponse`)**:
```json
{
  "server_url": "wss://example-project.livekit.cloud",
  "participant_token": "<jwt-efimero-livekit>"
}
```
- **Códigos HTTP**: `200`, `401`, `403` (CSRF), `404`, `409` (llamada no está en `connecting` ni `in_progress`).

### `POST /calls/{call_id}/sync`
Consulta participantes activos en LiveKit y actualiza la máquina de estados (`connecting -> in_progress`, `connecting -> failed` tras 120s, o `in_progress -> completed` si falta un participante).

- **Autorización**: Participante de la llamada + `require_trusted_origin`.
- **Response Body (`200 OK`)**: `CallResponse`.
- **Códigos HTTP**: `200`, `401`, `403` (CSRF), `404`, `503` (LiveKit no disponible).

### `POST /calls/{call_id}/end`
Cierra la sala en LiveKit y finaliza la llamada (`completed` con duración si ya tenía `started_at`, o `canceled` con duración `0` si seguía en `connecting`).

- **Autorización**: Participante de la llamada + `require_trusted_origin`.
- **Response Body (`200 OK`)**: `CallResponse`.
- **Códigos HTTP**: `200`, `401`, `403` (CSRF), `404`, `409` (no está en `connecting` ni `in_progress`), `503` (LiveKit no disponible).
