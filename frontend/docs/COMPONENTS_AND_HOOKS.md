# Referencia de Componentes, Contextos y Hooks

---

## 1. Contextos globales (`src/context/`)

### `SessionProvider` (`src/context/SessionProvider.tsx`) & `useSession` (`src/context/session.ts`)
- **Responsabilidad**: Administrar la sesión autenticada (`user`, `pending`, `error`, `expired`), restaurar sesión al inicio vía `GET /auth/me`, ejecutar `login`/`logout` y limpiar la caché de TanStack Query al expirar o cambiar de usuario.
- **Estado y caché**: `useQuery(['session'])` con `staleTime: Infinity` y `retry: false`; estado local `expired` activado por `sessionEvents`.
- **Relación**: Envuelve a `AppRouter` en `App.tsx`.

### `CallProvider` (`src/context/CallProvider.tsx`) & `useCommunication` (`src/context/communication.ts`)
- **Responsabilidad**: Orquestar globalmente las llamadas activas mientras el usuario navega por la aplicación.
- **Props**: `user`, `children`, `notify`, `logout`.
- **Consultas gestionadas**:
  - `['recover-call', user.id]`: `findCurrentCall()` al montar.
  - `['incoming', user.id]`: `calls.incoming()` cada `2_000` ms.
  - `['active-call', user.id, call?.id]`: `calls.get()` o `calls.sync()` cada `2_500` ms cuando `!!call && !busy`.
- **Estado y refs**: `call`, `busy`, `ready`, refs `current`, `handled` (IDs terminales ya procesados) y `operation` (exclusión mutua).
- **Relación**: Montado en `AuthenticatedRoutes` por encima de `DashboardLayout`; renderiza `<CallPanel />` de forma diferida (`React.lazy`).

---

## 2. Hooks personalizados (`src/hooks/`)

### `useContacts` y `useHistory` (`src/hooks/data.ts`)
- **`useContacts()`**: Consulta `GET /calls/contacts` con `queryKey: ['contacts', user?.id]`, `staleTime: 20_000` ms y `refetchInterval: 30_000` ms.
- **`useHistory(offset, limit)`**: Consulta `GET /calls` paginado con `queryKey: ['history', user?.id, offset, limit]`.

### `useVoice(callId)` (`src/hooks/useVoice.ts`)
- **Responsabilidad**: Gestionar la conexión WebRTC con LiveKit (`Room`), micrófono local, audio remoto y limpieza de recursos.
- **Parámetros**: `callId: string | undefined` (cuando es `undefined`, p. ej. en `ringing`, no se conecta).
- **Retorno**: `{ audioHost, voice, microphoneBusy, toggleMicrophone, playAudio, retry }`.
- **Mecanismos clave**:
  - `queueMicrotask()` para evitar conexiones duplicadas en React `StrictMode`.
  - `AbortController` para cancelar `POST /calls/{id}/token` y detener tracks si se desmonta durante la solicitud de permisos.
  - `microphoneLock` (`useRef`) para serializar `toggleMicrophone()`.
  - Limpieza en `useEffect`: `detach()` de elementos `<audio>`, `room.removeAllListeners()` y `room.disconnect()`.

---

## 3. Enrutamiento y Layout

### `AppRouter` (`src/routes/AppRouter.tsx`)
- **Responsabilidad**: Mostrar `SessionScreen` mientras carga o falla `/auth/me`, `/login` si no hay usuario, o `AuthenticatedRoutes` (`React.lazy` con `key={user.id}`) si hay sesión.

### `AuthenticatedRoutes` (`src/routes/AuthenticatedRoutes.tsx`)
- **Responsabilidad**: Montar `CallProvider`, `DashboardLayout` y las rutas `/`, `/contactos`, `/historial`, `/usuarios` (protegida por `user.role === 'admin'`) y `*` (`NotFoundPage`).

### `DashboardLayout` (`src/layouts/DashboardLayout.tsx`)
- **Responsabilidad**: Barra lateral colapsable en escritorio, `Drawer` móvil, `topbar` con estado de llamada activa y menú de perfil (`signOut`), enlace `skip-link` y `<Outlet />`.

---

## 4. Componentes (`src/components/`)

| Componente | Ubicación | Responsabilidad | Props principales |
| :--- | :--- | :--- | :--- |
| **`CallPanel`** | `CallPanel.tsx` | Diálogo modal o panel minimizado (`call-mini`) de llamada activa; integra `useVoice` y `CallTimer`. | `call`, `peer`, `outgoing`, `busy`, `syncProblem`, `act` |
| **`ContactList`** | `ContactList.tsx` | Cuadrícula de tarjetas de contactos autorizados con botón `Llamar` deshabilitado si `!canCall`. | `contacts` |
| **`HistoryTable`** | `HistoryTable.tsx` | Tabla accesible de historial con dirección, estado, fechas UTC formateadas y duración. | `records`, `userId`, `contacts`, `compact` |
| **`UserEditor`** | `UserEditor.tsx` | Modal para crear usuarios o editar el nombre de uno existente (`useQuery` para detalle). | `id?`, `onClose`, `onSaved` |
| **`Pagination`** | `Pagination.tsx` | Botones `Anterior`/`Siguiente` basados en `pageSize = 10`. | `page`, `hasNext`, `onChange` |
| **`Shared`** | `Shared.tsx` | `Brand`, `PersonAvatar`, `PageHeading`, `Loading`, `ErrorState`, `Empty`, `CallStatusChip`, `ConfirmDialog`. | Varias según componente |

---

## 5. Páginas (`src/pages/`)

| Página | Ruta | Rol | Descripción |
| :--- | :--- | :--- | :--- |
| **`LoginPage`** | `/login` | Pública | Formulario de acceso con toggle de contraseña y aviso de sesión expirada. |
| **`DashboardPage`** | `/` | Todos | Hero personalizado por rol, métricas sobre los últimos 100 registros, top 3 contactos y top 5 llamadas. |
| **`ContactsPage`** | `/contactos` | Todos | Directorio de contactos autorizados con búsqueda local por nombre. |
| **`CallHistoryPage`** | `/historial` | Todos | Historial paginado con filtros locales de estado y dirección sobre la página actual. |
| **`UsersPage`** | `/usuarios` | `admin` | CRUD paginado de usuarios con filtros locales, `UserEditor` y confirmación de activación/desactivación. |
| **`NotFoundPage`** | `*` | Todos | Mensaje 404 con botón de regreso a `/`. |
