"""
SessionIntegrityMiddleware

Runs on every request from a logged-in user and checks three things:

1. The session is still the user's ONE registered active session.
   (If staff terminated it, or the user logged in elsewhere under the
   "terminate_old" policy, this request is logged out.)
2. The browser fingerprint matches the one recorded at login.
   (A copied session cookie used from a different browser fails here.)
3. Updates a heartbeat so idle sessions can be detected.
"""
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.utils import timezone

from . import policy
from .models import ActiveSession, SecurityEvent


class SessionIntegrityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            problem = self.check(request)
            if problem:
                kind, detail, message = problem
                policy.log_event(kind, request, detail=detail)
                logout(request)  # flushes the session and rotates the key
                messages.error(request, message)
                return redirect("security:login")
        return self.get_response(request)

    def check(self, request):
        user = request.user
        key = request.session.session_key
        active = ActiveSession.objects.filter(user=user).first()

        if active is None or active.session_key != key:
            return (
                SecurityEvent.Kind.SESSION_REVOKED,
                "Session is not the user's registered active session",
                "Your session has ended. Please sign in again.",
            )

        if request.session.get("se_fingerprint") != policy.fingerprint(request):
            # Remove the registered session so the attacker AND the victim are
            # both forced to re-authenticate; the real student can log back in.
            policy.destroy_session(active.session_key)
            active.delete()
            return (
                SecurityEvent.Kind.FINGERPRINT_MISMATCH,
                "Browser fingerprint changed mid-session",
                "Your session was closed because it was used from a different browser.",
            )

        # Heartbeat (throttled to avoid a DB write on every request)
        now = timezone.now()
        interval = timedelta(seconds=policy.cfg("HEARTBEAT_WRITE_INTERVAL_SECONDS"))
        if now - active.last_seen > interval:
            ActiveSession.objects.filter(pk=active.pk).update(last_seen=now)
        return None
