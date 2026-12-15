import logging

from celery import shared_task

from . import pipeline
from .grobid import GrobidRejected, GrobidUnavailable
from .models import Job

logger = logging.getLogger(__name__)

GROBID_RETRIES = 3


@shared_task(bind=True, max_retries=GROBID_RETRIES)
def process_job(self, job_id: str) -> None:
    """Run an upload through the pipeline. Classification, analysis and illustration come next."""
    job = Job.objects.filter(pk=job_id).first()
    if job is None or job.is_finished:
        return

    try:
        pipeline.run_parsing(job)
    except pipeline.StageError as exc:
        pipeline.finish(job, exc.status, exc.code, exc.message)
    except GrobidUnavailable as exc:
        if self.request.retries < GROBID_RETRIES:
            raise self.retry(exc=exc, countdown=30 * 2**self.request.retries)
        pipeline.finish(job, Job.Status.FAILED, "parser_unavailable",
                        "Our PDF reader is busy. Please try again later.")
    except GrobidRejected:
        pipeline.finish(job, Job.Status.REJECTED, "unparseable",
                        "We couldn't read the text and structure of this PDF.")
    except Exception:
        logger.exception("Job %s failed", job_id)
        pipeline.finish(job, Job.Status.FAILED, "internal_error", "Something went wrong on our side.")
