import type { ReactNode } from 'react'
import type { Author } from './api.ts'

/** "Vaswani, Shazeer, Parmar et al." — first three surnames, then et al. */
export function formatAuthors(authors: Author[], max = 3): string {
  const names = authors.map((a) => a.last || a.first).filter(Boolean)
  if (names.length <= max) return names.join(', ')
  return `${names.slice(0, max).join(', ')} et al.`
}

/**
 * PDF text loses superscripts, so "(6.5±0.7)×10 9" arrives with a space where the exponent was.
 * Render exponents after "×10" or "10^" as superscripts.
 */
export function formatNumber(value: string): ReactNode {
  const match = value.match(/^(.*?(?:×|x)\s?10)(?:\s|\^)(-?\d+)(.*)$/)
  if (!match) return value
  const [, base, exponent, rest] = match
  return (
    <>
      {base}
      <sup>{exponent}</sup>
      {rest}
    </>
  )
}

/**
 * A Google Scholar lookup for a paper. Scholar has no API, but its lookup address (the one
 * publishers use in reference lists) goes straight to the paper when the title, first author
 * and year single it out, and falls back to a search otherwise.
 */
export function scholarUrl(title: string, authors: Author[], year: number | null): string {
  const params = new URLSearchParams({ title })
  if (authors[0]?.last) params.set('author', authors[0].last)
  if (year) params.set('publication_year', String(year))
  return `https://scholar.google.com/scholar_lookup?${params}`
}
