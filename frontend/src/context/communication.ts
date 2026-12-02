/**
 * Define el contrato del contexto global de comunicación (`CommunicationContext`).
 *
 * Expone el estado de la llamada activa, disponibilidad para iniciar una nueva
 * llamada (`canCall`), disparo de llamadas (`start`) y cierre seguro de sesión
 * con finalización previa de llamada (`signOut`).
 */

import { createContext, useContext } from 'react'
import type { Call, Contact } from '../types'

interface Communication {
  call: Call | undefined
  canCall: boolean
  start: (contact: Contact) => Promise<void>
  signOut: () => Promise<void>
  busy: boolean
}

export const CommunicationContext = createContext<Communication | null>(null)

/**
 * Hook para consumir el contexto global de llamadas desde páginas y componentes.
 *
 * @throws {Error} Si se invoca fuera de `CallProvider`.
 */
export function useCommunication() {
  const communication = useContext(CommunicationContext)
  if (!communication) throw new Error('CallProvider is required')
  return communication
}
