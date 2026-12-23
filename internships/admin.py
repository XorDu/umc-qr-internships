from django.contrib import admin

from internships.models import (
    CourseCertification,
    ExperienceRecord,
    QRVerificationToken,
    StudentProfile,
    VerificationAuditLog,
)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        "student_code",
        "full_name",
        "career",
        "semester",
        "availability_status",
        "medical_clearance_status",
    )
    search_fields = ("student_code", "full_name", "career")
    list_filter = ("availability_status", "medical_clearance_status", "career")


@admin.register(CourseCertification)
class CourseCertificationAdmin(admin.ModelAdmin):
    list_display = ("title", "institution", "student", "issued_date", "hours")
    search_fields = ("title", "institution", "student__student_code")


@admin.register(ExperienceRecord)
class ExperienceRecordAdmin(admin.ModelAdmin):
    list_display = ("role", "organization", "student", "start_date", "end_date")
    search_fields = ("role", "organization", "student__student_code")


@admin.register(QRVerificationToken)
class QRVerificationTokenAdmin(admin.ModelAdmin):
    list_display = (
        "token_id",
        "student",
        "expires_at",
        "is_revoked",
        "verification_count",
    )
    list_filter = ("is_revoked",)


@admin.register(VerificationAuditLog)
class VerificationAuditLogAdmin(admin.ModelAdmin):
    list_display = ("token_id_attempted", "result", "company_name", "verified_at")
    list_filter = ("result",)
    readonly_fields = (
        "token",
        "token_id_attempted",
        "verified_at",
        "company_name",
        "requester_ip",
        "user_agent",
        "result",
    )
