/**
 * Centraliza la comunicación HTTP con la API de FastAPI mediante Axios.
 *
 * Configura el envío automático de cookies HttpOnly (`withCredentials: true`),
 * el prefijo `/api` (redirigido por el proxy de Vite en desarrollo), el control
 * de expiración de sesión evitando condiciones de carrera entre peticiones en
 * vuelo y la traducción de errores del servidor a mensajes en español.
 */

import axios from 'axios'
import type { InternalAxiosRequestConfig } from 'axios'

export const api = axios.create({ baseURL: '/api', withCredentials: true, timeout: 15_000 })

/** Bus de eventos ligero para notificar a `SessionProvider` cuando una sesión expira (HTTP 401). */
export const sessionEvents = new EventTarget()

// Contador monotónico que identifica la generación actual de sesión para ignorar
// respuestas 401 tardías pertenecientes a una sesión anterior ya reemplazada.
let sessionVersion = 0
const requestVersions = new WeakMap<InternalAxiosRequestConfig, number>()

/**
 * Incrementa la versión de sesión tras login, logout o expiración.
 *
 * Evita que peticiones en curso iniciadas antes del cambio disparen falsos
 * eventos de sesión expirada al recibir 401.
 */
export function advanceSessionVersion() {
  sessionVersion += 1
}

api.interceptors.request.use(config => {
  requestVersions.set(config, sessionVersion)
  return config
}, undefined, { synchronous: true })

api.interceptors.response.use(undefined, (error: unknown) => {
  // Solo emite 'expired' si el 401 corresponde a la sesión vigente y no proviene
  // de /auth/login (credenciales inválidas) ni de /auth/me (restauración inicial).
  if (statusOf(error) === 401 && axios.isAxiosError(error) &&
      error.config && requestVersions.get(error.config) === sessionVersion &&
      error.config.url !== '/auth/login' && error.config.url !== '/auth/me') {
    sessionEvents.dispatchEvent(new Event('expired'))
  }
  return Promise.reject(error)
})

/**
 * Extrae el código de estado HTTP de un error si proviene de Axios.
 *
 * @param error Error capturado en una petición HTTP.
 * @returns Código numérico HTTP o `undefined` si es un error de red/cliente.
 */
export function statusOf(error: unknown) {
  return axios.isAxiosError(error) ? error.response?.status : undefined
}

const details: Record<string, string> = {
  'Invalid email or password.': 'El correo o la contraseña son incorrectos.',
  'Untrusted request origin.': 'El origen de la aplicación no está autorizado por el servidor.',
  'A user with this email already exists.': 'Ya existe una cuenta con este correo.',
  'Administrator accounts cannot be deactivated.': 'Las cuentas de administración deben permanecer activas.',
  'One of the participants is busy.': 'Uno de los participantes está ocupado en otra llamada.',
  'Participant unavailable.': 'Este contacto ya no está disponible.',
  'User not found.': 'El usuario ya no está disponible.',
  'Call not found.': 'La llamada ya no está disponible.',
  'The call is not ringing.': 'La llamada ya dejó de sonar.',
  'The call cannot be ended.': 'El estado de la llamada cambió.',
  'The call is not available for connection.': 'La llamada ya no admite conexiones.',
  'Unable to close LiveKit room.': 'No se pudo confirmar el cierre de la sala. Intenta de nuevo.',
}

/**
 * Normaliza errores de Axios y mensajes conocidos de FastAPI a texto claro en español.
 *
 * Prioriza el mapeo exacto del campo `detail` del backend y utiliza el código
 * HTTP como respaldo cuando no hay coincidencia literal.
 *
 * @param error Error capturado en la capa de UI o servicios.
 * @returns Mensaje amigable listo para mostrarse al usuario.
 */
export function errorMessage(error: unknown) {
  if (!axios.isAxiosError<{ detail?: unknown }>(error)) return 'No se pudo completar la operación.'
  const detail = error.response?.data?.detail
  if (typeof detail === 'string' && Object.hasOwn(details, detail)) return details[detail]
  switch (statusOf(error)) {
    case 400: return 'La solicitud no es válida.'
    case 401: return 'Tu sesión expiró. Vuelve a iniciar sesión.'
    case 403: return 'No tienes permiso para esta acción.'
    case 404: return 'El recurso solicitado ya no está disponible.'
    case 409: return 'El estado cambió. Actualiza e intenta de nuevo.'
    case 422: return 'Revisa los datos ingresados.'
    case 503: return 'El servicio está temporalmente indisponible. Intenta de nuevo.'
    case undefined: return 'No se pudo conectar con el servidor. Verifica tu conexión.'
    default: return 'Ocurrió un error en el servidor. Intenta de nuevo.'
  }
}
