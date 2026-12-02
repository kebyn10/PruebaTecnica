/**
 * Gestiona la conexión WebRTC de audio con LiveKit para una llamada activa.
 *
 * Encapsula la solicitud del token efímero, el ciclo de vida de la instancia
 * `Room`, la publicación del micrófono, la suscripción y reproducción de tracks
 * de audio remotos, el manejo de bloqueo de reproducción automática del
 * navegador y la limpieza exhaustiva de listeners y hardware al finalizar.
 */

import { useEffect, useRef, useState } from 'react'
import { DisconnectReason, Room, RoomEvent, Track } from 'livekit-client'
import type { RemoteTrack } from 'livekit-client'
import { calls } from '../api/calls'
import { errorMessage } from '../api/client'

interface VoiceState {
  state: 'connecting' | 'connected' | 'reconnecting' | 'disconnected'
  microphone: 'starting' | 'enabled' | 'muted' | 'unavailable'
  blocked: boolean
  speaking: boolean
  peerLeft: boolean
  issue?: string
}

const initial: VoiceState = {
  state: 'connecting', microphone: 'starting', blocked: false, speaking: false, peerLeft: false,
}

/**
 * Hook personalizado para administrar el canal multimedia WebRTC en LiveKit.
 *
 * @param callId UUID de la llamada cuando ya salió de `ringing`, o `undefined`
 *   para mantener inactiva la conexión multimedia mientras suena.
 * @returns Referencia `audioHost`, estado `voice`, indicador `microphoneBusy` y
 *   controles (`toggleMicrophone`, `playAudio`, `retry`).
 */
export function useVoice(callId: string | undefined) {
  const audioHost = useRef<HTMLDivElement>(null)
  const roomRef = useRef<Room | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [voice, setVoice] = useState(initial)
  const [microphoneBusy, setMicrophoneBusy] = useState(false)
  const microphoneLock = useRef(false)

  useEffect(() => {
    if (!callId) return
    const controller = new AbortController()
    const { signal } = controller
    let room: Room | undefined
    const audio = new Map<RemoteTrack, HTMLMediaElement>()
    const update = (patch: Partial<VoiceState>) => {
      if (!signal.aborted) setVoice(current => ({ ...current, ...patch }))
    }

    function detach(track: RemoteTrack) {
      const element = audio.get(track)
      if (!element) return
      track.detach(element)
      element.remove()
      audio.delete(track)
    }

    async function join(id: string) {
      try {
        const { server_url, participant_token } = await calls.token(id, signal)
        if (signal.aborted) return

        const connection = new Room({ adaptiveStream: true })
        room = connection
        roomRef.current = connection
        connection
          .on(RoomEvent.TrackSubscribed, track => {
            if (signal.aborted || track.kind !== Track.Kind.Audio || audio.has(track)) return
            const element = track.attach()
            audio.set(track, element)
            audioHost.current?.append(element)
          })
          .on(RoomEvent.TrackUnsubscribed, detach)
          .on(RoomEvent.AudioPlaybackStatusChanged, () => update({ blocked: !connection.canPlaybackAudio }))
          .on(RoomEvent.ActiveSpeakersChanged, speakers => update({ speaking: speakers.length > 0 }))
          .on(RoomEvent.Reconnecting, () => update({ state: 'reconnecting', speaking: false }))
          .on(RoomEvent.Reconnected, () => update({ state: 'connected', peerLeft: false }))
          .on(RoomEvent.ParticipantDisconnected, () => update({ peerLeft: true, speaking: false }))
          .on(RoomEvent.ParticipantConnected, () => update({ peerLeft: false }))
          .on(RoomEvent.Disconnected, reason => {
            update({
              state: 'disconnected', speaking: false, blocked: false, microphone: 'unavailable',
              issue: reason === DisconnectReason.DUPLICATE_IDENTITY
                ? 'Esta llamada se abrió en otra pestaña o dispositivo.'
                : 'Se perdió la conexión de audio. Puedes intentar reconectar.',
            })
          })

        await connection.connect(server_url, participant_token)
        if (signal.aborted) return
        update({ state: 'connected', blocked: !connection.canPlaybackAudio })
        try {
          const publication = await connection.localParticipant.setMicrophoneEnabled(true)
          // Si el efecto se desmontó mientras se resolvía el permiso del micrófono,
          // detenemos la pista inmediatamente para no dejar el hardware capturando.
          if (signal.aborted) {
            publication?.track?.stop()
            return
          }
          if (connection.state === 'disconnected') {
            publication?.track?.stop()
            return
          }
          if (!publication?.track) throw new Error('The microphone track was not published')
          update({ microphone: 'enabled' })
        } catch {
          update({
            microphone: 'unavailable',
            issue: 'No se pudo activar el micrófono. Revisa los permisos o el dispositivo e intenta de nuevo.',
          })
        }
      } catch (error) {
        update({
          state: 'disconnected', microphone: 'unavailable',
          issue: room ? 'No se pudo conectar el audio con LiveKit.' : errorMessage(error),
        })
      }
    }

    // Strict Mode completes its setup and cleanup probe before this task runs.
    queueMicrotask(() => {
      if (signal.aborted) return
      setVoice(initial)
      void join(callId)
    })

    // Limpieza determinista: aborta peticiones, desprende elementos <audio>,
    // remueve listeners y cierra la sala LiveKit para liberar el micrófono.
    return () => {
      controller.abort()
      for (const track of audio.keys()) detach(track)
      room?.removeAllListeners()
      if (roomRef.current === room) roomRef.current = null
      void room?.disconnect().catch(() => undefined)
    }
  }, [callId, attempt])

  /** Alterna el estado del micrófono local (`enabled` / `muted`) evitando pulsaciones concurrentes. */
  async function toggleMicrophone() {
    const room = roomRef.current
    if (!room || microphoneLock.current || voice.state !== 'connected') return
    microphoneLock.current = true
    setMicrophoneBusy(true)
    const enable = voice.microphone !== 'enabled'
    try {
      const publication = await room.localParticipant.setMicrophoneEnabled(enable)
      if (enable && !publication?.track) throw new Error('The microphone track was not published')
      if (roomRef.current === room && room.state !== 'disconnected') {
        setVoice(current => ({ ...current, microphone: enable ? 'enabled' : 'muted', issue: undefined }))
      } else {
        publication?.track?.stop()
      }
    } catch {
      if (roomRef.current === room) {
        setVoice(current => ({ ...current, issue: 'No se pudo cambiar el estado del micrófono. Revisa los permisos del navegador.' }))
      }
    } finally {
      microphoneLock.current = false
      setMicrophoneBusy(false)
    }
  }

  /** Reintenta habilitar la reproducción de audio cuando el navegador bloquea el autoplay. */
  async function playAudio() {
    const room = roomRef.current
    try {
      await room?.startAudio()
      if (room && roomRef.current === room) {
        setVoice(current => ({ ...current, blocked: !room.canPlaybackAudio }))
      }
    } catch {
      if (roomRef.current === room) setVoice(current => ({ ...current, blocked: true }))
    }
  }

  return {
    audioHost, voice, microphoneBusy, toggleMicrophone, playAudio,
    retry: () => { setVoice(initial); setAttempt(current => current + 1) },
  }
}
