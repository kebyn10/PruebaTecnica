# Integración con la API (Axios + Vite Proxy + TanStack Query)

## 1. Configuración de Axios y Proxy de Vite

- **Instancia Axios (`src/api/client.ts`)**:
  - `baseURL: '/api'`
  - `withCredentials: true` (envía y recibe la cookie `HttpOnly` `session_token`)
  - `timeout: 15_000` (15 segundos)
- **Proxy de desarrollo (`vite.config.ts`)**:
  - Redirige `/api/*` hacia `http://127.0.0.1:8000` eliminando el prefijo `/api`.
  - Usa **`changeOrigin: false`** para preservar `Origin: http://localhost:5173`, requisito indispensable para pasar la validación CSRF (`require_trusted_origin`) de FastAPI.
  - *Nota de producción*: En producción no existe el servidor de desarrollo de Vite; un proxy inverso (Nginx/Caddy/Cloudflare) debe enrutar `/api` al backend bajo el mismo origen o configurar `APP_ALLOWED_ORIGINS` con el dominio del frontend.

---

## 2. Endpoints consumidos

| Método | Ruta FastAPI | Servicio TS | Request / Params | Response TS | Rol | Consumidor |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/auth/me` | `auth.me()` | — | `User \| null` (401 -> `null`) | Autenticado | `SessionProvider` |
| `POST` | `/auth/login` | `auth.login()` | `Credentials` | `User` (+ cookie) | Público | `SessionProvider` / `LoginPage` |
| `POST` | `/auth/logout` | `auth.logout()` | — | `204` | Autenticado | `SessionProvider` / `CallProvider` |
| `GET` | `/users` | `users.list()` | `offset`, `limit` | `User[]` | `admin` | `UsersPage` |
| `GET` | `/users/{id}` | `users.get()` | `id` | `User` | `admin` | `UserEditor` |
| `POST` | `/users` | `users.create()` | `UserCreate` | `User` (`201`) | `admin` | `UserEditor` |
| `PATCH` | `/users/{id}` | `users.update()` | `id`, `UserUpdate` | `User` | `admin` | `UserEditor`, `UsersPage` |
| `GET` | `/calls` | `calls.list()` | `offset`, `limit` | `Call[]` | Todos | `useHistory`, `CallProvider` |
| `GET` | `/calls/incoming` | `calls.incoming()` | — | `Call[]` | Todos | `CallProvider` (polling 2s) |
| `GET` | `/calls/contacts` | `calls.contacts()` | — | `Contact[]` | Todos | `useContacts` (polling 30s) |
| `POST` | `/calls` | `calls.create()` | `{ receiver_id }` | `Call` (`201`) | Todos | `CallProvider.start()` |
| `GET` | `/calls/{id}` | `calls.get()` | `id` | `Call` | Participante | `CallProvider` |
| `POST` | `/calls/{id}/accept` | `calls.action(id, 'accept')` | `id` | `Call` | Receptor | `CallProvider.act()` |
| `POST` | `/calls/{id}/reject` | `calls.action(id, 'reject')` | `id` | `Call` | Receptor | `CallProvider.act()` |
| `POST` | `/calls/{id}/cancel` | `calls.action(id, 'cancel')` | `id` | `Call` | Emisor | `CallProvider.act()` |
| `POST` | `/calls/{id}/end` | `calls.action(id, 'end')` | `id` | `Call` | Participante | `CallProvider.act()` |
| `POST` | `/calls/{id}/sync` | `calls.sync()` | `id` | `Call` | Participante | `CallProvider` (polling 2.5s) |
| `POST` | `/calls/{id}/token` | `calls.token()` | `id` | `CallToken` | Participante | `useVoice` |

---

## 3. Manejo de códigos HTTP en la interfaz

`errorMessage()` y `statusOf()` en `src/api/client.ts` traducen las respuestas del servidor:

- **200 / 201 / 204**: Operación exitosa; actualiza estado de React y/o invalida cachés de TanStack Query.
- **401 Unauthorized**: En `/auth/me` devuelve `null`. En cualquier otro endpoint protegido (excepto `/auth/login`), el interceptor de Axios emite `sessionEvents` (`'expired'`), limpia caché y redirige a `LoginPage` con aviso.
- **403 Forbidden**: Traduce `'Untrusted request origin.'` o `'Administrator accounts cannot be deactivated.'` a mensajes claros en español.
- **404 Not Found**: `'User not found.'`, `'Call not found.'` o `'Participant unavailable.'` mostrados en `Alert` o `Snackbar`.
- **409 Conflict**: Por ejemplo `'One of the participants is busy.'`, `'A user with this email already exists.'` o `'The call is not ringing.'`; `CallProvider.act()` además consulta `calls.get()` para resincronizar el estado real.
- **422 Unprocessable Entity**: Muestra `'Revisa los datos ingresados.'`.
- **503 Service Unavailable**: Indica indisponibilidad temporal (p. ej. fallo de LiveKit en el backend); el polling reintenta automáticamente en el siguiente ciclo.
