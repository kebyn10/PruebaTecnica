/**
 * Orquesta el ciclo de vida global de las llamadas privadas en el frontend.
 *
 * Se monta por encima de `DashboardLayout` en `AuthenticatedRoutes` para que la
 * llamada y la conexión multimedia de `CallPanel` no se interrumpan cuando el
 * usuario navega entre páginas. Coordina recuperación inicial, polling de
 * llamadas entrantes (cada 2s), sincronización con LiveKit vía `/sync` (cada 2.5s),
 * serialización de acciones mutables y cierre ordenado al cerrar sesión.
 */

import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Alert, Box, Button } from '@mui/material'
import { calls } from '../api/calls'
import { errorMessage, statusOf } from '../api/client'
import { useContacts } from '../hooks/data'
import type { Call, CallAction, Contact, User } from '../types'
import { callLabels, isLive, peerId } from '../utils'
import { CommunicationContext } from './communication'

export type Notify = (text: string, severity?: 'success' | 'error' | 'warning' | 'info') => void

// Carga diferida de CallPanel para excluir livekit-client del bundle inicial.
const CallPanel = lazy(() => import('../components/CallPanel').then(module => ({ default: module.CallPanel })))

/**
 * Recorre el historial paginado buscando la primera llamada en estado activo.
 * Se utiliza al montar para intentar recuperar llamadas en curso tras recargar
 * y ante errores de red al crear una llamada.
 */
async function findCurrentCall(signal?: AbortSignal) {
  const limit = 100
  for (let offset = 0; ; offset += limit) {
    const page = await calls.list(offset, limit, signal)
    const current = page.find(isLive)
    if (current || page.length < limit) return current ?? null
  }
}

/**
 * Proveedor global de comunicación para el usuario autenticado.
 *
 * @param props.user Usuario autenticado actual.
 * @param props.children Árbol de rutas y layout del workspace.
 * @param props.notify Función global para mostrar notificaciones Snackbar.
 * @param props.logout Función de cierre de sesión provista por `SessionProvider`.
 */
export function CallProvider({ user, children, notify, logout }: {
  user: User; children: ReactNode
  notify: Notify; logout: () => Promise<void>
}) {
  const client = useQueryClient()
  const contacts = useContacts()
  const [call, setCall] = useState<Call>()
  // Referencias síncronas para evitar condiciones de carrera entre polling y acciones del usuario.
  const current = useRef<Call | undefined>(undefined)
  const handled = useRef(new Set<string>())
  const operation = useRef(false)
  const [busy, setBusy] = useState(false)
  const [ready, setReady] = useState(false)

  /**
   * Actualiza la llamada activa o procesa su transición a un estado terminal.
   * Registra los IDs finalizados en `handled` para que el polling no los reabra.
   */
  const remember = useCallback((value: Call) => {
    if (isLive(value)) {
      if (current.current && current.current.id !== value.id) return
      if (!current.current && handled.current.has(value.id)) return
      if (current.current?.status !== value.status) {
        void client.invalidateQueries({ queryKey: ['history', user.id] })
      }
      current.current = value
      setCall(value)
      return
    }
    if (current.current?.id !== value.id) return
    handled.current.add(value.id)
    current.current = undefined
    setCall(undefined)
    notify(`Llamada: ${callLabels[value.status].toLocaleLowerCase('es')}.`, value.status === 'failed' ? 'warning' : 'info')
    void client.invalidateQueries({ queryKey: ['history', user.id] })
    void client.invalidateQueries({ queryKey: ['incoming', user.id] })
  }, [client, user.id, notify])

  // Consulta inicial para detectar si existía una llamada activa previa (p. ej. tras recargar).
  const recovery = useQuery({
    queryKey: ['recover-call', user.id],
    queryFn: ({ signal }) => findCurrentCall(signal),
    staleTime: Infinity,
    refetchOnMount: 'always',
    retry: false,
  })

  // Polling periódico de llamadas entrantes cada 2 segundos, incluso en segundo plano.
  const incoming = useQuery({
    queryKey: ['incoming', user.id],
    queryFn: ({ signal }) => calls.incoming(signal),
    refetchInterval: 2_000,
    refetchIntervalInBackground: true,
    retry: false,
  })

  // Polling de seguimiento sobre la llamada activa cada 2.5 segundos.
  const monitoredKey = ['active-call', user.id, call?.id] as const
  const monitored = useQuery({
    queryKey: monitoredKey,
    queryFn: ({ signal }) => {
      if (!call) throw new Error('An active call is required')
      // A restored in-progress call needs time to rejoin before we reconcile the room.
      const restoringAudio = call.status === 'in_progress' && !client.getQueryData(monitoredKey)
      return call.status === 'ringing' || restoringAudio ? calls.get(call.id, signal) : calls.sync(call.id, signal)
    },
    enabled: !!call && !busy,
    refetchInterval: 2_500,
    refetchIntervalInBackground: true,
    retry: false,
  })

  useEffect(() => {
    if (!recovery.isSuccess || ready || operation.current) return
    if (recovery.data) remember(recovery.data)
    setReady(true)
  }, [recovery.data, recovery.isSuccess, remember, ready, busy])

  useEffect(() => {
    if (current.current || operation.current) return
    const next = incoming.data?.find(value => !handled.current.has(value.id))
    if (next) remember(next)
  }, [incoming.data, remember, call, busy])

  useEffect(() => {
    if (monitored.data && current.current?.id === monitored.data.id && !operation.current) {
      remember(monitored.data)
    }
  }, [monitored.data, remember])

  /** Serializa mutaciones de llamada cancelando sondeos en curso para evitar estados obsoletos. */
  async function exclusive(work: () => Promise<void>) {
    if (operation.current) return
    operation.current = true
    setBusy(true)
    try {
      await client.cancelQueries({ queryKey: ['active-call', user.id] })
      await work()
    } finally {
      operation.current = false
      setBusy(false)
    }
  }

  function apply(value: Call) {
    client.setQueryData(['active-call', user.id, value.id], value)
    remember(value)
  }

  /** Inicia una nueva llamada hacia un contacto autorizado, con recuperación si se pierde la respuesta. */
  async function start(contact: Contact) {
    if (!ready || current.current) return
    await exclusive(async () => {
      try {
        apply(await calls.create(contact.id))
      } catch (error) {
        if (statusOf(error) !== 401) notify(errorMessage(error), 'error')
        // A server commit can succeed even when the HTTP response is lost.
        if (statusOf(error) !== 401) {
          try {
            const recovered = await findCurrentCall()
            if (recovered) apply(recovered)
          } catch {
            // Incoming polling and the next server-validated attempt can recover again.
          }
        }
      }
    })
  }

  /** Ejecuta `accept`, `reject`, `cancel` o `end` sobre la llamada activa y resincroniza si falla. */
  async function act(action: CallAction) {
    const selected = current.current
    if (!selected) return
    await exclusive(async () => {
      try {
        apply(await calls.action(selected.id, action))
      } catch (error) {
        if (statusOf(error) !== 401) notify(errorMessage(error), 'error')
        try {
          apply(await calls.get(selected.id))
        } catch {
          // The regular polling cycle retries when the service is reachable.
        }
      }
    })
  }

  async function endForLogout(selected: Call) {
    const latest = await calls.get(selected.id)
    if (!isLive(latest)) {
      apply(latest)
      return
    }
    const action = latest.status !== 'ringing' ? 'end' : latest.caller_id === user.id ? 'cancel' : 'reject'
    apply(await calls.action(latest.id, action))
  }

  /** Intenta finalizar/cancelar cualquier llamada activa antes de cerrar sesión en el servidor. */
  async function signOut() {
    await exclusive(async () => {
      let cleanupProblem = false
      try {
        const selected = current.current ?? await findCurrentCall()
        if (selected) {
          try {
            await endForLogout(selected)
          } catch (error) {
            if (statusOf(error) !== 409) throw error
            await endForLogout(selected)
          }
        }
      } catch {
        cleanupProblem = true
      }

      try {
        await logout()
        if (cleanupProblem) notify('Sesión cerrada. No se pudo confirmar el cierre de la llamada en el servidor.', 'warning')
      } catch (error) {
        notify(cleanupProblem ? `No se pudo confirmar el cierre de la llamada. ${errorMessage(error)}` : errorMessage(error), 'error')
      }
    })
  }

  const incomingUnavailable = incoming.isError && !call
  const recoveryUnavailable = recovery.isError && !ready
  return <CommunicationContext.Provider value={{ call, canCall: ready && !call && !busy, start, signOut, busy }}>
    {(incomingUnavailable || recoveryUnavailable) && <Box sx={{ position: 'fixed', top: 76, right: 16, zIndex: 1150, maxWidth: 'calc(100% - 32px)' }}>
      <Alert severity="warning" action={<Button color="inherit" size="small" onClick={() => void (recoveryUnavailable ? recovery.refetch() : incoming.refetch())}>Reintentar</Button>}>
        {recoveryUnavailable ? 'No se pudo recuperar el estado de llamadas.' : 'No se pueden consultar llamadas entrantes.'}
      </Alert>
    </Box>}
    {children}
    {call && <Suspense fallback={<Alert className="call-mini" severity="info">Cargando controles de llamada…</Alert>}>
      <CallPanel key={call.id} call={call}
        peer={contacts.data?.find(contact => contact.id === peerId(call, user.id))}
        outgoing={call.caller_id === user.id} busy={busy} syncProblem={monitored.isError}
        act={action => void act(action)} />
    </Suspense>}
  </CommunicationContext.Provider>
}
