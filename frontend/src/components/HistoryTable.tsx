/**
 * Tabla reutilizable para mostrar registros del historial de llamadas.
 *
 * Cruza cada llamada con la lista de contactos activos para mostrar el nombre
 * del interlocutor, determina la dirección (saliente/entrante) y formatea
 * fechas UTC y duración persistida por el backend. Soporta modo compacto para
 * el resumen en `DashboardPage`.
 */

import { Box, Paper, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from '@mui/material'
import CallMadeRounded from '@mui/icons-material/CallMadeRounded'
import CallReceivedRounded from '@mui/icons-material/CallReceivedRounded'
import { CallStatusChip, PersonAvatar } from './Shared'
import { duration, formatDate, peerId } from '../utils'
import type { Call, Contact } from '../types'

/**
 * Tabla accesible de llamadas registradas.
 *
 * @param props.records Llamadas a renderizar.
 * @param props.userId UUID del usuario autenticado para distinguir dirección.
 * @param props.contacts Contactos activos usados para resolver nombres.
 * @param props.compact Si es `true`, omite las columnas de inicio y fin.
 */
export function HistoryTable({ records, userId, contacts, compact = false }: {
  records: Call[]; userId: string; contacts: Contact[]; compact?: boolean
}) {
  const names = new Map(contacts.map(contact => [contact.id, contact.name]))
  return <TableContainer component={Paper} variant="outlined" tabIndex={0} aria-label="Historial de llamadas">
    <Table size={compact ? 'small' : 'medium'} sx={{ minWidth: compact ? 560 : 800 }}>
      <TableHead><TableRow>
        <TableCell>Contacto</TableCell><TableCell>Dirección</TableCell><TableCell>Estado</TableCell>
        <TableCell>Solicitud</TableCell>
        {!compact && <><TableCell>Inicio</TableCell><TableCell>Fin</TableCell></>}
        <TableCell align="right">Duración</TableCell>
      </TableRow></TableHead>
      <TableBody>
        {records.map(call => {
          const outgoing = call.caller_id === userId
          const name = names.get(peerId(call, userId)) ?? 'Contacto no disponible'
          return <TableRow key={call.id} hover>
            <TableCell component="th" scope="row">
              <Stack direction="row" sx={{ alignItems: 'center', gap: 1.25 }}>
                <PersonAvatar name={name} size={32} />
                <Typography variant="body2" sx={{ fontWeight: 650 }}>{name}</Typography>
              </Stack>
            </TableCell>
            <TableCell>
              <Stack direction="row" sx={{ alignItems: 'center', gap: .75, color: 'text.secondary' }}>
                {outgoing ? <CallMadeRounded fontSize="small" /> : <CallReceivedRounded fontSize="small" />}
                {outgoing ? 'Saliente' : 'Entrante'}
              </Stack>
            </TableCell>
            <TableCell><CallStatusChip status={call.status} /></TableCell>
            <TableCell>{formatDate(call.requested_at)}</TableCell>
            {!compact && <><TableCell>{formatDate(call.started_at, 'time')}</TableCell><TableCell>{formatDate(call.ended_at)}</TableCell></>}
            <TableCell align="right"><Box sx={{ fontVariantNumeric: 'tabular-nums' }}>{duration(call.duration_seconds)}</Box></TableCell>
          </TableRow>
        })}
      </TableBody>
    </Table>
  </TableContainer>
}
