"""Idempotent management command to seed UMC demo internship dossiers."""

from __future__ import annotations

from datetime import date

from django.core.management.base import BaseCommand

from internships.models import (
    CourseCertification,
    ExperienceRecord,
    QRVerificationToken,
    StudentProfile,
)
from internships.services import issue_qr_token


class Command(BaseCommand):
    help = "Seed idempotent demo student dossiers, courses, experiences, and a signed QR token."

    def handle(self, *args, **options) -> None:
        student, created = StudentProfile.objects.get_or_create(
            student_code="UMC-2026-DEMO",
            defaults={
                "full_name": "Leonardo Conde",
                "career": "Ingenieria Informatica",
                "semester": 9,
                "gpa": "18.75",
                "email": "leonardo.conde@umc.edu.ve",
                "availability_status": StudentProfile.AvailabilityStatus.AVAILABLE,
                "summary": (
                    "Especialista en arquitectura backend Django/FastAPI, "
                    "bases de datos relacionales y algoritmos estadisticos."
                ),
                "medical_clearance_status": StudentProfile.MedicalClearanceStatus.CLEARED,
                "medical_clearance_date": date(2026, 12, 1),
                "medical_notes_public": "Solvencia medica vigente para pasantias.",
            },
        )

        CourseCertification.objects.get_or_create(
            student=student,
            title="Python, Estadistica y Machine Learning",
            institution="Samsung Innovation Campus",
            defaults={
                "issued_date": date(2024, 11, 20),
                "credential_id": "SIC-2024-VE-0142",
                "hours": 160,
            },
        )

        ExperienceRecord.objects.get_or_create(
            student=student,
            organization="FUNDACREDESA",
            role="Desarrollador Full-Stack",
            defaults={
                "start_date": date(2025, 3, 1),
                "end_date": date(2025, 11, 30),
                "summary": "Sistema clinico ambulatorio con Flask, SQLAlchemy y ReportLab.",
            },
        )

        active_token = (
            QRVerificationToken.objects.filter(student=student, is_revoked=False)
            .order_by("-created_at")
            .first()
        )
        if active_token is None:
            active_token = issue_qr_token(student, valid_days=60)

        state = "created" if created else "existing"
        self.stdout.write(
            self.style.SUCCESS(
                f"Demo student {student.student_code} ({state}) | "
                f"token={active_token.token_id} sig={active_token.signature}"
            )
        )
