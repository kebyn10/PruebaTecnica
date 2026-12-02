/**
 * Define las rutas privadas accesibles únicamente para usuarios autenticados.
 *
 * Envuelve el `DashboardLayout` dentro de `CallProvider` para mantener activa
 * la comunicación por voz durante la navegación, y restringe `/usuarios` en la
 * interfaz a cuentas con rol `admin` (complementando la autorización del backend).
 */

import { Navigate, Route, Routes } from 'react-router-dom'
import { CallProvider } from '../context/CallProvider'
import type { Notify } from '../context/CallProvider'
import { DashboardLayout } from '../layouts/DashboardLayout'
import { CallHistoryPage } from '../pages/CallHistoryPage'
import { ContactsPage } from '../pages/ContactsPage'
import { DashboardPage } from '../pages/DashboardPage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { UsersPage } from '../pages/UsersPage'
import type { User } from '../types'

/**
 * Árbol de rutas autenticadas con control de acceso visual basado en rol (RBAC).
 */
export default function AuthenticatedRoutes({ user, logout, notify }: {
  user: User; logout: () => Promise<void>; notify: Notify
}) {
  return <CallProvider user={user} logout={logout} notify={notify}>
    <Routes>
      <Route path="/login" element={<Navigate replace to="/" />} />
      <Route element={<DashboardLayout user={user} />}>
        <Route index element={<DashboardPage />} />
        <Route path="/contactos" element={<ContactsPage />} />
        <Route path="/historial" element={<CallHistoryPage />} />
        <Route path="/usuarios" element={user.role === 'admin' ? <UsersPage notify={notify} /> : <Navigate replace to="/" />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  </CallProvider>
}
