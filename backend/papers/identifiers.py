"""Normalization of paper identifiers, so different copies of one paper deduplicate."""

import re
import unicodedata

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.IGNORECASE)
# New-style (2007+) arXiv IDs, e.g. 1706.03762 or arXiv:2401.01234v2
ARXIV_RE = re.compile(r"arxiv\s*:?\s*(\d{4}\.\d{4,5})(v\d+)?", re.IGNORECASE)
ARXIV_BARE_RE = re.compile(r"^(\d{4}\.\d{4,5})(v\d+)?$")

MIN_TITLE_KEY_LENGTH = 20  # shorter titles are too generic to match on


def normalize_doi(value: str | None) -> str | None:
    """'https://doi.org/10.1000/ABC.' -> '10.1000/abc'"""
    if not value:
        return None
    match = DOI_RE.search(value.strip())
    if not match:
        return None
    return match.group(1).rstrip(".,;:)]}").lower()


def normalize_arxiv(value: str | None) -> str | None:
    """'arXiv:1706.03762v7' -> '1706.03762' (versions of one preprint are one paper)."""
    if not value:
        return None
    value = value.strip()
    match = ARXIV_RE.search(value) or ARXIV_BARE_RE.match(value)
    return match.group(1) if match else None


def arxiv_year(arxiv_id: str | None) -> int | None:
    """Year of first submission, encoded in new-style IDs: '1706.03762' -> 2017."""
    if not arxiv_id or not ARXIV_BARE_RE.match(arxiv_id):
        return None
    return 2000 + int(arxiv_id[:2])


def find_identifiers_in_text(text: str) -> tuple[str | None, str | None]:
    """Fallback for identifiers GROBID missed, e.g. the arXiv stamp on page one.

    A DOI is only trusted when exactly one distinct DOI appears, since a first page can also
    cite other works.
    """
    arxiv_match = ARXIV_RE.search(text)
    arxiv = arxiv_match.group(1) if arxiv_match else None
    dois = {normalize_doi(m.group(1)) for m in DOI_RE.finditer(text)}
    doi = dois.pop() if len(dois) == 1 else None
    return doi, arxiv


def title_key(title: str, first_author_last: str = "") -> str:
    """Accent-, case- and punctuation-insensitive key: 'Attention is all you need' + 'Vaswani'."""
    def squash(s: str) -> str:
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
        return re.sub(r"[^a-z0-9]", "", s.lower())

    key = squash(title)
    if len(key) < MIN_TITLE_KEY_LENGTH:
        return ""
    return f"{key}:{squash(first_author_last)}"
