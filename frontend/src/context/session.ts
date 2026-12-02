/**
 * Define el contrato del contexto de sesión y su hook consumidor `useSession`.
 *
 * Desacopla la definición del contexto de `SessionProvider` para permitir su
 * importación limpia en componentes, hooks y rutas protegidas.
 */

import { createContext, useContext } from 'react'
import type { Credentials, User } from '../types'

interface Session {
  user: User | null
  pending: boolean
  error: unknown
  expired: boolean
  retry: () => void
  login: (credentials: Credentials) => Promise<void>
  logout: () => Promise<void>
}

export const SessionContext = createContext<Session | null>(null)

/**
 * Accede al estado y operaciones de la sesión autenticada actual.
 *
 * @throws {Error} Si se invoca fuera de un `SessionProvider`.
 */
export function useSession() {
  const session = useContext(SessionContext)
  if (!session) throw new Error('SessionProvider is required')
  return session
}
