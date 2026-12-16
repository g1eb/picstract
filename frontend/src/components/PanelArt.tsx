import { useEffect, useRef, useState } from 'react'
import { Box } from '@mui/material'
import type { Panel } from '../api.ts'
import { animatePanel } from '../panelMotion.ts'

/**
 * A panel's drawing. SVG drawings are placed inline so their labelled parts can move; the
 * server has already stripped them down to plain shapes. Older raster images show as is.
 * Hovering shows the description, as on xkcd.
 */
export default function PanelArt({ panel, animate = true }: { panel: Panel; animate?: boolean }) {
  const box = useRef<HTMLDivElement>(null)
  const [markup, setMarkup] = useState<string | null>(null)
  const inline = animate && !!panel.image?.endsWith('.svg')

  useEffect(() => {
    if (!inline || !panel.image) return
    let cancelled = false
    fetch(panel.image)
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(String(r.status)))))
      .then((text) => !cancelled && setMarkup(text))
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [inline, panel.image])

  useEffect(() => {
    if (markup && box.current) return animatePanel(box.current)
  }, [markup])

  const fill = { width: '100%', height: '100%', display: 'block' }
  if (inline && markup) {
    return (
      <Box
        ref={box}
        role="img"
        aria-label={panel.alt_text}
        title={panel.alt_text}
        sx={{ ...fill, '& > svg': fill }}
        dangerouslySetInnerHTML={{ __html: markup }}
      />
    )
  }
  if (!panel.image || inline) return <Box sx={{ ...fill, bgcolor: '#fff6e0' }} />
  return <Box component="img" src={panel.image} alt={panel.alt_text} title={panel.alt_text} sx={{ ...fill, objectFit: 'cover' }} />
}
