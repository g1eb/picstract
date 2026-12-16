import { Box, Button, Container, Link, Typography } from '@mui/material'
import { Link as RouterLink, Outlet } from 'react-router-dom'
import { ink, panelColors, paper } from '../theme.ts'
import PaperPlanes from './PaperPlanes.tsx'
import { uploadsClosed, useUploadStatus } from '../uploadStatus.ts'

const band = { bgcolor: paper.main, position: 'relative', zIndex: 2 } as const

/** Three little comic panels, tilted like a strip pinned to a board. */
function Logo() {
  return (
    <Box component="svg" viewBox="0 0 44 32" aria-hidden="true" sx={{ width: 40, height: 30, flex: 'none' }}>
      {(['why', 'how', 'what'] as const).map((kind, i) => (
        <rect
          key={kind}
          x={2 + i * 14}
          y={5}
          width={12}
          height={22}
          rx={3}
          fill={panelColors[kind].fill}
          stroke={ink.main}
          strokeWidth={2.2}
          transform={`rotate(${[-6, 3, -3][i]} ${8 + i * 14} 16)`}
        />
      ))}
    </Box>
  )
}

export default function Layout() {
  const closed = uploadsClosed(useUploadStatus())
  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        bgcolor: paper.body,
        '@media print': { bgcolor: '#fff', minHeight: 0 },
      }}
    >
      <Box sx={{ displayPrint: 'none' }}>
        <PaperPlanes />
      </Box>

      <Box component="header" sx={{ ...band, borderBottom: `3px solid ${paper.edge}` }}>
        <Container maxWidth="lg" sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 1.25 }}>
          <Link
            component={RouterLink}
            to="/"
            underline="none"
            sx={{ display: 'flex', alignItems: 'center', gap: 1.25, mr: 'auto', color: ink.main }}
          >
            <Logo />
            <Typography component="span" sx={{ fontFamily: '"Baloo 2"', fontWeight: 800, fontSize: 28, lineHeight: 1 }}>
              Picstract
            </Typography>
          </Link>
          <Button component={RouterLink} to="/gallery" variant="text" sx={{ displayPrint: 'none' }}>
            Gallery
          </Button>
          <Button component={RouterLink} to="/about" variant="text" sx={{ displayPrint: 'none' }}>
            About
          </Button>
          {!closed && (
            <Button component={RouterLink} to="/" variant="contained" sx={{ display: { xs: 'none', sm: 'inline-flex' }, displayPrint: 'none' }}>
              Upload a paper
            </Button>
          )}
        </Container>
      </Box>

      <Container component="main" maxWidth="lg" sx={{ flexGrow: 1, py: { xs: 4, md: 6 }, position: 'relative', zIndex: 1, '@media print': { py: 3 } }}>
        <Outlet />
      </Container>

      <Box component="footer" sx={{ ...band, borderTop: `3px solid ${paper.edge}`, py: 2 }}>
        <Container maxWidth="lg">
          <Typography variant="body2" sx={{ color: ink.soft, textAlign: 'center' }}>
            Picstract is a doorway into the original research, not a replacement for it. Always read the
            original publication for the full picture.{' '}
            <Link component={RouterLink} to="/about" sx={{ fontWeight: 700, whiteSpace: 'nowrap' }}>
              Disclaimer
            </Link>
          </Typography>
        </Container>
      </Box>
    </Box>
  )
}
