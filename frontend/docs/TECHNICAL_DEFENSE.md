# Guía de Sustentación Técnica (Frontend - Nexo)

Guía de estudio con **45 preguntas técnicas** fundamentadas en el código real de `frontend/`.

---

## React y TypeScript

### 1. ¿Por qué utilizaste React y TypeScript?
React permite componer la UI de forma declarativa (como el layout compartido y los estados condicionales de `CallPanel`), mientras que TypeScript valida en tiempo de compilación que las respuestas de FastAPI (`User`, `Call`, `CallToken`), los 8 estados de `CallStatus` y las props entre componentes coincidan exactamente con el contrato del backend.

### 2. ¿Qué ventaja ofrece Vite?
Arranque instantáneo en desarrollo mediante ESM nativo, HMR veloz, empaquetado con Rollup/Rolldown y un proxy `/api` integrado en `vite.config.ts` que evita problemas de CORS y conserva el `Origin` real del navegador.

### 3. ¿Cómo está organizada la arquitectura del frontend?
En capas dentro de `src/`: `api/` (Axios + servicios por dominio), `context/` (`SessionProvider`, `CallProvider`), `hooks/` (`data.ts`, `useVoice.ts`), `routes/` (`AppRouter`, `AuthenticatedRoutes`), `layouts/` (`DashboardLayout`), `components/` (UI reutilizable y `CallPanel`), `pages/` (vistas por ruta), más `types.ts`, `utils.ts`, `theme.ts` y `config.ts`.

### 4. ¿Qué diferencia existe entre `props` y `estado`?
Las `props` son datos inmutables que un componente padre pasa a un hijo (por ejemplo `call` y `act` de `CallProvider` hacia `CallPanel`). El `estado` (`useState`) pertenece internamente al componente y dispara re-renderizados cuando cambia (por ejemplo `minimized` dentro de `CallPanel` o `search` en `ContactsPage`).

### 5. ¿Qué hace `useEffect`?
Sincroniza un componente con sistemas externos tras el renderizado: suscripción a `sessionEvents` en `SessionProvider`, reacción a datos de polling en `CallProvider`, temporizador de `CallTimer` y ciclo de vida de la conexión LiveKit `Room` en `useVoice`.

### 6. ¿Cómo funcionan sus dependencias y su función de limpieza?
El arreglo de dependencias determina cuándo se vuelve a ejecutar el efecto (p. ej. `[callId, attempt]` en `useVoice`). La función de retorno (*cleanup*) se ejecuta antes de re-ejecutar el efecto o al desmontar el componente, liberando intervalos (`clearInterval`), listeners (`removeEventListener`, `room.removeAllListeners()`), peticiones (`controller.abort()`) y conexiones (`room.disconnect()`).

### 7. ¿Por qué utilizas `useRef`?
Para guardar valores mutables que **no** deben disparar re-renderizados ni sufrir cierres (*closures*) obsoletos en operaciones asíncronas: `roomRef` y `microphoneLock` en `useVoice`, `current`/`handled`/`operation` en `CallProvider`, `audioHost` para montar `<audio>` en el DOM y `nextId` en `App.tsx`.

### 8. ¿Qué es React Strict Mode?
Es un wrapper de desarrollo (`main.tsx`) que monta, desmonta y vuelve a montar los componentes y sus `useEffect` para detectar efectos impuros o limpiezas incompletas.

### 9. ¿Qué problemas puede producir Strict Mode en una conexión multimedia?
Si `useVoice` llamara directamente a `calls.token()` y `room.connect()` al inicio del efecto, `StrictMode` dispararía dos solicitudes de token y dos intentos de conexión a LiveKit en milisegundos. Por eso `useVoice` difiere `join(callId)` con `queueMicrotask()`: el primer montaje se aborta en la limpieza síncrona antes de que la microtarea ejecute `join()`.

---

## Context API, TanStack Query y Gestión de Estado

### 10. ¿Qué diferencia existe entre Context API y TanStack Query?
**Context API** distribuye estado global de cliente y funciones de coordinación (`SessionContext`, `CommunicationContext`). **TanStack Query** gestiona estado asíncrono del servidor (caché, dedup, `AbortSignal`, `isPending`/`isError`, invalidación y polling).

### 11. ¿Por qué no utilizaste Redux?
Porque la mayoría del estado proviene del servidor (usuarios, contactos, historial, llamadas), donde TanStack Query resuelve caché, revalidación y polling sin *boilerplate* de reducers/actions, y los dos estados globales de UI (sesión y llamada activa) se cubren limpiamente con Context API.

### 12. ¿Cómo funciona `useQuery`?
Recibe una `queryKey` única, una `queryFn` (que recibe `AbortSignal` para cancelación) y opciones como `staleTime`, `enabled` o `refetchInterval`. Administra caché, estados `isPending`/`isError`/`isSuccess` y re-renderiza solo cuando cambian los datos o estado relevantes.

### 13. ¿Qué diferencia existe entre `useQuery` y `useMutation`?
`useQuery` es declarativo para lecturas (`GET` o `/sync` periódico) y se ejecuta automáticamente según su ciclo de vida. `useMutation` (usado en `UsersPage` para activar/desactivar cuentas) es imperativo (`toggle.mutate()`) para operaciones que modifican datos en el servidor.

### 14. ¿Qué son las `query keys`?
Identificadores serializables (como `['history', user?.id, offset, limit]` o `['active-call', user.id, call?.id]`) que indexan la caché de TanStack Query. Incluir `user?.id` aísla los datos por usuario autenticado.

### 15. ¿Cómo funciona la invalidación de caché?
Al llamar `client.invalidateQueries({ queryKey: ['history', user.id] })` (en `CallProvider.remember`) o `['user-list']` / `['contacts']` (en `UsersPage.refresh`), TanStack Query marca esas entradas como obsoletas y vuelve a consultarlas automáticamente si están activas en pantalla.

---

## Axios, Vite Proxy y Seguridad

### 16. ¿Cómo se comunican React y FastAPI?
Mediante servicios tipados en `src/api/` (`auth`, `users`, `calls`) sobre la instancia `api` de Axios, enviando JSON y cookies hacia `/api/*`, que el proxy de Vite redirige a `http://127.0.0.1:8000` en desarrollo.

### 17. ¿Para qué sirve el proxy de Vite?
Permite que el navegador haga peticiones al mismo origen (`http://localhost:5173/api/...`), evitando problemas de CORS y cookies de terceros en desarrollo, mientras mantiene `changeOrigin: false` para que FastAPI reciba la cabecera `Origin` real del frontend.

### 18. ¿Qué hace `withCredentials`?
`withCredentials: true` en Axios instruye al navegador a incluir cookies (como `session_token`) en las peticiones y aceptar cabeceras `Set-Cookie` de la respuesta.

### 19. ¿Cómo funciona una cookie `HttpOnly`?
Es una cookie que solo el servidor y el navegador gestionan en cabeceras HTTP; JavaScript (`document.cookie`) no puede leerla ni modificarla. El frontend nunca accede al token de sesión directamente.

### 20. ¿Por qué no almacenas tokens en `localStorage`?
Porque cualquier script inyectado vía XSS podría leer `localStorage` y robar el token. Con cookies `HttpOnly` + `SameSite=Strict` + sesiones en PostgreSQL, el token queda protegido frente a lectura por JS y puede revocarse en el servidor.

### 21. ¿Cómo recuperas la sesión al recargar?
`SessionProvider` ejecuta `useQuery(['session'], auth.me)` al montar la app. Si la cookie `HttpOnly` sigue vigente, FastAPI responde `200` con el `User`; si expiró o no existe, responde `401` y `auth.me()` devuelve `null`.

### 22. ¿Cómo proteges las rutas administrativas?
En `AuthenticatedRoutes.tsx`, la ruta `/usuarios` solo renderiza `UsersPage` si `user.role === 'admin'`; de lo contrario redirige con `<Navigate replace to="/" />`. En `DashboardLayout`, el ítem *"Usuarios"* se oculta para residentes. Esto es protección visual; la autorización real la aplica FastAPI con `require_admin`.

### 23. ¿Qué ocurre cuando el backend devuelve 401?
En `/auth/me`, `auth.me()` retorna `null`. En cualquier otro endpoint (excepto `/auth/login`), el interceptor de `client.ts` verifica que `requestVersions.get(config) === sessionVersion` y dispara `sessionEvents.dispatchEvent(new Event('expired'))`, haciendo que `SessionProvider` limpie la caché y muestre `LoginPage` con aviso de expiración.

### 24. ¿Qué ocurre cuando el backend devuelve 409?
`errorMessage()` traduce conflictos conocidos (correo duplicado, usuario ocupado en otra llamada, cambio de estado). Además, en `CallProvider.act()`, tras un error (como 409), consulta `calls.get()` para resincronizar la interfaz con el estado real en PostgreSQL.

---

## WebRTC y LiveKit

### 25. ¿Qué es WebRTC?
Es un estándar abierto de comunicación en tiempo real entre navegadores que permite capturar micrófono y transmitir audio con baja latencia sobre protocolos cifrados (DTLS-SRTP).

### 26. ¿Qué es LiveKit?
Es la plataforma SFU (*Selective Forwarding Unit*) en la nube usada por Nexo para enrutar el audio WebRTC entre portería y residente de forma escalable, controlada por salas y tokens JWT emitidos por FastAPI.

### 27. ¿Qué responsabilidad cumple una instancia `Room`?
`new Room({ adaptiveStream: true })` en `useVoice.ts` gestiona la conexión WebSocket de señalización con LiveKit, la negociación WebRTC, el estado de conexión/reconexión, la publicación del micrófono local y la suscripción a tracks remotos.

### 28. ¿Cómo se publica el micrófono?
Tras `await connection.connect(server_url, participant_token)`, `useVoice` ejecuta `connection.localParticipant.setMicrophoneEnabled(true)`, lo que solicita permiso al navegador y publica el track de audio hacia la sala.

### 29. ¿Cómo se reproduce el audio remoto?
Al dispararse `RoomEvent.TrackSubscribed` para un track de tipo `Track.Kind.Audio`, `useVoice` llama a `track.attach()` y añade el `<audio>` resultante dentro de un `<Box ref={media.audioHost} sx={{ display: 'none' }} />` montado en `CallPanel`. Si el navegador bloquea el autoplay, `AudioPlaybackStatusChanged` habilita el botón *"Activar audio"* que llama a `room.startAudio()`.

### 30. ¿Cómo funcionan los tokens multimedia?
`useVoice` solicita `POST /calls/{id}/token` al backend. FastAPI devuelve `{ server_url, participant_token }` (JWT firmado con TTL de 2 minutos, `room_create=False`, solo micrófono). Este token es independiente de la cookie de sesión HTTP.

### 31. ¿Por qué las llamadas utilizan UUID y no números telefónicos?
Para proteger la privacidad de residentes y portería: los contactos solo muestran nombre y rol, y LiveKit identifica a cada participante únicamente por su `UUID` (`str(user.id)`) dentro de una sala `call-<uuid>`.

---

## Sincronización, Concurrencia y Ciclo de Vida

### 32. ¿Cómo detectas llamadas entrantes?
`CallProvider` ejecuta un polling con `useQuery` sobre `GET /calls/incoming` cada `2_000` ms (`refetchIntervalInBackground: true`). Cuando aparece una llamada no presente en `handled`, `remember()` la asigna como llamada activa y abre `CallPanel`.

### 33. ¿Qué es polling?
Es una técnica donde el cliente consulta periódicamente al servidor a intervalos fijos (2s para entrantes, 2.5s para estado activo) para conocer cambios de estado.

### 34. ¿Por qué utilizas polling en lugar de WebSockets para los estados?
Porque el backend expone una arquitectura REST pura sin servidor WebSocket ni webhooks configurados de LiveKit. El polling con TanStack Query permite mantener la máquina de estados sincronizada de forma simple y resiliente ante cortes temporales.

### 35. ¿Cómo evitas generar múltiples conexiones multimedia?
Combinando tres mecanismos:
1. `CallProvider` solo mantiene una llamada activa (`current.current`) y serializa acciones con `exclusive()`.
2. `CallPanel` se monta con `key={call.id}` y solo invoca `useVoice(call.id)` cuando `status !== 'ringing'`.
3. `useVoice` usa `queueMicrotask()` + `AbortController` para neutralizar el doble montaje de `StrictMode` y cancelar conexiones previas en el cleanup.

### 36. ¿Cómo evitas que una llamada se desconecte al cambiar de pantalla?
`CallProvider` está montado en `AuthenticatedRoutes` **por encima** de `DashboardLayout` y `<Outlet />`. Cambiar de ruta solo reemplaza la página dentro del `<Outlet />`, sin desmontar `CallProvider`, `CallPanel` ni `useVoice`.

### 37. ¿Qué sucede si un participante pierde Internet?
LiveKit dispara `RoomEvent.Reconnecting` en el cliente afectado y `ParticipantDisconnected` en el otro (`peerLeft: true`). Si la desconexión persiste, el polling `POST /calls/{id}/sync` detecta en LiveKit que falta un participante, cierra la sala y pasa la llamada a `completed` (si estuvo `in_progress`) o `failed` (si superó los 120s en `connecting`).

### 38. ¿Qué sucede si el usuario recarga durante una llamada?
Al recargar, se pierde la instancia en memoria de `Room`. `CallProvider` ejecuta `recovery` (`findCurrentCall()`) al montar; si la llamada sigue activa, la restaura y usa `calls.get()` en la primera consulta (`restoringAudio`) para dar tiempo a `useVoice` a reconectar antes de que `/sync` evalúe la sala. *Nota*: Esta recuperación completa está pendiente de validación integral.

### 39. ¿Cómo liberas el micrófono y los listeners?
En el `return` del `useEffect` de `useVoice`: se aborta `AbortController`, se detienen tracks si estaban iniciando (`publication?.track?.stop()`), se desprenden los `<audio>` remotos (`detach`), se llama a `room?.removeAllListeners()` y se ejecuta `room?.disconnect()`.

### 40. ¿Cómo funciona el contador de duración?
`CallTimer` en `CallPanel` usa `setInterval` cada 1000 ms calculando la diferencia entre `Date.now()` y `requested_at` (mientras suena saliente) o `started_at` (cuando está `in_progress`). Es solo un indicador visual; la duración oficial la calcula y guarda PostgreSQL en el backend.

### 41. ¿Por qué el backend es la fuente de verdad?
Porque el frontend puede cerrarse, recargarse o perder red en cualquier momento. Solo FastAPI y PostgreSQL poseen bloqueos transaccionales (`FOR UPDATE`), validan permisos/estado y calculan y persisten `started_at`, `ended_at` y `duration_seconds`.

---

## Material UI, Rendimiento y Limitaciones

### 42. ¿Cómo funciona el tema de Material UI?
`src/theme.ts` define la paleta, tipografía, radios y `styleOverrides` con `createTheme()`, aplicados a toda la app mediante `<ThemeProvider theme={theme}>` y `<CssBaseline />` en `App.tsx`.

### 43. ¿Cómo se implementa el diseño responsive?
Combinando breakpoints de MUI (`{ xs, sm, md }` para `Drawer` móvil vs sidebar escritorio) con CSS Grid y `@media` queries en `src/index.css` (`1100px`, `899px`, `460px`).

### 44. ¿Qué significa el aviso de tamaño de paquetes JavaScript de Vite?
Al compilar (`vite build`), Vite advierte si algún *chunk* supera 500 kB (común al empaquetar `livekit-client` o Material UI). El proyecto ya mitiga el impacto inicial usando `React.lazy` en `AuthenticatedRoutes` y `CallPanel`, pero queda pendiente optimizar el *code splitting* con `manualChunks` si se requiere.

### 45. ¿Qué mejorarías para una versión de producción?
1. Validar audio bidireccional real con dos micrófonos y la recuperación tras recarga de página.
2. Reemplazar el polling de llamadas entrantes y `/sync` por WebSockets o SSE alimentados por webhooks de LiveKit.
3. Implementar búsqueda, filtros y conteo total en el servidor para `UsersPage` y `CallHistoryPage`.
4. Configurar `manualChunks` en `vite.config.ts` para reducir el tamaño de los bundles JS y realizar una auditoría formal de accesibilidad (WCAG) y pruebas E2E.
