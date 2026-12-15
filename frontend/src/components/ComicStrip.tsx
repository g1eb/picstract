import { Box, Typography } from '@mui/material'
import type { Panel } from '../api.ts'
import { panelColors, panelKickers } from '../theme.ts'

const INK = '#17130f'
const PAPER = '#fbf4e4'

/** The three panels as one printed comic strip: pictures and a one-line headline each, nothing more. */
export default function ComicStrip({ panels }: { panels: Panel[] }) {
  return (
    <Box
      component="figure"
      aria-label="The paper as a three-panel comic"
      sx={{
        m: 0,
        p: { xs: 1.5, md: 2 },
        bgcolor: PAPER,
        border: `3px solid ${INK}`,
        borderRadius: 4,
        display: 'grid',
        gap: { xs: 1.5, md: 2 },
        gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' },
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
        bgcolor: '#fff',
        border: `3px solid ${INK}`,
        borderRadius: 2,
        overflow: 'hidden',
      }}
    >
      <Box sx={{ aspectRatio: '1 / 1', borderBottom: `3px solid ${INK}` }}>
        {panel.image && (
          <Box
            component="img"
            src={panel.image}
            alt={panel.alt_text}
            sx={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
          />
        )}
      </Box>
      <Typography
        component="span"
        sx={{
          position: 'absolute',
          top: 10,
          left: 10,
          px: 1.25,
          py: 0.25,
          bgcolor: color,
          color: '#fff',
          border: `2.5px solid ${INK}`,
          borderRadius: 1.5,
          fontWeight: 800,
          fontSize: '0.95rem',
          letterSpacing: '0.04em',
          textTransform: 'uppercase',
          boxShadow: `2px 2px 0 ${INK}`,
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
          py: 1.75,
          color: INK,
          fontWeight: 700,
          fontSize: '1.05rem',
          lineHeight: 1.3,
        }}
      >
        {panel.headline}
      </Typography>
    </Box>
  )
}
