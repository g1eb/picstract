import { createTheme } from '@mui/material'
import { keyframes } from '@mui/material/styles'

/** The warm paper-and-ink palette of our WikiTown project. */
export const ink = {
  main: '#4b3a2e',
  soft: '#6b5646',
  faint: '#8a715c',
  outline: '#5a4334',
}

export const paper = {
  main: '#fff6e0', // header, footer and cards' warm cream
  body: '#fffbf2', // the page behind the content, a shade lighter than the bands for easy reading
  edge: '#ecd9a8',
  line: '#dcc48c',
  highlight: '#ffeec2',
  gold: '#f6b93b',
  link: '#a3401f',
}

/**
 * One color per panel, borrowed from WikiTown's districts: Why (coral), How (periwinkle),
 * What (leaf). `fill` is the badge or band color, always paired with ink text; `edge` is the
 * deeper tone for borders and icons.
 */
export const panelColors = {
  why: { fill: '#f08a6b', edge: '#cf5e40' },
  how: { fill: '#94a6d6', edge: '#6779b5' },
  what: { fill: '#8fcc6b', edge: '#5fa245' },
} as const

/** Bright lime for the research-field tag, the one loud color on the page. */
export const lime = '#c6f432'

export const panelKickers = { why: 'Why?', how: 'How?', what: 'What?' } as const

const display = '"Baloo 2", "Nunito", system-ui, sans-serif'

export const theme = createTheme({
  palette: {
    mode: 'light',
    primary: { main: paper.link, contrastText: '#fff' },
    secondary: { main: paper.gold, contrastText: ink.main },
    text: { primary: ink.main, secondary: ink.soft },
    background: { default: paper.body, paper: '#fff' },
    divider: paper.line,
    warning: { main: '#c26a12' },
  },
  shape: { borderRadius: 18 },
  typography: {
    fontFamily: '"Nunito", system-ui, -apple-system, "Segoe UI", sans-serif',
    h1: { fontFamily: display, fontWeight: 800, letterSpacing: '-0.01em', lineHeight: 1.05 },
    h2: { fontFamily: display, fontWeight: 800, lineHeight: 1.05 },
    h3: { fontFamily: display, fontWeight: 800, lineHeight: 1.1 },
    h4: { fontFamily: display, fontWeight: 800, lineHeight: 1.1 },
    h5: { fontFamily: display, fontWeight: 700, lineHeight: 1.15 },
    h6: { fontFamily: display, fontWeight: 700, lineHeight: 1.25 },
    overline: { fontWeight: 800, letterSpacing: '0.1em' },
    button: { fontWeight: 800, textTransform: 'none', fontSize: '0.95rem' },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        // Printed pages keep their colours (the panel labels and bands), on A4 or Letter alike.
        '@page': { margin: '12mm' },
        // Everything is sized in rem, so a smaller root size scales the whole page down to fit paper.
        '@media print': {
          html: { printColorAdjust: 'exact', WebkitPrintColorAdjust: 'exact', fontSize: '12px' },
        },
      },
    },
    MuiPaper: {
      defaultProps: { variant: 'outlined' },
      styleOverrides: {
        root: { backgroundImage: 'none' },
        outlined: { border: `2px solid ${paper.edge}` },
      },
    },
    MuiCard: { defaultProps: { variant: 'outlined' } },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: { borderRadius: 999, minHeight: 44, paddingInline: 18 },
        contained: {
          color: ink.main,
          backgroundColor: paper.gold,
          border: `2px solid ${ink.main}`,
          boxShadow: `0 3px 0 ${ink.main}`,
          '&:hover': { backgroundColor: '#ffca55', boxShadow: `0 3px 0 ${ink.main}` },
          '&:active': { transform: 'translateY(2px)', boxShadow: `0 1px 0 ${ink.main}` },
        },
        outlined: {
          color: ink.main,
          backgroundColor: '#fff',
          border: `2px solid ${paper.line}`,
          '&:hover': { backgroundColor: paper.highlight, border: `2px solid ${paper.line}` },
        },
        text: { color: paper.link, '&:hover': { backgroundColor: paper.highlight } },
      },
    },
    MuiChip: {
      styleOverrides: { root: { fontWeight: 800, color: ink.main, borderColor: paper.line, backgroundColor: '#fff' } },
    },
    MuiLink: { styleOverrides: { root: { color: paper.link } } },
    MuiAlert: { styleOverrides: { root: { borderRadius: 14 } } },
  },
})

/** One column on phones, two on tablets, three on wide screens. */
export const cardGrid = {
  display: 'grid',
  gap: 3,
  gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)', lg: 'repeat(3, 1fr)' },
} as const

const rise = keyframes`
  from { opacity: 0; transform: translateY(12px); }
`

/**
 * A card's entrance: a short slide up and fade in, a quieter cousin of the home page's question boxes.
 * Cards come in one after another, but only the first few wait, so a full page of results doesn't trickle in.
 */
export function riseIn(order: number) {
  return {
    // "backwards" holds the start until the card's turn, then lets go, so nothing lingers once it has played.
    animation: `${rise} 450ms cubic-bezier(0.5, 1, 0.89, 1) ${Math.min(order, 6) * 60}ms backwards`,
    '@media (prefers-reduced-motion: reduce)': { animation: 'none' },
    '@media print': { animation: 'none' },
  } as const
}
