# Integración con LiveKit y WebRTC (Frontend)

## 1. Arquitectura multimedia y separación de responsabilidades

En Nexo existen dos planos claramente diferenciados:
- **Plano de señalización y control (FastAPI + PostgreSQL)**: Crea la llamada (`ringing`), la acepta (`connecting`), emite tokens efímeros, verifica participantes (`/sync`) y persiste la duración definitiva.
- **Plano multimedia (LiveKit Cloud + WebRTC vía `livekit-client`)**: Transporta el audio bidireccional en tiempo real entre el navegador del emisor y el navegador del receptor sin exponer números telefónicos (las identidades en sala son UUIDs de usuario).

---

## 2. Diagrama de secuencia de una llamada

```mermaid
sequenceDiagram
    participant UI as CallPanel / CallProvider
    participant Hook as useVoice (livekit-client)
    participant API as FastAPI
    participant LK as LiveKit Cloud

    Note over UI,API: Estado RINGING (sin conexión multimedia aún)
    UI->>API: POST /calls/{id}/accept
    API->>LK: create_room(max_participants=2)
    API-->>UI: Call (status=connecting)

    Note over UI,Hook: CallPanel pasa call.id a useVoice(callId)
    Hook->>API: POST /calls/{id}/token
    API-->>Hook: { server_url, participant_token (JWT 2m) }
    Hook->>LK: room.connect(server_url, participant_token)
    Hook->>LK: localParticipant.setMicrophoneEnabled(true)
    LK-->>Hook: RoomEvent.TrackSubscribed (audio remoto)
    Hook->>UI: Adjunta <audio> en audioHost oculto

    loop Polling cada 2.5s mientras esté activa
        UI->>API: POST /calls/{id}/sync
        API->>LK: list_participants(room_name)
        API-->>UI: Call (status=in_progress, started_at)
    end

    UI->>API: POST /calls/{id}/end
    API->>LK: delete_room(room_name)
    LK-->>Hook: RoomEvent.Disconnected
    API-->>UI: Call (status=completed, duration_seconds)
```

---

## 3. Ciclo de vida de `Room` y eventos en `useVoice.ts`

1. **Activación condicional**: `CallPanel` invoca `useVoice(ringing ? undefined : call.id)`. Mientras la llamada está en `ringing`, no se solicitan permisos de micrófono ni tokens.
2. **Protección contra `StrictMode`**: `useVoice` programa `join(callId)` dentro de `queueMicrotask()`. En desarrollo, React `StrictMode` ejecuta montaje -> limpieza -> remontaje de forma síncrona; la limpieza aborta el `AbortController` antes de que la microtarea del primer montaje llegue a ejecutarse, evitando conexiones duplicadas.
3. **Suscripción de eventos LiveKit**:
   - `RoomEvent.TrackSubscribed`: Si es `Track.Kind.Audio`, llama a `track.attach()`, guarda el `<audio>` en un `Map` y lo inserta en `audioHost` (`<Box sx={{ display: 'none' }} />`).
   - `RoomEvent.TrackUnsubscribed`: Desprende el track, elimina el `<audio>` del DOM y lo borra del `Map`.
   - `RoomEvent.AudioPlaybackStatusChanged`: Actualiza `blocked = !connection.canPlaybackAudio` para mostrar el botón *"Activar audio"* si el navegador bloquea el autoplay.
   - `RoomEvent.ActiveSpeakersChanged`: Actualiza `speaking = speakers.length > 0` para activar la clase visual `.voice-ripple`.
   - `RoomEvent.Reconnecting` / `RoomEvent.Reconnected`: Actualiza `voice.state` y limpia `peerLeft` al reconectar.
   - `RoomEvent.ParticipantDisconnected` / `ParticipantConnected`: Actualiza `peerLeft` para informar si el interlocutor se desconectó mientras `/sync` confirma el cierre.
   - `RoomEvent.Disconnected`: Marca `state: 'disconnected'`, `microphone: 'unavailable'` y distingue `DisconnectReason.DUPLICATE_IDENTITY` (llamada abierta en otra pestaña).
4. **Publicación del micrófono**: Tras `connect()`, llama a `setMicrophoneEnabled(true)`. Si el usuario cancela o desmonta el componente durante el diálogo de permisos del navegador (`signal.aborted` o `connection.state === 'disconnected'`), detiene inmediatamente `publication.track.stop()`.
5. **Limpieza exhaustiva al finalizar**: El `return` del `useEffect` aborta `controller`, ejecuta `detach()` sobre todos los tracks remotos, llama a `room.removeAllListeners()`, limpia `roomRef.current` y ejecuta `room.disconnect()`.

---

## 4. Máquina de estados en la interfaz

- **Estados activos**: `ringing`, `connecting`, `in_progress` (mantienen abierto `CallPanel` y el polling de `monitored`).
- **Estados terminales**: `completed`, `rejected`, `canceled`, `missed`, `failed` (`CallProvider.remember()` cierra `CallPanel`, registra el `id` en `handled`, muestra `Snackbar` e invalida `history` e `incoming`).
- **Aceptar != Conectado**: Al aceptar (`connecting`), el backend creó la sala y la UI muestra *"Conectando audio"*. Solo cuando ambos clientes conectan WebRTC y `/sync` detecta ambos en estado `ACTIVE` en LiveKit, el backend transiciona a `in_progress` y fija `started_at`.

---

## 5. Seguridad, privacidad y limitaciones reales

- **Privacidad**: Identidades por `UUID` sin números telefónicos.
- **Tokens**: JWTs efímeros (TTL 2 min) restringidos a `room_name` y `microphone`. El frontend no conoce ni almacena `LIVEKIT_API_KEY` ni `LIVEKIT_API_SECRET`.
- **Cifrado**: Se apoya en el cifrado de transporte estándar de WebRTC (DTLS-SRTP) y TLS hacia LiveKit Cloud; no existe E2EE personalizado implementado en el cliente.
- **Limitaciones pendientes**: Audio bidireccional real con dos micrófonos físicos y recuperación completa de una llamada activa tras recargar la página están pendientes de validación integral.
