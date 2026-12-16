"""Monthly API spend cap: a hard stop so a traffic spike can't run up the bill."""

from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import Job

# Reserved for each job still in progress, whose real cost isn't recorded yet.
ESTIMATED_JOB_COST_USD = Decimal("0.60")


def month_start():
    return timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def next_month_start():
    start = month_start()
    return start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)


def spent_this_month() -> Decimal:
    """Recorded spend this month plus a reservation for every unfinished job."""
    totals = Job.objects.filter(created_at__gte=month_start()).aggregate(
        recorded=Sum("cost_usd"),
        running=Count("id", filter=~Q(status__in=Job.FINISHED)),
    )
    return (totals["recorded"] or Decimal(0)) + totals["running"] * ESTIMATED_JOB_COST_USD


def budget_available() -> bool:
    return spent_this_month() + ESTIMATED_JOB_COST_USD <= Decimal(str(settings.MONTHLY_BUDGET_USD))
