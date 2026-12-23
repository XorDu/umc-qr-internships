import uuid
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from internships.models import QRVerificationToken, StudentProfile, VerificationAuditLog
from internships.services import compute_token_signature, issue_qr_token

User = get_user_model()


@pytest.fixture()
def staff_user(db):
    return User.objects.create_user(
        username="coord_umc",
        password="StrongPassword123!",
        is_staff=True,
    )


@pytest.fixture()
def regular_user(db):
    return User.objects.create_user(
        username="viewer_umc",
        password="StrongPassword123!",
        is_staff=False,
    )


@pytest.fixture()
def student(db):
    return StudentProfile.objects.create(
        student_code="UMC-2026-001",
        full_name="Leonardo Conde",
        career="Ingenieria Informatica",
        semester=9,
        gpa="18.50",
        email="leonardo@example.edu",
        availability_status=StudentProfile.AvailabilityStatus.AVAILABLE,
        summary="Backend & ML specialist.",
        medical_clearance_status=StudentProfile.MedicalClearanceStatus.CLEARED,
        medical_clearance_date=date(2026, 12, 1),
        medical_notes_public="Apto para actividades operativas.",
    )


def test_health_endpoint(db, client):
    resp = client.get("/health/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "connected"}


def test_coordinator_endpoints_require_authentication(db):
    api = APIClient()
    resp = api.get("/api/v1/students/")
    assert resp.status_code in (401, 403)


def test_coordinator_endpoints_reject_non_staff_user(regular_user):
    api = APIClient()
    api.force_authenticate(user=regular_user)
    assert api.get("/api/v1/students/").status_code == 403
    assert api.get("/api/v1/audit-logs/").status_code == 403


def test_student_crud_and_nested_records(staff_user):
    api = APIClient()
    api.force_authenticate(user=staff_user)

    create_resp = api.post(
        "/api/v1/students/",
        {
            "student_code": "UMC-2026-099",
            "full_name": "Ana Torres",
            "career": "Ingenieria Maritima",
            "semester": 8,
            "gpa": "17.80",
            "email": "ana@example.edu",
            "availability_status": "AVAILABLE",
            "medical_clearance_status": "CLEARED",
        },
        format="json",
    )
    assert create_resp.status_code == 201
    sid = create_resp.json()["id"]

    c_resp = api.post(
        "/api/v1/courses/",
        {
            "student": sid,
            "title": "Python & Statistics",
            "institution": "Samsung Innovation Campus",
            "issued_date": "2024-11-15",
            "hours": 120,
        },
        format="json",
    )
    assert c_resp.status_code == 201

    e_resp = api.post(
        "/api/v1/experiences/",
        {
            "student": sid,
            "organization": "UMC Lab",
            "role": "Research Assistant",
            "start_date": "2025-02-01",
            "summary": "Data pipeline automation.",
        },
        format="json",
    )
    assert e_resp.status_code == 201

    detail = api.get(f"/api/v1/students/{sid}/")
    assert detail.status_code == 200
    data = detail.json()
    assert len(data["courses"]) == 1
    assert len(data["experiences"]) == 1


def test_issue_qr_token_and_valid_verification(staff_user, student):
    api = APIClient()
    api.force_authenticate(user=staff_user)

    issue_resp = api.post(
        f"/api/v1/students/{student.id}/qr-tokens/",
        {"valid_days": 15},
        format="json",
    )
    assert issue_resp.status_code == 201
    issued = issue_resp.json()
    token_id = issued["token_id"]
    sig = issued["signature"]

    anon = APIClient()
    verify_resp = anon.get(f"/api/v1/verify/{token_id}/?sig={sig}&company=Naviera%20SA")
    assert verify_resp.status_code == 200
    payload = verify_resp.json()
    assert payload["valid"] is True
    assert payload["verification_count"] == 1
    assert payload["dossier"]["student_code"] == student.student_code
    assert payload["dossier"]["medical_clearance_status"] == "CLEARED"

    log = VerificationAuditLog.objects.filter(token_id_attempted=token_id).first()
    assert log is not None
    assert log.result == VerificationAuditLog.Result.VALID
    assert log.company_name == "Naviera SA"


def test_tampered_signature_rejected_and_logged(student):
    token = issue_qr_token(student, valid_days=30)
    anon = APIClient()
    bad_sig = "0" * 64
    resp = anon.get(f"/api/v1/verify/{token.token_id}/?sig={bad_sig}")
    assert resp.status_code == 403
    assert resp.json()["error"] == VerificationAuditLog.Result.INVALID_SIGNATURE

    log = VerificationAuditLog.objects.filter(token=token).first()
    assert log is not None
    assert log.result == VerificationAuditLog.Result.INVALID_SIGNATURE


def test_expired_token_rejected_with_410(student):
    token_id = uuid.uuid4()
    sig = compute_token_signature(token_id, student.id)
    token = QRVerificationToken.objects.create(
        student=student,
        token_id=token_id,
        signature=sig,
        expires_at=timezone.now() - timedelta(minutes=5),
    )

    anon = APIClient()
    resp = anon.get(f"/api/v1/verify/{token.token_id}/?sig={sig}")
    assert resp.status_code == 410
    assert resp.json()["error"] == VerificationAuditLog.Result.EXPIRED


def test_revoked_token_rejected_with_410(staff_user, student):
    token = issue_qr_token(student, valid_days=30)
    api = APIClient()
    api.force_authenticate(user=staff_user)

    revoke_resp = api.post(f"/api/v1/qr-tokens/{token.token_id}/revoke/")
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["is_revoked"] is True

    anon = APIClient()
    resp = anon.get(f"/api/v1/verify/{token.token_id}/?sig={token.signature}")
    assert resp.status_code == 410
    assert resp.json()["error"] == VerificationAuditLog.Result.REVOKED


def test_unknown_token_returns_404_and_logs(db):
    unknown_id = uuid.uuid4()
    anon = APIClient()
    resp = anon.get(f"/api/v1/verify/{unknown_id}/?sig=abc")
    assert resp.status_code == 404
    assert resp.json()["error"] == VerificationAuditLog.Result.NOT_FOUND

    log = VerificationAuditLog.objects.filter(token_id_attempted=str(unknown_id)).first()
    assert log is not None
    assert log.result == VerificationAuditLog.Result.NOT_FOUND


def test_qr_svg_endpoint_valid_and_invalid_sig(student):
    token = issue_qr_token(student, valid_days=30)
    anon = APIClient()

    ok_resp = anon.get(f"/api/v1/qr-tokens/{token.token_id}/qr.svg?sig={token.signature}")
    assert ok_resp.status_code == 200
    assert ok_resp["Content-Type"].startswith("image/svg+xml")
    assert b"<svg" in ok_resp.content

    bad_resp = anon.get(f"/api/v1/qr-tokens/{token.token_id}/qr.svg?sig=tampered")
    assert bad_resp.status_code == 403


def test_public_html_dossier_view(student, client):
    token = issue_qr_token(student, valid_days=30)
    ok_resp = client.get(f"/verify/{token.token_id}/?sig={token.signature}")
    assert ok_resp.status_code == 200
    assert b"Leonardo Conde" in ok_resp.content
    assert b"VERIFICADO" in ok_resp.content

    bad_resp = client.get(f"/verify/{token.token_id}/?sig=wrong")
    assert bad_resp.status_code == 403
    assert b"NO VALIDO" in bad_resp.content


def test_audit_log_list_endpoint(staff_user, student):
    token = issue_qr_token(student, valid_days=30)
    anon = APIClient()
    anon.get(f"/api/v1/verify/{token.token_id}/?sig={token.signature}")

    api = APIClient()
    api.force_authenticate(user=staff_user)
    logs_resp = api.get("/api/v1/audit-logs/")
    assert logs_resp.status_code == 200
    assert len(logs_resp.json()) >= 1


def test_student_update_and_delete(staff_user, student):
    api = APIClient()
    api.force_authenticate(user=staff_user)
    patch_resp = api.patch(
        f"/api/v1/students/{student.id}/",
        {"availability_status": "IN_PROCESS"},
        format="json",
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["availability_status"] == "IN_PROCESS"

    del_resp = api.delete(f"/api/v1/students/{student.id}/")
    assert del_resp.status_code == 204
    assert not StudentProfile.objects.filter(pk=student.id).exists()


def test_issue_qr_token_invalid_days_returns_400(staff_user, student):
    api = APIClient()
    api.force_authenticate(user=staff_user)
    resp = api.post(
        f"/api/v1/students/{student.id}/qr-tokens/",
        {"valid_days": 0},
        format="json",
    )
    assert resp.status_code == 400


def test_multiple_verifications_increment_count_atomically(student):
    token = issue_qr_token(student, valid_days=10)
    anon = APIClient()
    for expected_count in (1, 2, 3):
        resp = anon.get(f"/api/v1/verify/{token.token_id}/?sig={token.signature}")
        assert resp.status_code == 200
        assert resp.json()["verification_count"] == expected_count


def test_non_uuid_token_in_service_logs_not_found(db):
    from internships.services import verify_dossier_token

    result, status_code, token = verify_dossier_token("not-a-uuid", "sig")
    assert result == VerificationAuditLog.Result.NOT_FOUND
    assert status_code == 404
    assert token is None


def test_seed_demo_data_command_is_idempotent(db):
    from django.core.management import call_command

    call_command("seed_demo_data")
    call_command("seed_demo_data")

    assert StudentProfile.objects.filter(student_code="UMC-2026-DEMO").count() == 1
    student = StudentProfile.objects.get(student_code="UMC-2026-DEMO")
    assert student.courses.count() == 1
    assert student.experiences.count() == 1
    assert student.qr_tokens.filter(is_revoked=False).count() == 1


