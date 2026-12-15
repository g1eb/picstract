"""Builds GROBID-shaped TEI documents for tests."""

from xml.sax.saxutils import escape

SENTENCE = "Sleep deprivation reduced recall in the maze task compared with rested controls. "


def make_tei(
    title: str = "Sleep Strengthens Spatial Memory in Adult Mice",
    authors: tuple[tuple[str, str], ...] = (("Ada", "Lovelace"), ("Alan", "Turing")),
    doi: str | None = "10.1000/SLEEP.2024.1",
    arxiv: str | None = None,
    year: str = "2024-03-01",
    sections: tuple[str, ...] = ("Introduction", "Methods", "Results", "Discussion"),
    words_per_section: int = 500,
    references: int = 5,
) -> str:
    author_xml = "".join(
        f'<author><persName><forename type="first">{escape(first)}</forename>'
        f"<surname>{escape(last)}</surname></persName></author>"
        for first, last in authors
    )
    ids = ""
    if doi:
        ids += f'<idno type="DOI">{escape(doi)}</idno>'
    if arxiv:
        ids += f'<idno type="arXiv">{escape(arxiv)}</idno>'
    paragraph = SENTENCE * (words_per_section // len(SENTENCE.split()) + 1)
    body = "".join(
        f'<div><head n="{i}">{escape(h)}</head><p>{paragraph}</p></div>' for i, h in enumerate(sections, 1)
    )
    body += "<div><p>A continuation paragraph without a heading.</p></div>"
    body += (
        '<figure xml:id="fig_0"><head>Figure 1</head><label>1</label><figDesc>Maze layout.</figDesc></figure>'
        '<figure type="table" xml:id="tab_0"><head>Table 1</head><label>1</label>'
        "<figDesc>Recall scores per group.</figDesc></figure>"
    )
    refs = "".join("<biblStruct><analytic><title>Ref</title></analytic></biblStruct>" for _ in range(references))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt><title level="a" type="main">{escape(title)}</title></titleStmt>
      <publicationStmt><date type="published" when="{year}">{year}</date></publicationStmt>
      <sourceDesc><biblStruct>
        <analytic>{author_xml}<title level="a" type="main">{escape(title)}</title></analytic>
        <monogr><title level="j" type="main">Journal of Sleep Research</title><imprint/></monogr>
        {ids}
      </biblStruct></sourceDesc>
    </fileDesc>
    <profileDesc><abstract><div><p>We show that sleep helps memory.</p></div></abstract></profileDesc>
  </teiHeader>
  <text><body>{body}</body><back><div type="references"><listBibl>{refs}</listBibl></div></back></text>
</TEI>"""
