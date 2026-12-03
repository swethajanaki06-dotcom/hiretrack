from rest_framework import filters, generics, viewsets
from rest_framework.permissions import AllowAny

from .models import Application, Company, Job, StatusHistory
from .serializers import (
    ApplicationSerializer,
    CompanySerializer,
    JobSerializer,
    RegisterSerializer,
)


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

        # Filters from the URL, e.g. ?status=interview&applied_after=2026-12-01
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
        # Log every status change in StatusHistory
        old_status = serializer.instance.status
        application = serializer.save()
        if old_status != application.status:
            StatusHistory.objects.create(
                application=application,
                old_status=old_status,
                new_status=application.status,
            )