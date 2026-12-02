/**
 * Configura el tema visual global de Material UI para Nexo.
 *
 * Centraliza la paleta de colores institucional, tipografía fluida (`clamp`),
 * radios de borde, estilos base de componentes (`MuiButton`, `MuiPaper`,
 * `MuiTableCell`, `MuiDialog`, etc.) e indicadores visibles de foco (`:focus-visible`)
 * para navegación por teclado.
 */

import { createTheme } from '@mui/material/styles'

export const theme = createTheme({
  palette: {
    primary: { main: '#2563EB', dark: '#1D4ED8', light: '#3B82F6' },
    background: { default: '#F8FAFC', paper: '#FFFFFF' },
    text: { primary: '#0F172A', secondary: '#52647B' },
    divider: '#E2E8F0',
    success: { main: '#15803D' },
    error: { main: '#B91C1C' },
    warning: { main: '#A34B09' },
  },
  shape: { borderRadius: 12 },
  typography: {
    fontFamily: 'Inter, "Segoe UI", system-ui, sans-serif',
    h1: { fontSize: 'clamp(2rem,4vw,3rem)', fontWeight: 750, letterSpacing: '-.045em', lineHeight: 1.1 },
    h2: { fontSize: 'clamp(1.65rem,3vw,2.25rem)', fontWeight: 750, letterSpacing: '-.035em' },
    h3: { fontSize: '1.125rem', fontWeight: 700 },
    button: { textTransform: 'none', fontWeight: 650 },
  },
  components: {
    MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: { root: { minHeight: 42, borderRadius: 9 } } },
    MuiPaper: { defaultProps: { elevation: 0 }, styleOverrides: { root: { backgroundImage: 'none' } } },
    MuiOutlinedInput: { styleOverrides: { root: { borderRadius: 9 } } },
    MuiTableCell: { styleOverrides: { head: { backgroundColor: '#F1F5F9', fontWeight: 700, whiteSpace: 'nowrap' } } },
    MuiDialog: { styleOverrides: { paper: { borderRadius: 18 } } },
    MuiChip: { styleOverrides: { root: { fontWeight: 650, borderRadius: 7 } } },
    MuiTooltip: { styleOverrides: { tooltip: { fontSize: '.8125rem' } } },
    MuiCssBaseline: { styleOverrides: {
      ':focus-visible': { outline: '3px solid #3B82F6', outlineOffset: 3 },
      '.Mui-focusVisible': { outline: '3px solid #3B82F6', outlineOffset: 2 },
    } },
  },
});
