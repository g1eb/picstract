import { useEffect, useState } from 'react'
import { Alert, Box, Button, CircularProgress, Stack, Typography } from '@mui/material'
import { listPapers, type PaperCard } from '../api.ts'
import GalleryCard from '../components/GalleryCard.tsx'
import { cardGrid } from '../theme.ts'

export default function GalleryPage() {
  const [papers, setPapers] = useState<PaperCard[]>([])
  const [next, setNext] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  const fetchPage = (url?: string) =>
    listPapers(url)
      .then((page) => {
        setPapers((current) => (url ? [...current, ...page.results] : page.results))
        setNext(page.next)
      })
      .catch(() => setError(true))
      .finally(() => setLoading(false))

  const loadMore = (url: string) => {
    setLoading(true)
    setError(false)
    fetchPage(url)
  }

  useEffect(() => {
    let cancelled = false
    listPapers()
      .then((page) => {
        if (cancelled) return
        setPapers(page.results)
        setNext(page.next)
      })
      .catch(() => !cancelled && setError(true))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <Stack spacing={4}>
      <Box>
        <Typography variant="h3" component="h1" gutterBottom>
          Gallery
        </Typography>
        <Typography color="text.secondary">Published research, each paper told in three pictures.</Typography>
      </Box>

      {error && <Alert severity="warning">We couldn't load the gallery. Please try again.</Alert>}

      {!loading && !error && papers.length === 0 && (
        <Typography color="text.secondary">No published Picstracts yet.</Typography>
      )}

      <Box sx={cardGrid}>
        {papers.map((paper) => (
          <GalleryCard key={paper.slug} paper={paper} />
        ))}
      </Box>

      {loading && (
        <Box sx={{ display: 'flex', justifyContent: 'center' }}>
          <CircularProgress />
        </Box>
      )}
      {next && !loading && (
        <Button variant="outlined" onClick={() => loadMore(next)} sx={{ alignSelf: 'center' }}>
          Load more
        </Button>
      )}
    </Stack>
  )
}
