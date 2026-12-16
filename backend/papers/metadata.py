"""A paper's bibliographic details from arXiv and Crossref.

GROBID reads the title, authors and journal off the page, and can be fooled by layout: it took the
banner "EUROPEAN ORGANISATION FOR NUCLEAR RESEARCH (CERN)" for the title of the Higgs boson paper.
When a paper has an arXiv ID or a DOI, these services know its details for certain. Only the
identifier is sent. Any failure counts as no answer, and the paper keeps what GROBID read.
"""

import html
import logging
import re
from dataclasses import dataclass, field
from urllib.parse import quote

import requests
from defusedxml.ElementTree import fromstring

from .identifiers import arxiv_id_from_doi, arxiv_id_from_link, normalize_doi
from .tei import FOOTNOTE_MARKS

logger = logging.getLogger(__name__)

ARXIV_API = "https://export.arxiv.org/api/query"
CROSSREF_API = "https://api.crossref.org/works/"
TIMEOUT_SECONDS = 5
HEADERS = {"User-Agent": "Picstract/1.0 (https://picstract.com)"}
ATOM = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

TAGS = re.compile(r"<[^>]+>")
# A title search needs a title long enough to be a paper's own.
MIN_TITLE_WORDS = 4
# How much of a looked-up title must appear on the first page for it to be this paper's.
PAGE_MATCH_SHARE = 0.8


@dataclass
class Metadata:
    title: str = ""
    authors: list[dict] = field(default_factory=list)  # [{"first": ..., "last": ...}], as GROBID gives them
    year: int | None = None
    venue: str = ""
    doi: str | None = None


def _clean(text: str | None) -> str:
    """Crossref titles can carry markup ("<i>in vivo</i>"), arXiv titles line breaks."""
    return " ".join(html.unescape(TAGS.sub("", text or "")).split())


def _split_name(full: str) -> dict:
    first, _, last = full.rpartition(" ")
    return {"first": first, "last": last}


def _arxiv_entries(params: dict) -> list[tuple[str, Metadata]]:
    """The papers an arXiv API query returns, with their IDs."""
    response = requests.get(ARXIV_API, params=params, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    entries = []
    for entry in fromstring(response.content).findall("atom:entry", ATOM):
        # An unknown ID comes back as an entry titled "Error", whose id isn't an abstract page.
        arxiv_id = arxiv_id_from_link(entry.findtext("atom:id", "", ATOM))
        if not arxiv_id:
            continue
        published = entry.findtext("atom:published", "", ATOM)
        entries.append((arxiv_id, Metadata(
            title=_clean(entry.findtext("atom:title", "", ATOM)),
            authors=[_split_name(_clean(a.findtext("atom:name", "", ATOM))) for a in entry.findall("atom:author", ATOM)],
            year=int(published[:4]) if published[:4].isdigit() else None,
            doi=normalize_doi(entry.findtext("arxiv:doi", "", ATOM)),
        )))
    return entries


def from_arxiv(arxiv_id: str) -> Metadata | None:
    entries = _arxiv_entries({"id_list": arxiv_id, "max_results": 1})
    return entries[0][1] if entries else None


def find_arxiv_id(doi: str) -> str | None:
    """The arXiv ID of the paper with this DOI, if it is on arXiv. Raises if a service can't be reached.

    In order: a DOI that arXiv issued itself; an arXiv record that carries the DOI, which authors add
    once their paper is published; and last, the title from Crossref searched on arXiv, accepted only
    when it matches word for word and the arXiv record names no other DOI.
    """
    if direct := arxiv_id_from_doi(doi):
        return direct
    for arxiv_id, found in _arxiv_entries({"search_query": f"doi:{doi}", "max_results": 3}):
        if found.doi == doi:
            return arxiv_id
    published = from_crossref(doi)
    words = _words(published.title) if published else []
    if len(words) < MIN_TITLE_WORDS:  # too short to tell one paper from another
        return None
    for arxiv_id, found in _arxiv_entries({"search_query": f'ti:"{" ".join(words)}"', "max_results": 5}):
        if _words(found.title) == words and found.doi in (None, doi):
            return arxiv_id
    return None


def from_crossref(doi: str) -> Metadata | None:
    response = requests.get(CROSSREF_API + quote(doi, safe="/"), headers=HEADERS, timeout=TIMEOUT_SECONDS)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    work = response.json()["message"]
    authors = []
    for author in work.get("author", []):
        if author.get("family"):
            authors.append({"first": _clean(author.get("given")), "last": _clean(author["family"])})
        elif author.get("name"):  # a collaboration, e.g. "ATLAS Collaboration"
            authors.append({"first": "", "last": _clean(author["name"])})
    date_parts = (work.get("issued") or {}).get("date-parts") or [[None]]
    year = date_parts[0][0]
    return Metadata(
        # Some publishers' records keep the title's footnote mark: "Hybrid forecasting of geopolitical events†".
        title=FOOTNOTE_MARKS.sub("", _clean((work.get("title") or [""])[0])),
        authors=authors,
        year=year if isinstance(year, int) else None,
        venue=_clean((work.get("container-title") or [""])[0]),
        doi=normalize_doi(work.get("DOI")),
    )


def _ask(source, identifier: str) -> Metadata | None:
    try:
        return source(identifier)
    except Exception:  # a lookup is a nicety: nothing about it may stop an upload
        logger.warning("Metadata lookup failed: %s(%s)", source.__name__, identifier, exc_info=True)
        return None


def look_up(doi: str | None, arxiv_id: str | None) -> Metadata | None:
    """The paper's details from arXiv (which can also supply the DOI) and Crossref, whose record of the
    published version wins where both know something. The year is the earliest either gives, since papers
    are cited by first appearance."""
    arxiv = _ask(from_arxiv, arxiv_id) if arxiv_id else None
    doi = doi or (arxiv and arxiv.doi)
    crossref = _ask(from_crossref, doi) if doi else None
    found = [m for m in (crossref, arxiv) if m and m.title]
    if not found:
        return None
    years = [m.year for m in found if m.year]
    return Metadata(
        title=found[0].title,
        authors=next((m.authors for m in found if m.authors), []),
        year=min(years) if years else None,
        venue=crossref.venue if crossref else "",
        doi=doi or None,
    )


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def matches_page(title: str, page: str) -> bool:
    """Whether a looked-up title is printed on the paper's first page, so a DOI that belongs to a cited
    work, or a misread arXiv stamp, can't rename the paper. Allows for maths and symbols written
    differently in the record than on the page."""
    words = [w for w in _words(title) if len(w) >= 4] or _words(title)
    if not words:
        return False
    on_page = set(_words(page))
    return sum(w in on_page for w in words) / len(words) >= PAGE_MATCH_SHARE
