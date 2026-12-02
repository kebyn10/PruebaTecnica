/**
 * Layout principal del espacio de trabajo autenticado.
 *
 * Provee la barra lateral colapsable en escritorio, un `Drawer` temporal en
 * dispositivos móviles, la barra superior con el estado de llamada activa y
 * menú de perfil, enlace de salto al contenido (`skip-link`) y el `<Outlet />`
 * de rutas hijas.
 */

import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { Box, Button, Chip, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText, Menu, MenuItem, Stack, Tooltip, Typography } from '@mui/material'
import GridViewRounded from '@mui/icons-material/GridViewRounded'
import ContactsOutlined from '@mui/icons-material/ContactsOutlined'
import HistoryRounded from '@mui/icons-material/HistoryRounded'
import ManageAccountsOutlined from '@mui/icons-material/ManageAccountsOutlined'
import LogoutRounded from '@mui/icons-material/LogoutRounded'
import MenuRounded from '@mui/icons-material/MenuRounded'
import ChevronLeftRounded from '@mui/icons-material/ChevronLeftRounded'
import ChevronRightRounded from '@mui/icons-material/ChevronRightRounded'
import CallRounded from '@mui/icons-material/CallRounded'
import ExpandMoreRounded from '@mui/icons-material/ExpandMoreRounded'
import { useCommunication } from '../context/communication'
import { Brand, PersonAvatar } from '../components/Shared'
import type { User } from '../types'
import { callLabels, roles } from '../utils'

const sections = [
  { to: '/', title: 'Inicio', Icon: GridViewRounded },
  { to: '/contactos', title: 'Contactos', Icon: ContactsOutlined },
  { to: '/historial', title: 'Historial de llamadas', Icon: HistoryRounded },
  { to: '/usuarios', title: 'Usuarios', Icon: ManageAccountsOutlined, admin: true },
]

/**
 * Contenedor visual compartido para todas las páginas autenticadas.
 *
 * @param props.user Usuario autenticado utilizado para filtrar navegación por rol
 *   y mostrar perfil y rol en la barra lateral y superior.
 */
export function DashboardLayout({ user }: { user: User }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [profile, setProfile] = useState<HTMLElement | null>(null)
  const location = useLocation()
  const communication = useCommunication()
  const { signOut, busy } = communication
  const visible = sections.filter(section => !section.admin || user.role === 'admin')
  const title = visible.find(section => section.to === location.pathname)?.title ?? 'Página no encontrada'

  function sidebar(compact: boolean, mobile: boolean) {
    return <Box component="nav" aria-label="Navegación principal" className={compact ? 'sidebar-content is-compact' : 'sidebar-content'}>
      <Box className="sidebar-brand">
        <Brand compact={compact} />
        {!mobile && !compact && <IconButton aria-label="Colapsar barra lateral" onClick={() => setCollapsed(true)}><ChevronLeftRounded /></IconButton>}
        {mobile && <IconButton aria-label="Cerrar navegación" onClick={() => setMobileOpen(false)}><ChevronLeftRounded /></IconButton>}
      </Box>
      {compact && <IconButton className="expand-navigation" aria-label="Expandir barra lateral" onClick={() => setCollapsed(false)}><ChevronRightRounded /></IconButton>}
      <List className="nav-links" disablePadding>
        {visible.map(({ to, title: label, Icon }) => <Tooltip key={to} title={compact ? label : ''} placement="right">
          <ListItemButton component={NavLink} to={to} end={to === '/'} aria-label={label}
            onClick={() => setMobileOpen(false)}>
            <ListItemIcon><Icon fontSize="small" /></ListItemIcon>
            {!compact && <ListItemText primary={label} />}
          </ListItemButton>
        </Tooltip>)}
      </List>
      <Box className="sidebar-footer">
        <PersonAvatar name={user.name} size={36} />
        {!compact && <Box sx={{ minWidth: 0, flex: 1 }}>
          <Typography variant="body2" noWrap sx={{ fontWeight: 700 }}>{user.name}</Typography>
          <Typography variant="body2" color="text.secondary">{roles[user.role]}</Typography>
        </Box>}
        <Tooltip title="Cerrar sesión">
          <span><IconButton aria-label="Cerrar sesión" disabled={busy} onClick={() => void signOut()}><LogoutRounded fontSize="small" /></IconButton></span>
        </Tooltip>
      </Box>
    </Box>
  }

  return <Box className={collapsed ? 'workspace sidebar-collapsed' : 'workspace'}>
    <a className="skip-link" href="#main-content">Ir al contenido</a>
    <Box className="sidebar-desktop">{sidebar(collapsed, false)}</Box>
    <Drawer open={mobileOpen} onClose={() => setMobileOpen(false)} slotProps={{ paper: { sx: { width: 270 } } }}>
      {sidebar(false, true)}
    </Drawer>
    <Box className="workspace-body">
      <Box component="header" className="topbar">
        <Stack direction="row" sx={{ alignItems: 'center', gap: 1, minWidth: 0 }}>
          <IconButton aria-label="Abrir navegación" onClick={() => setMobileOpen(true)} sx={{ display: { md: 'none' } }}><MenuRounded /></IconButton>
          <Typography noWrap sx={{ fontWeight: 700 }}>{title}</Typography>
        </Stack>
        <Stack direction="row" sx={{ alignItems: 'center', gap: { xs: .5, sm: 1.5 } }}>
          {communication.call && <Chip size="small" icon={<CallRounded />} color="primary" variant="outlined" label={callLabels[communication.call.status]} />}
          <Button color="inherit" aria-label="Abrir menú de perfil" aria-haspopup="menu" aria-expanded={Boolean(profile)}
            onClick={event => setProfile(event.currentTarget)} endIcon={<ExpandMoreRounded />} sx={{ minWidth: 0, px: 1 }}>
            <PersonAvatar name={user.name} size={32} />
            <Typography variant="body2" noWrap sx={{ display: { xs: 'none', sm: 'block' }, ml: 1, maxWidth: 160 }}>{user.name}</Typography>
          </Button>
          <Menu anchorEl={profile} open={!!profile} onClose={() => setProfile(null)}>
            <MenuItem disabled={busy} onClick={() => { setProfile(null); void signOut() }}><LogoutRounded fontSize="small" sx={{ mr: 1 }} /> Cerrar sesión</MenuItem>
          </Menu>
        </Stack>
      </Box>
      <Box component="main" id="main-content" tabIndex={-1} key={location.pathname} className="workspace-main">
        <Outlet />
      </Box>
    </Box>
  </Box>
}
