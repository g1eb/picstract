"""Parse GROBID's TEI XML into the plain structure the rest of the pipeline uses."""

import re
import unicodedata
from dataclasses import asdict, dataclass, field

from defusedxml.ElementTree import fromstring

from .identifiers import normalize_arxiv, normalize_doi

NS = {"tei": "http://www.tei-c.org/ns/1.0"}

# GROBID sometimes reads an affiliation line ("Google Brain") as an author's name.
ORGANIZATION_WORDS = {
    "google", "microsoft", "deepmind", "openai", "facebook", "meta", "ibm", "nvidia", "amazon",
    "research", "brain", "university", "universitat", "universität", "université", "universidad",
    "institute", "institut", "instituto", "laboratory", "laboratories", "lab", "labs", "inc",
    "ltd", "corp", "corporation", "department", "dept", "college", "school", "centre", "center",
    "hospital", "foundation", "academy",
}

# Footnote marks publishers hang on a title, e.g. "Hybrid forecasting of geopolitical events †".
FOOTNOTE_MARKS = re.compile(r"[\s†‡§¶*∗⁎]+$")


def looks_like_organization(first: str, last: str) -> bool:
    words = re.findall(r"\w+", f"{first} {last}".lower())
    return any(word in ORGANIZATION_WORDS for word in words)


@dataclass
class Section:
    heading: str
    paragraphs: list[str] = field(default_factory=list)


@dataclass
class Figure:
    kind: str  # "figure" or "table"
    label: str
    caption: str


@dataclass
class ParsedPaper:
    title: str = ""
    authors: list[dict] = field(default_factory=list)  # [{"first": ..., "last": ...}]
    year: int | None = None
    venue: str = ""
    doi: str | None = None
    arxiv_id: str | None = None
    abstract: str = ""
    sections: list[Section] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    reference_count: int = 0

    @property
    def word_count(self) -> int:
        return sum(len(p.split()) for s in self.sections for p in s.paragraphs)

    @property
    def headed_section_count(self) -> int:
        return sum(1 for s in self.sections if s.heading)

    def to_dict(self) -> dict:
        return asdict(self)


def strip_private_use(text: str) -> str:
    """Drop private-use code points: PDF fonts use them for thin spaces and symbols, and they
    make the text unquotable ("42\uf0a0±\uf0a03 μas")."""
    return "".join(ch for ch in text if unicodedata.category(ch) != "Co")


def _text(element) -> str:
    if element is None:
        return ""
    return re.sub(r"\s+", " ", strip_private_use("".join(element.itertext()))).strip()


def parse_tei(xml: str | bytes) -> ParsedPaper:
    root = fromstring(xml.encode() if isinstance(xml, str) else xml)
    paper = ParsedPaper()

    header = root.find("tei:teiHeader", NS)
    if header is not None:
        paper.title = FOOTNOTE_MARKS.sub("", _text(header.find(".//tei:titleStmt/tei:title", NS)))

        bibl = header.find(".//tei:sourceDesc/tei:biblStruct", NS)
        if bibl is not None:
            for pers in bibl.findall("tei:analytic/tei:author/tei:persName", NS):
                first = " ".join(_text(f) for f in pers.findall("tei:forename", NS))
                last = _text(pers.find("tei:surname", NS))
                if last and not looks_like_organization(first, last):
                    paper.authors.append({"first": first, "last": last})
            paper.venue = _text(bibl.find("tei:monogr/tei:title", NS))
            for idno in bibl.iterfind(".//tei:idno", NS):
                kind = (idno.get("type") or "").lower()
                if kind == "doi" and not paper.doi:
                    paper.doi = normalize_doi(_text(idno))
                elif kind == "arxiv" and not paper.arxiv_id:
                    paper.arxiv_id = normalize_arxiv(_text(idno))

        for date in header.iterfind(".//tei:date", NS):
            match = re.match(r"(\d{4})", date.get("when") or "")
            if match:
                paper.year = int(match.group(1))
                break

        abstract = header.find(".//tei:profileDesc/tei:abstract", NS)
        if abstract is not None:
            paper.abstract = " ".join(_text(p) for p in abstract.iterfind(".//tei:p", NS))

    body = root.find("tei:text/tei:body", NS)
    if body is not None:
        for div in body.findall("tei:div", NS):
            paragraphs = [t for t in (_text(p) for p in div.findall("tei:p", NS)) if t]
            heading = _text(div.find("tei:head", NS))
            if len(heading) == 1 and heading.isalpha() and paragraphs and paragraphs[0][:1].islower():
                # A drop cap ("B" + "acteria and archaea ...") misread as a heading.
                paragraphs[0] = heading + paragraphs[0]
                heading = ""
            if not heading and paper.sections:
                paper.sections[-1].paragraphs.extend(paragraphs)  # continues the previous section
            elif heading or paragraphs:
                paper.sections.append(Section(heading=heading, paragraphs=paragraphs))

        for fig in body.iter(f"{{{NS['tei']}}}figure"):
            caption = _text(fig.find("tei:figDesc", NS))
            if caption:
                kind = "table" if fig.get("type") == "table" else "figure"
                paper.figures.append(Figure(kind=kind, label=_text(fig.find("tei:label", NS)), caption=caption))

    paper.reference_count = len(root.findall(".//tei:back//tei:listBibl/tei:biblStruct", NS))
    return paper
