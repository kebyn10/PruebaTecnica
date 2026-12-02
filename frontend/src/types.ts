/**
 * Define los contratos de tipos e interfaces TypeScript compartidos en el frontend.
 *
 * Modela los roles RBAC, entidades de usuario, credenciales, estados de la
 * máquina de llamadas, acciones permitidas y tokens efímeros de LiveKit en
 * correspondencia directa con los esquemas Pydantic del backend.
 */

/** Roles de usuario reconocidos por el sistema (`admin` = portería, `user` = residente). */
export type UserRole = 'admin' | 'user'

/** Representación pública mínima de un contacto autorizado para llamadas. */
export interface Contact {
  id: string
  name: string
  role: UserRole
}

/** Perfil completo de usuario autenticado o gestionado en administración. */
export interface User extends Contact {
  email: string
  is_active: boolean
  created_at: string
  updated_at: string
}

/** Credenciales enviadas en el inicio de sesión (`POST /auth/login`). */
export interface Credentials {
  email: string
  password: string
}

/** Carga útil para registrar un nuevo usuario (`POST /users`). */
export interface UserCreate extends Credentials {
  name: string
  role: UserRole
}

/** Campos opcionales permitidos en la edición parcial de usuarios (`PATCH /users/{id}`). */
export type UserUpdate = Partial<Pick<User, 'name' | 'is_active'>>

/** Ocho estados posibles de la máquina de estados de llamadas controlada por el backend. */
export type CallStatus = 'ringing' | 'connecting' | 'in_progress' | 'completed'
  | 'rejected' | 'canceled' | 'missed' | 'failed'

/** Registro de llamada retornado por los endpoints `/calls`. */
export interface Call {
  id: string
  caller_id: string
  receiver_id: string
  status: CallStatus
  requested_at: string
  started_at: string | null
  ended_at: string | null
  duration_seconds: number | null
}

/** Credenciales temporales emitidas por el backend para conectar a una sala de LiveKit. */
export interface CallToken {
  server_url: string
  participant_token: string
}

/** Acciones de transición sobre una llamada invocadas mediante `POST /calls/{id}/{action}`. */
export type CallAction = 'accept' | 'reject' | 'cancel' | 'end'
