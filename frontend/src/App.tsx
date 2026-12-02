/**
 * Componente raíz que ensambla los proveedores globales de Nexo.
 *
 * Configura el tema de Material UI (`ThemeProvider` + `CssBaseline`), el
 * cliente de TanStack Query (`QueryClientProvider`), el enrutador
 * (`BrowserRouter`), el proveedor de sesión (`SessionProvider`) y el sistema
 * global de notificaciones (`Snackbar`).
 */

import { useCallback, useRef, useState } from 'react'
import { Alert, CssBaseline, Snackbar } from '@mui/material'
import { ThemeProvider } from '@mui/material/styles'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import { SessionProvider } from './context/SessionProvider'
import type { Notify } from './context/CallProvider'
import { AppRouter } from './routes/AppRouter'
import { product } from './config'
import { theme } from './theme'

// Desactiva reintentos automáticos para responder rápido ante errores 401/403/409.
const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: true } },
})

document.title = `${product.name} · ${product.description}`

/** Raíz de la aplicación con manejo centralizado de notificaciones `Snackbar`. */
export default function App() {
  const nextId = useRef(0)
  const [notice, setNotice] = useState<{ id: number; text: string; severity: 'success' | 'error' | 'warning' | 'info' } | null>(null)
  const notify: Notify = useCallback((text, severity = 'info') => {
    nextId.current += 1
    setNotice({ id: nextId.current, text, severity })
  }, [])

  return <ThemeProvider theme={theme}>
    <CssBaseline />
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <SessionProvider><AppRouter notify={notify} /></SessionProvider>
      </BrowserRouter>
    </QueryClientProvider>
    <Snackbar key={notice?.id} open={!!notice} autoHideDuration={notice?.severity === 'warning' ? 8500 : 5500}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
      onClose={(_, reason) => { if (reason !== 'clickaway') setNotice(null) }}>
      {notice ? <Alert severity={notice.severity} onClose={() => setNotice(null)} variant="filled">{notice.text}</Alert> : undefined}
    </Snackbar>
  </ThemeProvider>
}
