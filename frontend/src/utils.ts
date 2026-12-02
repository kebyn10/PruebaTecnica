/**
 * Provee utilidades puras de presentación, formateo temporal y consulta de llamadas.
 *
 * Centraliza las etiquetas en español para roles y estados de llamada, el
 * cálculo de iniciales para avatares y el formateo de fechas UTC y duraciones.
 */

import type { Call, CallStatus, UserRole } from './types'

/** Traducción de roles técnicos a etiquetas legibles en la interfaz. */
export const roles: Record<UserRole, string> = { admin: 'Portería', user: 'Residente' }

/** Etiquetas en español correspondientes a cada estado de la máquina de llamadas. */
export const callLabels: Record<CallStatus, string> = {
  ringing: 'Sonando',
  connecting: 'Conectando',
  in_progress: 'En curso',
  completed: 'Completada',
  rejected: 'Rechazada',
  canceled: 'Cancelada',
  missed: 'Sin respuesta',
  failed: 'Fallida',
}

/**
 * Determina si una llamada se encuentra en un estado activo (no terminal).
 *
 * @param call Registro de llamada a evaluar.
 * @returns `true` si el estado es `ringing`, `connecting` o `in_progress`.
 */
export const isLive = (call: Call) =>
  call.status === 'ringing' || call.status === 'connecting' || call.status === 'in_progress'

/**
 * Obtiene el UUID del otro participante de la llamada respecto al usuario actual.
 *
 * @param call Registro de llamada.
 * @param userId UUID del usuario autenticado.
 * @returns UUID del contacto remoto.
 */
export const peerId = (call: Call, userId: string) =>
  call.caller_id === userId ? call.receiver_id : call.caller_id

/**
 * Extrae hasta dos iniciales en mayúsculas a partir del nombre de un usuario.
 *
 * @param name Nombre completo del usuario.
 * @returns Iniciales formateadas según la configuración regional `es`.
 */
export function initials(name: string) {
  return name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('').toLocaleUpperCase('es')
}

const dateTime = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short' })
const dateOnly = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium' })
const timeOnly = new Intl.DateTimeFormat('es-CO', { timeStyle: 'short' })

/**
 * Formatea una marca temporal ISO-8601 UTC a la zona horaria local (`es-CO`).
 *
 * @param value Cadena ISO o `null`.
 * @param format Nivel de detalle deseado (`date`, `time` o `both`).
 * @returns Fecha/hora formateada o `'—'` si el valor es nulo.
 */
export function formatDate(value: string | null, format: 'date' | 'time' | 'both' = 'both') {
  if (!value) return '—'
  const formatter = format === 'date' ? dateOnly : format === 'time' ? timeOnly : dateTime
  return formatter.format(new Date(value))
}

/**
 * Convierte una duración en segundos a formato `MM:SS` o `HH:MM:SS`.
 *
 * @param seconds Duración entera en segundos o `null`.
 * @returns Cadena con ceros a la izquierda o `'—'` si es nula.
 */
export function duration(seconds: number | null) {
  if (seconds === null) return '—'
  const parts = [Math.floor(seconds / 60) % 60, seconds % 60]
  if (seconds >= 3600) parts.unshift(Math.floor(seconds / 3600))
  return parts.map(part => String(part).padStart(2, '0')).join(':')
}
