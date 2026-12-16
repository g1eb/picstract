import { useCallback, useEffect, useState } from 'react'
import { Box, Stack, Typography } from '@mui/material'
import FeaturedPapers from '../components/FeaturedPapers.tsx'
import ThreePanels from '../components/ThreePanels.tsx'
import { useSearchParams } from 'react-router-dom'
import UploadBox from '../components/UploadBox.tsx'
import UploadsClosed from '../components/UploadsClosed.tsx'
import { uploadsClosed, useUploadStatus } from '../uploadStatus.ts'

/** The longest the question boxes wait for the gallery picks. */
const PICKS_WAIT_MS = 2500

export default function HomePage() {
  const status = useUploadStatus()
  // Someone following an upload that was accepted before uploads closed still sees its progress.
  const [params] = useSearchParams()
  const closed = uploadsClosed(status) && !params.get('job')

  // The question boxes come in after the gallery picks, which would otherwise push them down mid-entrance.
  // If the picks are slow, the boxes stop waiting.
  const [picksSettled, setPicksSettled] = useState(false)
  const settlePicks = useCallback(() => setPicksSettled(true), [])
  useEffect(() => {
    const timer = setTimeout(settlePicks, PICKS_WAIT_MS)
    return () => clearTimeout(timer)
  }, [settlePicks])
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

      {closed && status ? <UploadsClosed status={status} /> : <UploadBox />}

      <FeaturedPapers onSettled={settlePicks} />

      <ThreePanels ready={picksSettled} />
    </Stack>
  )
}
