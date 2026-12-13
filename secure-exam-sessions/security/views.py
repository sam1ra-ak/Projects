from datetime import timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from exams.models import ExamAttempt

from . import policy
from .models import ActiveSession, SecurityEvent


# ---------------------------------------------------------------------------
# Login / logout
# ---------------------------------------------------------------------------
def login_view(request):
    if request.user.is_authenticated:
        return redirect("exams:home")

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST":
        username = request.POST.get("username", "")
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)

        if user is None:
            policy.log_event(SecurityEvent.Kind.LOGIN_FAILED, request, detail=f"username={username[:50]}")
            messages.error(request, "Wrong username or password.")
        elif not user.is_active:
            messages.error(request, "This account is disabled.")
        elif policy.check_concurrent_login(user, request) == policy.LoginDecision.BLOCK:
            messages.error(
                request,
                "This account is already signed in on another device. "
                "Sign out there first, or ask the invigilator to end that session.",
            )
        else:
            login(request, user)  # Django rotates the session key here
            policy.register_session(user, request)
            policy.log_event(SecurityEvent.Kind.LOGIN_OK, request, user)
            return redirect("security:dashboard" if user.is_staff else "exams:home")

    return render(request, "security/login.html", {"form": form})


def logout_view(request):
    if request.method == "POST" and request.user.is_authenticated:
        policy.log_event(SecurityEvent.Kind.LOGOUT, request)
        policy.release_session(request.user)
        logout(request)
        messages.success(request, "You have been signed out.")
    return redirect("security:login")


# ---------------------------------------------------------------------------
# Staff dashboard
# ---------------------------------------------------------------------------
def _alive_sessions():
    cutoff = timezone.now() - timedelta(seconds=policy.cfg("IDLE_TIMEOUT_SECONDS"))
    return ActiveSession.objects.select_related("user").filter(last_seen__gte=cutoff)


@staff_member_required(login_url="security:login")
def dashboard(request):
    now = timezone.now()
    today = now - timedelta(hours=24)
    events_24h = SecurityEvent.objects.filter(created_at__gte=today)

    stats = {
        "active_sessions": _alive_sessions().count(),
        "exams_in_progress": ExamAttempt.objects.filter(submitted_at__isnull=True).count(),
        "blocked_24h": events_24h.filter(kind=SecurityEvent.Kind.CONCURRENT_BLOCKED).count(),
        "hijack_24h": events_24h.filter(kind=SecurityEvent.Kind.FINGERPRINT_MISMATCH).count(),
        "focus_24h": events_24h.filter(kind=SecurityEvent.Kind.FOCUS_LOST).count(),
        "failed_24h": events_24h.filter(kind=SecurityEvent.Kind.LOGIN_FAILED).count(),
    }

    # Students with the most alerts in the last 7 days (who to watch)
    watchlist = (
        SecurityEvent.objects.filter(
            created_at__gte=now - timedelta(days=7), kind__in=SecurityEvent.ALERT_KINDS
        )
        .exclude(username="")
        .values("username")
        .annotate(alerts=Count("id"))
        .order_by("-alerts")[:5]
    )

    kind_filter = request.GET.get("kind", "")
    recent = SecurityEvent.objects.all()
    if kind_filter:
        recent = recent.filter(kind=kind_filter)

    context = {
        "stats": stats,
        "sessions": _alive_sessions()[:50],
        "recent_events": recent[:15],
        "watchlist": watchlist,
        "kinds": SecurityEvent.Kind.choices,
        "kind_filter": kind_filter,
        "policy": {"block_new": "block new login", "terminate_old": "end older session"}.get(
            policy.cfg("CONCURRENT_LOGIN_POLICY"), policy.cfg("CONCURRENT_LOGIN_POLICY")
        ),
        "bind_ip": policy.cfg("BIND_IP_ADDRESS"),
        "idle_minutes": policy.cfg("IDLE_TIMEOUT_SECONDS") // 60,
    }
    return render(request, "security/dashboard.html", context)


@staff_member_required(login_url="security:login")
def dashboard_data(request):
    """JSON for the two charts. Kept separate so the page loads fast."""
    days = 14
    start = (timezone.now() - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    tracked = [
        SecurityEvent.Kind.CONCURRENT_BLOCKED,
        SecurityEvent.Kind.FINGERPRINT_MISMATCH,
        SecurityEvent.Kind.FOCUS_LOST,
        SecurityEvent.Kind.LOGIN_FAILED,
    ]
    rows = (
        SecurityEvent.objects.filter(created_at__gte=start, kind__in=tracked)
        .annotate(day=TruncDate("created_at"))
        .values("day", "kind")
        .annotate(n=Count("id"))
    )
    labels = [(start + timedelta(days=i)).date() for i in range(days)]
    series = {k: [0] * days for k in tracked}
    index = {d: i for i, d in enumerate(labels)}
    for r in rows:
        if r["day"] in index:
            series[r["kind"]][index[r["day"]]] = r["n"]

    by_kind = (
        SecurityEvent.objects.filter(created_at__gte=start)
        .values("kind")
        .annotate(n=Count("id"))
        .order_by("-n")
    )
    names = dict(SecurityEvent.Kind.choices)
    return JsonResponse(
        {
            "labels": [d.strftime("%d %b") for d in labels],
            "series": [{"kind": k, "label": names[k], "data": v} for k, v in series.items()],
            "by_kind": [{"label": names[r["kind"]], "n": r["n"]} for r in by_kind],
        }
    )


@staff_member_required(login_url="security:login")
@require_POST
def terminate_session(request, pk):
    active = get_object_or_404(ActiveSession, pk=pk)
    target = active.user
    policy.destroy_session(active.session_key)
    active.delete()
    policy.log_event(
        SecurityEvent.Kind.ADMIN_TERMINATED, request, target, f"Ended by {request.user.username}"
    )
    messages.success(request, f"Session for {target.username} terminated.")
    return redirect("security:dashboard")
