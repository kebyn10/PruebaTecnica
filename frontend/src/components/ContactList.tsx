/**
 * Renderiza la cuadrícula de contactos autorizados con acción directa de llamada.
 *
 * Consume `useCommunication()` para deshabilitar el botón de llamada cuando ya
 * existe una comunicación activa o una operación en curso (`!canCall`).
 */

import { Button, Box, Paper, Stack, Typography } from '@mui/material'
import CallOutlined from '@mui/icons-material/CallOutlined'
import type { Contact } from '../types'
import { roles } from '../utils'
import { useCommunication } from '../context/communication'
import { PersonAvatar } from './Shared'

/** Lista responsiva de tarjetas de contacto con botón para iniciar llamada de voz. */
export function ContactList({ contacts }: { contacts: Contact[] }) {
  const { canCall, start } = useCommunication()
  return <Box className="contact-grid">
    {contacts.map(contact => <Paper key={contact.id} variant="outlined" className="contact-card">
      <Stack direction="row" sx={{ alignItems: 'center', gap: 1.5, minWidth: 0 }}>
        <PersonAvatar name={contact.name} size={46} />
        <Box sx={{ minWidth: 0, overflowWrap: 'anywhere' }}>
          <Typography sx={{ fontWeight: 700 }}>{contact.name}</Typography>
          <Typography variant="body2" color="text.secondary">{roles[contact.role]}</Typography>
        </Box>
      </Stack>
      <Button startIcon={<CallOutlined />} aria-label={`Llamar a ${contact.name}`} disabled={!canCall}
        variant="outlined" onClick={() => void start(contact)}>Llamar</Button>
    </Paper>)}
  </Box>
}
