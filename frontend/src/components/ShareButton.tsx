import { useState } from 'react'
import { IconButton, Snackbar, Tooltip } from '@mui/material'
import Check from '@mui/icons-material/Check'
import IosShare from '@mui/icons-material/IosShare'
import LinkRounded from '@mui/icons-material/LinkRounded'
import { ink, paper } from '../theme.ts'

// Phones and tablets have a share sheet worth using; on a computer copying the link is quicker.
const canShare = () =>
  typeof navigator.share === 'function' && window.matchMedia('(pointer: coarse)').matches

async function copy(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    // Older browsers, or a page not served over HTTPS.
    const field = document.createElement('textarea')
    field.value = text
    field.setAttribute('readonly', '')
    field.style.cssText = 'position:fixed;top:0;left:0;opacity:0'
    document.body.appendChild(field)
    field.select()
    let done = false
    try {
      done = document.execCommand('copy')
    } catch {
      done = false
    }
    field.remove()
    return done
  }
}

/** A round button that opens the share sheet on a phone, and copies the page's link elsewhere. */
export default function ShareButton({ title }: { title: string }) {
  const [note, setNote] = useState('')
  const sharing = canShare()
  const label = sharing ? 'Share this Picstract' : 'Copy the link to this Picstract'

  const onClick = async () => {
    const url = `${window.location.origin}${window.location.pathname}`
    if (sharing) {
      try {
        await navigator.share({ title: `${title} · Picstract`, url })
        return
      } catch (error) {
        if ((error as Error).name === 'AbortError') return // the visitor closed the sheet
      }
    }
    setNote((await copy(url)) ? 'Link copied' : 'Could not copy the link')
  }

  return (
    <>
      <Tooltip title={label}>
        <IconButton
          onClick={onClick}
          aria-label={label}
          sx={{
            width: 44,
            height: 44,
            color: ink.main,
            bgcolor: '#fff',
            border: `2px solid ${paper.line}`,
            '&:hover': { bgcolor: paper.highlight },
          }}
        >
          {note === 'Link copied' ? <Check /> : sharing ? <IosShare /> : <LinkRounded />}
        </IconButton>
      </Tooltip>
      <Snackbar
        open={note !== ''}
        autoHideDuration={2200}
        onClose={() => setNote('')}
        message={note}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      />
    </>
  )
}
