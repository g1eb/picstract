import { Box } from '@mui/material'
import { ink, lime } from '../theme.ts'

/** The paper's research field as a bright lime tag. */
export default function FieldChip({ field }: { field: string }) {
  return (
    <Box
      component="span"
      sx={{
        alignSelf: 'flex-start',
        display: 'inline-block',
        px: 1.5,
        py: 0.25,
        bgcolor: lime,
        color: ink.main,
        border: `2px solid ${ink.main}`,
        borderRadius: 999,
        boxShadow: `0 2px 0 ${ink.main}`,
        fontWeight: 800,
        fontSize: '0.8rem',
        letterSpacing: '0.04em',
        textTransform: 'uppercase',
        lineHeight: 1.6,
      }}
    >
      {field}
    </Box>
  )
}
