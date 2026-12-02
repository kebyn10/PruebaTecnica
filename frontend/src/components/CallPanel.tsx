/**
 * Interfaz flotante/modal para gestionar la llamada activa y el audio en tiempo real.
 *
 * Conecta el estado de señalización recibido desde `CallProvider` con el canal
 * multimedia administrado por `useVoice`. Puede alternar entre un diálogo modal
 * y un panel minimizado (`call-mini`) cuando la llamada ya salió de `ringing`,
 * manteniendo el nodo `audioHost` montado para no interrumpir la reproducción.
 */

import { useEffect, useState } from 'react'
import { Alert, Box, Button, Dialog, DialogContent, DialogTitle, IconButton, Paper, Stack, Typography } from '@mui/material'
import CallRounded from '@mui/icons-material/CallRounded'
import CallEndRounded from '@mui/icons-material/CallEndRounded'
import MicRounded from '@mui/icons-material/MicRounded'
import MicOffRounded from '@mui/icons-material/MicOffRounded'
import RemoveRounded from '@mui/icons-material/RemoveRounded'
import OpenInFullRounded from '@mui/icons-material/OpenInFullRounded'
import VolumeUpRounded from '@mui/icons-material/VolumeUpRounded'
import type { Call, CallAction, Contact } from '../types'
import { callLabels, duration, roles } from '../utils'
import { useVoice } from '../hooks/useVoice'
import { PersonAvatar } from './Shared'

/**
 * Contador visual en tiempo real (`MM:SS` / `HH:MM:SS`) desde una marca UTC.
 * Es únicamente informativo para la UI; la duración definitiva se calcula y
 * persiste en el backend al finalizar la llamada.
 */
function CallTimer({ from }: { from: string }) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  return <Typography variant="h3" sx={{ fontVariantNumeric: 'tabular-nums' }}>
    {duration(Math.max(0, Math.floor((now - Date.parse(from)) / 1000)))}
  </Typography>
}

/**
 * Panel principal de llamada entrante, saliente o en curso.
 *
 * @param props.call Registro de llamada activa provisto por `CallProvider`.
 * @param props.peer Datos del contacto remoto si está disponible en la caché.
 * @param props.outgoing Indica si el usuario autenticado originó la llamada.
 * @param props.busy Bloquea botones mientras hay una acción HTTP en curso.
 * @param props.syncProblem Indica fallo temporal en el polling `/sync`.
 * @param props.act Despacha `accept`, `reject`, `cancel` o `end` hacia el backend.
 */
export function CallPanel({ call, peer, outgoing, busy, syncProblem, act }: {
  call: Call; peer?: Contact; outgoing: boolean; busy: boolean; syncProblem: boolean
  act: (action: CallAction) => void
}) {
  const [minimized, setMinimized] = useState(false)
  const ringing = call.status === 'ringing'
  // Solo inicia la conexión LiveKit cuando la llamada deja de estar en RINGING.
  const media = useVoice(ringing ? undefined : call.id)
  const { voice } = media
  const title = ringing ? (outgoing ? 'Llamando…' : 'Llamada entrante') : callLabels[call.status]
  const name = peer?.name ?? 'Contacto'
  const micOn = voice.microphone === 'enabled'
  const from = ringing && outgoing ? call.requested_at : call.status === 'in_progress' ? call.started_at : null
  const connectionText = {
    connecting: 'Conectando audio',
    connected: voice.peerLeft ? 'El contacto se desconectó. Verificando la llamada…' : 'Audio conectado',
    reconnecting: 'Reconectando audio',
    disconnected: 'Audio desconectado',
  }[voice.state]
  const controls = <Stack direction="row" sx={{ flexWrap: 'wrap', justifyContent: 'center', gap: 1 }}>
    {ringing && !outgoing && <Button startIcon={<CallRounded />} variant="contained" color="success" disabled={busy} onClick={() => act('accept')}>Aceptar</Button>}
    {!ringing && <Button startIcon={micOn ? <MicRounded /> : <MicOffRounded />} variant="outlined"
      disabled={voice.state !== 'connected' || voice.microphone === 'starting'} loading={media.microphoneBusy}
      onClick={() => void media.toggleMicrophone()}>
      {micOn ? 'Silenciar' : 'Activar micrófono'}
    </Button>}
    <Button startIcon={<CallEndRounded />} color="error" variant="contained" disabled={busy}
      onClick={() => act(!ringing ? 'end' : outgoing ? 'cancel' : 'reject')}>
      {!ringing ? 'Finalizar' : outgoing ? 'Cancelar' : 'Rechazar'}
    </Button>
    {!ringing && voice.blocked && <Button startIcon={<VolumeUpRounded />} onClick={() => void media.playAudio()}>Activar audio</Button>}
    {!ringing && voice.state === 'disconnected' && <Button onClick={media.retry}>Reconectar</Button>}
  </Stack>

  return <>
    {/* Contenedor oculto persistente donde useVoice adjunta los elementos <audio> remotos. */}
    <Box ref={media.audioHost} aria-hidden="true" sx={{ display: 'none' }} />
    {!ringing && minimized
      ? <Paper className="call-mini" variant="outlined" aria-label="Controles de llamada">
          <Stack direction="row" sx={{ gap: 1, alignItems: 'center', justifyContent: 'space-between' }}>
            <Box>
              <Typography sx={{ fontWeight: 700 }}>{name}</Typography>
              <Typography variant="body2" color="text.secondary" role="status">{title} · {connectionText}</Typography>
              {from && <CallTimer from={from} />}
            </Box>
            <IconButton onClick={() => setMinimized(false)} aria-label="Expandir llamada"><OpenInFullRounded /></IconButton>
          </Stack>
          {(syncProblem || voice.issue) && <Alert severity="warning">{voice.issue ?? 'No se pudo consultar el estado de la llamada.'}</Alert>}
          {controls}
        </Paper>
      : <Dialog open fullWidth maxWidth="xs" aria-labelledby="call-title">
          <DialogTitle id="call-title" sx={{ textAlign: 'center' }}>
            {title}
            {!ringing && <IconButton aria-label="Minimizar llamada" onClick={() => setMinimized(true)} sx={{ position: 'absolute', right: 12, top: 12 }}><RemoveRounded /></IconButton>}
          </DialogTitle>
          <DialogContent>
            <Stack spacing={2} sx={{ alignItems: 'center', textAlign: 'center', py: 2 }}>
              <Box className={ringing || call.status === 'connecting' ? 'call-ripple' : voice.speaking ? 'voice-ripple' : undefined}>
                <PersonAvatar name={name} size={84} />
              </Box>
              <Box>
                <Typography variant="h2" sx={{ fontSize: '1.65rem' }}>{name}</Typography>
                <Typography color="text.secondary">{peer && `${roles[peer.role]} · `}Comunicación privada</Typography>
              </Box>
              {!ringing && <Typography variant="body2" role="status" color="text.secondary">
                {connectionText}{voice.microphone === 'muted' && ' · Micrófono silenciado'}
              </Typography>}
              {from && <CallTimer from={from} />}
              {syncProblem && <Alert severity="warning">No se pudo consultar el estado de la llamada. Se reintentará.</Alert>}
              {!ringing && voice.issue && <Alert severity="warning">{voice.issue}</Alert>}
              {controls}
            </Stack>
          </DialogContent>
        </Dialog>}
  </>
}
