from rest_framework import filters, generics, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Application, Company, Job, Resume, StatusHistory
from .serializers import (
    ApplicationSerializer,
    CompanySerializer,
    JobSerializer,
    RegisterSerializer,
    ResumeSerializer,
)
from .skills import extract_text, find_skills,match_skills
from .reminders import get_followups

from datetime import timedelta

from django.db.models import Count
from django.utils import timezone
from rest_framework.views import APIView



class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class CompanyViewSet(viewsets.ModelViewSet):
    queryset = Company.objects.all().order_by("name")
    serializer_class = CompanySerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "company__name", "location"]
    ordering_fields = ["created_at", "title"]

    def get_queryset(self):
        # Only the logged-in user's jobs
        return (
            Job.objects.filter(user=self.request.user)
            .select_related("company")
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["get"])
    def match(self, request, pk=None):
        job = self.get_object()

        # Use ?resume=<id> if given, otherwise the latest resume
        resumes = Resume.objects.filter(user=request.user)
        resume_id = request.query_params.get("resume")
        if resume_id:
            resumes = resumes.filter(id=resume_id)
        resume = resumes.order_by("-uploaded_at").first()

        if resume is None:
            return Response(
                {"detail": "Upload a resume first."}, status=400
            )

        # Use the job's required skills, or find skills in its description
        job_skills = job.required_skills or find_skills(job.description)
        result = match_skills(resume.extracted_skills, job_skills)
        result["job"] = job.title
        result["resume_id"] = resume.id
        return Response(result)


class ApplicationViewSet(viewsets.ModelViewSet):
    serializer_class = ApplicationSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["job__title", "job__company__name", "notes"]
    ordering_fields = ["applied_date", "status"]

    def get_queryset(self):
        queryset = (
            Application.objects.filter(job__user=self.request.user)
            .select_related("job", "job__company")
            .order_by("-applied_date", "-id")
        )

        params = self.request.query_params
        status = params.get("status")
        applied_after = params.get("applied_after")
        applied_before = params.get("applied_before")

        if status:
            queryset = queryset.filter(status=status)
        if applied_after:
            queryset = queryset.filter(applied_date__gte=applied_after)
        if applied_before:
            queryset = queryset.filter(applied_date__lte=applied_before)
        return queryset

    def perform_update(self, serializer):
        old_status = serializer.instance.status
        application = serializer.save()
        if old_status != application.status:
            StatusHistory.objects.create(
                application=application,
                old_status=old_status,
                new_status=application.status,
            )


class ResumeViewSet(viewsets.ModelViewSet):
    serializer_class = ResumeSerializer
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        return Resume.objects.filter(user=self.request.user).order_by("-uploaded_at")

    def perform_create(self, serializer):
        resume = serializer.save(user=self.request.user)
        text = extract_text(resume.file.path)
        resume.extracted_skills = find_skills(text)
        resume.save()


class AnalyticsView(APIView):
    def get(self, request):
        applications = Application.objects.filter(job__user=request.user)
        total = applications.count()

        # Applications per status, in one query
        status_counts = {s: 0 for s in Application.Status.values}
        for row in applications.values("status").annotate(n=Count("id")):
            status_counts[row["status"]] = row["n"]

        # Response rate: anything beyond "applied" counts as a response
        responded = total - status_counts["applied"]
        response_rate = round(responded / total * 100) if total else 0

        # Applications per week for the last 8 weeks
        since = timezone.now().date() - timedelta(weeks=8)
        weekly = {}
        for d in applications.filter(applied_date__gte=since).values_list(
            "applied_date", flat=True
        ):
            week_start = d - timedelta(days=d.weekday())
            weekly[str(week_start)] = weekly.get(str(week_start), 0) + 1

        # Average days from applying to the first move to "interview"
        history = StatusHistory.objects.filter(
            application__job__user=request.user,
            new_status="interview",
        ).select_related("application")
        days = [
            (h.changed_at.date() - h.application.applied_date).days
            for h in history
        ]
        avg_days = round(sum(days) / len(days), 1) if days else None

        return Response(
            {
                "total_applications": total,
                "by_status": status_counts,
                "response_rate_percent": response_rate,
                "applications_per_week": dict(sorted(weekly.items())),
                "avg_days_to_interview": avg_days,
            }
        )



class FollowUpView(APIView):
    def get(self, request):
        try:
            days = int(request.query_params.get("days", 7))
        except ValueError:
            return Response({"detail": "days must be a number."}, status=400)

        items = get_followups(user=request.user, days=days)
        for item in items:
            item.pop("user_id")
        return Response({"days": days, "count": len(items), "followups": items})