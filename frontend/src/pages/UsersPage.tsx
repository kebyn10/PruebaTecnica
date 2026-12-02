/**
 * Página administrativa para la gestión de cuentas de usuarios (`/usuarios`).
 *
 * Accesible únicamente para el rol `admin`. Permite listar con paginación de
 * servidor, filtrar por búsqueda/rol/estado sobre la página actual, crear y
 * editar usuarios mediante `UserEditor`, y activar/desactivar residentes previa
 * confirmación con `ConfirmDialog`, invalidando las cachés de `user-list` y
 * `contacts` tras cada mutación.
 */

import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Box, Button, Chip, IconButton, InputAdornment, MenuItem, Paper, Stack, Table, TableBody, TableCell,
  TableContainer, TableHead, TableRow, TextField, Tooltip, Typography,
} from '@mui/material'
import AddRounded from '@mui/icons-material/AddRounded'
import EditOutlined from '@mui/icons-material/EditOutlined'
import SearchRounded from '@mui/icons-material/SearchRounded'
import PersonOffOutlined from '@mui/icons-material/PersonOffOutlined'
import PersonAddAltOutlined from '@mui/icons-material/PersonAddAltOutlined'
import { users } from '../api/users'
import { useSession } from '../context/session'
import type { Notify } from '../context/CallProvider'
import { ConfirmDialog, Empty, ErrorState, Loading, PageHeading, PersonAvatar } from '../components/Shared'
import { Pagination, pageSize } from '../components/Pagination'
import { UserEditor } from '../components/UserEditor'
import type { User } from '../types'
import { formatDate } from '../utils'

/** Módulo CRUD de usuarios para portería/administración. */
export function UsersPage({ notify }: { notify: Notify }) {
  const client = useQueryClient()
  const { user } = useSession()
  const [page, setPage] = useState(0)
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [status, setStatus] = useState('')
  const [editor, setEditor] = useState<string | null>(null)
  const [confirmation, setConfirmation] = useState<User | null>(null)
  const list = useQuery({
    queryKey: ['user-list', user?.id, page],
    queryFn: ({ signal }) => users.list(page * pageSize, pageSize + 1, signal),
  })

  function refresh(updated: User) {
    client.setQueryData(['user-detail', updated.id], updated)
    void client.invalidateQueries({ queryKey: ['user-list'] })
    void client.invalidateQueries({ queryKey: ['contacts'] })
  }

  const toggle = useMutation({
    mutationFn: (selected: User) => users.update(selected.id, { is_active: !selected.is_active }),
    onSuccess: updated => {
      refresh(updated)
      setConfirmation(null)
      notify(updated.is_active ? 'Cuenta reactivada.' : 'Cuenta desactivada.', 'success')
    },
  })

  const term = search.trim().toLocaleLowerCase('es')
  const records = list.data?.slice(0, pageSize).filter(item =>
    (!role || item.role === role) &&
    (!status || item.is_active === (status === 'active')) &&
    (!term || [item.name, item.email].some(value => value.toLocaleLowerCase('es').includes(term))),
  ) ?? []

  return <>
    <PageHeading title="Administración de usuarios" description="Gestiona las cuentas y el acceso a la comunicación residencial."
      action={<Button startIcon={<AddRounded />} variant="contained" onClick={() => setEditor('new')}>Crear usuario</Button>} />
    <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, mb: 1 }}>
      <TextField label="Buscar por nombre o correo" size="small" value={search} onChange={event => setSearch(event.target.value)}
        sx={{ flex: 1, maxWidth: { sm: 360 } }}
        slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchRounded fontSize="small" /></InputAdornment> } }} />
      <TextField select label="Rol" value={role} size="small" onChange={event => setRole(event.target.value)} sx={{ minWidth: 155 }}>
        <MenuItem value="">Todos los roles</MenuItem><MenuItem value="admin">Administrador</MenuItem><MenuItem value="user">Residente</MenuItem>
      </TextField>
      <TextField select label="Estado" value={status} size="small" onChange={event => setStatus(event.target.value)} sx={{ minWidth: 155 }}>
        <MenuItem value="">Todos los estados</MenuItem><MenuItem value="active">Activo</MenuItem><MenuItem value="inactive">Inactivo</MenuItem>
      </TextField>
    </Stack>
    <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>La búsqueda y los filtros se aplican a la página actual.</Typography>
    {list.isError && <ErrorState error={list.error} retry={() => void list.refetch()} />}
    {list.isPending && <Loading />}
    {list.isSuccess && <>
      {records.length ? <TableContainer component={Paper} variant="outlined" tabIndex={0} aria-label="Cuentas de usuarios">
        <Table sx={{ minWidth: 720 }}>
          <TableHead><TableRow>
            <TableCell>Nombre</TableCell><TableCell>Correo electrónico</TableCell><TableCell>Rol</TableCell>
            <TableCell>Estado</TableCell><TableCell>Creación</TableCell><TableCell align="right">Acciones</TableCell>
          </TableRow></TableHead>
          <TableBody>
            {records.map(item => <TableRow key={item.id} hover>
              <TableCell component="th" scope="row">
                <Stack direction="row" sx={{ alignItems: 'center', gap: 1.25 }}>
                  <PersonAvatar name={item.name} size={34} />
                  <Typography variant="body2" sx={{ fontWeight: 700 }}>{item.name}</Typography>
                </Stack>
              </TableCell>
              <TableCell>{item.email}</TableCell>
              <TableCell>{item.role === 'admin' ? 'Administrador' : 'Residente'}</TableCell>
              <TableCell><Chip size="small" variant="outlined" color={item.is_active ? 'success' : 'default'} label={item.is_active ? 'Activo' : 'Inactivo'} /></TableCell>
              <TableCell>{formatDate(item.created_at, 'date')}</TableCell>
              <TableCell align="right">
                <Stack direction="row" sx={{ justifyContent: 'flex-end' }}>
                  <Tooltip title="Editar nombre">
                    <IconButton aria-label={`Editar a ${item.name}`} onClick={() => setEditor(item.id)}><EditOutlined fontSize="small" /></IconButton>
                  </Tooltip>
                  {item.role !== 'admin' && <Tooltip title={item.is_active ? 'Desactivar cuenta' : 'Reactivar cuenta'}>
                    <IconButton aria-label={`${item.is_active ? 'Desactivar' : 'Reactivar'} a ${item.name}`}
                      onClick={() => { toggle.reset(); setConfirmation(item) }}>
                      {item.is_active ? <PersonOffOutlined fontSize="small" /> : <PersonAddAltOutlined fontSize="small" />}
                    </IconButton>
                  </Tooltip>}
                </Stack>
              </TableCell>
            </TableRow>)}
          </TableBody>
        </Table>
      </TableContainer> : <Empty title="Sin usuarios para mostrar" text="Revisa la búsqueda o los filtros de esta página." />}
      <Pagination page={page} hasNext={list.data.length > pageSize} onChange={setPage} />
    </>}
    {editor !== null && <UserEditor id={editor === 'new' ? undefined : editor} onClose={() => setEditor(null)}
      onSaved={updated => {
        refresh(updated)
        if (editor === 'new') setPage(0)
        notify(editor === 'new' ? 'Usuario creado.' : 'Cambios guardados.', 'success')
        setEditor(null)
      }} />}
    {confirmation && <Box><ConfirmDialog
      title={confirmation.is_active ? 'Desactivar cuenta' : 'Reactivar cuenta'}
      text={confirmation.is_active ? `${confirmation.name} perderá el acceso y se cerrarán sus sesiones.` : `${confirmation.name} podrá volver a iniciar sesión.`}
      confirm={confirmation.is_active ? 'Desactivar' : 'Reactivar'} color={confirmation.is_active ? 'error' : 'primary'}
      busy={toggle.isPending} error={toggle.error} onClose={() => setConfirmation(null)} onConfirm={() => toggle.mutate(confirmation)}
    /></Box>}
  </>
}
