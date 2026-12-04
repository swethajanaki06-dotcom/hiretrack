from datetime import timedelta

from django.db.models import Max
from django.utils import timezone

from .models import Application


def get_followups(user=None, days=7):
    """Open applications with no activity for `days` days."""
    cutoff = timezone.now().date() - timedelta(days=days)

    applications = (
        Application.objects.filter(status__in=["applied", "interview"])
        .select_related("job", "job__company")
        .annotate(last_change=Max("history__changed_at"))
    )
    if user is not None:
        applications = applications.filter(job__user=user)

    results = []
    for app in applications:
        # Last activity = latest status change, or the applied date
        last_activity = app.last_change.date() if app.last_change else app.applied_date
        if last_activity <= cutoff:
            results.append(
                {
                    "application_id": app.id,
                    "job": app.job.title,
                    "company": app.job.company.name,
                    "status": app.status,
                    "last_activity": str(last_activity),
                    "days_waiting": (timezone.now().date() - last_activity).days,
                    "user_id": app.job.user_id,
                }
            )
    return results