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


# What people paste: https://arxiv.org/abs/1706.03762v7, arxiv.org/pdf/1706.03762.pdf, arXiv:1706.03762, or
# the bare ID. Only arXiv's own addresses, so a link elsewhere that happens to contain an ID isn't taken.
ARXIV_LINK_RE = re.compile(
    r"^(?:(?:https?://)?(?:www\.|export\.)?arxiv\.org/(?:abs|pdf|html)/|arxiv\s*:\s*)?"
    r"(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?/?(?:[?#].*)?$",
    re.IGNORECASE,
)


def arxiv_id_from_link(text: str) -> str | None:
    """'https://arxiv.org/abs/1706.03762v7' -> '1706.03762'. None for anything else, including
    old-style IDs like hep-th/9901001."""
    match = ARXIV_LINK_RE.match(text.strip())
    return match.group(1) if match else None


# A DOI as people paste it: 10.1038/nature14539, doi:10.1038/..., or https://doi.org/10.1038/...
DOI_LINK_RE = re.compile(r"^(?:doi\s*:\s*|(?:https?://)?(?:dx\.)?doi\.org/)?(10\.\d{4,9}/\S+)$", re.IGNORECASE)
# DOIs arXiv gives its own papers: 10.48550/arXiv.1706.03762
ARXIV_DOI_RE = re.compile(r"^10\.48550/arxiv\.(\d{4}\.\d{4,5})(?:v\d+)?$", re.IGNORECASE)


def doi_from_text(text: str) -> str | None:
    """'https://doi.org/10.1038/Nature14539' -> '10.1038/nature14539'. None for anything else."""
    match = DOI_LINK_RE.match(text.strip())
    return normalize_doi(match.group(1)) if match else None


def arxiv_id_from_doi(doi: str) -> str | None:
    """The arXiv ID inside a DOI that arXiv itself issued, if it is one."""
    match = ARXIV_DOI_RE.match(doi)
    return match.group(1) if match else None


def arxiv_year(arxiv_id: str | None) -> int | None:
    """Year of first submission, encoded in new-style IDs: '1706.03762' -> 2017."""
    if not arxiv_id or not ARXIV_BARE_RE.match(arxiv_id):
        return None
    return 2000 + int(arxiv_id[:2])


# "Downloaded from https://www.science.org on December 14, 2026": the reader's date, not the paper's.
DOWNLOAD_STAMP_RE = re.compile(r"downloaded from\s.{0,100}?\son\s.{0,20}?\b((?:19|20)\d{2})\b", re.IGNORECASE)
_MONTH_DATE = r"(?:\d{1,2}\s+)?[A-Z][a-z]+\.?\s+(?:\d{1,2},?\s+)?((?:19|20)\d{2})\b"
DATE_LINE_RES = [  # most to least telling
    re.compile(rf"\bPublished(?: online)?\s*:?\s*(?:on\s+)?{_MONTH_DATE}", re.IGNORECASE),
    re.compile(rf"\bAccepted\s*:?\s*{_MONTH_DATE}", re.IGNORECASE),
    re.compile(rf"\bReceived\s*:?\s*{_MONTH_DATE}", re.IGNORECASE),
]


def publication_year(candidate: int | None, first_page: str, current_year: int) -> int | None:
    """Sanity-check the year GROBID found against the first page.

    Drops download-stamp dates and future years, then falls back to the first page's
    "Published / Accepted / Received" line. Returns None rather than guess.
    """
    stamped = {int(y) for y in DOWNLOAD_STAMP_RE.findall(first_page)}
    if candidate and candidate not in stamped and candidate <= current_year:
        return candidate
    for pattern in DATE_LINE_RES:
        match = pattern.search(first_page)
        if match and int(match.group(1)) <= current_year:
            return int(match.group(1))
    return None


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
