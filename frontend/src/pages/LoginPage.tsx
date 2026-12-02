/**
 * Página pública de inicio de sesión.
 *
 * Presenta la narrativa de privacidad de Nexo en escritorio y un formulario
 * controlado con visibilidad opcional de contraseña. Muestra aviso cuando la
 * sesión previa expiró (`expired` en `useSession`) y errores normalizados.
 */

import { useState } from 'react'
import type { FormEvent } from 'react'
import { Alert, Box, Button, IconButton, InputAdornment, Stack, TextField, Typography } from '@mui/material'
import VisibilityOutlined from '@mui/icons-material/VisibilityOutlined'
import VisibilityOffOutlined from '@mui/icons-material/VisibilityOffOutlined'
import GraphicEqRounded from '@mui/icons-material/GraphicEqRounded'
import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
import { useSession } from '../context/session'
import { Brand, ErrorState } from '../components/Shared'
import { product } from '../config'

/** Pantalla de autenticación conectada a `useSession().login`. */
export function LoginPage() {
  const { login, expired } = useSession()
  const [visible, setVisible] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const form = new FormData(event.currentTarget)
    setError(null)
    setPending(true)
    try {
      await login({ email: String(form.get('email')).trim(), password: String(form.get('password')) })
    } catch (failure) {
      setError(failure)
    } finally {
      setPending(false)
    }
  }

  return <Box className="login-layout">
    <Box component="aside" className="login-story">
      <Brand />
      <Box className="signal-art" aria-hidden="true">
        <span className="signal-orbit orbit-one" />
        <span className="signal-orbit orbit-two" />
        <span className="signal-orbit orbit-three" />
        <span className="signal-node node-one" />
        <span className="signal-node node-two" />
        <span className="signal-center"><GraphicEqRounded /></span>
      </Box>
      <Box className="login-story-copy">
        <Typography component="p" variant="h1">Conectamos hogares,<br /> protegemos la privacidad</Typography>
        <Typography sx={{ color: '#C7D7F2', maxWidth: '35ch', mt: 2 }}>
          Llamadas de voz entre portería y residentes, sin compartir números de teléfono.
        </Typography>
      </Box>
    </Box>
    <Box component="main" className="login-main">
      <Stack className="login-form" spacing={3}>
        <Brand />
        <Box>
          <Typography component="h1" variant="h2">Bienvenido a {product.name}</Typography>
          <Typography color="text.secondary" sx={{ mt: 1 }}>Inicia sesión con tu cuenta residencial.</Typography>
        </Box>
        {expired && !error && <Alert severity="info">Tu sesión expiró. Vuelve a iniciar sesión.</Alert>}
        {!!error && <ErrorState error={error} />}
        <Stack component="form" spacing={2.5} onSubmit={submit}>
          <TextField autoComplete="username" name="email" label="Correo electrónico" type="email" required disabled={pending} />
          <TextField autoComplete="current-password" name="password" label="Contraseña" required
            type={visible ? 'text' : 'password'} disabled={pending}
            slotProps={{ htmlInput: { maxLength: 128 }, input: { endAdornment: <InputAdornment position="end">
              <IconButton aria-label={visible ? 'Ocultar contraseña' : 'Mostrar contraseña'} aria-pressed={visible}
                onClick={() => setVisible(value => !value)} edge="end">
                {visible ? <VisibilityOffOutlined /> : <VisibilityOutlined />}
              </IconButton>
            </InputAdornment> } }} />
          <Button type="submit" variant="contained" size="large" loading={pending}>Iniciar sesión</Button>
        </Stack>
        <Stack direction="row" sx={{ gap: 1, alignItems: 'center', color: 'text.secondary' }}>
          <ShieldOutlined fontSize="small" />
          <Typography variant="body2">{product.description}</Typography>
        </Stack>
      </Stack>
    </Box>
  </Box>
}
