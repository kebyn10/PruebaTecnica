# Arquitectura del Frontend (Nexo)

## 1. Descripción general

El frontend de **Nexo** es una aplicación SPA (*Single Page Application*) desarrollada con React 19, TypeScript y Vite que provee la interfaz de comunicación privada por voz entre portería (`admin`) y residentes (`user`).

El diseño arquitectónico separa estrictamente:
- **Estado de servidor y sincronización HTTP** (TanStack Query + Axios).
- **Estado global de sesión y comunicación** (Context API: `SessionProvider` y `CallProvider`).
- **Canal multimedia WebRTC** (hook `useVoice` sobre `livekit-client`).
- **Capa visual y enrutamiento** (Material UI, Emotion, `index.css` y React Router DOM).

---

## 2. Stack tecnológico y justificación

| Tecnología | Versión | Responsabilidad y justificación |
| :--- | :--- | :--- |
| **React** | 19.3 | Composición declarativa de UI, `StrictMode` y `React.lazy` para dividir código (`AuthenticatedRoutes`, `CallPanel`). |
| **TypeScript** | ~7.0 | Tipado estático estricto de contratos de API (`types.ts`), estados de llamada (`CallStatus`) y props. |
| **Vite** | 8.4 | Servidor de desarrollo rápido, empaquetado optimizado y proxy `/api` con `changeOrigin: false`. |
| **Material UI + Emotion** | 9.6 / 11.14 | Sistema de diseño consistente (`ThemeProvider`, `CssBaseline`, `Dialog`, `Table`, `Snackbar`) con soporte responsivo. |
| **TanStack React Query** | 5.108 | Caché de servidor, deduplicación, invalidación, `AbortSignal`, polling condicional y estados `isPending`/`isError`. |
| **Axios** | 1.22 | Cliente HTTP con `withCredentials: true`, timeout de 15s, interceptores para 401 y mapeo de errores. |
| **React Router DOM** | 7.18 | Enrutamiento declarativo, protección de rutas privadas/administrativas y redirecciones. |
| **LiveKit Client** | 2.26 | SDK WebRTC para conectar a salas, publicar micrófono y reproducir audio remoto. |

---

## 3. Arquitectura modular y flujo de datos

```text
Componente React (Page / Component)
        ↓
Hook o Contexto (useSession / useCommunication / useContacts / useHistory / useVoice)
        ↓
Servicio HTTP (src/api/auth.ts, users.ts, calls.ts)
        ↓
Instancia Axios (src/api/client.ts: baseURL '/api', withCredentials: true)
        ↓
Proxy de Vite (vite.config.ts: /api -> http://127.0.0.1:8000, changeOrigin: false)
        ↓
FastAPI (Backend) ──▶ PostgreSQL (sesiones, usuarios, llamadas) / LiveKit Cloud (salas, JWT, audio WebRTC)
```

### Diagrama de componentes y proveedores

```mermaid
flowchart TB
    Main["main.tsx (StrictMode)"] --> App["App.tsx (ThemeProvider, QueryClientProvider, BrowserRouter, Snackbar)"]
    App --> SessionP["SessionProvider (GET /auth/me, sessionEvents)"]
    SessionP --> AppRouter["AppRouter.tsx"]
    AppRouter -->|"!user"| Login["LoginPage.tsx"]
    AppRouter -->|"user (lazy, key=user.id)"| AuthRoutes["AuthenticatedRoutes.tsx"]
    AuthRoutes --> CallP["CallProvider.tsx (Polling + Estado Global)"]
    CallP --> Layout["DashboardLayout.tsx (Sidebar + Topbar + Outlet)"]
    CallP -->|"call activa (lazy)"| CallPanel["CallPanel.tsx + useVoice.ts"]
    Layout --> Pages["DashboardPage | ContactsPage | CallHistoryPage | UsersPage | NotFoundPage"]
    CallPanel <-->|"WebRTC Audio (JWT)"| LiveKit["LiveKit Cloud"]
```

---

## 4. Flujo de autenticación y seguridad

1. **Restauración al recargar**: `SessionProvider` ejecuta `useQuery(['session'], auth.me)` con `staleTime: Infinity`. Si el backend devuelve `401`, `auth.me` retorna `null` sin lanzar error y `AppRouter` muestra `LoginPage`.
2. **Cookies `HttpOnly` y CSRF**: El frontend nunca lee el token de sesión (inaccesible por JS gracias a `HttpOnly`). Axios envía la cookie automáticamente mediante `withCredentials: true`. En desarrollo, el proxy de Vite usa `changeOrigin: false` para conservar `Origin: http://localhost:5173`, permitiendo que FastAPI valide `require_trusted_origin`.
3. **Control de expiración sin condiciones de carrera**: `client.ts` mantiene un contador `sessionVersion` y un `WeakMap` por petición. Si una petición de una sesión anterior responde `401` tarde, se ignora; solo un `401` de la sesión vigente (excluyendo `/auth/login` y `/auth/me`) dispara `sessionEvents` (`'expired'`), limpiando caché y mostrando el aviso en `LoginPage`.
4. **Cambio de usuario**: `AppRouter` renderiza `<AuthenticatedRoutes key={user.id} />`, garantizando el desmontaje y reinicio completo de `CallProvider` si cambia el usuario.
5. **Autorización visual vs servidor**: `AuthenticatedRoutes` oculta `/usuarios` si `user.role !== 'admin'`, pero la seguridad real reside en FastAPI (`require_admin`, `get_call_by_id`).

---

## 5. Ciclo de vida global de llamadas y sincronización

- **Persistencia entre pantallas**: `CallProvider` envuelve a `DashboardLayout` (no está dentro de una página), por lo que navegar entre Inicio, Contactos, Historial o Usuarios mantiene intactos el estado `call`, el `<CallPanel />` y la conexión WebRTC `Room`.
- **Polling HTTP vs WebRTC**:
  - `incoming` consulta `GET /calls/incoming` cada **2.000 ms**.
  - `monitored` consulta `GET /calls/{id}` (si está en `ringing` o restaurando audio tras recarga) o `POST /calls/{id}/sync` (en `connecting` o `in_progress`) cada **2.500 ms**.
  - `LiveKit` gestiona aparte el flujo de audio en tiempo real sobre WebRTC.
- **Serialización**: `exclusive()` en `CallProvider` usa `operation.current` y `client.cancelQueries(['active-call', user.id])` para evitar que un polling en curso sobrescriba una transición iniciada por el usuario (`start`, `act`, `signOut`).

---

## 6. Limitaciones y estado real de pruebas

- **Pruebas verificadas previamente**: `npm run build`, `npm run lint`, integración HTTP con FastAPI/PostgreSQL, autenticación, RBAC, CRUD de usuarios, ciclo de llamadas, emisión de tokens y cierre de salas.
- **Pendiente de validación completa**:
  - Audio bidireccional real desde React con dos micrófonos físicos.
  - Recuperación completa de una llamada activa tras recargar el navegador (existe lógica `recovery` + `restoringAudio`, pendiente de prueba integral).
  - Validación visual exhaustiva en escritorio, tablet y móvil.
  - Optimización del tamaño de chunks JS (aviso de Vite por `livekit-client` / `@mui`).
- **Filtros locales**: La búsqueda en `ContactsPage` y los filtros en `CallHistoryPage` y `UsersPage` operan sobre los registros ya cargados de la página actual.
