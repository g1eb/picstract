"""Thin client for the GROBID REST API (https://grobid.readthedocs.io)."""

import requests
from django.conf import settings


class GrobidUnavailable(Exception):
    """GROBID is down, overloaded or timed out. Worth retrying later."""


class GrobidRejected(Exception):
    """GROBID could not extract anything from this PDF. Retrying won't help."""


def process_fulltext(file) -> str:
    """Send a PDF to GROBID and return the TEI XML of the full document."""
    try:
        response = requests.post(
            f"{settings.GROBID_URL}/api/processFulltextDocument",
            files={"input": ("paper.pdf", file, "application/pdf")},
            data={
                # 0 = use only what's in the PDF. External lookups can attach the DOI of a
                # different paper, which would wrongly merge two papers during deduplication.
                "consolidateHeader": "0",
                "consolidateCitations": "0",
            },
            timeout=settings.GROBID_TIMEOUT,
        )
    except (requests.ConnectionError, requests.Timeout) as exc:
        raise GrobidUnavailable(str(exc)) from exc

    status = response.status_code
    if status == 200:
        return response.text
    if status == 503 or status in (502, 504):
        # 503: all GROBID workers busy; 502/504: proxy trouble.
        raise GrobidUnavailable(f"GROBID returned {status}")
    # 204 (nothing extracted), 400 (bad input) and 500 (failed on this document).
    raise GrobidRejected(f"GROBID returned {status}")
