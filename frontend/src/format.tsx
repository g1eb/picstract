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
