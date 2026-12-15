import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def process_job(job_id: str) -> None:
    """Run an upload through the pipeline. Stages (GROBID, analysis, illustration) come next."""
    logger.info("Job %s queued for processing", job_id)
