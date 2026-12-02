/**
 * Página de historial completo de llamadas con paginación y filtros locales.
 *
 * Consulta páginas de `pageSize + 1` elementos vía `useHistory()` para
 * determinar la existencia de página siguiente y filtra por estado y dirección
 * sobre los registros de la página actual en el cliente.
 */

import { useState } from 'react'
import { MenuItem, Stack, TextField, Typography } from '@mui/material'
import { HistoryTable } from '../components/HistoryTable'
import { Pagination, pageSize } from '../components/Pagination'
import { Empty, ErrorState, Loading, PageHeading } from '../components/Shared'
import { useSession } from '../context/session'
import { useContacts, useHistory } from '../hooks/data'
import { callLabels } from '../utils'

/** Historial paginado de comunicaciones del usuario autenticado. */
export function CallHistoryPage() {
  const { user } = useSession()
  const [page, setPage] = useState(0)
  const [status, setStatus] = useState('')
  const [direction, setDirection] = useState('')
  const history = useHistory(page * pageSize, pageSize + 1)
  const contacts = useContacts()
  if (!user) return null
  const records = history.data?.slice(0, pageSize).filter(call =>
    (!status || call.status === status) &&
    (!direction || (call.caller_id === user.id ? 'outgoing' : 'incoming') === direction),
  ) ?? []

  return <>
    <PageHeading title="Historial de llamadas" description="Consulta tu actividad y la duración registrada de cada comunicación." />
    <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, mb: 1 }}>
      <TextField select label="Estado" size="small" value={status} onChange={event => setStatus(event.target.value)} sx={{ minWidth: 170 }}>
        <MenuItem value="">Todos los estados</MenuItem>
        {Object.entries(callLabels).map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
      </TextField>
      <TextField select label="Dirección" size="small" value={direction} onChange={event => setDirection(event.target.value)} sx={{ minWidth: 170 }}>
        <MenuItem value="">Todas las llamadas</MenuItem>
        <MenuItem value="incoming">Entrantes</MenuItem>
        <MenuItem value="outgoing">Salientes</MenuItem>
      </TextField>
    </Stack>
    <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>Los filtros se aplican a la página actual.</Typography>
    {history.isError && <ErrorState error={history.error} retry={() => void history.refetch()} />}
    {contacts.isError && <ErrorState error={contacts.error} retry={() => void contacts.refetch()} />}
    {history.isPending && <Loading />}
    {history.isSuccess && <>
      {records.length ? <HistoryTable records={records} userId={user.id} contacts={contacts.data ?? []} />
        : <Empty title="Sin llamadas para mostrar" text="Cambia los filtros o consulta otra página si está disponible." />}
      <Pagination page={page} hasNext={history.data.length > pageSize} onChange={setPage} />
    </>}
  </>
}
