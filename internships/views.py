"""REST API and public HTML views for UMC QR internship dossier verification."""

from __future__ import annotations

from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from internships.models import (
    CourseCertification,
    ExperienceRecord,
    QRVerificationToken,
    StudentProfile,
    VerificationAuditLog,
)
from internships.serializers import (
    CourseCertificationSerializer,
    ExperienceRecordSerializer,
    IssueQRTokenInputSerializer,
    PublicDossierSerializer,
    QRVerificationTokenSerializer,
    StudentProfileSerializer,
    VerificationAuditLogSerializer,
)
from internships.services import (
    issue_qr_token,
    render_qr_svg,
    verify_dossier_token,
    verify_token_signature,
)


def _client_ip(request) -> str | None:
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def health_view(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    return JsonResponse({"status": "ok", "database": "connected"})


class StudentListCreateView(generics.ListCreateAPIView):
    queryset = StudentProfile.objects.prefetch_related("courses", "experiences").all()
    serializer_class = StudentProfileSerializer
    permission_classes = [permissions.IsAdminUser]


class StudentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = StudentProfile.objects.prefetch_related("courses", "experiences").all()
    serializer_class = StudentProfileSerializer
    permission_classes = [permissions.IsAdminUser]


class CourseListCreateView(generics.ListCreateAPIView):
    queryset = CourseCertification.objects.all()
    serializer_class = CourseCertificationSerializer
    permission_classes = [permissions.IsAdminUser]


class ExperienceListCreateView(generics.ListCreateAPIView):
    queryset = ExperienceRecord.objects.all()
    serializer_class = ExperienceRecordSerializer
    permission_classes = [permissions.IsAdminUser]


class IssueQRTokenView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, student_id: int):
        student = get_object_or_404(StudentProfile, pk=student_id)
        inp = IssueQRTokenInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        token = issue_qr_token(student, valid_days=inp.validated_data["valid_days"])
        verify_path = reverse("public-verify-html", kwargs={"token_id": token.token_id})
        verify_url = request.build_absolute_uri(f"{verify_path}?sig={token.signature}")
        svg_path = reverse("qr-token-svg", kwargs={"token_id": token.token_id})
        svg_url = request.build_absolute_uri(f"{svg_path}?sig={token.signature}")

        data = QRVerificationTokenSerializer(token).data
        data["verification_url"] = verify_url
        data["qr_svg_url"] = svg_url
        return Response(data, status=status.HTTP_201_CREATED)


class RevokeQRTokenView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, token_id):
        token = get_object_or_404(QRVerificationToken, token_id=token_id)
        token.is_revoked = True
        token.save(update_fields=["is_revoked"])
        return Response(QRVerificationTokenSerializer(token).data, status=status.HTTP_200_OK)


class AuditLogListView(generics.ListAPIView):
    queryset = VerificationAuditLog.objects.all()
    serializer_class = VerificationAuditLogSerializer
    permission_classes = [permissions.IsAdminUser]


class PublicVerifyAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, token_id):
        sig = request.query_params.get("sig", "")
        company = request.query_params.get("company", "")
        result, http_status, token = verify_dossier_token(
            token_id_raw=str(token_id),
            provided_sig=sig,
            company_name=company,
            requester_ip=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )

        if result != VerificationAuditLog.Result.VALID or token is None:
            return Response(
                {
                    "valid": False,
                    "error": result,
                    "token_id": str(token_id),
                },
                status=http_status,
            )

        dossier = PublicDossierSerializer(token.student).data
        return Response(
            {
                "valid": True,
                "result": result,
                "token_id": str(token.token_id),
                "expires_at": token.expires_at,
                "verification_count": token.verification_count,
                "dossier": dossier,
            },
            status=status.HTTP_200_OK,
        )


class QRTokenSVGView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, token_id):
        token = get_object_or_404(QRVerificationToken, token_id=token_id)
        sig = request.query_params.get("sig", "")
        if not verify_token_signature(token, sig):
            return HttpResponse("Invalid signature", status=403, content_type="text/plain")
        verify_path = reverse("public-verify-html", kwargs={"token_id": token.token_id})
        verify_url = request.build_absolute_uri(f"{verify_path}?sig={token.signature}")
        svg_bytes = render_qr_svg(verify_url)
        return HttpResponse(svg_bytes, content_type="image/svg+xml")


def public_verify_html_view(request, token_id):
    sig = request.GET.get("sig", "")
    company = request.GET.get("company", "")
    result, http_status, token = verify_dossier_token(
        token_id_raw=str(token_id),
        provided_sig=sig,
        company_name=company,
        requester_ip=_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )

    context = {
        "valid": result == VerificationAuditLog.Result.VALID and token is not None,
        "result": result,
        "token": token,
        "student": token.student if token is not None else None,
        "courses": token.student.courses.all() if token is not None else [],
        "experiences": token.student.experiences.all() if token is not None else [],
    }
    return render(request, "internships/verify.html", context, status=http_status)
