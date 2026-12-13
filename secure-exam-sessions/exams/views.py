from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from security import policy
from security.models import SecurityEvent

from .models import Exam, ExamAttempt


@login_required
def home(request):
    attempts = {a.exam_id: a for a in ExamAttempt.objects.filter(user=request.user)}
    exams = [(e, attempts.get(e.id)) for e in Exam.objects.filter(is_open=True)]
    return render(request, "exams/home.html", {"exams": exams})


def _attempt_for_this_session(request, attempt):
    """An attempt may only be continued from the session that started it."""
    if attempt.session_key != request.session.session_key:
        policy.log_event(
            SecurityEvent.Kind.SESSION_REVOKED, request,
            detail=f"Attempt {attempt.pk} accessed from a different session",
        )
        return False
    return True


@login_required
def take_exam(request, exam_id):
    exam = get_object_or_404(Exam, pk=exam_id, is_open=True)
    attempt, created = ExamAttempt.objects.get_or_create(
        user=request.user, exam=exam,
        defaults={"session_key": request.session.session_key},
    )
    if attempt.submitted_at:
        messages.info(request, "You have already submitted this exam.")
        return redirect("exams:home")
    if not _attempt_for_this_session(request, attempt):
        return HttpResponseForbidden("This exam was started in another session.")

    if request.method == "POST" or attempt.is_overdue:
        score = 0
        for q in exam.questions.all():
            if request.POST.get(f"q{q.pk}") == q.correct:
                score += 1
        attempt.score = score
        attempt.submitted_at = timezone.now()
        attempt.save()
        messages.success(request, f"Submitted. Score: {score}/{exam.questions.count()}")
        return redirect("exams:home")

    return render(request, "exams/take_exam.html", {
        "exam": exam,
        "attempt": attempt,
        "questions": exam.questions.all(),
        "seconds_left": max(0, int((attempt.deadline - timezone.now()).total_seconds())),
    })


@login_required
@require_POST
def focus_lost(request, attempt_id):
    """Called by the exam page's JavaScript when the student leaves the tab."""
    attempt = get_object_or_404(ExamAttempt, pk=attempt_id, user=request.user)
    if attempt.submitted_at or not _attempt_for_this_session(request, attempt):
        return JsonResponse({"ok": False}, status=403)
    attempt.focus_lost_count += 1
    attempt.save(update_fields=["focus_lost_count"])
    policy.log_event(SecurityEvent.Kind.FOCUS_LOST, request, detail=f"{attempt.exam.course_code}")
    return JsonResponse({"ok": True, "count": attempt.focus_lost_count})
