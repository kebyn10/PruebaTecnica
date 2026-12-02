/**
 * Reúne componentes visuales reutilizables de identidad, estados y confirmación.
 *
 * Incluye `Brand`, `PersonAvatar`, `PageHeading`, `Loading`, `ErrorState`,
 * `Empty`, `CallStatusChip` y `ConfirmDialog` para mantener consistencia visual
 * y accesibilidad en toda la interfaz.
 */

import { Box, Avatar, Alert, Button, Chip, Skeleton, Stack, Typography, Dialog, DialogTitle, DialogContent, DialogContentText, DialogActions, Paper } from '@mui/material'
import type { ReactNode } from 'react'
import type { CallStatus } from '../types'
import { errorMessage } from '../api/client'
import { callLabels, initials } from '../utils'
import { product } from '../config'
import SettingsPhoneRounded from '@mui/icons-material/SettingsPhoneRounded'
import InboxRounded from '@mui/icons-material/InboxRounded'

/** Logotipo de Nexo; en modo compacto oculta el texto para la barra lateral colapsada. */
export function Brand({ compact = false }: { compact?: boolean }) {
  return <Stack direction="row" aria-label={product.name} sx={{ alignItems: 'center', gap: 1.3 }}>
    <Box className="brand-mark"><SettingsPhoneRounded fontSize="small" /></Box>
    {!compact && <Typography component="span" sx={{ fontSize: 25, fontWeight: 750, letterSpacing: '-.06em' }}>{product.name}</Typography>}
  </Stack>
}

/** Avatar circular con iniciales del usuario, marcado `aria-hidden` para lectores de pantalla. */
export function PersonAvatar({ name, size = 40 }: { name: string; size?: number }) {
  return <Avatar aria-hidden="true" sx={{ bgcolor: '#E7EFFE', color: '#1845A1', width: size, height: size, fontWeight: 700, fontSize: size * .35 }}>
    {initials(name)}
  </Avatar>
}

/** Encabezado estándar de página con título `h1`, descripción y acción opcional a la derecha. */
export function PageHeading({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ alignItems: { sm: 'center' }, justifyContent: 'space-between', gap: 2, mb: 3 }}>
    <Box>
      <Typography component="h1" variant="h2">{title}</Typography>
      <Typography color="text.secondary" sx={{ mt: .75 }}>{description}</Typography>
    </Box>
    {action}
  </Stack>
}

/** Indicador de carga mediante `Skeleton` con rol accesible `status`. */
export function Loading({ rows = 3 }: { rows?: number }) {
  return <Stack role="status" aria-label="Cargando" spacing={1.25} sx={{ py: 1 }}>
    {Array.from({ length: rows }, (_, index) => <Skeleton key={index} variant="rounded" height={44} />)}
  </Stack>
}

/** Alerta de error normalizada con `errorMessage()` y botón opcional de reintento. */
export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  return <Alert severity="error" action={retry && <Button color="inherit" size="small" onClick={retry}>Reintentar</Button>}>
    {errorMessage(error)}
  </Alert>
}

/** Estado vacío uniforme cuando una lista o búsqueda no produce resultados. */
export function Empty({ title, text }: { title: string; text?: string }) {
  return <Paper variant="outlined" sx={{ textAlign: 'center', p: { xs: 3, sm: 5 } }}>
    <InboxRounded color="primary" />
    <Typography variant="h3" component="p" sx={{ mt: .75 }}>{title}</Typography>
    {text && <Typography color="text.secondary" sx={{ mt: .5 }}>{text}</Typography>}
  </Paper>
}

const statusColors = {
  ringing: 'primary', connecting: 'primary', in_progress: 'primary', completed: 'success',
  rejected: 'error', canceled: 'default', missed: 'warning', failed: 'error',
} as const

/** Etiqueta `Chip` con color semántico para cada estado de llamada. */
export function CallStatusChip({ status }: { status: CallStatus }) {
  return <Chip size="small" color={statusColors[status]} label={callLabels[status]} variant="outlined" />
}

/** Diálogo modal de confirmación para acciones sensibles (como desactivar cuentas). */
export function ConfirmDialog({ title, text, confirm, color = 'error', busy, error, onClose, onConfirm }: {
  title: string; text: string; confirm: string; color?: 'primary' | 'error'; busy: boolean; error: unknown
  onClose: () => void; onConfirm: () => void
}) {
  return <Dialog open onClose={busy ? undefined : onClose} aria-labelledby="confirm-title">
    <DialogTitle id="confirm-title">{title}</DialogTitle>
    <DialogContent>
      <DialogContentText>{text}</DialogContentText>
      {!!error && <Box sx={{ mt: 2 }}><ErrorState error={error} /></Box>}
    </DialogContent>
    <DialogActions sx={{ p: 2 }}>
      <Button onClick={onClose} disabled={busy}>Cancelar</Button>
      <Button color={color} variant="contained" loading={busy} onClick={onConfirm}>{confirm}</Button>
    </DialogActions>
  </Dialog>
}
