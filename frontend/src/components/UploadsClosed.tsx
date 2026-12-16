import { Link as RouterLink } from 'react-router-dom'
import { Box, Button, Paper, Stack, Typography } from '@mui/material'
import { BedtimeOutlined, ConstructionOutlined } from '@mui/icons-material'
import type { UploadStatus } from '../api.ts'

/** Shown in place of the upload box while uploads are closed. The rest of the site works as usual. */
export default function UploadsClosed({ status }: { status: UploadStatus }) {
  const budget = status.reason === 'budget'
  const reopens = status.reopens_at
    ? new Date(status.reopens_at).toLocaleDateString(undefined, { month: 'long', day: 'numeric', timeZone: 'UTC' })
    : null
  const Icon = budget ? BedtimeOutlined : ConstructionOutlined
  return (
    <Paper sx={{ p: { xs: 3, sm: 6 }, textAlign: 'center', borderStyle: 'dashed', borderWidth: 2, borderColor: 'divider' }}>
      <Stack spacing={2} sx={{ alignItems: 'center', maxWidth: 560, mx: 'auto' }} aria-live="polite">
        <Icon sx={{ fontSize: 48, color: 'text.secondary' }} />
        <Box>
          <Typography variant="h6" component="h2">
            {budget ? 'Our pencils are resting until next month' : 'Uploads are paused for a little while'}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {budget
              ? `We've drawn all the papers we can this month. New uploads open again${reopens ? ` on ${reopens}` : ' next month'}.`
              : "We're doing some work behind the scenes. Please come back soon."}{' '}
            Meanwhile, every Picstract in the gallery is still here for you.
          </Typography>
        </Box>
        <Button component={RouterLink} to="/gallery" variant="contained">
          Browse the gallery
        </Button>
      </Stack>
    </Paper>
  )
}
