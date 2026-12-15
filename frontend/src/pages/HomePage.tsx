import { Box, Paper, Stack, Typography } from '@mui/material'
import UploadFileOutlined from '@mui/icons-material/UploadFileOutlined'
import ThreePanels from '../components/ThreePanels.tsx'

export default function HomePage() {
  return (
    <Stack spacing={6}>
      <Box sx={{ textAlign: 'center', maxWidth: 720, mx: 'auto' }}>
        <Typography variant="h2" component="h1" gutterBottom>
          Research, in three pictures
        </Typography>
        <Typography variant="h6" color="text.secondary">
          Upload a research article. Picstract reads the whole paper and turns it into a visual story: why
          they did it, how they did it, and what they found.
        </Typography>
      </Box>

      {/* Placeholder: drag-and-drop upload is wired up together with the upload API. */}
      <Paper
        sx={{
          p: 6,
          textAlign: 'center',
          borderStyle: 'dashed',
          borderWidth: 2,
          color: 'text.secondary',
        }}
      >
        <UploadFileOutlined sx={{ fontSize: 48 }} />
        <Typography variant="h6" color="text.primary">
          Drop a research PDF here
        </Typography>
        <Typography variant="body2">PDF up to 20 MB. Uploads are coming soon.</Typography>
      </Paper>

      <ThreePanels />
    </Stack>
  )
}
