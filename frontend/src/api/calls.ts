/**
 * Servicio HTTP para señalización, historial, contactos y tokens de llamadas (`/calls`).
 *
 * Conecta `CallProvider`, `useVoice` y los hooks de datos con la máquina de
 * estados del backend en FastAPI.
 */

import { api } from './client'
import type { Call, CallAction, CallToken, Contact } from '../types'

/** Cliente tipado para el módulo de comunicación privada. */
export const calls = {
  /** Lista el historial paginado de llamadas del usuario (`GET /calls`). */
  async list(offset: number, limit: number, signal?: AbortSignal) {
    return (await api.get<Call[]>('/calls', { params: { offset, limit }, signal })).data
  },
  /** Consulta llamadas entrantes activas en estado `ringing` (`GET /calls/incoming`). */
  async incoming(signal?: AbortSignal) {
    return (await api.get<Call[]>('/calls/incoming', { signal })).data
  },
  /** Lista los contactos activos autorizados del rol contrario (`GET /calls/contacts`). */
  async contacts(signal?: AbortSignal) {
    return (await api.get<Contact[]>('/calls/contacts', { signal })).data
  },
  /** Inicia una nueva llamada hacia `receiverId` (`POST /calls`). */
  async create(receiverId: string) {
    return (await api.post<Call>('/calls', { receiver_id: receiverId })).data
  },
  /** Consulta el estado actual de una llamada específica (`GET /calls/{id}`). */
  async get(id: string, signal?: AbortSignal) {
    return (await api.get<Call>(`/calls/${id}`, { signal })).data
  },
  /** Ejecuta una transición explícita (`accept`, `reject`, `cancel`, `end`) en el backend. */
  async action(id: string, action: CallAction) {
    return (await api.post<Call>(`/calls/${id}/${action}`)).data
  },
  /** Sincroniza el estado en PostgreSQL consultando participantes activos en LiveKit (`POST /calls/{id}/sync`). */
  async sync(id: string, signal?: AbortSignal) {
    return (await api.post<Call>(`/calls/${id}/sync`, undefined, { signal })).data
  },
  /** Solicita credenciales efímeras (`server_url` y JWT) para unirse a LiveKit (`POST /calls/{id}/token`). */
  async token(id: string, signal: AbortSignal) {
    return (await api.post<CallToken>(`/calls/${id}/token`, undefined, { signal })).data
  },
}
