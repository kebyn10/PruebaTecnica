/**
 * Enrutador principal de la aplicación según el estado de la sesión.
 *
 * Muestra pantalla de carga o error mientras se verifica `GET /auth/me`,
 * redirige a `/login` si no hay sesión activa y carga de forma diferida
 * (`React.lazy`) el módulo `AuthenticatedRoutes` cuando el usuario está
 * autenticado.
 */

import { lazy, Suspense } from 'react'
import { Box, Stack } from '@mui/material'
import { Navigate, Route, Routes } from 'react-router-dom'
import { Brand, ErrorState, Loading } from '../components/Shared'
import type { Notify } from '../context/CallProvider'
import { useSession } from '../context/session'
import { LoginPage } from '../pages/LoginPage'

const AuthenticatedRoutes = lazy(() => import('./AuthenticatedRoutes'))

function SessionScreen({ error, retry }: { error?: unknown; retry?: () => void }) {
  return <Box className="login-main" sx={{ minHeight: '100dvh' }}>
    <Stack spacing={2} sx={{ width: 'min(100%, 400px)' }}>
      <Brand />
      {error ? <ErrorState error={error} retry={retry} /> : <Loading rows={2} />}
    </Stack>
  </Box>
}

/**
 * Decide entre rutas públicas y privadas sin exponer pantallas protegidas
 * antes de confirmar la sesión en el backend.
 */
export function AppRouter({ notify }: { notify: Notify }) {
  const { user, pending, error, retry, logout } = useSession()

  if (pending || error) return <SessionScreen error={error} retry={retry} />

  if (!user) return <Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route path="*" element={<Navigate replace to="/login" />} />
  </Routes>

  // key={user.id} fuerza el remontaje completo de CallProvider al cambiar de usuario.
  return <Suspense fallback={<SessionScreen />}>
    <AuthenticatedRoutes key={user.id} user={user} logout={logout} notify={notify} />
  </Suspense>
}
