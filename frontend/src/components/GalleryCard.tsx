import { Link as RouterLink } from 'react-router-dom'
import { Box, Card, CardActionArea, Stack, Typography } from '@mui/material'
import type { PaperCard } from '../api.ts'
import { formatAuthors } from '../format.tsx'
import { ink, riseIn } from '../theme.ts'
import FieldChip from './FieldChip.tsx'

interface Props {
  paper: PaperCard
  headingLevel?: 'h2' | 'h3'
  /** Its place among the cards appearing together, which staggers their entrance. Without it, no entrance. */
  order?: number
}

/** A paper in the gallery: its three panels, title, authors and one-line summary. */
export default function GalleryCard({ paper, headingLevel = 'h2', order }: Props) {
  const meta = [formatAuthors(paper.authors, 1), paper.year].filter(Boolean).join(' · ')
  return (
    <Card variant="outlined" sx={{ height: '100%', ...(order !== undefined && riseIn(order)) }}>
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
            <FieldChip field={paper.field} />
          )}
          <Typography variant="h6" component={headingLevel} sx={{ fontWeight: 700, lineHeight: 1.25 }}>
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
