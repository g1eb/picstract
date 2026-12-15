"""Deterministic checks of the analysis against the paper text. No model involved."""

import re
import unicodedata
from dataclasses import asdict, dataclass, field

from .analysis import Analysis, render_paper
from .tei import strip_private_use

PANELS = ("why", "how", "what")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
MIN_QUOTE_CHARS = 20

_TRANSLATE = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"', "′": "'",
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
    "­": None, " ": " ",
})


def normalize(text: str) -> str:
    text = strip_private_use(unicodedata.normalize("NFKC", text)).translate(_TRANSLATE).lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,.;:!?)\]])", r"\1", text)
    text = re.sub(r"([(\[])\s+", r"\1", text)
    return text.strip()


def _core(quote: str) -> str:
    """Quote without surrounding quotation marks or a trailing full stop."""
    return normalize(quote).strip(" \"'").rstrip(".")


class VerificationFailed(Exception):
    pass


@dataclass
class Report:
    dropped_evidence: list[str] = field(default_factory=list)
    dropped_numbers: list[str] = field(default_factory=list)
    dropped_key_points: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def verify(analysis: Analysis, extracted: dict) -> tuple[dict, Report]:
    """Return the analysis with everything unverifiable removed, plus what was removed.

    Raises VerificationFailed when the result can't be trusted at all: a panel without any
    verified evidence, or a headline / caption stating a number the paper doesn't contain.
    """
    source = normalize(render_paper(extracted))
    source_numbers = set(NUMBER_RE.findall(source))
    report = Report()

    def in_source(quote: str) -> bool:
        core = _core(quote)
        return len(core) >= MIN_QUOTE_CHARS and core in source

    def unsupported_numbers(text: str) -> list[str]:
        return [n for n in NUMBER_RE.findall(normalize(text)) if n not in source_numbers]

    data = analysis.model_dump(mode="json")

    for name in PANELS:
        panel = data[name]
        kept = []
        for item in panel["evidence"]:
            if in_source(item["quote"]):
                kept.append(item)
            else:
                report.dropped_evidence.append(item["quote"])
        panel["evidence"] = kept
        if not kept:
            raise VerificationFailed(f"No supporting quote for the {name} panel could be found in the paper.")

        for part in ("headline", "caption"):
            bad = unsupported_numbers(panel[part])
            if bad:
                raise VerificationFailed(f"The {name} {part} mentions numbers not in the paper: {bad}")

        points = []
        for point in panel["key_points"]:
            if unsupported_numbers(point):
                report.dropped_key_points.append(point)
            else:
                points.append(point)
        panel["key_points"] = points

    numbers = []
    for item in data["numbers"]:
        value = normalize(item["value"])
        if NUMBER_RE.search(value) and in_source(item["quote"]) and value in normalize(item["quote"]):
            numbers.append(item)
        else:
            report.dropped_numbers.append(item["value"])
    data["numbers"] = numbers

    return data, report
