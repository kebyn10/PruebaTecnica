/**
 * Página del directorio de contactos autorizados.
 *
 * Obtiene los contactos del rol contrario mediante `useContacts()` y aplica
 * búsqueda por nombre localmente en el cliente.
 */

import { useState } from 'react'
import { Box, TextField, InputAdornment } from '@mui/material'
import SearchRounded from '@mui/icons-material/SearchRounded'
import { ContactList } from '../components/ContactList'
import { Empty, ErrorState, Loading, PageHeading } from '../components/Shared'
import { useContacts } from '../hooks/data'

/** Directorio filtrable de contactos disponibles para iniciar llamadas. */
export function ContactsPage() {
  const [search, setSearch] = useState('')
  const contacts = useContacts()
  const filtered = contacts.data?.filter(contact =>
    contact.name.toLocaleLowerCase('es').includes(search.trim().toLocaleLowerCase('es')),
  ) ?? []

  return <>
    <PageHeading title="Contactos" description="Encuentra a las personas con las que puedes comunicarte por voz." />
    <Box sx={{ mb: 3 }}>
      <TextField size="small" label="Buscar por nombre" value={search} onChange={event => setSearch(event.target.value)}
        slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchRounded fontSize="small" /></InputAdornment> } }} />
    </Box>
    {contacts.isError && <ErrorState error={contacts.error} retry={() => void contacts.refetch()} />}
    {contacts.isPending && <Loading />}
    {contacts.isSuccess && (filtered.length
      ? <ContactList contacts={filtered} />
      : <Empty title={search.trim() ? 'Sin coincidencias' : 'Aún no hay contactos autorizados'} />)}
  </>
}
