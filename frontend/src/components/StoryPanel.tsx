import { useState } from 'react'
import { Box, Button, Collapse, Paper, Stack, Typography } from '@mui/material'
import FormatQuote from '@mui/icons-material/FormatQuote'
import type { Panel, PanelAnalysis } from '../api.ts'
import { panelColors } from '../theme.ts'

const KICKERS = { why: 'Why?', how: 'How?', what: 'What?' } as const

interface Props {
  panel: Panel
  analysis?: PanelAnalysis
}

/** One panel of the story: illustration, then headline and caption as real text, never in the image. */
export default function StoryPanel({ panel, analysis }: Props) {
  const [showQuotes, setShowQuotes] = useState(false)
  const color = panelColors[panel.kind]
  const keyPoints = analysis?.key_points ?? []
  const evidence = analysis?.evidence ?? []

  return (
    <Paper
      component="article"
      className="story-panel"
      sx={{ overflow: 'hidden', display: 'flex', flexDirection: 'column', borderTop: 4, borderTopColor: color }}
    >
      <Box sx={{ aspectRatio: '1 / 1', bgcolor: '#fff' }}>
        {panel.image && (
          <Box
            component="img"
            src={panel.image}
            alt={panel.alt_text}
            sx={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
          />
        )}
      </Box>

      <Stack spacing={1.5} sx={{ p: 3, flexGrow: 1 }}>
        <Typography variant="overline" sx={{ color, fontWeight: 800, fontSize: '0.9rem', lineHeight: 1 }}>
          {KICKERS[panel.kind]}
        </Typography>
        <Typography variant="h5" component="h2" sx={{ fontWeight: 700, lineHeight: 1.2 }}>
          {panel.headline}
        </Typography>
        <Typography color="text.secondary">{panel.caption}</Typography>

        {keyPoints.length > 0 && (
          <Box component="ul" sx={{ pl: 2.5, my: 0, '& li': { mb: 0.5 } }}>
            {keyPoints.map((point) => (
              <Typography component="li" variant="body2" key={point}>
                {point}
              </Typography>
            ))}
          </Box>
        )}

        {evidence.length > 0 && (
          <Box sx={{ mt: 'auto !important', pt: 1 }}>
            <Button
              size="small"
              startIcon={<FormatQuote />}
              onClick={() => setShowQuotes((v) => !v)}
              aria-expanded={showQuotes}
              sx={{ color }}
            >
              {showQuotes ? 'Hide' : 'Show'} what the paper says
            </Button>
            <Collapse in={showQuotes}>
              <Stack spacing={1.5} sx={{ mt: 1 }}>
                {evidence.map((e) => (
                  <Box
                    key={e.quote}
                    component="blockquote"
                    sx={{ m: 0, pl: 1.5, borderLeft: 3, borderColor: color }}
                  >
                    <Typography variant="body2" sx={{ fontStyle: 'italic' }}>
                      “{e.quote}”
                    </Typography>
                    {e.section && (
                      <Typography variant="caption" color="text.secondary">
                        {e.section}
                      </Typography>
                    )}
                  </Box>
                ))}
              </Stack>
            </Collapse>
          </Box>
        )}
      </Stack>
    </Paper>
  )
}
