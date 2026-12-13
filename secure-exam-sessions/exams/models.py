from django.conf import settings
from django.db import models
from django.utils import timezone


class Exam(models.Model):
    title = models.CharField(max_length=200)
    course_code = models.CharField(max_length=20)
    duration_minutes = models.PositiveIntegerField(default=30)
    is_open = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.course_code} – {self.title}"


class Question(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="questions")
    text = models.TextField()
    option_a = models.CharField(max_length=200)
    option_b = models.CharField(max_length=200)
    option_c = models.CharField(max_length=200)
    option_d = models.CharField(max_length=200)
    correct = models.CharField(max_length=1, choices=[(c, c.upper()) for c in "abcd"])

    def options(self):
        return [("a", self.option_a), ("b", self.option_b), ("c", self.option_c), ("d", self.option_d)]

    def __str__(self):
        return self.text[:60]


class ExamAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="attempts")
    # The session that started the attempt. An attempt can only be continued
    # from that same session, so a second device cannot submit answers.
    session_key = models.CharField(max_length=40)
    started_at = models.DateTimeField(default=timezone.now)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.PositiveIntegerField(null=True, blank=True)
    focus_lost_count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "exam"], name="one_attempt_per_exam"),
        ]

    @property
    def deadline(self):
        return self.started_at + timezone.timedelta(minutes=self.exam.duration_minutes)

    @property
    def is_overdue(self):
        return timezone.now() > self.deadline

    def __str__(self):
        return f"{self.user} – {self.exam}"
