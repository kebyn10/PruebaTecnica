# Nexo · Comunicación residencial privada

Frontend en React, TypeScript y Material UI para llamadas de voz entre portería y residentes. FastAPI autoriza las operaciones, PostgreSQL registra sesiones y llamadas, y LiveKit transporta el audio por WebRTC con identidades internas. Los participantes no necesitan proporcionar ni compartir números de teléfono.

## Ejecutar en local

Requiere Node.js 20.19+ o 22.12+, Python, Docker con Compose y un proyecto LiveKit.

1. Configura `backend/.env` con las variables de PostgreSQL (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST=127.0.0.1` y `POSTGRES_PORT=5433`) y de LiveKit (`LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`). Conserva los valores del entorno existente si ya está configurado. Para desarrollo por HTTP en loopback, usa `COOKIE_SECURE=false` y `APP_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`. En HTTPS, configura `COOKIE_SECURE=true` y autoriza el origen público exacto.
2. Desde la raíz, inicia PostgreSQL.

   ```powershell
   docker compose --env-file backend/.env up -d db
   ```

3. En otra terminal, inicia FastAPI desde `backend/`. Usa el entorno virtual existente. Si necesitas crear uno nuevo, instala `requirements.txt` y las dependencias que indica la nota de abajo.

   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

   Si la base de datos todavía no tiene administrador, ejecuta `.\.venv\Scripts\python.exe -m app.scripts.create_admin` desde `backend/`. Desde esa cuenta puedes crear el residente en Nexo.

4. Inicia Vite y abre [Nexo en local](http://localhost:5173).

   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```

   Si las dependencias ya están instaladas, basta con `npm run dev`. Vite utiliza el puerto estricto 5173 y reenvía `/api/*` a FastAPI eliminando el prefijo y conservando la cabecera `Origin`.

En una instalación limpia, el manifiesto actual de Python omite dependencias importadas por el backend. Después de `pip install -r requirements.txt`, instala las mismas dependencias que están presentes en el entorno local comprobado.

```powershell
.\.venv\Scripts\python.exe -m pip install "SQLAlchemy==2.1.9" "alembic==1.20.1" "psycopg[binary]==3.3.9" "pwdlib[argon2]==0.4.2" "email-validator==2.4.0"
```

Para publicar el resultado de `npm run build`, sirve `dist/` con fallback a `index.html` para las rutas de React. En el mismo origen HTTPS, reenvía `/api/*` a FastAPI, retira el prefijo y conserva `Origin` y las cabeceras de cookies.

## Arquitectura y contratos

Se agregaron `src/api/`, `src/context/`, `src/hooks/`, `src/components/`, `src/layouts/`, `src/pages/`, `src/routes/`, y los archivos `src/config.ts`, `src/theme.ts`, `src/types.ts` y `src/utils.ts`. Se actualizaron `src/App.tsx`, `src/index.css`, `index.html`, `public/favicon.svg`, `vite.config.ts`, `tsconfig.app.json` y este README.

| Módulo | Endpoints de FastAPI |
| --- | --- |
| Sesión | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Usuarios | `GET /users`, `GET /users/{id}`, `POST /users`, `PATCH /users/{id}` |
| Llamadas | `POST /calls`, `GET /calls`, `GET /calls/contacts`, `GET /calls/incoming`, `GET /calls/{id}` |
| Acciones | `POST /calls/{id}/accept`, `/reject`, `/cancel`, `/token`, `/sync`, `/end` |

- `src/api/` concentra Axios con credenciales, contratos TypeScript y traducción de errores. `src/context/` maneja sesión y llamadas de forma global. `src/hooks/` contiene consultas TanStack Query y la conexión con LiveKit. `src/components/`, `src/pages/`, `src/layouts/` y `src/routes/` contienen la interfaz y el acceso por rol.
- La sesión se restaura con `/auth/me` y el navegador administra la cookie HttpOnly. Al cerrar sesión o detectar un `401` de una petición protegida, se limpia la caché de la sesión y se desmonta la conexión multimedia. El servidor conserva la decisión final sobre los permisos. La cuenta de residente se redirige al inicio al intentar abrir `/usuarios`.
- La aplicación consulta llamadas entrantes cada 2 s y el estado de la llamada actual cada 2,5 s. Durante `ringing` lee el detalle. Durante `connecting` y `in_progress` usa `/sync` para que FastAPI determine la transición con información de LiveKit. Un fallo temporal de sincronización conserva el último estado confirmado. Al recargar, el frontend busca una llamada vigente en el historial paginado y solicita un token nuevo si corresponde.
- LiveKit se carga al mostrar la primera llamada. `Room` persiste al navegar o minimizar el panel. Publica el micrófono, adjunta el audio remoto y gestiona reconexión, mute, reproducción bloqueada y limpieza. El JWT multimedia se conserva en memoria durante la conexión. El indicador de voz responde a los hablantes detectados por LiveKit.
- El contador en curso parte de `started_at`. El historial usa `duration_seconds` y presenta fechas con el huso horario del navegador. La paginación usa `offset` y `limit`, los filtros indican su alcance por página y las estadísticas de llamadas cubren hasta los 100 registros personales más recientes. El historial muestra «Contacto no disponible» cuando el endpoint de contactos autorizados no devuelve el participante.
- El polling agrega latencia y tráfico periódico, y las pestañas en segundo plano pueden consultar con menor frecuencia por limitaciones del navegador. Los webhooks enviarían eventos de LiveKit al servidor sin esperar un sondeo del cliente. La recuperación de una llamada ya iniciada tras recargar depende de si el servidor alcanza a reconciliar la ausencia antes de que el navegador se conecte de nuevo.

## Verificación

```powershell
npm run build
npm run lint
```

Se verificó mediante HTTP, a través del proxy Vite, con FastAPI y PostgreSQL reales y cuentas aisladas de prueba:

- Login de ambos roles, restauración mediante `/auth/me`, logout, credenciales inválidas, acceso anónimo, CSRF, atributos de la cookie y rechazo de operaciones administrativas desde una cuenta residente.
- Listado y detalle de usuarios, creación, correo duplicado, edición del nombre, desactivación, revocación de sesión y reactivación.
- Contactos, llamadas en ambos sentidos, recepción, conflicto por participante ocupado, rechazo, cancelación, expiración, historial y duración cero cuando no hubo conexión.
- Aceptación con creación de una sala real en LiveKit, emisión de credenciales para ambos participantes, sincronización y cierre desde el estado de conexión.

Pendiente en navegador con dos sesiones independientes: confirmar audio audible en ambos sentidos, controles de micrófono, diálogo minimizado durante navegación, recuperación tras recarga, desconexión, duración positiva, cierre de sesión durante una llamada, accesibilidad por teclado y layout de escritorio, tablet y móvil. La automatización de Brave se detuvo antes de estas comprobaciones al no poder verificar la URL de la ventana.

