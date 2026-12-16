import { useCallback, useEffect, useRef, useState, type DragEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Alert, Box, Button, LinearProgress, Paper, Stack, Step, StepLabel, Stepper, Typography } from '@mui/material'
import UploadFileOutlined from '@mui/icons-material/UploadFileOutlined'
import { ApiError, FINISHED, getJob, submitArxivLink, uploadPaper, type Job, type JobStatus } from '../api.ts'
import { loadTurnstile, SITE_KEY, type TurnstileApi } from '../turnstile.ts'
import ArxivLinkForm, { type LinkResult } from './ArxivLinkForm.tsx'

const MAX_UPLOAD_MB = 20
const POLL_MS = 2000

const STEPS: { label: string; statuses: JobStatus[]; doing: string }[] = [
  { label: 'Reading the PDF', statuses: ['queued', 'parsing'], doing: 'Finding the title, the authors and every section.' },
  {
    label: 'Checking it is a research article',
    statuses: ['classifying'],
    doing: 'Making sure this is a research article we can tell as a story.',
  },
  {
    label: 'Reading the whole paper',
    statuses: ['analyzing', 'verifying'],
    doing: 'Working out why, how and what, and checking every quote against the paper.',
  },
  {
    label: 'Drawing the panels',
    statuses: ['illustrating'],
    doing: 'Drawing three panels and bringing them to life. This is the longest step: a few minutes on its own.',
  },
]

function activeStep(status: JobStatus): number {
  if (status === 'done') return STEPS.length
  return Math.max(0, STEPS.findIndex((s) => s.statuses.includes(status)))
}

type State =
  | { kind: 'idle' }
  | { kind: 'verifying'; submission: { file: File } | { link: string } } // waiting for the human check
  | { kind: 'uploading'; name: string }
  | { kind: 'fetching' } // getting the paper from arXiv
  | { kind: 'processing'; job: Job }
  | { kind: 'error'; message: string }

/** Drag-and-drop upload, or an arXiv link, that follows the job until its Picstract is ready. */
export default function UploadBox() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const jobId = params.get('job')
  const [state, setState] = useState<State>({ kind: 'idle' })
  const [link, setLink] = useState('')
  const [linkResult, setLinkResult] = useState<LinkResult>({ kind: 'none' })
  const [dragging, setDragging] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const [token, setToken] = useState<string | null>(null)
  const [checkFailed, setCheckFailed] = useState(false)
  const widgetBox = useRef<HTMLDivElement>(null)
  const widget = useRef<{ api: TurnstileApi; id: string } | null>(null)

  // Cloudflare Turnstile runs invisibly and only shows itself if it needs the visitor to click.
  useEffect(() => {
    let cancelled = false
    loadTurnstile()
      .then((api) => {
        if (cancelled || !widgetBox.current) return
        const id = api.render(widgetBox.current, {
          sitekey: SITE_KEY,
          action: 'upload',
          theme: 'light',
          appearance: 'interaction-only',
          callback: (t) => {
            setToken(t)
            setCheckFailed(false)
          },
          'expired-callback': () => setToken(null), // Turnstile fetches a fresh one by itself
          'error-callback': () => {
            setToken(null)
            setCheckFailed(true)
          },
        })
        widget.current = { api, id }
      })
      .catch(() => !cancelled && setCheckFailed(true))
    return () => {
      cancelled = true
      if (widget.current) widget.current.api.remove(widget.current.id)
      widget.current = null
    }
  }, [])

  // Tokens are single-use: get a new one after every upload attempt.
  const renewToken = () => {
    setToken(null)
    if (widget.current) widget.current.api.reset(widget.current.id)
  }

  const follow = useCallback(
    (job: Job) => {
      if (job.status === 'done' && job.paper_slug) {
        navigate(`/p/${job.paper_slug}`)
      } else if (job.status === 'rejected' || job.status === 'failed') {
        setState({ kind: 'error', message: job.error_message || 'We could not create a Picstract for this paper.' })
        setParams({}, { replace: true })
      } else {
        setState({ kind: 'processing', job })
        if (job.id && job.id !== jobId) setParams({ job: job.id }, { replace: true })
      }
    },
    [jobId, navigate, setParams],
  )

  // Poll the job named in the URL, so a refresh keeps following it.
  useEffect(() => {
    if (!jobId) return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout>
    const poll = async () => {
      try {
        const job = await getJob(jobId)
        if (cancelled) return
        follow(job)
        if (!FINISHED.includes(job.status)) timer = setTimeout(poll, POLL_MS)
      } catch (err) {
        if (cancelled) return
        if (err instanceof ApiError && err.status === 404) {
          setState({ kind: 'idle' })
          setParams({}, { replace: true })
        } else {
          timer = setTimeout(poll, POLL_MS * 2) // transient: keep trying
        }
      }
    }
    poll()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [jobId, follow, setParams])

  const submit = async (file: File | undefined) => {
    if (!file) return
    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) {
      setState({ kind: 'error', message: 'Please choose a PDF file.' })
      return
    }
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      setState({ kind: 'error', message: `That PDF is larger than ${MAX_UPLOAD_MB} MB.` })
      return
    }
    if (!token) {
      setState({ kind: 'verifying', submission: { file } })
      return
    }
    send(file, token)
  }

  const send = async (file: File, turnstileToken: string) => {
    setState({ kind: 'uploading', name: file.name })
    renewToken()
    try {
      follow(await uploadPaper(file, turnstileToken))
    } catch (err) {
      setState({ kind: 'error', message: err instanceof Error ? err.message : 'Upload failed.' })
    }
  }

  const submitLink = (link: string) => {
    setLinkResult({ kind: 'none' })
    if (token) sendLink(link, token)
    else setState({ kind: 'verifying', submission: { link } })
  }

  const sendLink = async (link: string, turnstileToken: string) => {
    setState({ kind: 'fetching' })
    renewToken()
    try {
      const job = await submitArxivLink(link, turnstileToken)
      if (job.status === 'done' && job.paper_slug) {
        // Already illustrated: say so beside the link, rather than whisk the visitor away.
        setState({ kind: 'idle' })
        setLinkResult({ kind: 'existing', slug: job.paper_slug, title: job.paper_title ?? 'This paper' })
      } else {
        follow(job)
      }
    } catch (err) {
      setState({ kind: 'idle' })
      setLinkResult({ kind: 'error', message: err instanceof Error ? err.message : 'That link didn’t work.' })
    }
  }

  // A file dropped, or a link sent, before the human check finished goes as soon as it passes.
  useEffect(() => {
    if (state.kind !== 'verifying' || !token) return
    const { submission } = state
    if ('file' in submission) send(submission.file, token)
    else sendLink(submission.link, token)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, token])

  const onDrop = (event: DragEvent) => {
    event.preventDefault()
    setDragging(false)
    if (state.kind === 'idle' || state.kind === 'error') submit(event.dataTransfer.files[0])
  }

  const busy = state.kind !== 'idle' && state.kind !== 'error'

  return (
    <Stack spacing={2}>
      <Paper
        onDragOver={(e) => {
          e.preventDefault()
          if (!busy) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        sx={{
          p: { xs: 3, sm: 6 },
          textAlign: 'center',
          borderStyle: busy ? 'solid' : 'dashed',
          borderWidth: 2,
          borderColor: dragging ? 'primary.main' : 'divider',
          bgcolor: dragging ? 'action.hover' : 'background.paper',
          transition: 'border-color 120ms, background-color 120ms',
        }}
      >
        <input
          ref={input}
          type="file"
          accept="application/pdf,.pdf"
          hidden
          onChange={(e) => {
            submit(e.target.files?.[0])
            e.target.value = ''
          }}
        />

        {busy ? (
          <Stack spacing={3} sx={{ maxWidth: 720, mx: 'auto' }} aria-live="polite">
            <Typography variant="h6">
              {state.kind === 'verifying'
                ? 'Checking that you’re human…'
                : state.kind === 'uploading'
                  ? `Uploading ${state.name}…`
                  : state.kind === 'fetching'
                    ? 'Fetching the paper from arXiv…'
                    : 'Creating your Picstract'}
            </Typography>
            <LinearProgress />
            {state.kind === 'processing' && (
              <>
                <Stepper activeStep={activeStep(state.job.status)} alternativeLabel>
                  {STEPS.map((step) => (
                    <Step key={step.label}>
                      <StepLabel>{step.label}</StepLabel>
                    </Step>
                  ))}
                </Stepper>
                <Typography sx={{ fontWeight: 600 }}>{STEPS[Math.min(activeStep(state.job.status), STEPS.length - 1)].doing}</Typography>
                <Box>
                  <Typography variant="h6" component="p" sx={{ fontFamily: '"Baloo 2"', fontWeight: 800 }}>
                    Sit back and relax, this takes a few minutes.
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    A new paper usually takes four to six minutes. You can leave this page open, or come back to this
                    link later: it will be waiting for you.
                  </Typography>
                </Box>
              </>
            )}
          </Stack>
        ) : (
          <Stack spacing={2} sx={{ alignItems: 'center' }}>
            {state.kind === 'error' && (
              <Alert severity="warning" sx={{ textAlign: 'left' }}>
                {state.message}
              </Alert>
            )}
            <UploadFileOutlined sx={{ fontSize: 48, color: 'text.secondary' }} />
            <Box>
              <Typography variant="h6">Drop a research article PDF here</Typography>
              <Typography variant="body2" color="text.secondary">
                Full research articles, up to {MAX_UPLOAD_MB} MB. We delete the PDF once it has been read.
              </Typography>
            </Box>
            <Button variant="contained" onClick={() => input.current?.click()}>
              Choose a PDF
            </Button>
            {checkFailed && (
              <Typography variant="body2" color="warning.main">
                Our human check couldn’t run. Disable content blockers for this site or try another browser.
              </Typography>
            )}
            <Typography variant="caption" color="text.secondary">
              Uploads are protected by Cloudflare Turnstile.
            </Typography>
          </Stack>
        )}
        {/* Kept mounted in every state so the widget survives; empty unless Cloudflare asks for a click. */}
        <Box ref={widgetBox} sx={{ display: 'flex', justifyContent: 'center', '&:not(:empty)': { mt: 2 } }} />
      </Paper>
      {!busy && (
        <ArxivLinkForm
          link={link}
          onLinkChange={(value) => {
            setLink(value)
            setLinkResult({ kind: 'none' }) // an edited link has no answer yet
          }}
          result={linkResult}
          onSubmit={submitLink}
        />
      )}
    </Stack>
  )
}
