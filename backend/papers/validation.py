"""Cheap, local checks run on every upload before anything is queued or paid for."""

import hashlib
from collections import Counter
import logging
from dataclasses import dataclass

from django.conf import settings
from pypdf import PdfReader
from pypdf.errors import PdfReadError

logger = logging.getLogger(__name__)

# A real article has a text layer; scanned images without OCR would give GROBID nothing to read.
MIN_TEXT_CHARS = 200
TEXT_SAMPLE_PAGES = 3

NO_TEXT_MESSAGE = (
    "This PDF has no readable text: its pages are pictures, as in a scan or a browser's "
    "\u201cPrint to PDF\u201d. Please upload the PDF from the publisher's website instead."
)


class PdfValidationError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class PdfInfo:
    sha256: str
    size_bytes: int
    page_count: int


def _text_beyond_stamps(pages: list[str]) -> str:
    """The pages' text without lines found on more than one page. Publishers stamp a text line
    such as "Downloaded from ..." onto pages, and it survives even when the pages are pictures."""
    per_page = [{line.strip() for line in page.splitlines()} for page in pages]
    seen = Counter(line for lines in per_page for line in lines)
    return "".join(line for lines in per_page for line in lines if seen[line] == 1)


def validate_pdf(file) -> PdfInfo:
    """Validate an uploaded file object and return its fingerprint. Raises PdfValidationError."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if file.size > max_bytes:
        raise PdfValidationError("too_large", f"The file is larger than {settings.MAX_UPLOAD_MB} MB.")
    if file.size == 0:
        raise PdfValidationError("empty", "The file is empty.")

    file.seek(0)
    if b"%PDF-" not in file.read(1024):
        raise PdfValidationError("not_pdf", "This file is not a PDF.")

    file.seek(0)
    digest = hashlib.sha256()
    for chunk in iter(lambda: file.read(1024 * 1024), b""):
        digest.update(chunk)

    file.seek(0)
    try:
        reader = PdfReader(file, strict=False)
        if reader.is_encrypted and not reader.decrypt(""):
            # Owner-password-only PDFs open with an empty password; anything else is locked.
            raise PdfValidationError("encrypted", "This PDF is password protected.")
        page_count = len(reader.pages)
        sample = _text_beyond_stamps(
            [reader.pages[i].extract_text() or "" for i in range(min(page_count, TEXT_SAMPLE_PAGES))]
        )
    except PdfValidationError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError, OSError) as exc:
        logger.info("Unreadable PDF: %s", exc)
        raise PdfValidationError("unreadable", "This PDF could not be read.") from exc
    finally:
        file.seek(0)

    if page_count == 0:
        raise PdfValidationError("empty", "This PDF has no pages.")
    if page_count > settings.MAX_PDF_PAGES:
        raise PdfValidationError(
            "too_many_pages", f"This PDF has more than {settings.MAX_PDF_PAGES} pages."
        )
    if len(sample.strip()) < MIN_TEXT_CHARS:
        raise PdfValidationError("no_text", NO_TEXT_MESSAGE)

    return PdfInfo(sha256=digest.hexdigest(), size_bytes=file.size, page_count=page_count)
