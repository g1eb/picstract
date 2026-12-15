import { Button, Typography } from '@mui/material'
import { Link as RouterLink } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <>
      <Typography variant="h3" component="h1" gutterBottom>
        Page not found
      </Typography>
      <Button component={RouterLink} to="/" variant="outlined">
        Back to home
      </Button>
    </>
  )
}
