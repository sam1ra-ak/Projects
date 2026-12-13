"""
python manage.py seed_demo

Creates a staff account, ten students, two exams and two weeks of
realistic-looking security events so the dashboard has something to show.
Safe to run more than once (it wipes previous demo events first).
"""
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from exams.models import Exam, ExamAttempt, Question
from security.models import ActiveSession, SecurityEvent

DEMO_PASSWORD = "ExamDemo#2026"

QUESTIONS = {
    "CS201": [
        ("Which HTTP header carries the session cookie back to the server?", "Cookie", "Set-Cookie", "Authorization", "Referer", "a"),
        ("What does the HttpOnly flag on a cookie prevent?", "Sending over HTTP", "Reading it from JavaScript", "Cross-site requests", "Expiry", "b"),
        ("Rotating the session ID at login defends against…", "SQL injection", "Session fixation", "XSS", "DDoS", "b"),
        ("SameSite=Strict mainly mitigates…", "CSRF", "Brute force", "Clickjacking", "Phishing", "a"),
    ],
    "CS305": [
        ("Which Django setting makes the session cookie HTTPS-only?", "SESSION_COOKIE_HTTPONLY", "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_SSL_REDIRECT", "b"),
        ("Where does Django's db session backend store session data?", "In the cookie", "In the database", "In memory only", "In the URL", "b"),
        ("A OneToOne link from ActiveSession to User guarantees…", "One session per user", "One user per IP", "Unique passwords", "Faster logins", "a"),
    ],
}


class Command(BaseCommand):
    help = "Load demo users, exams and security events for the dashboard."

    def handle(self, *args, **opts):
        random.seed(7)
        User = get_user_model()

        staff, _ = User.objects.get_or_create(username="invigilator", defaults={"is_staff": True, "is_superuser": True})
        staff.is_staff = staff.is_superuser = True
        staff.set_password(DEMO_PASSWORD)
        staff.save()

        students = []
        for i in range(1, 11):
            u, _ = User.objects.get_or_create(username=f"student{i:02d}")
            u.set_password(DEMO_PASSWORD)
            u.save()
            students.append(u)

        titles = {"CS201": "Web Security Fundamentals – Quiz 3", "CS305": "Secure Web Frameworks – Midterm"}
        for code, qs in QUESTIONS.items():
            exam, created = Exam.objects.get_or_create(course_code=code, defaults={"title": titles[code], "duration_minutes": 20})
            if created:
                for text, a, b, c, d, ok in qs:
                    Question.objects.create(exam=exam, text=text, option_a=a, option_b=b, option_c=c, option_d=d, correct=ok)

        # Wipe old demo data
        SecurityEvent.objects.all().delete()
        ActiveSession.objects.exclude(user=staff).delete()
        ExamAttempt.objects.all().delete()

        now = timezone.now()
        ips = [f"10.0.{random.randint(1, 4)}.{random.randint(10, 250)}" for _ in students]
        K = SecurityEvent.Kind
        events = []

        def ev(kind, user, when, ip, detail=""):
            when = min(when, now - timedelta(minutes=random.randint(1, 30)))  # never in the future
            events.append(SecurityEvent(kind=kind, user=user, username=user.username if user else "",
                                        ip_address=ip, detail=detail, user_agent="Mozilla/5.0 (demo)"))
            events[-1]._when = when

        # 14 days of background activity, busier on "exam days"
        exam_days = {2, 5, 9, 12, 13}
        for day in range(14):
            base = now - timedelta(days=13 - day)
            busy = (13 - day) in exam_days or day == 13
            for idx, s in enumerate(students):
                if random.random() < (0.9 if busy else 0.35):
                    t = base.replace(hour=random.randint(8, 16), minute=random.randint(0, 59))
                    t = min(t, now - timedelta(minutes=random.randint(1, 50)))
                    ev(K.LOGIN_OK, s, t, ips[idx])
                    if random.random() < 0.15:
                        ev(K.LOGIN_FAILED, s, t - timedelta(minutes=1), ips[idx], f"username={s.username}")
                    if busy:
                        for _ in range(random.choice([0, 0, 0, 1, 1, 2, 4])):
                            ev(K.FOCUS_LOST, s, t + timedelta(minutes=random.randint(2, 18)), ips[idx], random.choice(list(QUESTIONS)))
                        if random.random() < 0.18:
                            other = f"10.0.{random.randint(5, 9)}.{random.randint(10, 250)}"
                            ev(K.CONCURRENT_BLOCKED, s, t + timedelta(minutes=random.randint(3, 15)), other, f"Already signed in from {ips[idx]}")
                        if random.random() < 0.04:
                            ev(K.FINGERPRINT_MISMATCH, s, t + timedelta(minutes=random.randint(3, 15)), ips[idx], "Browser fingerprint changed mid-session")
                    if random.random() < 0.6:
                        ev(K.LOGOUT, s, t + timedelta(minutes=random.randint(20, 40)), ips[idx])
                    elif random.random() < 0.3:
                        ev(K.STALE_SESSION_REPLACED, s, t + timedelta(hours=3), ips[idx], "Previous session was idle or expired")

        # A repeat offender, so the watchlist has a clear top entry
        for m in (6, 14, 23):
            ev(K.CONCURRENT_BLOCKED, students[3], now - timedelta(hours=2, minutes=m), "10.0.8.77", f"Already signed in from {ips[3]}")
        ev(K.FINGERPRINT_MISMATCH, students[6], now - timedelta(minutes=48), ips[6], "Browser fingerprint changed mid-session")
        ev(K.ADMIN_TERMINATED, students[6], now - timedelta(minutes=47), "127.0.0.1", "Ended by invigilator")
        # A typo'd username: shows that failed logins without a real account are logged too
        events.append(SecurityEvent(kind=K.LOGIN_FAILED, username="", ip_address="10.0.9.12", detail="username=studnet05"))
        events[-1]._when = now - timedelta(minutes=35)

        created = SecurityEvent.objects.bulk_create(events)
        for e, src in zip(created, events):
            SecurityEvent.objects.filter(pk=e.pk).update(created_at=src._when)

        # Seven students "currently" sitting an exam (sessions are placeholders;
        # they appear on the dashboard but cannot be used to log in)
        cs201 = Exam.objects.get(course_code="CS201")
        for idx, s in enumerate(students[:7]):
            started = now - timedelta(minutes=random.randint(12, 40))
            ActiveSession.objects.update_or_create(user=s, defaults={
                "session_key": f"demo-session-{s.username}", "ip_address": ips[idx],
                "user_agent": "Mozilla/5.0 (demo)", "fingerprint": "demo",
                "last_seen": now - timedelta(minutes=random.randint(0, 9)),
            })
            ActiveSession.objects.filter(user=s).update(created_at=started)
            ExamAttempt.objects.create(user=s, exam=cs201, session_key=f"demo-session-{s.username}",
                                       started_at=started,
                                       focus_lost_count=random.choice([0, 0, 1, 2]))

        self.stdout.write(self.style.SUCCESS(
            f"Demo data loaded: {len(students)} students, {SecurityEvent.objects.count()} events.\n"
            f"Staff login: invigilator / {DEMO_PASSWORD}\n"
            f"Student logins: student01 … student10 / {DEMO_PASSWORD}\n"
            "Note: student01–07 show as 'in an exam' with placeholder sessions. Those sessions\n"
            "are not real, so logging in as one of them replaces it (logged as 'Idle session replaced').\n"
            "To see a concurrent login blocked, sign in as student08 in two different browsers."
        ))
