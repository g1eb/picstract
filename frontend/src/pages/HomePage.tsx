import { Box, Stack, Typography } from '@mui/material'
import ThreePanels from '../components/ThreePanels.tsx'
import UploadBox from '../components/UploadBox.tsx'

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

      <UploadBox />

      <ThreePanels />
    </Stack>
  )
}
