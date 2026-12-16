import hashlib
import logging
import re
import hmac
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user
from django.core.cache import caches
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.db.models import Count, F, Q, TextField
from django.db.models.functions import Cast
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from . import metadata, turnstile
from .arxiv import ArxivPdfError, fetch_pdf
from .budget import budget_available, next_month_start
from .categories import Category
from .identifiers import arxiv_id_from_link, doi_from_text
from .models import REMOVED_MESSAGE, DocumentHash, Job, Paper
from .serializers import JobSerializer, PaperDetailSerializer, PaperListSerializer
from .tasks import process_job
from .validation import PdfValidationError, validate_pdf


def client_hash(request) -> str:
    """HMAC of the client's IP (honours REST_FRAMEWORK NUM_PROXIES). The raw IP is never stored."""
    ident = BaseThrottle().get_ident(request) or "unknown"
    return hmac.new(settings.SECRET_KEY.encode(), ident.encode(), hashlib.sha256).hexdigest()


def is_staff(request) -> bool:
    """Whether the browser is signed in to the Django admin as staff.

    DRF authentication is switched off (see settings), and DRF then replaces the request's user
    with an anonymous one, so look the session user up directly.
    """
    user = get_user(request._request)
    return user.is_active and user.is_staff


def error(code: str, message: str, http_status: int) -> Response:
    return Response({"error_code": code, "error_message": message}, status=http_status)


logger = logging.getLogger(__name__)

MAX_SEARCH_WORDS = 8
VIEW_WINDOW_SECONDS = 24 * 60 * 60

PAUSED_MESSAGE = "Uploads are paused for a little while. Please try again later."


def uploads_closed() -> str:
    """Why uploads are closed right now ("paused" or "budget"), or "" if they are open."""
    if settings.UPLOADS_PAUSED:
        return "paused"
    if not budget_available():
        return "budget"
    return ""


class UploadStatusView(APIView):
    """Whether uploads are open, so the site can say so before anyone picks a file."""

    def get(self, request):
        reason = uploads_closed()
        return Response({
            "open": not reason,
            "reason": reason or None,
            "reopens_at": next_month_start().isoformat() if reason == "budget" else None,
        })


def check_human(request) -> Response | None:
    """The checks every new submission passes first: uploads are open, and a person is sending it.
    Returns the refusal, or None. First, so scripted submissions cost us nothing beyond the request."""
    if settings.UPLOADS_PAUSED:
        return error("uploads_paused", PAUSED_MESSAGE, status.HTTP_503_SERVICE_UNAVAILABLE)
    try:
        turnstile.verify(request.data.get("turnstile_token"), BaseThrottle().get_ident(request))
    except turnstile.VerificationFailed:
        return error("verification_failed", "We couldn't confirm you're human. Please try again.",
                     status.HTTP_403_FORBIDDEN)
    except turnstile.VerificationUnavailable:
        return error("verification_unavailable", "Uploads are briefly unavailable. Please try again shortly.",
                     status.HTTP_503_SERVICE_UNAVAILABLE)
    return None


def accept_pdf(request, file) -> Response:
    """Take a PDF in: return an existing Picstract, an existing job, or a newly queued job."""
    try:
        info = validate_pdf(file)
    except PdfValidationError as exc:
        code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE if exc.code == "too_large" else 400
        return error(exc.code, exc.message, code)

    # 0b. A paper we took down: refuse before anything is spent on it.
    if DocumentHash.objects.filter(sha256=info.sha256, paper__removed_at__isnull=False).exists():
        return error("removed", REMOVED_MESSAGE, status.HTTP_403_FORBIDDEN)

    # 1. Exact file already turned into a finished Picstract: free.
    known = DocumentHash.objects.select_related("paper").filter(
        sha256=info.sha256, paper__is_published=True
    ).first()
    if known:
        return Response(
            {"id": None, "status": Job.Status.DONE, "paper_slug": known.paper.slug, "paper_title": known.paper.title},
            status=status.HTTP_200_OK,
        )

    # 2. Same file already queued, running or rejected: don't pay for it twice.
    previous = (
        Job.objects.filter(sha256=info.sha256).exclude(status=Job.Status.FAILED).order_by("-created_at").first()
    )
    if previous:
        return Response(JobSerializer(previous).data, status=status.HTTP_200_OK)

    # 3. Per-client limit, counting only uploads that create new work. Staff signed in to the
    # admin skip it, so they can stock the gallery; the monthly budget below still applies.
    client = client_hash(request)
    since = timezone.now() - timedelta(days=1)
    if (
        not is_staff(request)
        and Job.objects.filter(client_hash=client, created_at__gte=since).count()
        >= settings.UPLOADS_PER_CLIENT_PER_DAY
    ):
        return error(
            "rate_limited",
            f"You can submit {settings.UPLOADS_PER_CLIENT_PER_DAY} new papers per day. Try again tomorrow.",
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

    # 4. Global monthly spend cap.
    if not budget_available():
        return error(
            "budget_exhausted",
            "Picstract has reached its processing limit for this month. Please try again later.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    with transaction.atomic():
        job = Job(
            sha256=info.sha256,
            original_filename=file.name[:255],
            size_bytes=info.size_bytes,
            page_count=info.page_count,
            client_hash=client,
        )
        job.upload.save(f"{job.id}.pdf", ContentFile(file.read()), save=False)
        job.save()
        transaction.on_commit(lambda: process_job.delay(str(job.id)))

    return Response(JobSerializer(job).data, status=status.HTTP_202_ACCEPTED)


class JobCreateView(APIView):
    """Upload a PDF. Returns an existing Picstract, an existing job, or a newly queued job."""

    parser_classes = [MultiPartParser]

    def post(self, request):
        if refusal := check_human(request):
            return refusal
        file = request.FILES.get("file")
        if file is None:
            return error("no_file", "Attach a PDF as the 'file' field.", status.HTTP_400_BAD_REQUEST)
        return accept_pdf(request, file)


def known_paper(paper: Paper | None) -> Response | None:
    """The answer for a paper already in Picstract, if it is: refused if we took it down, or the
    finished Picstract, for free."""
    if paper and paper.removed_at:
        return error("removed", REMOVED_MESSAGE, status.HTTP_403_FORBIDDEN)
    if paper and paper.is_published:
        return Response(
            {"id": None, "status": Job.Status.DONE, "paper_slug": paper.slug, "paper_title": paper.title},
            status=status.HTTP_200_OK,
        )
    return None


def arxiv_unavailable(what: str) -> Response:
    logger.warning("arXiv lookup failed for %s", what, exc_info=True)
    return error("arxiv_unavailable", "We couldn't reach arXiv. Please try again later.",
                 status.HTTP_503_SERVICE_UNAVAILABLE)


class ArxivJobCreateView(APIView):
    """Submit an arXiv link or a DOI instead of uploading the PDF. Returns what an upload would, once it is
    known to lead to a paper on arXiv; the PDF is then fetched from arXiv and goes through the same checks."""

    def post(self, request):
        if refusal := check_human(request):
            return refusal
        text = str(request.data.get("url", ""))
        arxiv_id = arxiv_id_from_link(text)
        if not arxiv_id:
            doi = doi_from_text(text)
            if not doi:
                return error(
                    "not_arxiv",
                    "Paste an arXiv link or a DOI, like https://arxiv.org/abs/1706.03762 or 10.1103/PhysRevLett.116.061102.",
                    status.HTTP_400_BAD_REQUEST,
                )
            # Already here: answer without asking anyone anything.
            if answer := known_paper(Paper.objects.filter(doi=doi).first()):
                return answer
            try:
                arxiv_id = metadata.find_arxiv_id(doi)
            except Exception:
                return arxiv_unavailable(doi)
            if not arxiv_id:
                return error(
                    "not_on_arxiv",
                    "We couldn't find this paper on arXiv, so we can't fetch it for you. If you have the PDF, "
                    "upload it instead.",
                    status.HTTP_404_NOT_FOUND,
                )

        if answer := known_paper(Paper.objects.filter(arxiv_id=arxiv_id).first()):
            return answer

        try:
            found = metadata.from_arxiv(arxiv_id)
        except Exception:
            return arxiv_unavailable(arxiv_id)
        if not found:
            return error("arxiv_not_found", "We couldn't find that paper on arXiv. Check the link and try again.",
                         status.HTTP_404_NOT_FOUND)

        try:
            pdf = fetch_pdf(arxiv_id)
        except ArxivPdfError as exc:
            codes = {"too_large": 413, "no_pdf": 404}
            return error(exc.code, exc.message, codes.get(exc.code, status.HTTP_503_SERVICE_UNAVAILABLE))
        return accept_pdf(request, SimpleUploadedFile(f"arXiv-{arxiv_id}.pdf", pdf, "application/pdf"))


class JobDetailView(RetrieveAPIView):
    """Poll the status of an upload."""

    queryset = Job.objects.select_related("paper")
    serializer_class = JobSerializer


class GalleryPagination(PageNumberPagination):
    page_size = 24


class PaperListView(ListAPIView):
    """The public gallery: finished Picstracts of published (DOI / arXiv) papers only.

    ?q= searches titles, authors, fields, venues, abstracts and summaries; every word must start a word
    in one of them.
    ?category= keeps one category. ?sort= is recent (default), popular or year.
    """

    queryset = Paper.objects.filter(visibility=Paper.Visibility.PUBLIC, is_published=True).prefetch_related("panels")
    serializer_class = PaperListSerializer
    pagination_class = GalleryPagination
    orderings = {
        "recent": ["-created_at"],
        "popular": ["-view_count", "-created_at"],
        "year": [F("year").desc(nulls_last=True), "-created_at"],
    }

    def get_queryset(self):
        papers = super().get_queryset()
        params = self.request.query_params

        words = params.get("q", "")[:200].split()[:MAX_SEARCH_WORDS]
        if words:
            papers = papers.annotate(authors_text=Cast("authors", TextField()))
        for word in words:
            # Match the start of a word (Postgres's \m), so "rna" finds "RNA-guided" but not "journal".
            # A word that begins with punctuation, such as "(and", can't start one, so match it anywhere.
            start = (r"\m" if word[0].isalnum() else "") + re.escape(word)
            papers = papers.filter(
                Q(title__iregex=start) | Q(authors_text__iregex=start) | Q(field__iregex=start)
                | Q(venue__iregex=start) | Q(abstract__iregex=start) | Q(analysis__one_liner__iregex=start)
            )

        if params.get("category") in Category.values:
            papers = papers.filter(category=params["category"])

        return papers.order_by(*self.orderings.get(params.get("sort", ""), self.orderings["recent"]))


class CategoryListView(APIView):
    """The categories that have papers in the gallery, biggest first, for the filter chips."""

    def get(self, request):
        counts = (
            PaperListView.queryset.order_by().values("category").annotate(count=Count("pk")).filter(count__gt=0)
        )
        labels = dict(Category.choices)
        rows = [{"value": row["category"], "label": labels.get(row["category"], row["category"]),
                 "count": row["count"]} for row in counts]
        # "Other" always goes last.
        rows.sort(key=lambda row: (row["value"] == Category.OTHER, -row["count"], row["label"]))
        return Response(rows)


class FeaturedPaperListView(ListAPIView):
    """The papers on the home page: the ones we picked first, newest first, then the newest of the
    rest of the gallery, so the row is always full."""

    serializer_class = PaperListSerializer
    pagination_class = None
    count = 3

    def get_queryset(self):
        gallery = PaperListView.queryset
        picked = list(gallery.filter(featured=True)[: self.count])
        rest = list(gallery.exclude(pk__in=[p.pk for p in picked])[: self.count - len(picked)])
        return picked + rest


class PaperDetailView(RetrieveAPIView):
    """A single Picstract. Unlisted papers are reachable by their unguessable slug."""

    queryset = Paper.objects.filter(is_published=True).prefetch_related("panels")
    serializer_class = PaperDetailSerializer
    lookup_field = "slug"

    def get_object(self):
        # An old address, from before the paper's title was corrected, finds the paper too. The response
        # carries the current slug, and the site moves the address bar to it.
        slug = self.kwargs["slug"]
        papers = self.get_queryset()
        paper = papers.filter(slug=slug).first() or papers.filter(old_slugs__slug=slug).first()
        if paper is None:
            raise Http404
        return paper

    def retrieve(self, request, *args, **kwargs):
        response = super().retrieve(request, *args, **kwargs)
        count_view(request, response.data["slug"])
        return response


def count_view(request, slug: str) -> None:
    """Add a view for "Most viewed", once per visitor per paper per day. Visitors are told apart by the
    same IP hash as the upload limit, kept in the cache for a day; no cookie is set. Page loads by the
    site's own app only, so crawlers that don't run JavaScript aren't counted."""
    key = f"viewed:{slug}:{client_hash(request)}"
    try:
        first_today = caches["views"].add(key, 1, timeout=VIEW_WINDOW_SECONDS)
    except Exception:  # a cache outage must never break a paper page
        logger.warning("View not counted: cache unavailable", exc_info=True)
        return
    if first_today:
        Paper.objects.filter(slug=slug).update(view_count=F("view_count") + 1)
