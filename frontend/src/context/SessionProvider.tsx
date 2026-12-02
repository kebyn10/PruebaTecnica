/**
 * Gestiona el estado global de autenticación del usuario mediante TanStack Query.
 *
 * Restaura la sesión al cargar la aplicación consultando `GET /auth/me` (con
 * `staleTime: Infinity`), coordina `login` y `logout` limpiando la caché de
 * otros usuarios y escucha eventos de expiración (HTTP 401) emitidos por Axios.
 */

import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { auth } from '../api/auth'
import { advanceSessionVersion, sessionEvents } from '../api/client'
import type { Credentials, User } from '../types'
import { SessionContext } from './session'

const key = ['session'] as const

/**
 * Proveedor raíz de sesión para toda la aplicación.
 *
 * El frontend no lee la cookie `HttpOnly` directamente; su existencia y
 * vigencia se infieren a partir de la respuesta de `/auth/me` y los códigos 401.
 */
export function SessionProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient()
  const [expired, setExpired] = useState(false)
  const session = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => auth.me(signal),
    retry: false,
    staleTime: Infinity,
  })

  useEffect(() => {
    // Ante un 401 de sesión vigente, limpia toda la caché del usuario anterior
    // y marca expired=true para mostrar el aviso en LoginPage.
    function expire() {
      if (!client.getQueryData<User>(key)) return
      advanceSessionVersion()
      client.setQueryData(key, null)
      client.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== 'session' })
      client.getMutationCache().clear()
      setExpired(true)
    }

    sessionEvents.addEventListener('expired', expire)
    return () => sessionEvents.removeEventListener('expired', expire)
  }, [client])

  /** Inicia sesión, avanza la versión de sesión y limpia datos cacheados previos. */
  async function login(credentials: Credentials) {
    const user = await auth.login(credentials)
    advanceSessionVersion()
    client.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== 'session' })
    client.setQueryData(key, user)
    setExpired(false)
  }

  /** Revoca la sesión en el backend y vacía caché y mutaciones pendientes. */
  async function logout() {
    await auth.logout()
    advanceSessionVersion()
    client.setQueryData(key, null)
    client.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== 'session' })
    client.getMutationCache().clear()
    setExpired(false)
  }

  return (
    <SessionContext.Provider value={{
      user: session.data ?? null, pending: session.isPending, error: session.error,
      expired, retry: () => void session.refetch(), login, logout,
    }}>
      {children}
    </SessionContext.Provider>
  )
}
