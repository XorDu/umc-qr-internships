"""URL routing for internships API and public verification views."""

from django.urls import path

from internships.views import (
    AuditLogListView,
    CourseListCreateView,
    ExperienceListCreateView,
    IssueQRTokenView,
    PublicVerifyAPIView,
    QRTokenSVGView,
    RevokeQRTokenView,
    StudentDetailView,
    StudentListCreateView,
    health_view,
    public_verify_html_view,
)

urlpatterns = [
    path("health/", health_view, name="health"),
    path("verify/<uuid:token_id>/", public_verify_html_view, name="public-verify-html"),
    path("api/v1/students/", StudentListCreateView.as_view(), name="student-list-create"),
    path("api/v1/students/<int:pk>/", StudentDetailView.as_view(), name="student-detail"),
    path("api/v1/courses/", CourseListCreateView.as_view(), name="course-list-create"),
    path("api/v1/experiences/", ExperienceListCreateView.as_view(), name="experience-list-create"),
    path(
        "api/v1/students/<int:student_id>/qr-tokens/",
        IssueQRTokenView.as_view(),
        name="issue-qr-token",
    ),
    path(
        "api/v1/qr-tokens/<uuid:token_id>/revoke/",
        RevokeQRTokenView.as_view(),
        name="revoke-qr-token",
    ),
    path(
        "api/v1/qr-tokens/<uuid:token_id>/qr.svg",
        QRTokenSVGView.as_view(),
        name="qr-token-svg",
    ),
    path("api/v1/verify/<uuid:token_id>/", PublicVerifyAPIView.as_view(), name="public-verify-api"),
    path("api/v1/audit-logs/", AuditLogListView.as_view(), name="audit-log-list"),
]
