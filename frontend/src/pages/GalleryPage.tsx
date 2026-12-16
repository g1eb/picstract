import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  IconButton,
  InputAdornment,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from '@mui/material'
import SearchIcon from '@mui/icons-material/Search'
import CloseIcon from '@mui/icons-material/Close'
import { listCategories, listPapers, type Category, type GallerySort, type PaperCard } from '../api.ts'
import GalleryCard from '../components/GalleryCard.tsx'
import { cardGrid, ink, paper as paperColors } from '../theme.ts'

interface Results {
  key: string | null
  papers: PaperCard[]
  /** Where the papers that arrived last begin, so only those make an entrance. */
  arrived: number
  count: number | null
  next: string | null
  error: boolean
}

const SORTS: { value: GallerySort; label: string }[] = [
  { value: 'recent', label: 'Recently added' },
  { value: 'popular', label: 'Most viewed' },
  { value: 'year', label: 'Newest research' },
]

/** How long to wait after the last keystroke before searching. */
const SEARCH_DELAY_MS = 300

/** The address bar's parameters with some set or, when empty or the default, removed. */
function withChanges(current: URLSearchParams, changes: Record<string, string>): URLSearchParams {
  const updated = new URLSearchParams(current)
  for (const [name, value] of Object.entries(changes)) {
    if (value && !(name === 'sort' && value === 'recent')) updated.set(name, value)
    else updated.delete(name)
  }
  return updated
}

export default function GalleryPage() {
  // The search, category and sort live in the address bar, so a filtered gallery can be shared.
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const category = params.get('category') ?? ''
  const sort = SORTS.find((s) => s.value === params.get('sort'))?.value ?? 'recent'
  const filtered = Boolean(q || category)

  const [text, setText] = useState(q)
  const [categories, setCategories] = useState<Category[]>([])
  // What's on screen, and which search it answers; while that differs from the address bar, a newer
  // search is on its way.
  const key = `${q}|${category}|${sort}`
  const [shown, setShown] = useState<Results>({ key: null, papers: [], arrived: 0, count: null, next: null, error: false })
  const [loadingMore, setLoadingMore] = useState(false)
  const { papers, arrived, count, next, error } = shown
  const loading = shown.key !== key || loadingMore

  const update = (changes: Record<string, string>) =>
    setParams((current) => withChanges(current, changes), { replace: true })

  // Search once typing pauses.
  useEffect(() => {
    if (text.trim() === q) return
    const timer = setTimeout(
      () => setParams((current) => withChanges(current, { q: text.trim() }), { replace: true }),
      SEARCH_DELAY_MS,
    )
    return () => clearTimeout(timer)
  }, [text, q, setParams])

  // Follow the address bar when it changes from outside, e.g. the back button.
  const [shownQ, setShownQ] = useState(q)
  if (q !== shownQ) {
    setShownQ(q)
    if (text.trim() !== q) setText(q)
  }

  useEffect(() => {
    let cancelled = false
    listCategories()
      .then((rows) => !cancelled && setCategories(rows))
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    listPapers({ q, category, sort })
      .then((page) => {
        if (!cancelled) setShown({ key, papers: page.results, arrived: 0, count: page.count, next: page.next, error: false })
      })
      .catch(() => {
        if (!cancelled) setShown((current) => ({ ...current, key, error: true }))
      })
    return () => {
      cancelled = true
    }
  }, [key, q, category, sort])

  const loadMore = (url: string) => {
    setLoadingMore(true)
    listPapers(url)
      .then((page) =>
        setShown((current) => ({
          ...current,
          papers: [...current.papers, ...page.results],
          arrived: current.papers.length,
          next: page.next,
          error: false,
        })),
      )
      .catch(() => setShown((current) => ({ ...current, error: true })))
      .finally(() => setLoadingMore(false))
  }

  const clear = () => {
    setText('')
    update({ q: '', category: '' })
  }

  const summary = count !== null && filtered ? `${count} ${count === 1 ? 'paper' : 'papers'} found` : ''

  return (
    <Stack spacing={4}>
      <Box>
        <Typography variant="h3" component="h1" gutterBottom sx={{ fontSize: { xs: '2rem', sm: '2.6rem', md: undefined } }}>
          Gallery:{' '}
          <Box component="span" sx={{ color: 'text.secondary', fontWeight: 600 }}>
            browse illustrated research
          </Box>
        </Typography>
        <Typography color="text.secondary">Published research, each paper told in three pictures.</Typography>
      </Box>

      <Stack spacing={2} component="search">
        <TextField
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Search papers, authors or topics…"
          fullWidth
          slotProps={{
            htmlInput: { 'aria-label': 'Search the gallery', enterKeyHint: 'search' },
            input: {
              sx: { bgcolor: '#fff', borderRadius: 3 },
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon />
                </InputAdornment>
              ),
              endAdornment: text && (
                <InputAdornment position="end">
                  <IconButton
                    aria-label="Clear the search"
                    onClick={() => setText('')}
                    // edge="end" would pull it 12px into the padding; 7px leaves its hover circle clear of the border.
                    sx={{ mr: '-7px' }}
                  >
                    <CloseIcon />
                  </IconButton>
                </InputAdornment>
              ),
            },
          }}
        />

        {categories.length > 0 && (
          <Box role="group" aria-label="Filter by category" sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
            {[{ value: '', label: 'All' }, ...categories].map((option) => {
              const selected = option.value === category
              return (
                <Chip
                  key={option.value || 'all'}
                  label={option.label}
                  clickable
                  aria-pressed={selected}
                  onClick={() => update({ category: option.value })}
                  variant={selected ? 'filled' : 'outlined'}
                  sx={{
                    border: `2px solid ${selected ? ink.main : paperColors.line}`,
                    ...(selected && {
                      bgcolor: paperColors.gold,
                      '&:hover': { bgcolor: paperColors.gold },
                      '&.MuiChip-clickable:hover': { bgcolor: paperColors.gold },
                    }),
                  }}
                />
              )
            })}
          </Box>
        )}

        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, flexWrap: 'wrap' }}>
          <TextField
            select
            size="small"
            value={sort}
            onChange={(event) => update({ sort: event.target.value })}
            slotProps={{ htmlInput: { 'aria-label': 'Sort the gallery' }, input: { sx: { bgcolor: '#fff' } } }}
            sx={{ minWidth: 190 }}
          >
            {SORTS.map((option) => (
              <MenuItem key={option.value} value={option.value}>
                {option.label}
              </MenuItem>
            ))}
          </TextField>
          <Typography color="text.secondary" role="status">
            {summary}
          </Typography>
        </Box>
      </Stack>

      {error && <Alert severity="warning">We couldn't load the gallery. Please try again.</Alert>}

      {!loading && !error && papers.length === 0 && (
        <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
          <Typography color="text.secondary">
            {filtered ? 'No papers match your search yet.' : 'No published Picstracts yet.'}
          </Typography>
          {filtered && (
            <Button variant="outlined" onClick={clear}>
              Clear search and filters
            </Button>
          )}
        </Stack>
      )}

      {/* A new search or filter starts a fresh grid, so its cards come in anew even when some were already shown. */}
      <Box
        key={shown.key ?? ''}
        sx={{ ...cardGrid, opacity: loading && papers.length ? 0.5 : 1, transition: 'opacity 150ms' }}
      >
        {papers.map((paper, index) => (
          <GalleryCard key={paper.slug} paper={paper} order={Math.max(0, index - arrived)} />
        ))}
      </Box>

      {loading && papers.length === 0 && (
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
