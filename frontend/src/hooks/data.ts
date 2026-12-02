/**
 * Provee hooks de consulta con TanStack Query para contactos e historial de llamadas.
 *
 * Incluye `user?.id` en las `queryKey` para aislar la caché por usuario
 * autenticado y evitar mezclar datos entre sesiones.
 */

import { useQuery } from '@tanstack/react-query'
import { calls } from '../api/calls'
import { useSession } from '../context/session'

/**
 * Consulta la lista de contactos autorizados con actualización automática cada 30s.
 *
 * Mantiene `staleTime` de 20 segundos para reutilizar la caché entre vistas
 * (`DashboardPage`, `ContactsPage` y `CallProvider`).
 */
export function useContacts() {
  const { user } = useSession()
  return useQuery({
    queryKey: ['contacts', user?.id],
    queryFn: ({ signal }) => calls.contacts(signal),
    staleTime: 20_000,
    refetchInterval: 30_000,
  })
}

/**
 * Consulta una página del historial de llamadas del usuario autenticado.
 *
 * @param offset Desplazamiento inicial de registros.
 * @param limit Cantidad máxima de registros solicitados.
 */
export function useHistory(offset: number, limit: number) {
  const { user } = useSession()
  return useQuery({
    queryKey: ['history', user?.id, offset, limit],
    queryFn: ({ signal }) => calls.list(offset, limit, signal),
  })
}
