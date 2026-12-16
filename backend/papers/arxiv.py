"""Fetch a paper's PDF from arXiv, for papers submitted as a link instead of an upload.

Only arXiv's own address is ever fetched, built from the paper's ID, never a URL someone typed.
"""

import time

import requests
from django.conf import settings

from .metadata import HEADERS

# arXiv asks automated clients to use its export mirror.
PDF_URL = "https://export.arxiv.org/pdf/{}"
CONNECT_TIMEOUT_SECONDS = 5
READ_TIMEOUT_SECONDS = 20
TOTAL_SECONDS = 60  # a PDF trickling in slower than this isn't worth waiting for


class ArxivPdfError(Exception):
    """Ends the request with a message the visitor can act on."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def fetch_pdf(arxiv_id: str) -> bytes:
    """The latest version's PDF. Raises ArxivPdfError."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    deadline = time.monotonic() + TOTAL_SECONDS
    try:
        with requests.get(
            PDF_URL.format(arxiv_id), headers=HEADERS, stream=True,
            timeout=(CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS),
        ) as response:
            if response.status_code == 404:
                raise ArxivPdfError("no_pdf", "arXiv has no PDF for this paper.")
            response.raise_for_status()
            chunks, size = [], 0
            for chunk in response.iter_content(64 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise ArxivPdfError("too_large", f"This paper's PDF is larger than {settings.MAX_UPLOAD_MB} MB.")
                if time.monotonic() > deadline:
                    raise ArxivPdfError("arxiv_unavailable", "arXiv is slow to respond right now. Please try again later.")
                chunks.append(chunk)
    except requests.RequestException as exc:
        raise ArxivPdfError("arxiv_unavailable", "We couldn't reach arXiv. Please try again later.") from exc
    return b"".join(chunks)
