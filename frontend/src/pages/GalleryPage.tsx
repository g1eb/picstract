import { useEffect, useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { Alert, Box, Button, Card, CardActionArea, CircularProgress, Stack, Typography } from '@mui/material'
import { listPapers, type PaperCard } from '../api.ts'
import { formatAuthors } from '../format.tsx'
import { ink } from '../theme.ts'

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

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)', lg: 'repeat(3, 1fr)' } }}>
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

function GalleryCard({ paper }: { paper: PaperCard }) {
  const meta = [formatAuthors(paper.authors, 1), paper.year].filter(Boolean).join(' · ')
  return (
    <Card variant="outlined" sx={{ height: '100%' }}>
      <CardActionArea
        component={RouterLink}
        to={`/p/${paper.slug}`}
        sx={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'stretch' }}
      >
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '3px', bgcolor: ink.main, borderBottom: `3px solid ${ink.main}` }}>
          {paper.panels.map((panel) => (
            <Box
              key={panel.kind}
              component="img"
              src={panel.image ?? undefined}
              alt=""
              loading="lazy"
              sx={{ width: '100%', aspectRatio: '1 / 1', objectFit: 'cover', display: 'block', bgcolor: '#fff6e0' }}
            />
          ))}
        </Box>
        <Stack spacing={1} sx={{ p: 2.5, flexGrow: 1 }}>
          {paper.field && (
            <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.2 }}>
              {paper.field}
            </Typography>
          )}
          <Typography variant="h6" component="h2" sx={{ fontWeight: 700, lineHeight: 1.25 }}>
            {paper.title}
          </Typography>
          {meta && (
            <Typography variant="body2" color="text.secondary">
              {meta}
            </Typography>
          )}
          {paper.one_liner && (
            <Typography
              variant="body2"
              sx={{ display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}
            >
              {paper.one_liner}
            </Typography>
          )}
        </Stack>
      </CardActionArea>
    </Card>
  )
}
