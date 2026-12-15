import secrets
import uuid

from django.db import models
from django.utils.text import slugify

TOKEN_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"


def make_token(length: int = 8) -> str:
    """Unguessable, URL-friendly token. Keeps unlisted pages private-by-obscurity."""
    return "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(length))


class Paper(models.Model):
    """A research article that has (or is being given) a Picstract."""

    class Visibility(models.TextChoices):
        # Listed in the gallery: only papers with a DOI or arXiv ID, i.e. already published.
        PUBLIC = "public", "Public"
        # Reachable by link only: everything else, e.g. manuscripts under review.
        UNLISTED = "unlisted", "Unlisted"

    slug = models.SlugField(max_length=100, unique=True, editable=False)
    title = models.TextField()
    authors = models.JSONField(default=list, blank=True)  # [{"first": "...", "last": "..."}]
    year = models.PositiveSmallIntegerField(null=True, blank=True)
    venue = models.CharField(max_length=300, blank=True)
    doi = models.CharField(max_length=255, unique=True, null=True, blank=True)  # normalized, lowercase
    arxiv_id = models.CharField(max_length=50, unique=True, null=True, blank=True)  # without version
    # Normalized title + first author surname, for matching copies that carry no DOI or arXiv ID
    title_key = models.CharField(max_length=300, blank=True, db_index=True)
    field = models.CharField(max_length=100, blank=True)  # broad research field, from screening
    abstract = models.TextField(blank=True)
    bibtex = models.TextField(blank=True)

    visibility = models.CharField(max_length=10, choices=Visibility, default=Visibility.UNLISTED)
    is_published = models.BooleanField(default=False)  # True once all panels are generated
    analysis = models.JSONField(default=dict, blank=True)  # verified Why / How / What output

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["visibility", "is_published", "-created_at"])]

    def __str__(self) -> str:
        return self.title[:80]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:80].rstrip("-") or "paper"
            self.slug = f"{base}-{make_token()}"
        super().save(*args, **kwargs)

    @property
    def has_identifier(self) -> bool:
        return bool(self.doi or self.arxiv_id)


class DocumentHash(models.Model):
    """SHA-256 of an uploaded file. Several files (publisher PDF, arXiv PDF) can map to one paper."""

    sha256 = models.CharField(max_length=64, primary_key=True)
    paper = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="hashes")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.sha256


class Panel(models.Model):
    """One of the three panels of a Picstract."""

    class Kind(models.TextChoices):
        WHY = "why", "Why?"
        HOW = "how", "How?"
        WHAT = "what", "What?"

    paper = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="panels")
    kind = models.CharField(max_length=4, choices=Kind)
    order = models.PositiveSmallIntegerField()
    headline = models.CharField(max_length=200)
    caption = models.TextField()  # rendered as HTML/SVG text, never baked into the image
    image = models.FileField(upload_to="panels/", blank=True)  # flat vector SVG
    alt_text = models.TextField(blank=True)

    class Meta:
        ordering = ["order"]
        constraints = [models.UniqueConstraint(fields=["paper", "kind"], name="unique_panel_kind")]

    def __str__(self) -> str:
        return f"{self.paper_id}:{self.kind}"


class Job(models.Model):
    """One upload moving through the processing pipeline."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PARSING = "parsing", "Parsing"
        CLASSIFYING = "classifying", "Classifying"
        ANALYZING = "analyzing", "Analyzing"
        VERIFYING = "verifying", "Verifying"
        ILLUSTRATING = "illustrating", "Illustrating"
        DONE = "done", "Done"
        REJECTED = "rejected", "Rejected"  # not a suitable research article
        FAILED = "failed", "Failed"  # something broke on our side

    FINISHED = (Status.DONE, Status.REJECTED, Status.FAILED)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.CharField(max_length=12, choices=Status, default=Status.QUEUED)
    sha256 = models.CharField(max_length=64, db_index=True)
    upload = models.FileField(upload_to="uploads/", blank=True)  # deleted once processing ends
    original_filename = models.CharField(max_length=255, blank=True)
    size_bytes = models.PositiveIntegerField()
    page_count = models.PositiveSmallIntegerField()
    client_hash = models.CharField(max_length=64, db_index=True)  # HMAC of the IP, never the raw IP
    paper = models.ForeignKey(Paper, null=True, blank=True, on_delete=models.SET_NULL, related_name="jobs")
    error_code = models.CharField(max_length=50, blank=True)
    error_message = models.TextField(blank=True)
    cost_usd = models.DecimalField(max_digits=8, decimal_places=4, default=0)  # API spend for this job
    # Sectioned full text from GROBID, input for the analysis stages. Cleared once the job ends,
    # so we never keep a copy of the paper's text beyond processing.
    extracted = models.JSONField(default=dict, blank=True)
    classification = models.JSONField(default=dict, blank=True)  # screening result, kept for review

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.id} ({self.status})"

    @property
    def is_finished(self) -> bool:
        return self.status in self.FINISHED
