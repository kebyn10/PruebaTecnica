/**
 * Servicio HTTP para los endpoints de autenticación (`/auth`).
 *
 * Encapsula la restauración de sesión (`me`), el inicio de sesión (`login`) y
 * el cierre de sesión (`logout`) apoyándose en la cookie HttpOnly gestionada
 * por el navegador.
 */

import { api, statusOf } from './client'
import type { Credentials, User } from '../types'

/** Operaciones de autenticación contra FastAPI. */
export const auth = {
  /** Consulta el usuario autenticado actual; devuelve `null` ante HTTP 401 (sin sesión). */
  async me(signal?: AbortSignal) {
    try {
      return (await api.get<User>('/auth/me', { signal })).data
    } catch (error) {
      if (statusOf(error) === 401) return null
      throw error
    }
  },
  /** Envía credenciales a `POST /auth/login` para establecer la cookie HttpOnly y obtener el perfil. */
  async login(credentials: Credentials) {
    return (await api.post<User>('/auth/login', credentials)).data
  },
  /** Solicita a `POST /auth/logout` revocar la sesión en PostgreSQL y limpiar la cookie. */
  async logout() {
    await api.post('/auth/logout')
  },
}
