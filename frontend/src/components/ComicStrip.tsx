import { Box, Typography } from '@mui/material'
import type { Panel } from '../api.ts'
import { ink, panelColors, panelKickers } from '../theme.ts'
import PanelArt from './PanelArt.tsx'

/** The three panels as one printed comic strip: pictures and a one-line headline each, nothing more. */
export default function ComicStrip({ panels }: { panels: Panel[] }) {
  return (
    <Box
      component="figure"
      aria-label="The paper as a three-panel comic"
      sx={{
        m: 0,
        p: { xs: 1.5, md: 2 },
        bgcolor: '#fff',
        border: `3px solid ${ink.main}`,
        borderRadius: '8px',
        boxShadow: `0 6px 0 ${ink.main}`,
        display: 'grid',
        gap: { xs: 1.5, md: 2 },
        gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' },
        // On paper the strip is always three panels side by side, as on a wide screen.
        '@media print': { gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px', p: '10px', breakInside: 'avoid' },
      }}
    >
      {panels.map((panel) => (
        <ComicPanel key={panel.kind} panel={panel} />
      ))}
    </Box>
  )
}

function ComicPanel({ panel }: { panel: Panel }) {
  const color = panelColors[panel.kind]
  return (
    <Box
      className="comic-panel"
      sx={{
        position: 'relative',
        display: 'flex',
        flexDirection: 'column',
        bgcolor: '#fff6e0',
        border: `3px solid ${ink.main}`,
        borderRadius: '3px',
        overflow: 'hidden',
        // Printed even if the panels' entrance animation has not finished yet.
        '@media print': { opacity: '1 !important', transform: 'none !important' },
      }}
    >
      <Box sx={{ aspectRatio: '1 / 1', borderBottom: `3px solid ${ink.main}` }}>
        <PanelArt panel={panel} />
      </Box>
      <Typography
        component="span"
        sx={{
          position: 'absolute',
          top: 10,
          left: 10,
          px: 1.5,
          py: 0.1,
          bgcolor: color.fill,
          color: ink.main,
          border: `2.5px solid ${ink.main}`,
          borderRadius: 999,
          fontFamily: '"Baloo 2"',
          fontWeight: 800,
          fontSize: '1.05rem',
          boxShadow: `0 2px 0 ${ink.main}`,
        }}
      >
        {panelKickers[panel.kind]}
      </Typography>
      <Typography
        component="figcaption"
        sx={{
          flexGrow: 1,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          textAlign: 'center',
          px: 2,
          py: 1.5,
          color: ink.main,
          fontFamily: '"Baloo 2"',
          fontWeight: 700,
          fontSize: '1.2rem',
          lineHeight: 1.2,
          '@media print': { fontSize: '0.95rem', px: 1, py: 1 },
        }}
      >
        {panel.headline}
      </Typography>
    </Box>
  )
}
