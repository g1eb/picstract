/** Typed client for the Picstract API (proxied to Django in development). */

export type JobStatus =
  | 'queued'
  | 'parsing'
  | 'classifying'
  | 'analyzing'
  | 'verifying'
  | 'illustrating'
  | 'done'
  | 'rejected'
  | 'failed'

export interface Job {
  id: string | null // null when the upload matched a paper that's already published
  status: JobStatus
  paper_slug: string | null
  paper_title: string | null
  error_code: string
  error_message: string
}

export interface Author {
  first: string
  last: string
}

export type PanelKind = 'why' | 'how' | 'what'

export interface Panel {
  kind: PanelKind
  order: number
  headline: string
  caption: string
  image: string | null
  alt_text: string
}

export interface Evidence {
  quote: string
  section: string
}

export interface PanelAnalysis {
  headline: string
  caption: string
  key_points: string[]
  evidence: Evidence[]
}

export interface KeyNumber {
  value: string
  unit: string
  label: string
  quote: string
}

export interface Analysis {
  one_liner: string
  why: PanelAnalysis
  how: PanelAnalysis
  what: PanelAnalysis
  numbers: KeyNumber[]
  limitations: string[]
}

export interface PaperCard {
  slug: string
  title: string
  authors: Author[]
  year: number | null
  venue: string
  field: string
  category: string
  one_liner: string
  panels: Panel[]
}

export interface Category {
  value: string
  label: string
  count: number
}

export type GallerySort = 'recent' | 'popular' | 'year'

export interface GalleryQuery {
  q?: string
  category?: string
  sort?: GallerySort
}

export interface Paper extends Omit<PaperCard, 'one_liner'> {
  abstract: string
  doi: string | null
  doi_url: string | null
  arxiv_id: string | null
  arxiv_url: string | null
  bibtex: string
  visibility: 'public' | 'unlisted'
  analysis: Analysis
}

export interface Page<T> {
  count: number
  next: string | null
  results: T[]
}

export const FINISHED: JobStatus[] = ['done', 'rejected', 'failed']

export class ApiError extends Error {
  status: number
  code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, init)
  } catch {
    throw new ApiError(0, 'network', "We couldn't reach Picstract. Check your connection and try again.")
  }
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new ApiError(
      response.status,
      body.error_code ?? (response.status === 404 ? 'not_found' : 'error'),
      body.error_message ?? body.detail ?? 'Something went wrong. Please try again.',
    )
  }
  return body as T
}

export interface UploadStatus {
  open: boolean
  reason: 'paused' | 'budget' | null
  reopens_at: string | null // when the monthly budget resets, if that is what closed them
}

export function getUploadStatus(): Promise<UploadStatus> {
  return request<UploadStatus>('/api/uploads/')
}

export function uploadPaper(file: File, turnstileToken: string): Promise<Job> {
  const form = new FormData()
  form.append('turnstile_token', turnstileToken)
  form.append('file', file)
  return request<Job>('/api/jobs/', { method: 'POST', body: form })
}

/** Submit a paper by its arXiv link instead of uploading the PDF. Answers like an upload. */
export function submitArxivLink(url: string, turnstileToken: string): Promise<Job> {
  return request<Job>('/api/jobs/arxiv/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, turnstile_token: turnstileToken }),
  })
}

export function getJob(id: string): Promise<Job> {
  return request<Job>(`/api/jobs/${id}/`)
}

export function getPaper(slug: string): Promise<Paper> {
  return request<Paper>(`/api/papers/${encodeURIComponent(slug)}/`)
}

/** Up to three papers for the home page: the ones we picked, topped up with the newest. */
export function listFeaturedPapers(): Promise<PaperCard[]> {
  return request<PaperCard[]>('/api/papers/featured/')
}

/** The gallery, searched, filtered and sorted. Pass a page's `next` URL to load more. */
export function listPapers(query: GalleryQuery | string = {}): Promise<Page<PaperCard>> {
  if (typeof query === 'string') return request<Page<PaperCard>>(query)
  const params = new URLSearchParams()
  if (query.q?.trim()) params.set('q', query.q.trim())
  if (query.category) params.set('category', query.category)
  if (query.sort && query.sort !== 'recent') params.set('sort', query.sort)
  const search = params.toString()
  return request<Page<PaperCard>>(`/api/papers/${search ? `?${search}` : ''}`)
}

/** The categories that have papers in the gallery, biggest first. */
export function listCategories(): Promise<Category[]> {
  return request<Category[]>('/api/papers/categories/')
}
