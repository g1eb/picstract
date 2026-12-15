import { useRef } from 'react'
import { Box, Paper, Typography } from '@mui/material'
import LightbulbOutlined from '@mui/icons-material/LightbulbOutlined'
import ScienceOutlined from '@mui/icons-material/ScienceOutlined'
import InsightsOutlined from '@mui/icons-material/InsightsOutlined'
import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { panelColors } from '../theme.ts'

gsap.registerPlugin(useGSAP)

const panels = [
  { key: 'why', title: 'Why?', text: 'Research question and motivation', Icon: LightbulbOutlined },
  { key: 'how', title: 'How?', text: 'Methodology and experiments', Icon: ScienceOutlined },
  { key: 'what', title: 'What?', text: 'Results and implications', Icon: InsightsOutlined },
] as const

/** The three-panel format, revealed in sequence like a comic strip. */
export default function ThreePanels() {
  const container = useRef<HTMLDivElement>(null)

  useGSAP(
    () => {
      if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
      gsap.from('.panel', { y: 24, opacity: 0, duration: 0.6, stagger: 0.18, ease: 'power2.out' })
    },
    { scope: container },
  )

  return (
    <Box
      ref={container}
      sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' } }}
    >
      {panels.map(({ key, title, text, Icon }) => (
        <Paper key={key} className="panel" sx={{ p: 4, textAlign: 'center' }}>
          <Icon sx={{ fontSize: 48, color: panelColors[key].edge }} />
          <Typography variant="h5" sx={{ fontWeight: 700, mt: 1 }}>
            {title}
          </Typography>
          <Typography color="text.secondary">{text}</Typography>
        </Paper>
      ))}
    </Box>
  )
}
