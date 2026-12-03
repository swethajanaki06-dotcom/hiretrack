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
from .skills import extract_text, find_skills, match_skills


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