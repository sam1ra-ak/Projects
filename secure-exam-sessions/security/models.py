from django.conf import settings
from django.db import models
from django.utils import timezone


class ActiveSession(models.Model):
    """
    The single session a user is allowed to have at any moment.

    The OneToOne relation to the user is what makes concurrent logins
    impossible at the database level: a second row for the same user
    cannot exist.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="active_session"
    )
    session_key = models.CharField(max_length=40, unique=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    fingerprint = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField()

    class Meta:
        ordering = ["-last_seen"]

    def __str__(self):
        return f"{self.user} @ {self.ip_address}"

    @property
    def last_seen_label(self):
        """'just now', '1 minute ago', '12 minutes ago' … for the dashboard."""
        minutes = int((timezone.now() - self.last_seen).total_seconds() // 60)
        if minutes < 1:
            return "just now"
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"


class SecurityEvent(models.Model):
    """Audit log of everything the security layer decides."""

    class Kind(models.TextChoices):
        LOGIN_OK = "LOGIN_OK", "Successful login"
        LOGIN_FAILED = "LOGIN_FAILED", "Wrong username or password"
        CONCURRENT_BLOCKED = "CONCURRENT_BLOCKED", "Concurrent login blocked"
        OLD_SESSION_TERMINATED = "OLD_SESSION_TERMINATED", "Older session terminated"
        STALE_SESSION_REPLACED = "STALE_SESSION_REPLACED", "Idle session replaced"
        FINGERPRINT_MISMATCH = "FINGERPRINT_MISMATCH", "Possible session hijack"
        SESSION_REVOKED = "SESSION_REVOKED", "Session no longer valid"
        ADMIN_TERMINATED = "ADMIN_TERMINATED", "Terminated by staff"
        FOCUS_LOST = "FOCUS_LOST", "Left exam tab"
        LOGOUT = "LOGOUT", "Logout"

    # Which kinds count as "alerts" on the dashboard.
    ALERT_KINDS = [
        Kind.CONCURRENT_BLOCKED,
        Kind.FINGERPRINT_MISMATCH,
        Kind.SESSION_REVOKED,
        Kind.FOCUS_LOST,
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    username = models.CharField(max_length=150, blank=True)  # kept if user is deleted
    kind = models.CharField(max_length=32, choices=Kind.choices)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    detail = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.kind} {self.username}"

    @property
    def is_alert(self):
        return self.kind in self.ALERT_KINDS
