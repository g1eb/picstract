import { useEffect, type ReactNode } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { Alert, Box, Link, Stack, Typography } from '@mui/material'

const DEFAULT_TITLE = 'Picstract: research, in three pictures'

export default function AboutPage() {
  useEffect(() => {
    document.title = 'About · Picstract'
    return () => {
      document.title = DEFAULT_TITLE
    }
  }, [])

  return (
    <Stack spacing={4} sx={{ maxWidth: 720 }}>
      <Typography variant="h3" component="h1">
        About Picstract
      </Typography>

      <Section title="What it is">
        Picstract turns research articles into short visual stories. Each paper becomes three pictures: why the
        authors did the work, how they did it, and what they found, with a plain-language explanation and the key
        numbers under each one. Anyone can <Link component={RouterLink} to="/">upload a paper</Link> or{' '}
        <Link component={RouterLink} to="/gallery">browse the gallery</Link>.
      </Section>

      <Section title="How it's made">
        Picstract reads the whole PDF, not just the abstract. AI (Claude, by Anthropic) picks out the question, the
        method and the results, writes the story, and draws each panel. Key numbers are checked against quotes from
        the paper before they're shown.
      </Section>

      <Box component="section" aria-labelledby="accuracy">
        <Typography id="accuracy" variant="h5" component="h2" sx={{ fontWeight: 700, mb: 1.5 }}>
          A note on accuracy
        </Typography>
        <Alert severity="info" sx={{ fontSize: '1rem' }}>
          This AI-generated visual story is intended to make research more approachable. It simplifies the original
          publication and may contain inaccuracies. Always refer to the original paper for authoritative findings.
        </Alert>
      </Box>

      <Section title="Privacy">
        No tracking cookies and no analytics scripts. Visit statistics come from the server's own logs.
      </Section>

      <Section title="Open source">
        Picstract's code is public on{' '}
        <Link href="https://github.com/g1eb/picstract" target="_blank" rel="noopener">
          GitHub
        </Link>
        .
      </Section>
    </Stack>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = title.toLowerCase().replace(/[^a-z]+/g, '-')
  return (
    <Box component="section" aria-labelledby={id}>
      <Typography id={id} variant="h5" component="h2" sx={{ fontWeight: 700, mb: 1 }}>
        {title}
      </Typography>
      <Typography sx={{ fontSize: '1.05rem', lineHeight: 1.7 }}>{children}</Typography>
    </Box>
  )
}
