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

      <Section title="What happens to an uploaded paper">
        <Typography sx={{ mb: 1.5, font: 'inherit' }}>
          Your PDF is read on Picstract's own server to pull out its text. The file itself is deleted as soon as that
          is done, and the extracted text once the Picstract is finished. A paper sent as an arXiv link or a DOI is
          fetched from arXiv and handled the same way.
        </Typography>
        <Typography sx={{ mb: 1.5, font: 'inherit' }}>
          That text is sent to Anthropic, the company behind Claude, which writes the story and draws the panels.
          Anthropic handles it under its{' '}
          <Link href="https://www.anthropic.com/legal/commercial-terms" target="_blank" rel="noopener">
            commercial terms
          </Link>
          , which don't let it train its models on what we send.
        </Typography>
        <Typography sx={{ mb: 1.5, font: 'inherit' }}>
          If the paper has a DOI or an arXiv ID, Picstract looks up its title, authors and journal on{' '}
          <Link href="https://www.crossref.org" target="_blank" rel="noopener">
            Crossref
          </Link>{' '}
          and{' '}
          <Link href="https://arxiv.org" target="_blank" rel="noopener">
            arXiv
          </Link>
          . Only the identifier is sent to them, plus the paper's published title when a DOI is searched for on
          arXiv.
        </Typography>
        <Typography sx={{ mb: 1.5, font: 'inherit' }}>
          What stays is the Picstract: the paper's title, authors, year, journal, abstract and identifiers, the story
          with its short quotations from the paper, and the three drawings. A fingerprint of the file is kept too, so
          the same PDF uploaded again opens the existing Picstract.
        </Typography>
        <Typography sx={{ font: 'inherit' }}>
          Papers with a DOI or arXiv ID are added to the public gallery. Any other paper gets an unlisted page: it
          isn't in the gallery or its search, but anyone with the link can open it.
        </Typography>
        <Alert severity="warning" sx={{ fontSize: '1rem', mt: 2 }}>
          Please don't upload confidential or unpublished manuscripts, or papers under review, unless you have
          permission to share them.
        </Alert>
      </Section>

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
      <Typography component="div" sx={{ fontSize: '1.05rem', lineHeight: 1.7 }}>
        {children}
      </Typography>
    </Box>
  )
}
