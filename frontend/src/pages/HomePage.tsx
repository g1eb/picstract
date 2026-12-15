import { Box, Stack, Typography } from '@mui/material'
import ThreePanels from '../components/ThreePanels.tsx'
import UploadBox from '../components/UploadBox.tsx'

export default function HomePage() {
  return (
    <Stack spacing={6}>
      <Box sx={{ maxWidth: 760 }}>
        <Typography variant="h2" component="h1" gutterBottom sx={{ fontSize: { xs: '2.4rem', sm: '3.2rem', md: '3.75rem' } }}>
          Research, in three pictures
        </Typography>
        <Typography variant="h6" component="p" color="text.secondary" sx={{ fontFamily: 'Nunito', fontWeight: 600 }}>
          Upload a research article. Picstract reads the whole paper and turns it into a visual story: why
          they did it, how they did it, and what they found.
        </Typography>
      </Box>

      <UploadBox />

      <ThreePanels />
    </Stack>
  )
}
