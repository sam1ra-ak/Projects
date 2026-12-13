"""
The rules of the Secure Exam Sessions layer, kept in one place.

Everything here is plain functions so it is easy to unit-test and to
explain: the login view and the middleware only call these.
"""
import hashlib
from datetime import timedelta

from django.conf import settings
from django.contrib.sessions.models import Session
from django.utils import timezone

from .models import ActiveSession, SecurityEvent


def cfg(key):
    return settings.SECURE_EXAM[key]


# ---------------------------------------------------------------------------
# Request helpers
# ---------------------------------------------------------------------------
def client_ip(request):
    # Only trust REMOTE_ADDR. X-Forwarded-For can be forged by the client
    # unless a trusted reverse proxy overwrites it.
    return request.META.get("REMOTE_ADDR")


def user_agent(request):
    return request.META.get("HTTP_USER_AGENT", "")[:300]


def fingerprint(request):
    """
    A hash of the browser properties a session is bound to.

    This is deliberately simple (User-Agent, optionally IP). It will not
    stop a determined attacker who copies the header too, but it does stop
    the common case of a stolen cookie being replayed from another browser.
    """
    parts = []
    if cfg("BIND_USER_AGENT"):
        parts.append(user_agent(request))
    if cfg("BIND_IP_ADDRESS"):
        parts.append(client_ip(request) or "")
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def log_event(kind, request=None, user=None, detail=""):
    if user is None and request is not None and request.user.is_authenticated:
        user = request.user
    return SecurityEvent.objects.create(
        user=user if (user and user.pk) else None,
        username=getattr(user, "username", "") or "",
        kind=kind,
        ip_address=client_ip(request) if request else None,
        user_agent=user_agent(request) if request else "",
        detail=detail[:300],
    )


# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
def is_session_alive(active):
    """True if the recorded session still exists and has been used recently."""
    if active is None:
        return False
    idle_limit = timezone.now() - timedelta(seconds=cfg("IDLE_TIMEOUT_SECONDS"))
    if active.last_seen < idle_limit:
        return False
    return Session.objects.filter(
        session_key=active.session_key, expire_date__gt=timezone.now()
    ).exists()


def destroy_session(session_key):
    Session.objects.filter(session_key=session_key).delete()


class LoginDecision:
    ALLOW = "allow"
    BLOCK = "block"


def check_concurrent_login(user, request):
    """
    Decide whether `user` may log in from `request`.

    Called after the password has been verified but BEFORE django.contrib.auth.login(),
    so a blocked login never creates a session at all.
    """
    active = ActiveSession.objects.filter(user=user).first()

    if active is None:
        return LoginDecision.ALLOW

    if not is_session_alive(active):
        # Crashed browser / walked away: free the slot.
        destroy_session(active.session_key)
        active.delete()
        log_event(SecurityEvent.Kind.STALE_SESSION_REPLACED, request, user,
                  "Previous session was idle or expired")
        return LoginDecision.ALLOW

    if cfg("CONCURRENT_LOGIN_POLICY") == "terminate_old":
        destroy_session(active.session_key)
        log_event(SecurityEvent.Kind.OLD_SESSION_TERMINATED, request, user,
                  f"Previous session from {active.ip_address} ended")
        active.delete()
        return LoginDecision.ALLOW

    # Default: block_new
    log_event(SecurityEvent.Kind.CONCURRENT_BLOCKED, request, user,
              f"Already signed in from {active.ip_address}")
    return LoginDecision.BLOCK


def register_session(user, request):
    """Record the brand-new session as the user's one active session."""
    if not request.session.session_key:
        request.session.save()
    request.session["se_fingerprint"] = fingerprint(request)
    ActiveSession.objects.update_or_create(
        user=user,
        defaults={
            "session_key": request.session.session_key,
            "ip_address": client_ip(request),
            "user_agent": user_agent(request),
            "fingerprint": request.session["se_fingerprint"],
            "last_seen": timezone.now(),
        },
    )


def release_session(user):
    ActiveSession.objects.filter(user=user).delete()
