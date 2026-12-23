"""Cryptographic signing, QR SVG rendering, and atomic dossier verification services."""

from __future__ import annotations

import hashlib
import hmac
import io
import uuid
from datetime import timedelta

import segno
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from internships.models import QRVerificationToken, StudentProfile, VerificationAuditLog


def compute_token_signature(token_id: uuid.UUID | str, student_id: int) -> str:
    """Compute HMAC-SHA256 hex digest binding token_id and student_id."""
    secret = settings.QR_HMAC_SECRET.encode("utf-8")
    message = f"{token_id}:{student_id}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_token_signature(token: QRVerificationToken, provided_sig: str) -> bool:
    """Constant-time verification of the provided HMAC-SHA256 hex signature."""
    if not provided_sig:
        return False
    expected = compute_token_signature(token.token_id, token.student_id)
    return hmac.compare_digest(expected, provided_sig.strip())


def issue_qr_token(student: StudentProfile, valid_days: int = 30) -> QRVerificationToken:
    """Create and persist a signed QR verification token for a student."""
    if valid_days < 1 or valid_days > 365:
        raise ValueError("valid_days must be between 1 and 365.")
    token_id = uuid.uuid4()
    signature = compute_token_signature(token_id, student.id)
    expires_at = timezone.now() + timedelta(days=valid_days)
    return QRVerificationToken.objects.create(
        student=student,
        token_id=token_id,
        signature=signature,
        expires_at=expires_at,
    )


def render_qr_svg(verification_url: str, scale: int = 5) -> bytes:
    """Render a crisp SVG QR code encoding the verification URL."""
    qr = segno.make(verification_url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=scale, xmldecl=True, dark="#0f172a", light="#ffffff")
    return buf.getvalue()


def verify_dossier_token(
    token_id_raw: str,
    provided_sig: str,
    company_name: str = "",
    requester_ip: str | None = None,
    user_agent: str = "",
) -> tuple[str, int, QRVerificationToken | None]:
    """
    Validate a QR token atomically and record a VerificationAuditLog entry.

    Returns (result_code, http_status, token_or_none).
    """
    try:
        parsed_uuid = uuid.UUID(str(token_id_raw))
    except (ValueError, TypeError):
        VerificationAuditLog.objects.create(
            token=None,
            token_id_attempted=str(token_id_raw)[:64],
            company_name=company_name[:160],
            requester_ip=requester_ip,
            user_agent=user_agent[:255],
            result=VerificationAuditLog.Result.NOT_FOUND,
        )
        return VerificationAuditLog.Result.NOT_FOUND, 404, None

    with transaction.atomic():
        token = (
            QRVerificationToken.objects.select_for_update()
            .select_related("student")
            .filter(token_id=parsed_uuid)
            .first()
        )

        if token is None:
            VerificationAuditLog.objects.create(
                token=None,
                token_id_attempted=str(parsed_uuid),
                company_name=company_name[:160],
                requester_ip=requester_ip,
                user_agent=user_agent[:255],
                result=VerificationAuditLog.Result.NOT_FOUND,
            )
            return VerificationAuditLog.Result.NOT_FOUND, 404, None

        if not verify_token_signature(token, provided_sig):
            VerificationAuditLog.objects.create(
                token=token,
                token_id_attempted=str(parsed_uuid),
                company_name=company_name[:160],
                requester_ip=requester_ip,
                user_agent=user_agent[:255],
                result=VerificationAuditLog.Result.INVALID_SIGNATURE,
            )
            return VerificationAuditLog.Result.INVALID_SIGNATURE, 403, token

        if token.is_revoked:
            VerificationAuditLog.objects.create(
                token=token,
                token_id_attempted=str(parsed_uuid),
                company_name=company_name[:160],
                requester_ip=requester_ip,
                user_agent=user_agent[:255],
                result=VerificationAuditLog.Result.REVOKED,
            )
            return VerificationAuditLog.Result.REVOKED, 410, token

        if timezone.now() >= token.expires_at:
            VerificationAuditLog.objects.create(
                token=token,
                token_id_attempted=str(parsed_uuid),
                company_name=company_name[:160],
                requester_ip=requester_ip,
                user_agent=user_agent[:255],
                result=VerificationAuditLog.Result.EXPIRED,
            )
            return VerificationAuditLog.Result.EXPIRED, 410, token

        now = timezone.now()
        QRVerificationToken.objects.filter(pk=token.pk).update(
            verification_count=F("verification_count") + 1,
            last_verified_at=now,
        )
        token.refresh_from_db()

        VerificationAuditLog.objects.create(
            token=token,
            token_id_attempted=str(parsed_uuid),
            company_name=company_name[:160],
            requester_ip=requester_ip,
            user_agent=user_agent[:255],
            result=VerificationAuditLog.Result.VALID,
        )
        return VerificationAuditLog.Result.VALID, 200, token
