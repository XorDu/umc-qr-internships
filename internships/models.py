"""Domain models for UMC QR internship dossier verification."""

from __future__ import annotations

import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class StudentProfile(models.Model):
    class AvailabilityStatus(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        IN_PROCESS = "IN_PROCESS", "In Process"
        PLACED = "PLACED", "Placed"

    class MedicalClearanceStatus(models.TextChoices):
        CLEARED = "CLEARED", "Cleared"
        PENDING = "PENDING", "Pending"
        RESTRICTED = "RESTRICTED", "Restricted"

    student_code = models.CharField(max_length=32, unique=True, db_index=True)
    full_name = models.CharField(max_length=160)
    career = models.CharField(max_length=120)
    semester = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    gpa = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(20)],
    )
    email = models.EmailField()
    availability_status = models.CharField(
        max_length=20,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.AVAILABLE,
        db_index=True,
    )
    summary = models.TextField(blank=True)
    medical_clearance_status = models.CharField(
        max_length=20,
        choices=MedicalClearanceStatus.choices,
        default=MedicalClearanceStatus.PENDING,
        db_index=True,
    )
    medical_clearance_date = models.DateField(null=True, blank=True)
    medical_notes_public = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["student_code"]
        indexes = [
            models.Index(fields=["career", "availability_status"]),
            models.Index(fields=["medical_clearance_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.student_code} - {self.full_name}"


class CourseCertification(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="courses",
    )
    title = models.CharField(max_length=180)
    institution = models.CharField(max_length=160)
    issued_date = models.DateField()
    credential_id = models.CharField(max_length=120, blank=True)
    hours = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-issued_date", "id"]
        indexes = [
            models.Index(fields=["student", "issued_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.institution})"


class ExperienceRecord(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="experiences",
    )
    organization = models.CharField(max_length=160)
    role = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    summary = models.TextField(blank=True)

    class Meta:
        ordering = ["-start_date", "id"]
        indexes = [
            models.Index(fields=["student", "start_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.role} at {self.organization}"


class QRVerificationToken(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="qr_tokens",
    )
    token_id = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True, editable=False)
    signature = models.CharField(max_length=64)
    expires_at = models.DateTimeField(db_index=True)
    is_revoked = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_verified_at = models.DateTimeField(null=True, blank=True)
    verification_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["student", "is_revoked", "expires_at"]),
        ]

    def __str__(self) -> str:
        return f"QR {self.token_id} ({self.student.student_code})"


class VerificationAuditLog(models.Model):
    class Result(models.TextChoices):
        VALID = "VALID", "Valid"
        EXPIRED = "EXPIRED", "Expired"
        REVOKED = "REVOKED", "Revoked"
        INVALID_SIGNATURE = "INVALID_SIGNATURE", "Invalid Signature"
        NOT_FOUND = "NOT_FOUND", "Not Found"

    token = models.ForeignKey(
        QRVerificationToken,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    token_id_attempted = models.CharField(max_length=64, db_index=True)
    verified_at = models.DateTimeField(auto_now_add=True, db_index=True)
    company_name = models.CharField(max_length=160, blank=True)
    requester_ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    result = models.CharField(
        max_length=24,
        choices=Result.choices,
        db_index=True,
    )

    class Meta:
        ordering = ["-verified_at"]
        indexes = [
            models.Index(fields=["result", "verified_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.token_id_attempted} -> {self.result}"
