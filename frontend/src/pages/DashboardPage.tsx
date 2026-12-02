/**
 * Página de inicio adaptada dinámicamente al rol (`admin` o `user`).
 *
 * Muestra un saludo personalizado, acceso directo a llamada o contactos,
 * métricas calculadas en el cliente sobre los últimos 100 registros de historial,
 * vista previa de contactos autorizados (hasta 3) y actividad reciente (hasta 5).
 */

import { Link } from 'react-router-dom'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import CallOutlined from '@mui/icons-material/CallOutlined'
import CallMissedRounded from '@mui/icons-material/CallMissedRounded'
import CheckCircleOutlineRounded from '@mui/icons-material/CheckCircleOutlineRounded'
import PeopleAltOutlined from '@mui/icons-material/PeopleAltOutlined'
import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
import { useSession } from '../context/session'
import { useCommunication } from '../context/communication'
import { useContacts, useHistory } from '../hooks/data'
import { ContactList } from '../components/ContactList'
import { HistoryTable } from '../components/HistoryTable'
import { Empty, ErrorState, Loading } from '../components/Shared'
import { callLabels, roles } from '../utils'

/** Tablero principal de portería y residentes. */
export function DashboardPage() {
  const { user } = useSession()
  const communication = useCommunication()
  const contacts = useContacts()
  const history = useHistory(0, 100)
  if (!user) return null

  const admin = user.role === 'admin'
  const records = history.data
  const available = contacts.data
  const metrics = [
    { label: admin ? 'Residentes activos' : 'Contactos de portería', value: available?.length, Icon: PeopleAltOutlined },
    { label: 'Llamadas registradas', value: records?.length, Icon: CallOutlined },
    { label: 'Completadas', value: records?.filter(call => call.status === 'completed').length, Icon: CheckCircleOutlineRounded },
    { label: 'Sin respuesta', value: records?.filter(call => call.status === 'missed').length, Icon: CallMissedRounded },
  ]

  return <Stack spacing={3.5}>
    <Paper className="dashboard-hero">
      <Box className="dashboard-hero-copy">
        <Stack direction="row" className="hero-role" sx={{ alignItems: 'center', gap: 1 }}>
          <ShieldOutlined fontSize="small" />
          <Typography variant="body2" sx={{ fontWeight: 700 }}>{roles[user.role]}</Typography>
        </Stack>
        <Typography component="h1" variant="h1">Hola, {user.name}</Typography>
        <Typography className="hero-description">{admin
          ? 'Comunícate con los residentes y revisa la actividad de portería.'
          : 'Comunícate con portería a través de una llamada de voz privada.'}</Typography>
        <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1.25, mt: 2.5 }}>
          {!admin && available?.length === 1
            ? <Button startIcon={<CallOutlined />} variant="contained" disabled={!communication.canCall}
                onClick={() => void communication.start(available[0])}>Llamar a portería</Button>
            : <Button component={Link} to="/contactos" startIcon={<CallOutlined />} variant="contained">
                {admin ? 'Ver contactos' : 'Contactar con portería'}
              </Button>}
          {admin && <Button component={Link} to="/usuarios" className="hero-secondary" variant="outlined">Administrar usuarios</Button>}
        </Stack>
      </Box>
      <Box className="hero-graphic" aria-hidden="true"><CallOutlined /></Box>
    </Paper>
    {communication.call && <Alert severity="info">Comunicación actual · {callLabels[communication.call.status]}</Alert>}

    <Box component="section" aria-labelledby="summary-title">
      <Typography id="summary-title" component="h2" variant="h3">Resumen de actividad</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mt: .5, mb: 1.75 }}>Las cifras de llamadas cubren hasta los últimos 100 registros de tu historial.</Typography>
      <Box className="metrics-grid">
        {metrics.map(({ label, value, Icon }) => <Paper key={label} variant="outlined" className="metric-card">
          <Box className="metric-icon"><Icon fontSize="small" /></Box>
          <Typography sx={{ fontSize: '1.65rem', fontWeight: 750 }}>{value ?? '—'}</Typography>
          <Typography variant="body2" color="text.secondary">{label}</Typography>
        </Paper>)}
      </Box>
    </Box>

    <Box component="section" aria-labelledby="contacts-title">
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', gap: 2, mb: 1 }}>
        <Typography id="contacts-title" component="h2" variant="h3">Contactos autorizados</Typography>
        <Button component={Link} to="/contactos">Ver todos</Button>
      </Stack>
      {contacts.isError && <ErrorState error={contacts.error} retry={() => void contacts.refetch()} />}
      {contacts.isPending && <Loading rows={2} />}
      {available && (available.length ? <ContactList contacts={available.slice(0, 3)} /> : <Empty title="Aún no hay contactos autorizados" />)}
    </Box>

    <Box component="section" aria-labelledby="recent-title">
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', gap: 2, mb: 1 }}>
        <Typography id="recent-title" component="h2" variant="h3">Actividad reciente</Typography>
        <Button component={Link} to="/historial">Ver historial</Button>
      </Stack>
      {history.isError && <ErrorState error={history.error} retry={() => void history.refetch()} />}
      {history.isPending && <Loading />}
      {records && (records.length
        ? <HistoryTable records={records.slice(0, 5)} userId={user.id} contacts={available ?? []} compact />
        : <Empty title="Aún no hay llamadas registradas" />)}
    </Box>
  </Stack>
}
