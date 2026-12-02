/**
 * Vista de respaldo (404) para rutas inexistentes dentro del área autenticada.
 */

import { Link } from 'react-router-dom'
import { Button } from '@mui/material'
import { PageHeading } from '../components/Shared'

/** Muestra un mensaje amigable y enlace directo al inicio del dashboard. */
export function NotFoundPage() {
  return <PageHeading title="Página no encontrada" description="Revisa la dirección o regresa al inicio."
    action={<Button component={Link} to="/" variant="contained">Volver al inicio</Button>} />
}
