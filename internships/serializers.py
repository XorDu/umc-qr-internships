"""DRF serializers for coordinator management and public dossier verification."""

from __future__ import annotations

from rest_framework import serializers

from internships.models import (
    CourseCertification,
    ExperienceRecord,
    QRVerificationToken,
    StudentProfile,
    VerificationAuditLog,
)


class CourseCertificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseCertification
        fields = [
            "id",
            "student",
            "title",
            "institution",
            "issued_date",
            "credential_id",
            "hours",
        ]
        read_only_fields = ["id"]


class ExperienceRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExperienceRecord
        fields = [
            "id",
            "student",
            "organization",
            "role",
            "start_date",
            "end_date",
            "summary",
        ]
        read_only_fields = ["id"]


class StudentProfileSerializer(serializers.ModelSerializer):
    courses = CourseCertificationSerializer(many=True, read_only=True)
    experiences = ExperienceRecordSerializer(many=True, read_only=True)

    class Meta:
        model = StudentProfile
        fields = [
            "id",
            "student_code",
            "full_name",
            "career",
            "semester",
            "gpa",
            "email",
            "availability_status",
            "summary",
            "medical_clearance_status",
            "medical_clearance_date",
            "medical_notes_public",
            "courses",
            "experiences",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PublicDossierSerializer(serializers.ModelSerializer):
    """Public dossier projection exposed to verifying companies."""

    courses = CourseCertificationSerializer(many=True, read_only=True)
    experiences = ExperienceRecordSerializer(many=True, read_only=True)

    class Meta:
        model = StudentProfile
        fields = [
            "student_code",
            "full_name",
            "career",
            "semester",
            "gpa",
            "availability_status",
            "summary",
            "medical_clearance_status",
            "medical_clearance_date",
            "medical_notes_public",
            "courses",
            "experiences",
        ]


class QRVerificationTokenSerializer(serializers.ModelSerializer):
    student_code = serializers.CharField(source="student.student_code", read_only=True)

    class Meta:
        model = QRVerificationToken
        fields = [
            "id",
            "token_id",
            "student",
            "student_code",
            "signature",
            "expires_at",
            "is_revoked",
            "created_at",
            "last_verified_at",
            "verification_count",
        ]
        read_only_fields = fields


class IssueQRTokenInputSerializer(serializers.Serializer):
    valid_days = serializers.IntegerField(default=30, min_value=1, max_value=365)


class VerificationAuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = VerificationAuditLog
        fields = [
            "id",
            "token",
            "token_id_attempted",
            "verified_at",
            "company_name",
            "requester_ip",
            "user_agent",
            "result",
        ]
        read_only_fields = fields
