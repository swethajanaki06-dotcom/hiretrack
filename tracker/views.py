from rest_framework import generics, viewsets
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
    queryset = Company.objects.all()
    serializer_class = CompanySerializer


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer

    def get_queryset(self):
        # Only the logged-in user's jobs
        return Job.objects.filter(user=self.request.user).select_related("company")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ApplicationViewSet(viewsets.ModelViewSet):
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        return Application.objects.filter(
            job__user=self.request.user
        ).select_related("job")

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