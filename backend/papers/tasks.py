import logging

from celery import shared_task

from . import pipeline
from .grobid import GrobidRejected, GrobidUnavailable
from .llm import LLMRefused, LLMUnavailable
from .models import Job
from .recraft import RecraftRefused, RecraftUnavailable

logger = logging.getLogger(__name__)

MAX_RETRIES = 3

UNAVAILABLE_MESSAGES = {
    GrobidUnavailable: ("parser_unavailable", "Our PDF reader is busy. Please try again later."),
    LLMUnavailable: ("ai_unavailable", "Our AI service is busy. Please try again later."),
    RecraftUnavailable: ("illustrator_unavailable", "Our illustration service is busy. Please try again later."),
}


@shared_task(bind=True, max_retries=MAX_RETRIES)
def process_job(self, job_id: str) -> None:
    """Run an upload through the pipeline, resuming from the stage the job is in."""
    job = Job.objects.select_related("paper").filter(pk=job_id).first()
    if job is None or job.is_finished:
        return

    try:
        if job.status in (Job.Status.QUEUED, Job.Status.PARSING):
            pipeline.run_parsing(job)
        if job.status == Job.Status.CLASSIFYING:
            pipeline.run_classification(job)
        if job.status == Job.Status.ANALYZING:
            pipeline.run_analysis(job)
        if job.status == Job.Status.ILLUSTRATING:
            pipeline.run_illustration(job)
    except pipeline.StageError as exc:
        pipeline.finish(job, exc.status, exc.code, exc.message)
    except (GrobidUnavailable, LLMUnavailable, RecraftUnavailable) as exc:
        if self.request.retries < MAX_RETRIES:
            raise self.retry(exc=exc, countdown=30 * 2**self.request.retries)
        code, message = UNAVAILABLE_MESSAGES[type(exc)]
        pipeline.finish(job, Job.Status.FAILED, code, message)
    except GrobidRejected:
        pipeline.finish(job, Job.Status.REJECTED, "unparseable",
                        "We couldn't read the text and structure of this PDF.")
    except LLMRefused as exc:
        logger.info("Job %s declined by the model: %s", job_id, exc)
        pipeline.finish(job, Job.Status.REJECTED, "content_declined",
                        "We can't create a Picstract for this paper.")
    except RecraftRefused:
        logger.warning("Job %s: illustration prompt declined by Recraft", job_id)
        pipeline.finish(job, Job.Status.FAILED, "illustration_declined",
                        "We couldn't illustrate this paper.")
    except Exception:
        logger.exception("Job %s failed", job_id)
        pipeline.finish(job, Job.Status.FAILED, "internal_error", "Something went wrong on our side.")
