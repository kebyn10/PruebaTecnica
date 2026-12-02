/**
 * Diálogo modal para crear nuevos usuarios o editar el nombre de uno existente.
 *
 * Utiliza `useQuery` para cargar el detalle cuando recibe un `id` y valida en
 * el cliente longitud de nombre y coincidencia de contraseñas antes de invocar
 * `users.create` o `users.update`.
 */

import { useState } from 'react'
import type { FormEvent } from 'react'
import { Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack, TextField } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { users } from '../api/users'
import type { User, UserCreate } from '../types'
import { ErrorState, Loading } from './Shared'

function UserForm({ user, onClose, onSaved }: { user?: User; onClose: () => void; onSaved: (user: User) => void }) {
  const [validation, setValidation] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = new FormData(event.currentTarget)
    const name = String(form.get('name')).trim()
    const password = String(form.get('password') ?? '')
    setValidation('')
    setError(null)
    if (name.length < 2 || name.length > 100) {
      setValidation('El nombre debe tener entre 2 y 100 caracteres.')
      return
    }
    if (!user && password !== form.get('confirmation')) {
      setValidation('Las contraseñas no coinciden.')
      return
    }
    const input: UserCreate = {
      name,
      email: String(form.get('email')).trim(),
      password,
      role: form.get('role') === 'admin' ? 'admin' : 'user',
    }
    setBusy(true)
    try {
      onSaved(user ? await users.update(user.id, { name }) : await users.create(input))
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return <Dialog open onClose={busy ? undefined : onClose}
    fullWidth maxWidth="xs" aria-labelledby="user-edit-title">
    <DialogTitle id="user-edit-title">{user ? 'Editar usuario' : 'Crear usuario'}</DialogTitle>
    <form onSubmit={submit}>
      <DialogContent>
        <Stack sx={{ gap: 2, pt: .5 }}>
          {validation && <Alert severity="error">{validation}</Alert>}
          {!!error && <ErrorState error={error} />}
          <TextField autoFocus label="Nombre completo" name="name" defaultValue={user?.name}
            required slotProps={{ htmlInput: { minLength: 2, maxLength: 100 } }} disabled={busy} />
          {!user && <>
            <TextField required label="Correo electrónico" name="email" type="email" autoComplete="off"
              slotProps={{ htmlInput: { maxLength: 254 } }} disabled={busy} />
            <TextField required label="Contraseña" name="password" type="password" autoComplete="new-password"
              helperText="Entre 8 y 128 caracteres." slotProps={{ htmlInput: { minLength: 8, maxLength: 128 } }} disabled={busy} />
            <TextField required label="Confirmar contraseña" name="confirmation" type="password" autoComplete="new-password"
              slotProps={{ htmlInput: { maxLength: 128 } }} disabled={busy} />
            <TextField select label="Rol" name="role" defaultValue="user" disabled={busy}>
              <MenuItem value="user">Residente</MenuItem><MenuItem value="admin">Administrador / Portería</MenuItem>
            </TextField>
          </>}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ p: 2 }}>
        <Button onClick={onClose} disabled={busy}>Cancelar</Button>
        <Button type="submit" variant="contained" loading={busy}>{user ? 'Guardar cambios' : 'Crear usuario'}</Button>
      </DialogActions>
    </form>
  </Dialog>
}

/**
 * Contenedor de carga y edición de usuario; si no recibe `id`, abre en modo creación.
 */
export function UserEditor({ id, onClose, onSaved }: { id?: string; onClose: () => void; onSaved: (user: User) => void }) {
  const detail = useQuery({
    queryKey: ['user-detail', id],
    enabled: !!id,
    queryFn: ({ signal }) => {
      if (!id) throw new Error('A user ID is required')
      return users.get(id, signal)
    },
  })
  if (!id || detail.isSuccess) return <UserForm user={detail.data} onClose={onClose} onSaved={onSaved} />
  return <Dialog open onClose={onClose} fullWidth maxWidth="xs" aria-labelledby="user-load-title">
    <DialogTitle id="user-load-title">Editar usuario</DialogTitle>
    <DialogContent>
      {detail.isPending && <Loading rows={1} />}
      {detail.isError && <ErrorState error={detail.error} retry={() => void detail.refetch()} />}
    </DialogContent>
    <DialogActions><Button onClick={onClose}>Cerrar</Button></DialogActions>
  </Dialog>
}
