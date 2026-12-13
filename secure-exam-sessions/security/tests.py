"""
Tests for the session-security rules. Run with:  python manage.py test
Each test maps to one claim the project makes.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from exams.models import Exam, ExamAttempt
from security.models import ActiveSession, SecurityEvent

PW = "S3cure!pass-word"
UA_LAPTOP = "Mozilla/5.0 (Laptop)"
UA_PHONE = "Mozilla/5.0 (Phone)"


def secure_exam(**overrides):
    from django.conf import settings
    cfg = dict(settings.SECURE_EXAM)
    cfg.update(overrides)
    return override_settings(SECURE_EXAM=cfg)


class Base(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user("alice", password=PW)
        self.staff = User.objects.create_user("prof", password=PW, is_staff=True)

    def client_for(self, ua=UA_LAPTOP, ip="10.0.0.1"):
        return Client(HTTP_USER_AGENT=ua, REMOTE_ADDR=ip)

    def do_login(self, client, username="alice"):
        return client.post(reverse("security:login"), {"username": username, "password": PW})

    def kinds(self):
        return list(SecurityEvent.objects.values_list("kind", flat=True))


class ConcurrentLoginTests(Base):
    def test_first_login_succeeds_and_registers_session(self):
        c = self.client_for()
        self.do_login(c)
        self.assertEqual(ActiveSession.objects.filter(user=self.user).count(), 1)
        self.assertIn(SecurityEvent.Kind.LOGIN_OK, self.kinds())

    def test_second_device_is_blocked(self):
        laptop, phone = self.client_for(), self.client_for(UA_PHONE, "10.0.0.2")
        self.do_login(laptop)
        r = self.do_login(phone)
        self.assertContains(r, "already signed in")
        self.assertNotIn("_auth_user_id", phone.session)
        self.assertIn(SecurityEvent.Kind.CONCURRENT_BLOCKED, self.kinds())
        # The original session still works
        self.assertEqual(laptop.get(reverse("exams:home")).status_code, 200)

    @secure_exam(CONCURRENT_LOGIN_POLICY="terminate_old")
    def test_terminate_old_policy_kicks_first_device(self):
        laptop, phone = self.client_for(), self.client_for(UA_PHONE, "10.0.0.2")
        self.do_login(laptop)
        self.do_login(phone)
        self.assertEqual(phone.get(reverse("exams:home")).status_code, 200)
        self.assertRedirects(laptop.get(reverse("exams:home")), reverse("security:login") + "?next=/")
        self.assertIn(SecurityEvent.Kind.OLD_SESSION_TERMINATED, self.kinds())

    def test_idle_session_does_not_lock_student_out(self):
        laptop, phone = self.client_for(), self.client_for(UA_PHONE)
        self.do_login(laptop)
        ActiveSession.objects.update(last_seen=timezone.now() - timedelta(hours=1))
        self.do_login(phone)
        self.assertEqual(phone.get(reverse("exams:home")).status_code, 200)
        self.assertIn(SecurityEvent.Kind.STALE_SESSION_REPLACED, self.kinds())

    def test_logout_frees_the_slot(self):
        laptop, phone = self.client_for(), self.client_for(UA_PHONE)
        self.do_login(laptop)
        laptop.post(reverse("security:logout"))
        self.do_login(phone)
        self.assertEqual(phone.get(reverse("exams:home")).status_code, 200)

    def test_wrong_password_logged(self):
        c = self.client_for()
        c.post(reverse("security:login"), {"username": "alice", "password": "nope"})
        self.assertIn(SecurityEvent.Kind.LOGIN_FAILED, self.kinds())
        self.assertFalse(ActiveSession.objects.exists())


class SessionIntegrityTests(Base):
    def test_session_key_rotates_on_login(self):
        c = self.client_for()
        c.get(reverse("security:login"))
        c.cookies["sessionid"] = "attacker-chosen-id"
        self.do_login(c)
        self.assertNotEqual(c.cookies["sessionid"].value, "attacker-chosen-id")

    def test_stolen_cookie_from_other_browser_is_rejected(self):
        victim = self.client_for()
        self.do_login(victim)
        stolen = victim.cookies["sessionid"].value

        attacker = self.client_for(UA_PHONE, "10.9.9.9")
        attacker.cookies["sessionid"] = stolen
        r = attacker.get(reverse("exams:home"))
        self.assertRedirects(r, reverse("security:login"), fetch_redirect_response=False)
        self.assertIn(SecurityEvent.Kind.FINGERPRINT_MISMATCH, self.kinds())
        self.assertFalse(Session.objects.filter(session_key=stolen).exists())

    @secure_exam(BIND_IP_ADDRESS=True)
    def test_ip_binding_when_enabled(self):
        c = self.client_for(ip="10.0.0.1")
        self.do_login(c)
        r = c.get(reverse("exams:home"), REMOTE_ADDR="10.0.0.99")
        self.assertEqual(r.status_code, 302)
        self.assertIn(SecurityEvent.Kind.FINGERPRINT_MISMATCH, self.kinds())

    def test_staff_can_terminate_a_session(self):
        student, prof = self.client_for(), self.client_for(UA_PHONE, "10.0.0.5")
        self.do_login(student)
        self.do_login(prof, "prof")
        pk = ActiveSession.objects.get(user=self.user).pk
        prof.post(reverse("security:terminate", args=[pk]))
        r = student.get(reverse("exams:home"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(SecurityEvent.Kind.ADMIN_TERMINATED, self.kinds())


class ExamBindingTests(Base):
    def test_attempt_cannot_continue_from_another_session(self):
        exam = Exam.objects.create(title="Quiz", course_code="CS1")
        c = self.client_for()
        self.do_login(c)
        c.get(reverse("exams:take", args=[exam.pk]))
        ExamAttempt.objects.update(session_key="some-other-session")
        r = c.get(reverse("exams:take", args=[exam.pk]))
        self.assertEqual(r.status_code, 403)

    def test_focus_lost_is_recorded(self):
        exam = Exam.objects.create(title="Quiz", course_code="CS1")
        c = self.client_for()
        self.do_login(c)
        c.get(reverse("exams:take", args=[exam.pk]))
        attempt = ExamAttempt.objects.get()
        c.post(reverse("exams:focus_lost", args=[attempt.pk]))
        attempt.refresh_from_db()
        self.assertEqual(attempt.focus_lost_count, 1)


class DashboardTests(Base):
    def test_students_cannot_open_dashboard(self):
        c = self.client_for()
        self.do_login(c)
        self.assertEqual(c.get(reverse("security:dashboard")).status_code, 302)

    def test_staff_dashboard_and_data(self):
        c = self.client_for()
        self.do_login(c, "prof")
        self.assertContains(c.get(reverse("security:dashboard")), "Security dashboard")
        data = c.get(reverse("security:dashboard_data")).json()
        self.assertEqual(len(data["labels"]), 14)
