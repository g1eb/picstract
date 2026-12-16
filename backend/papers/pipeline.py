"""Processing stages for an upload. Each stage either advances the job or finishes it."""

import logging

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from pypdf import PdfReader

from . import grobid, llm, metadata
from .analysis import analysis_request
from .bibtex import make_bibtex
from .budget import budget_available
from .drawing import drawing_kwargs
from .classify import Classification, classification_request
from .identifiers import arxiv_year, find_identifiers_in_text, publication_year, title_key
from .svg import InvalidSvg, clean_svg
from .models import REMOVED_MESSAGE, DocumentHash, Job, Panel, Paper, make_token
from .tei import ParsedPaper, parse_tei
from .verify import PANELS, VerificationFailed, verify

logger = logging.getLogger(__name__)

# What a research article minimally looks like once GROBID has read it. Section headings are
# not required: short Science / Nature reports have none. The screening model judges structure.
MIN_WORDS = 1500
MIN_REFERENCES = 3


class StageError(Exception):
    """Ends the job with a user-facing reason."""

    def __init__(self, status: str, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def finish(job: Job, status: str, code: str = "", message: str = "") -> None:
    """End a job: record the outcome, then forget the upload: delete the PDF and drop its
    extracted text and file name."""
    if job.upload:
        job.upload.delete(save=False)
    job.original_filename = ""
    job.status = status
    job.error_code = code
    job.error_message = message
    job.extracted = {}
    job.finished_at = timezone.now()
    job.save()


def charge(job: Job, cost) -> None:
    """Add API spend to the job right away, so the monthly cap sees it even if a stage fails."""
    Job.objects.filter(pk=job.pk).update(cost_usd=F("cost_usd") + cost)
    job.cost_usd += cost


def _first_page_text(file) -> str:
    try:
        return PdfReader(file, strict=False).pages[0].extract_text() or ""
    except Exception:  # noqa: BLE001 - fallback only, GROBID already succeeded
        return ""
    finally:
        file.seek(0)


def check_structure(parsed: ParsedPaper) -> None:
    if not parsed.title:
        problem = "no title was found"
    elif parsed.word_count < MIN_WORDS:
        problem = f"it has fewer than {MIN_WORDS} words of body text"
    elif parsed.reference_count < MIN_REFERENCES:
        problem = "it has no reference list"
    else:
        return
    raise StageError(
        Job.Status.REJECTED, "not_research_article",
        f"This doesn't look like a full research article: {problem}.",
    )


def find_existing_paper(parsed: ParsedPaper, key: str) -> Paper | None:
    """Same paper if the DOI or arXiv ID matches, or the title + first author match and no
    identifiers contradict each other."""
    query = Q()
    if parsed.doi:
        query |= Q(doi=parsed.doi)
    if parsed.arxiv_id:
        query |= Q(arxiv_id=parsed.arxiv_id)
    if key:
        query |= Q(title_key=key)
    if not query:
        return None
    for candidate in Paper.objects.filter(query):
        doi_conflict = parsed.doi and candidate.doi and parsed.doi != candidate.doi
        arxiv_conflict = parsed.arxiv_id and candidate.arxiv_id and parsed.arxiv_id != candidate.arxiv_id
        if not (doi_conflict or arxiv_conflict):
            return candidate
    return None


def use_metadata(parsed: ParsedPaper, found: metadata.Metadata | None, first_page: str) -> None:
    """Prefer what arXiv and Crossref know about the paper to what GROBID read off the page, provided
    the title they give is the one printed on it."""
    if not found:
        return
    if not metadata.matches_page(found.title, first_page):
        logger.info("Looked-up title %r isn't on the first page; keeping GROBID's", found.title[:60])
        return
    parsed.title = found.title
    parsed.authors = found.authors or parsed.authors
    parsed.venue = found.venue or parsed.venue
    parsed.year = found.year or parsed.year
    parsed.doi = parsed.doi or found.doi


def run_parsing(job: Job) -> None:
    """GROBID stage: extract, validate structure, deduplicate, create the Paper, delete the PDF."""
    job.status = Job.Status.PARSING
    job.save(update_fields=["status", "updated_at"])

    with job.upload.open("rb") as file:
        tei = grobid.process_fulltext(file)
        file.seek(0)
        first_page = _first_page_text(file)

    parsed = parse_tei(tei)
    if not (parsed.doi and parsed.arxiv_id):
        doi, arxiv = find_identifiers_in_text(first_page)
        parsed.doi = parsed.doi or doi
        parsed.arxiv_id = parsed.arxiv_id or arxiv

    if parsed.doi or parsed.arxiv_id:
        use_metadata(parsed, metadata.look_up(parsed.doi, parsed.arxiv_id), first_page)

    parsed.year = publication_year(parsed.year, first_page, timezone.now().year)

    # A revised arXiv version carries its revision date; papers are cited by first appearance.
    first_year = arxiv_year(parsed.arxiv_id)
    if first_year and (parsed.year is None or first_year < parsed.year):
        parsed.year = first_year

    check_structure(parsed)

    first_last = parsed.authors[0]["last"] if parsed.authors else ""
    key = title_key(parsed.title, first_last)

    removed = False
    with transaction.atomic():
        paper = find_existing_paper(parsed, key)
        if paper and paper.removed_at:
            # Another copy of a paper we took down: refuse it, and remember this file too.
            DocumentHash.objects.get_or_create(sha256=job.sha256, defaults={"paper": paper})
            removed = True
        elif paper and paper.is_published:
            # Another copy of an already finished paper: remember this file too, and we're done.
            DocumentHash.objects.get_or_create(sha256=job.sha256, defaults={"paper": paper})
            job.paper = paper
    if removed:
        raise StageError(Job.Status.REJECTED, "removed", REMOVED_MESSAGE)
    if job.paper_id:
        raise StageError(Job.Status.DONE, "", "")

    with transaction.atomic():
        paper = find_existing_paper(parsed, key)
        if paper and paper.jobs.exclude(pk=job.pk).exclude(status__in=Job.FINISHED).exists():
            raise StageError(
                Job.Status.FAILED, "in_progress_elsewhere",
                "Another copy of this paper is being processed right now. Try again in a few minutes.",
            )

        paper = paper or Paper(title=parsed.title)
        paper.title = parsed.title
        paper.authors = parsed.authors
        paper.year = parsed.year
        paper.venue = parsed.venue
        paper.abstract = parsed.abstract
        paper.doi = paper.doi or parsed.doi
        paper.arxiv_id = paper.arxiv_id or parsed.arxiv_id
        paper.title_key = key
        paper.visibility = Paper.Visibility.PUBLIC if paper.has_identifier else Paper.Visibility.UNLISTED
        paper.bibtex = make_bibtex(
            title=paper.title, authors=paper.authors, year=paper.year, venue=paper.venue,
            doi=paper.doi, arxiv_id=paper.arxiv_id,
        )
        paper.save()
        DocumentHash.objects.get_or_create(sha256=job.sha256, defaults={"paper": paper})

        job.paper = paper
        job.extracted = parsed.to_dict()
        job.status = Job.Status.CLASSIFYING
        job.save()

    # The text we need is extracted: the PDF itself is no longer kept.
    job.upload.delete(save=True)
    logger.info("Job %s parsed: %r (%d words)", job.id, paper.title[:60], parsed.word_count)


def run_classification(job: Job) -> None:
    """Screening stage: a cheap model decides whether the paper is worth the full analysis."""
    result: Classification = llm.parse(
        model=settings.CLASSIFIER_MODEL,
        on_cost=lambda cost: charge(job, cost),
        **classification_request(job.extracted),
    ).parsed
    job.classification = result.model_dump(mode="json")

    if not result.accepted:
        job.save(update_fields=["classification", "updated_at"])
        raise StageError(Job.Status.REJECTED, "not_suitable", result.reason)

    job.paper.field = result.field[:100]
    job.paper.category = result.category.value
    job.paper.save(update_fields=["field", "category", "updated_at"])
    job.status = Job.Status.ANALYZING
    job.save(update_fields=["classification", "status", "updated_at"])
    logger.info("Job %s accepted as %s in %s", job.id, result.article_type.value, result.field)


def run_analysis(job: Job) -> None:
    """Analysis stage: the full paper becomes a verified Why / How / What story and three panels."""
    response = llm.parse(
        model=settings.ANALYSIS_MODEL,
        on_cost=lambda cost: charge(job, cost),
        fallbacks=True,
        **analysis_request(job.extracted, settings.ANALYSIS_EFFORT),
    )
    try:
        data, report = verify(response.parsed, job.extracted)
    except VerificationFailed as exc:
        logger.warning("Job %s analysis failed verification: %s", job.id, exc)
        raise StageError(
            Job.Status.FAILED, "analysis_unverified",
            "We couldn't check our summary against the paper closely enough to publish it.",
        ) from exc

    paper = job.paper
    with transaction.atomic():
        paper.analysis = {**data, "verification": report.to_dict(), "model": response.model}
        paper.save(update_fields=["analysis", "updated_at"])
        for order, kind in enumerate(PANELS, start=1):
            panel = data[kind]
            Panel.objects.update_or_create(
                paper=paper, kind=kind,
                defaults={
                    "order": order,
                    "headline": panel["headline"][:200],
                    "caption": panel["caption"],
                    "alt_text": panel["scene"],
                },
            )
        # The full text has served its purpose: illustration works from the panels.
        job.extracted = {}
        job.status = Job.Status.ILLUSTRATING
        job.save(update_fields=["extracted", "status", "updated_at"])
    logger.info("Job %s analyzed; dropped %s", job.id, report.to_dict())


DRAWING_ATTEMPTS = 2


def start_redraw(paper: Paper, notes: str = "") -> Job:
    """Queue a fresh drawing of a published paper's panels, with an admin's optional feedback.
    The current drawings stay up until the new ones are ready. Raises ValueError with the reason
    it can't start."""
    from .tasks import process_job  # tasks imports this module

    if paper.removed_at or not paper.is_published:
        raise ValueError("only papers that are up on the site can be redrawn")
    if paper.jobs.exclude(status__in=Job.FINISHED).exists():
        raise ValueError("it is already being processed")
    if not budget_available():
        raise ValueError("the monthly budget is used up")
    with transaction.atomic():
        # A job of its own, so the spend counts towards the monthly budget like any other.
        job = Job.objects.create(sha256="0" * 64, size_bytes=0, page_count=0, client_hash="redraw",
                                 original_filename="(redraw)", paper=paper, status=Job.Status.ILLUSTRATING,
                                 redraw=True, redraw_notes=notes.strip())
        transaction.on_commit(lambda: process_job.delay(str(job.id)))
    return job


def run_illustration(job: Job, redraw: bool = False) -> None:
    """Illustration stage: Claude draws the three panels together as SVG, then the paper is
    published. All three are drawn in one go so they share characters and setting, and a
    drawing that fails our SVG checks is drawn again once before the job fails. `redraw`
    replaces drawings a paper already has."""
    paper = job.paper
    redraw = redraw or job.redraw
    if redraw or paper.panels.filter(image="").exists():
        panels = {panel.kind: panel for panel in paper.panels.all()}
        current = None
        if job.redraw_notes:
            # The feedback is about these drawings, so the illustrator sees them.
            current = {}
            for kind, panel in panels.items():
                if panel.image:
                    with panel.image.open("rb") as f:
                        current[kind] = f.read().decode()
        for attempt in range(1, DRAWING_ATTEMPTS + 1):
            response = llm.parse(
                model=settings.DRAWING_MODEL,
                on_cost=lambda cost: charge(job, cost),
                fallbacks=True,
                **drawing_kwargs(paper.analysis, paper.title, settings.DRAWING_EFFORT, job.redraw_notes, current),
            )
            try:
                drawings = {kind: clean_svg(getattr(response.parsed, kind)) for kind in panels}
                break
            except InvalidSvg as exc:
                logger.warning("Job %s: drawing attempt %s unusable: %s", job.id, attempt, exc)
        else:
            raise StageError(Job.Status.FAILED, "illustration_failed", "We couldn't illustrate this paper.")

        with transaction.atomic():
            for kind, markup in drawings.items():
                panel = panels[kind]
                if panel.image:
                    panel.image.delete(save=False)
                panel.image.save(f"{paper.pk}-{kind}-{make_token()}.svg",
                                 ContentFile(markup.encode()), save=True)
            paper.analysis = {**paper.analysis, "drawing": {"model": response.model,
                                                            "cast": response.parsed.cast}}
            paper.save(update_fields=["analysis", "updated_at"])

    with transaction.atomic():
        # Taken down while it was being drawn: don't put it back up.
        removed = Paper.objects.select_for_update().filter(pk=paper.pk, removed_at__isnull=False).exists()
        if not removed:
            paper.is_published = True
            paper.save(update_fields=["is_published", "updated_at"])
            finish(job, Job.Status.DONE)
    if removed:
        paper.refresh_from_db()
        paper.remove()  # deletes the drawings just made
        raise StageError(Job.Status.REJECTED, "removed", REMOVED_MESSAGE)
    logger.info("Job %s published %s", job.id, paper.slug)
