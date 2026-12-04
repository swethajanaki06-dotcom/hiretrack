from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    AnalyticsView,
    ApplicationViewSet,
    CompanyViewSet,
    FollowUpView,
    JobViewSet,
    RegisterView,
    ResumeViewSet,
)

router = DefaultRouter()
router.register("companies", CompanyViewSet, basename="company")
router.register("jobs", JobViewSet, basename="job")
router.register("applications", ApplicationViewSet, basename="application")
router.register("resumes", ResumeViewSet, basename="resume")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", TokenObtainPairView.as_view(), name="login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("analytics/", AnalyticsView.as_view(), name="analytics"),
    path("followups/", FollowUpView.as_view(), name="followups"),
    path("", include(router.urls)),
]