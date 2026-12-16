import { useEffect, useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { Box, Button, Stack, Typography } from '@mui/material'
import ArrowForward from '@mui/icons-material/ArrowForward'
import { listFeaturedPapers, type PaperCard } from '../api.ts'
import GalleryCard from './GalleryCard.tsx'

/** Three across from tablets in landscape up. In between, two cards, so no card sits alone on a row. */
const showcaseGrid = {
  display: 'grid',
  gap: 3,
  gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)', md: 'repeat(3, 1fr)' },
  '& > :nth-of-type(3)': { display: { xs: 'block', sm: 'none', md: 'block' } },
} as const

/**
 * A few papers from the gallery, so visitors see what Picstract makes before they upload.
 * `onSettled` is told once the papers are shown, or once it's clear there are none to show.
 */
export default function FeaturedPapers({ onSettled }: { onSettled?: () => void }) {
  const [papers, setPapers] = useState<PaperCard[]>([])

  useEffect(() => {
    let cancelled = false
    listFeaturedPapers()
      .then((results) => !cancelled && setPapers(results))
      // Nice to have: if the gallery can't load, the home page simply goes without it.
      .catch(() => {})
      .finally(() => !cancelled && onSettled?.())
    return () => {
      cancelled = true
    }
  }, [onSettled])

  if (papers.length === 0) return null

  return (
    <Stack component="section" spacing={3} aria-labelledby="featured-heading">
      <Box sx={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', flexWrap: 'wrap', gap: 1 }}>
        <Typography id="featured-heading" variant="h4" component="h2" sx={{ fontWeight: 700 }}>
          From the gallery
        </Typography>
        <Button component={RouterLink} to="/gallery" endIcon={<ArrowForward />}>
          See them all
        </Button>
      </Box>
      <Box sx={showcaseGrid}>
        {papers.map((paper, order) => (
          <GalleryCard key={paper.slug} paper={paper} headingLevel="h3" order={order} />
        ))}
      </Box>
    </Stack>
  )
}
