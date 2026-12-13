from django.contrib import admin

from .models import Exam, ExamAttempt, Question


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 1


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ("course_code", "title", "duration_minutes", "is_open")
    inlines = [QuestionInline]


@admin.register(ExamAttempt)
class ExamAttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "exam", "started_at", "submitted_at", "score", "focus_lost_count")
    list_filter = ("exam",)
