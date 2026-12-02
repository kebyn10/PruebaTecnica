/**
 * Punto de entrada de la aplicación React en el DOM.
 *
 * Carga los estilos globales (`index.css`) y monta `<App />` envuelto en
 * `StrictMode` para detectar efectos impuros y problemas de limpieza durante el
 * desarrollo.
 */

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
