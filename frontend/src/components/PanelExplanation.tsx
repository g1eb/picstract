import { Box, Paper, Stack, Typography } from '@mui/material'
import type { Panel, PanelAnalysis } from '../api.ts'
import { panelColors, panelKickers } from '../theme.ts'

interface Props {
  panel: Panel
  analysis?: PanelAnalysis
}

/** What one comic panel stands for, in plain words, with the paper's own sentences behind it. */
export default function PanelExplanation({ panel, analysis }: Props) {
  const color = panelColors[panel.kind]
  const keyPoints = analysis?.key_points ?? []
  const evidence = analysis?.evidence ?? []

  return (
    <Paper component="article" sx={{ p: 3, borderTop: 4, borderTopColor: color }}>
      <Stack spacing={1.5}>
        <Typography variant="overline" sx={{ color, fontWeight: 800, fontSize: '0.9rem', lineHeight: 1 }}>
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
          <Stack spacing={1.5} sx={{ pt: 1 }}>
            <Typography variant="caption" sx={{ color, fontWeight: 700, textTransform: 'uppercase' }}>
              From the paper
            </Typography>
            {evidence.map((e) => (
              <Box key={e.quote} component="blockquote" sx={{ m: 0, pl: 1.5, borderLeft: 3, borderColor: color }}>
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
        )}
      </Stack>
    </Paper>
  )
}
