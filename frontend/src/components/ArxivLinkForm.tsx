import type { FormEvent } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { Box, Button, InputAdornment, Link, Paper, Stack, TextField, Typography } from '@mui/material'
import LinkIcon from '@mui/icons-material/Link'
import CheckCircleOutlined from '@mui/icons-material/CheckCircleOutlined'

export type LinkResult =
  | { kind: 'none' }
  | { kind: 'error'; message: string }
  | { kind: 'existing'; slug: string; title: string }

interface Props {
  link: string
  /** Kept by the caller, so the link survives while the form is out of sight. */
  onLinkChange: (link: string) => void
  result: LinkResult
  onSubmit: (link: string) => void
}

/**
 * The other way in: an arXiv link, or a DOI of a paper that is also on arXiv, for when pasting is easier than
 * downloading and uploading.
 */
export default function ArxivLinkForm({ link, onLinkChange, result, onSubmit }: Props) {
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (link.trim()) onSubmit(link.trim())
  }

  return (
    <Paper variant="outlined" sx={{ p: { xs: 2, sm: 2.5 } }}>
      <Stack component="form" onSubmit={submit} spacing={1.5}>
        <Typography component="label" htmlFor="arxiv-link" sx={{ fontWeight: 700 }}>
          Or paste an arXiv link or a DOI
        </Typography>
        <Box sx={{ display: 'flex', gap: 1 }}>
          <TextField
            id="arxiv-link"
            value={link}
            onChange={(event) => onLinkChange(event.target.value)}
            placeholder="https://arxiv.org/abs/1706.03762 or 10.1103/PhysRevLett.116.061102"
            fullWidth
            size="small"
            error={result.kind === 'error'}
            helperText={result.kind === 'error' ? result.message : undefined}
            slotProps={{
              htmlInput: { inputMode: 'url', autoComplete: 'off', spellCheck: false, enterKeyHint: 'go' },
              input: {
                sx: { bgcolor: '#fff' },
                startAdornment: (
                  <InputAdornment position="start">
                    <LinkIcon />
                  </InputAdornment>
                ),
              },
            }}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={!link.trim()}
            sx={{ flexShrink: 0, alignSelf: 'flex-start', height: 40 }}
          >
            Illustrate
          </Button>
        </Box>
        {result.kind === 'existing' && (
          <Box role="status" sx={{ display: 'flex', gap: 1.5, alignItems: 'center' }}>
            <CheckCircleOutlined color="success" />
            <Box>
              <Link component={RouterLink} to={`/p/${result.slug}`} sx={{ fontWeight: 700 }}>
                {result.title}
              </Link>
              <Typography variant="body2" color="text.secondary">
                Already illustrated, no need to make it again.
              </Typography>
            </Box>
          </Box>
        )}
      </Stack>
    </Paper>
  )
}
