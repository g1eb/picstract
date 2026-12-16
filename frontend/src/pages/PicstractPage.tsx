import { useEffect, useRef, useState } from 'react'
import { Link as RouterLink, useLocation, useNavigate, useParams } from 'react-router-dom'
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Divider,
  Paper,
  Snackbar,
  Stack,
  Typography,
} from '@mui/material'
import OpenInNew from '@mui/icons-material/OpenInNew'
import ContentCopy from '@mui/icons-material/ContentCopy'
import School from '@mui/icons-material/School'
import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { ApiError, getPaper, type Paper as PaperData } from '../api.ts'
import FieldChip from '../components/FieldChip.tsx'
import ComicStrip from '../components/ComicStrip.tsx'
import PanelExplanation from '../components/PanelExplanation.tsx'
import ShareButton from '../components/ShareButton.tsx'
import { formatAuthors, formatNumber, scholarUrl } from '../format.tsx'

gsap.registerPlugin(useGSAP)

type State = { kind: 'loading' } | { kind: 'ready'; paper: PaperData } | { kind: 'error'; message: string }

export default function PicstractPage() {
  const { slug = '' } = useParams()
  // Keyed by slug, so moving to another paper starts again from a fresh loading state.
  return <PaperLoader key={slug} slug={slug} />
}

function PaperLoader({ slug }: { slug: string }) {
  const navigate = useNavigate()
  const location = useLocation()
  // Arriving from the paper's old address, the paper comes along, so it isn't loaded twice.
  const handedOver = (location.state as { paper?: PaperData } | null)?.paper
  const [state, setState] = useState<State>(
    handedOver?.slug === slug ? { kind: 'ready', paper: handedOver } : { kind: 'loading' },
  )
  const ready = state.kind === 'ready'

  useEffect(() => {
    if (ready) return
    let cancelled = false
    getPaper(slug)
      .then((paper) => {
        if (cancelled) return
        // An old address, from before the title was corrected: move to the paper's current one.
        if (paper.slug !== slug) navigate(`/p/${paper.slug}${location.hash}`, { replace: true, state: { paper } })
        else setState({ kind: 'ready', paper })
      })
      .catch((err) => {
        if (cancelled) return
        const message =
          err instanceof ApiError && err.status === 404
            ? "We couldn't find this Picstract."
            : 'Something went wrong loading this Picstract.'
        setState({ kind: 'error', message })
      })
    return () => {
      cancelled = true
    }
  }, [slug, ready, navigate, location.hash])

  useEffect(() => {
    if (state.kind === 'ready') document.title = `${state.paper.title} · Picstract`
    return () => {
      document.title = 'Picstract: research, in three pictures'
    }
  }, [state])

  // An unlisted paper is only for people who have its link, so ask search engines to leave it out even
  // if the link is posted somewhere public. Google reads tags added by JavaScript.
  const unlisted = state.kind === 'ready' && state.paper.visibility === 'unlisted'
  useEffect(() => {
    if (!unlisted) return
    const robots = document.createElement('meta')
    robots.name = 'robots'
    robots.content = 'noindex'
    document.head.appendChild(robots)
    return () => robots.remove()
  }, [unlisted])

  if (state.kind === 'loading') {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 10 }}>
        <CircularProgress />
      </Box>
    )
  }
  if (state.kind === 'error') {
    return (
      <Stack spacing={3} sx={{ alignItems: 'flex-start' }}>
        <Alert severity="info">{state.message}</Alert>
        <Button component={RouterLink} to="/" variant="outlined">
          Back to home
        </Button>
      </Stack>
    )
  }
  return <PaperView paper={state.paper} />
}

function PaperView({ paper }: { paper: PaperData }) {
  const container = useRef<HTMLDivElement>(null)
  const [copied, setCopied] = useState(false)
  const { analysis } = paper
  const originalUrl = paper.doi_url ?? paper.arxiv_url
  const meta = [formatAuthors(paper.authors), paper.venue, paper.year].filter(Boolean).join(' · ')

  useGSAP(
    () => {
      if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
      gsap.from('.comic-panel', { y: 32, opacity: 0, duration: 0.7, stagger: 0.25, ease: 'power2.out' })
    },
    { scope: container },
  )

  const copyBibtex = async () => {
    await navigator.clipboard.writeText(paper.bibtex)
    setCopied(true)
  }

  return (
    <Stack spacing={6} ref={container}>
      <Stack spacing={2}>
        {paper.field && <FieldChip field={paper.field} />}
        <Typography variant="h3" component="h1" sx={{ fontSize: { xs: '1.9rem', md: '2.6rem' } }}>
          {paper.title}
        </Typography>
        {meta && <Typography color="text.secondary">{meta}</Typography>}
        {analysis.one_liner && (
          <Typography variant="h6" component="p" sx={{ fontWeight: 400, maxWidth: 900 }}>
            {analysis.one_liner}
          </Typography>
        )}
        <Stack direction="row" spacing={1.5} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center', displayPrint: 'none' }}>
          {originalUrl && (
            <Button variant="contained" href={originalUrl} target="_blank" rel="noopener" endIcon={<OpenInNew />}>
              Read the original paper
            </Button>
          )}
          <Button
            variant="outlined"
            href={scholarUrl(paper.title, paper.authors, paper.year)}
            target="_blank"
            rel="noopener"
            startIcon={<School />}
          >
            Google Scholar
          </Button>
          {paper.bibtex && (
            <Button variant="outlined" onClick={copyBibtex} startIcon={<ContentCopy />}>
              Copy BibTeX
            </Button>
          )}
          <ShareButton title={paper.title} />
        </Stack>
      </Stack>

      {/* Buttons do nothing on paper: print where the paper and this page can be found instead. */}
      <Typography variant="body2" sx={{ display: 'none', displayPrint: 'block', mt: -3 }}>
        {originalUrl && <>Original paper: {originalUrl} · </>}
        picstract.com/p/{paper.slug}
      </Typography>

      <ComicStrip panels={paper.panels} />

      <Box component="section" sx={{ pt: { xs: 2, md: 4 } }}>
        <Divider sx={{ mb: 4, '&::before, &::after': { borderTopWidth: 2 } }}>
          <Typography variant="h5" component="h2" sx={{ fontWeight: 700, px: 1 }}>
            The story, explained
          </Typography>
        </Divider>
        <Typography color="text.secondary" sx={{ textAlign: 'center', mt: -2, mb: 4 }}>
          What each panel stands for, with the sentences from the paper behind it.
        </Typography>
        <Box
          sx={{
            display: 'grid',
            gap: 3,
            gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' },
            '@media print': { gridTemplateColumns: 'repeat(3, 1fr)', gap: '12px', alignItems: 'start' },
          }}
        >
          {paper.panels.map((panel) => (
            <PanelExplanation key={panel.kind} panel={panel} analysis={analysis[panel.kind]} />
          ))}
        </Box>
      </Box>

      {analysis.numbers?.length > 0 && (
        <Box component="section">
          <Typography variant="h5" component="h2" gutterBottom sx={{ fontWeight: 700 }}>
            Key numbers
          </Typography>
          <Box
            sx={{ display: 'grid', gap: 2, gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 220px), 1fr))' }}
          >
            {analysis.numbers.map((n) => (
              <Paper key={`${n.value}-${n.label}`} sx={{ p: 2.5 }} title={`“${n.quote}”`}>
                <Typography variant="h4" component="p" sx={{ fontWeight: 700, lineHeight: 1.1 }}>
                  {formatNumber(n.value)}
                </Typography>
                <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>
                  {n.unit}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {n.label}
                </Typography>
              </Paper>
            ))}
          </Box>
        </Box>
      )}

      {analysis.limitations?.length > 0 && (
        <Box component="section">
          <Typography variant="h5" component="h2" gutterBottom sx={{ fontWeight: 700 }}>
            Keep in mind
          </Typography>
          <Box component="ul" sx={{ pl: 2.5, my: 0, maxWidth: 900 }}>
            {analysis.limitations.map((item) => (
              <Typography component="li" key={item} color="text.secondary" sx={{ mb: 1 }}>
                {item}
              </Typography>
            ))}
          </Box>
        </Box>
      )}

      {paper.bibtex && (
        <Box component="section">
          <Typography variant="h5" component="h2" gutterBottom sx={{ fontWeight: 700 }}>
            Cite the original
          </Typography>
          <Paper
            component="pre"
            sx={{
              p: 2,
              m: 0,
              overflowX: 'auto',
              fontSize: '0.85rem',
              fontFamily: 'ui-monospace, monospace',
              '@media print': { whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' },
            }}
          >
            {paper.bibtex}
          </Paper>
        </Box>
      )}

      <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 900 }}>
        This summary and its illustrations were generated by AI from the full text of the paper. Every quote and
        number was checked against the paper's text, but the illustrations are artistic impressions. Read the original
        for the full picture.
      </Typography>

      <Snackbar
        open={copied}
        autoHideDuration={2500}
        onClose={() => setCopied(false)}
        message="BibTeX copied"
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      />
    </Stack>
  )
}
