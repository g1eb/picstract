import { createTheme } from '@mui/material'

/** One accent color per panel: Why (orange), How (blue), What (green). */
export const panelColors = {
  why: '#e8711a',
  how: '#2b63e8',
  what: '#1f9d4c',
} as const

export const panelKickers = { why: 'Why?', how: 'How?', what: 'What?' } as const

export const theme = createTheme({
  palette: {
    mode: 'dark',
    background: { default: '#000', paper: '#0b0b0b' },
    divider: 'rgba(255,255,255,0.14)',
  },
  shape: { borderRadius: 14 },
  typography: {
    fontFamily: '"Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
    h1: { fontWeight: 700, letterSpacing: '-0.02em' },
    h2: { fontWeight: 700, letterSpacing: '-0.01em' },
  },
  components: {
    MuiPaper: {
      defaultProps: { variant: 'outlined' },
      styleOverrides: { root: { backgroundImage: 'none' } },
    },
    MuiButton: {
      styleOverrides: { root: { textTransform: 'none', fontWeight: 600 } },
    },
  },
})
