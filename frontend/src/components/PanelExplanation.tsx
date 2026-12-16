import { useId, useState } from 'react'
import { Box, ButtonBase, Collapse, Paper, Stack, Typography } from '@mui/material'
import ExpandMore from '@mui/icons-material/ExpandMore'
import type { Panel, PanelAnalysis } from '../api.ts'
import { ink, panelColors, panelKickers } from '../theme.ts'

interface Props {
  panel: Panel
  analysis?: PanelAnalysis
}

/** What one comic panel stands for, in plain words, with the paper's own sentences behind it. */
export default function PanelExplanation({ panel, analysis }: Props) {
  const color = panelColors[panel.kind]
  const keyPoints = analysis?.key_points ?? []
  const evidence = analysis?.evidence ?? []
  const [quotesOpen, setQuotesOpen] = useState(false) // closed, so the page isn't crowded with text
  const quotesId = useId()

  return (
    <Paper
      component="article"
      sx={{ p: 3, borderTop: `8px solid ${color.fill}`, '@media print': { p: 2, breakInside: 'avoid' } }}
    >
      <Stack spacing={1.5}>
        <Typography
          component="span"
          sx={{
            alignSelf: 'flex-start',
            px: 1.5,
            bgcolor: color.fill,
            color: ink.main,
            borderRadius: 999,
            fontFamily: '"Baloo 2"',
            fontWeight: 800,
            fontSize: '1rem',
          }}
        >
          {panelKickers[panel.kind]}
        </Typography>
        <Typography variant="h6" component="h3" sx={{ fontWeight: 700, lineHeight: 1.25 }}>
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
          <Box sx={{ pt: 1 }}>
            <ButtonBase
              onClick={() => setQuotesOpen((open) => !open)}
              aria-expanded={quotesOpen}
              aria-controls={quotesId}
              sx={{
                width: '100%',
                justifyContent: 'space-between',
                borderRadius: 1,
                color: ink.faint,
                '&:hover': { color: ink.main },
                '&.Mui-focusVisible': { outline: `2px solid ${color.edge}`, outlineOffset: 2 },
              }}
            >
              <Typography variant="overline" sx={{ lineHeight: 1.5 }}>
                From the paper
              </Typography>
              <ExpandMore
                sx={{
                  transition: 'transform 200ms',
                  transform: quotesOpen ? 'rotate(180deg)' : 'none',
                  displayPrint: 'none',
                }}
              />
            </ButtonBase>
            {/* Printed pages always show the quotes. */}
            <Collapse
              in={quotesOpen}
              id={quotesId}
              sx={{ '@media print': { height: 'auto !important', visibility: 'visible !important' } }}
            >
              <Stack spacing={1.5} sx={{ pt: 1 }}>
                {evidence.map((e) => (
                  <Box key={e.quote} component="blockquote" sx={{ m: 0, pl: 1.5, borderLeft: `4px solid ${color.fill}` }}>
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
