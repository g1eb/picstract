"""BibTeX entry for citing the original paper."""

import re
import unicodedata

LATEX_SPECIAL = str.maketrans({c: f"\\{c}" for c in "&%$#_{}"})


def _escape(text: str) -> str:
    return text.translate(LATEX_SPECIAL)


def _ascii_word(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text.lower())


def citation_key(authors: list[dict], year: int | None, title: str) -> str:
    """'vaswani2017attention', the familiar Google Scholar style."""
    last = _ascii_word(authors[0]["last"]) if authors else "anon"
    words = [_ascii_word(w) for w in title.split()]
    first_word = next((w for w in words if w and w not in {"a", "an", "the", "on", "of"}), "paper")
    return f"{last or 'anon'}{year or ''}{first_word}"


def make_bibtex(
    *, title: str, authors: list[dict], year: int | None = None, venue: str = "",
    doi: str | None = None, arxiv_id: str | None = None,
) -> str:
    fields: list[tuple[str, str]] = [("title", f"{{{_escape(title)}}}")]  # double braces keep capitals
    if authors:
        names = [f"{a['last']}, {a['first']}".strip(", ") for a in authors]
        fields.append(("author", _escape(" and ".join(names))))
    if year:
        fields.append(("year", str(year)))

    if venue:
        entry_type = "article"
        fields.append(("journal", _escape(venue)))
    else:
        entry_type = "misc"
    if doi:
        fields.append(("doi", doi))
    if arxiv_id:
        fields += [("eprint", arxiv_id), ("archivePrefix", "arXiv")]
        if not doi:
            fields.append(("url", f"https://arxiv.org/abs/{arxiv_id}"))

    body = ",\n".join(f"  {name} = {{{value}}}" for name, value in fields)
    return f"@{entry_type}{{{citation_key(authors, year, title)},\n{body}\n}}"
