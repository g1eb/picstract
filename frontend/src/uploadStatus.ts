import { useEffect, useState } from 'react'
import { getUploadStatus, type UploadStatus } from './api.ts'

// Shared by the header and the home page, and asked again at most once a minute.
const FRESH_MS = 60_000
let cached: { at: number; status: Promise<UploadStatus | null> } | null = null

function fetchStatus(): Promise<UploadStatus | null> {
  if (!cached || Date.now() - cached.at > FRESH_MS) {
    // If the server can't say, assume uploads are open: the upload itself reports any problem.
    cached = { at: Date.now(), status: getUploadStatus().catch(() => null) }
  }
  return cached.status
}

/** Whether uploads are open; null until known, or if the server couldn't say. */
export function useUploadStatus(): UploadStatus | null {
  const [status, setStatus] = useState<UploadStatus | null>(null)
  useEffect(() => {
    let cancelled = false
    fetchStatus().then((s) => !cancelled && setStatus(s))
    return () => {
      cancelled = true
    }
  }, [])
  return status
}

export const uploadsClosed = (status: UploadStatus | null) => status !== null && !status.open
