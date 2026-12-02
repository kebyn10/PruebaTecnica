/**
 * Servicio HTTP para la administración de usuarios (`/users`).
 *
 * Todas sus operaciones requieren una sesión con rol `admin` en el backend.
 */

import { api } from './client'
import type { User, UserCreate, UserUpdate } from '../types'

/** Cliente tipado para CRUD parcial de usuarios en FastAPI. */
export const users = {
  /** Obtiene una página de usuarios ordenada por creación (`GET /users`). */
  async list(offset: number, limit: number, signal?: AbortSignal) {
    return (await api.get<User[]>('/users', { params: { offset, limit }, signal })).data
  },
  /** Consulta el detalle de un usuario por UUID (`GET /users/{id}`). */
  async get(id: string, signal?: AbortSignal) {
    return (await api.get<User>(`/users/${id}`, { signal })).data
  },
  /** Registra una nueva cuenta de residente o administrador (`POST /users`). */
  async create(input: UserCreate) {
    return (await api.post<User>('/users', input)).data
  },
  /** Actualiza nombre o estado `is_active` de un usuario (`PATCH /users/{id}`). */
  async update(id: string, input: UserUpdate) {
    return (await api.patch<User>(`/users/${id}`, input)).data
  },
}
