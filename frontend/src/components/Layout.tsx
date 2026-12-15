import { AppBar, Box, Button, Container, Link, Toolbar, Typography } from '@mui/material'
import { Link as RouterLink, Outlet } from 'react-router-dom'

export default function Layout() {
  return (
    <Box sx={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <AppBar position="static" color="transparent" elevation={0} sx={{ borderBottom: 1, borderColor: 'divider' }}>
        <Toolbar>
          <Link component={RouterLink} to="/" underline="none" color="inherit" sx={{ flexGrow: 1 }}>
            <Typography variant="h6" component="span" sx={{ fontWeight: 700 }}>
              Picstract
            </Typography>
          </Link>
          <Button component={RouterLink} to="/gallery" color="inherit">
            Gallery
          </Button>
        </Toolbar>
      </AppBar>

      <Container component="main" maxWidth="lg" sx={{ flexGrow: 1, py: 6 }}>
        <Outlet />
      </Container>

      <Box component="footer" sx={{ borderTop: 1, borderColor: 'divider', py: 3 }}>
        <Container maxWidth="lg">
          <Typography variant="body2" color="text.secondary">
            Picstract is a doorway into the original research, not a replacement for it. Always read the
            original publication for the full picture.
          </Typography>
        </Container>
      </Box>
    </Box>
  )
}
