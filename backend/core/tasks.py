from celery import shared_task


@shared_task
def ping():
    """Smoke-test task to confirm the worker is consuming from Redis."""
    return "pong"
