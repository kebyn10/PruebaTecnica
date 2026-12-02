# Sistema de Diseño y Experiencia de Usuario (Nexo)

## 1. Identidad visual y configuración del tema (`src/theme.ts`)

El diseño se centraliza mediante `createTheme()` de Material UI y se aplica globalmente en `App.tsx` con `<ThemeProvider>` y `<CssBaseline />`:

- **Paleta real de colores**:
  - `primary`: `#2563EB` (`dark: #1D4ED8`, `light: #3B82F6`)
  - `background`: `default: #F8FAFC`, `paper: #FFFFFF`
  - `text`: `primary: #0F172A`, `secondary: #52647B`
  - `divider`: `#E2E8F0`
  - Estados semánticos: `success: #15803D`, `error: #B91C1C`, `warning: #A34B09`
- **Tipografía**: `Inter, "Segoe UI", system-ui, sans-serif`, con encabezados fluidos (`clamp(2rem,4vw,3rem)` en `h1`, `clamp(1.65rem,3vw,2.25rem)` en `h2`) y botones sin `text-transform: uppercase`.
- **Componentes personalizados**: Botones sin elevación (`minHeight: 42`, `borderRadius: 9`), `MuiPaper` plano, `MuiDialog` (`borderRadius: 18`), encabezados de tabla `#F1F5F9` y `tabular-nums` en contadores y duraciones.

---

## 2. Diseño responsive (`src/index.css` + `DashboardLayout.tsx`)

- **Escritorio (`>= 900px`)**: Grid `.workspace` con barra lateral fija (`246px`, colapsable a `76px` mediante `.sidebar-collapsed`) y contenido principal centrado (`max-width: 1480px`).
- **Tablet / Móvil (`<= 899px`)**: Se oculta `.sidebar-desktop` y `.login-story`, aparece el botón hamburguesa (`display: { md: 'none' }`) que abre un `Drawer` de MUI (`width: 270`), y `.workspace` pasa a una sola columna.
- **Móvil pequeño (`<= 460px`)**: Se oculta `.hero-graphic`, `.metrics-grid` se organiza en 2 columnas y `.contact-card` permite salto de línea (`flex-wrap: wrap`).
- **Panel minimizado (`.call-mini`)**: Fijo en esquina inferior derecha respetando `env(safe-area-inset-right)` y `env(safe-area-inset-bottom)`.

---

## 3. Animaciones y microinteracciones

- **Decorativas / Transiciones**:
  - `@keyframes appear`: Entrada suave (`opacity` + `translateY(4px)`) en `.login-form`, `.workspace-main` y `.call-mini`.
  - `@keyframes signal`: Pulso de nodos orbitales en `.login-story`.
  - `@keyframes ripple` (`.call-ripple`): Ondas concéntricas mientras la llamada está en `ringing` o `connecting`.
  - Hover en `.contact-card` (borde `#9cbcf3` y sombra sutil) y `transition: grid-template-columns .2s ease` al colapsar la barra lateral.
- **Reactivas a actividad multimedia real**:
  - `.voice-ripple`: Halo azul (`box-shadow: 0 0 0 7px #a7c5ff77`) activado únicamente cuando `voice.speaking` es `true` (evento `RoomEvent.ActiveSpeakersChanged` de LiveKit).
- **Movimiento reducido**: `@media (prefers-reduced-motion: reduce)` reduce duraciones de animaciones y transiciones a `.01ms`.

---

## 4. Accesibilidad (Implementado vs Pendiente)

- **Implementado**:
  - Enlace `.skip-link` (*"Ir al contenido"*) hacia `#main-content` (`tabIndex={-1}`).
  - Contornos de foco visibles (`:focus-visible` y `.Mui-focusVisible` con `#3B82F6`).
  - Atributos `aria-label`, `aria-labelledby`, `aria-hidden="true"` en elementos decorativos y `role="status"` en `Loading` y estado de audio en `CallPanel`.
  - Confirmación modal (`ConfirmDialog`) antes de desactivar/reactivar cuentas y deshabilitación de botones mientras `busy` o `loading` está activo.
- **Pendiente**: No se ha ejecutado una auditoría formal de accesibilidad (WCAG) ni validación visual completa en todos los tamaños de pantalla.
