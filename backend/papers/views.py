import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from . import turnstile
from .budget import budget_available, next_month_start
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


class JobCreateView(APIView):
    """Upload a PDF. Returns an existing Picstract, an existing job, or a newly queued job."""

    parser_classes = [MultiPartParser]

    def post(self, request):
        if settings.UPLOADS_PAUSED:
            return error("uploads_paused", PAUSED_MESSAGE, status.HTTP_503_SERVICE_UNAVAILABLE)

        # 0. Human check first, so scripted uploads cost us nothing beyond receiving the request.
        try:
            turnstile.verify(request.data.get("turnstile_token"), BaseThrottle().get_ident(request))
        except turnstile.VerificationFailed:
            return error("verification_failed", "We couldn't confirm you're human. Please try again.",
                         status.HTTP_403_FORBIDDEN)
        except turnstile.VerificationUnavailable:
            return error("verification_unavailable", "Uploads are briefly unavailable. Please try again shortly.",
                         status.HTTP_503_SERVICE_UNAVAILABLE)

        file = request.FILES.get("file")
        if file is None:
            return error("no_file", "Attach a PDF as the 'file' field.", status.HTTP_400_BAD_REQUEST)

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
                {"id": None, "status": Job.Status.DONE, "paper_slug": known.paper.slug},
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


class JobDetailView(RetrieveAPIView):
    """Poll the status of an upload."""

    queryset = Job.objects.select_related("paper")
    serializer_class = JobSerializer


class GalleryPagination(PageNumberPagination):
    page_size = 24


class PaperListView(ListAPIView):
    """The public gallery: finished Picstracts of published (DOI / arXiv) papers only."""

    queryset = Paper.objects.filter(visibility=Paper.Visibility.PUBLIC, is_published=True).prefetch_related("panels")
    serializer_class = PaperListSerializer
    pagination_class = GalleryPagination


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
