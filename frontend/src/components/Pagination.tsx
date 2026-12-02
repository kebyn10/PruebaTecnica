/**
 * Controles de paginación por cursor/desplazamiento (`Anterior` / `Siguiente`).
 *
 * Las páginas solicitan `pageSize + 1` elementos al backend para saber si
 * existe una página siguiente (`hasNext`) sin requerir un conteo total.
 */

import { Button, Stack, Typography } from '@mui/material'

export const pageSize = 10

/** Barra de paginación reutilizable para `CallHistoryPage` y `UsersPage`. */
export function Pagination({ page, hasNext, onChange }: { page: number; hasNext: boolean; onChange: (page: number) => void }) {
  return <Stack direction="row" spacing={1} sx={{ justifyContent: 'flex-end', alignItems: 'center', flexWrap: 'wrap', mt: 2 }}>
    <Typography color="text.secondary" variant="body2" component="span">Página {page + 1}</Typography>
    <Button disabled={page === 0} onClick={() => onChange(page - 1)}>Anterior</Button>
    <Button disabled={!hasNext} onClick={() => onChange(page + 1)}>Siguiente</Button>
  </Stack>
}
