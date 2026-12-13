# Secure Exam Sessions

A Django application, built for research, that **blocks concurrent logins** and **protects session integrity** for online exams. It includes a staff **security dashboard** where invigilators can see who is signed in, which integrity alerts have fired, and end any session with one click.

![Security dashboard](docs/screenshots/dashboard.png)

**Try it in your browser:** [`docs/lab/index.html`](docs/lab/index.html) is an interactive lab that simulates the same rules on four devices (the student's laptop, a second device, an attacker and an invigilator), with nine guided scenarios. With GitHub Pages on for this repo (Settings → Pages → *Deploy from a branch* → `main` / `(root)`), it is served at <https://sam1ra-ak.github.io/Projects/secure-exam-sessions/docs/lab/>.

---

## 1. Problem

Online exams usually trust whoever holds a valid session cookie. That leaves three gaps:

| Threat | Example | What usually happens |
|---|---|---|
| **Credential sharing** | A student gives their password to a friend, who signs in on a second laptop to help | Both sessions are valid at the same time |
| **Session hijacking** | A session cookie is copied (shared computer, malware, a screenshot of dev tools) and replayed from another browser | The server can't tell the copy from the real browser |
| **Session fixation** | An attacker plants a known session ID before the victim signs in | The victim signs in "into" the attacker's session |

**Research question:** *How far can these risks be reduced with simple, server-side controls in a standard web framework, without proctoring software or extra hardware?*

## 2. Approach

| Control | Where | How it works |
|---|---|---|
| **One active session per user** | `security/models.py` → `ActiveSession` | A `OneToOneField` to the user means the database cannot hold two active sessions for the same account. |
| **Concurrent-login policy** | `security/policy.py` → `check_concurrent_login` | Checked *after* the password is verified and *before* a session is created. `block_new` (default) refuses the second login. `terminate_old` lets it in and ends the first session instead. |
| **Idle-session release** | same | A session unused for 15 min is treated as abandoned, so a crashed laptop doesn't lock a student out. |
| **Browser binding** | `security/middleware.py` | At login, a SHA-256 hash of the User-Agent (and optionally the IP address) is stored in the session. Every request is checked against it; on a mismatch, both sessions are destroyed. |
| **Session ID rotation** | Django `login()` | A new session key is issued at login, which defeats fixation. A test proves it. |
| **Exam-attempt binding** | `exams/views.py` | An exam attempt stores the session key that started it, so it can't be continued or submitted from any other session. |
| **Tab-switch logging** | `take_exam.html` + `focus_lost` view | The Page Visibility API reports when the student leaves the exam tab. |
| **Hardened cookies** | `config/settings.py` | `HttpOnly`, `SameSite=Strict`, `Secure` (in production), 2-hour lifetime, expires when the browser closes, `X-Frame-Options: DENY`. |
| **Audit log** | `SecurityEvent` | Every decision is recorded. The log is read-only in the admin. |

### Request flow

```
Login POST ──► authenticate() ──► check_concurrent_login()
                                     ├─ no live session ─────────► login() + rotate key + register_session()
                                     ├─ live session, block_new ─► refuse, log CONCURRENT_BLOCKED
                                     └─ live session, terminate_old ► destroy old, then login

Every request ──► SessionIntegrityMiddleware
                    ├─ session ≠ user's ActiveSession ─► logout, log SESSION_REVOKED
                    ├─ fingerprint mismatch ───────────► destroy both, log FINGERPRINT_MISMATCH
                    └─ OK ─────────────────────────────► heartbeat (at most every 30 s)
```

## 3. The dashboard

Open `/dashboard/` (staff only). It shows:

- **Stat tiles:** active sessions, exams in progress, and these counts for the last 24 hours: concurrent logins blocked, possible hijacks, tab switches and failed logins
- **Security events per day:** a stacked bar chart covering 14 days
- **Events by type:** how often each kind of event happened
- **Active sessions:** each with an **End session** button
- **Watchlist:** the five students with the most alerts this week
- **Recent events:** filterable by event type

The charts refresh every 30 seconds. Chart.js is bundled in `static/vendor/`, so the dashboard also works on an exam-hall network with no internet access.

## 4. Run it

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo        # demo users, 2 exams, 14 days of events
python manage.py runserver
```

Run these commands inside the `secure-exam-sessions` folder, then open <http://127.0.0.1:8000/login/>.

| Account | Password | Role |
|---|---|---|
| `invigilator` | `ExamDemo#2026` | Staff: dashboard and admin |
| `student01` … `student10` | `ExamDemo#2026` | Students |

**Try it yourself:**
1. **Concurrent login:** sign in as `student08` in Chrome, then as `student08` in Firefox or a private window. The second login is refused.
2. **Hijack:** copy the `sessionid` cookie from one browser into a different browser. The copied session is rejected and both are signed out.
3. **Staff termination:** as `invigilator`, click **End session** next to a student. Their next click sends them to the login page.
4. **Switch policy:** `SE_CONCURRENT_POLICY=terminate_old python manage.py runserver`

## 5. Tests

```bash
python manage.py test
```

There are 14 tests, and each one checks a claim from section 2. They cover: blocking a second device, the terminate-old policy, release of idle sessions, logout freeing the slot, logging of failed logins, session-key rotation (fixation), rejection of a stolen cookie, optional IP binding, staff termination, exam binding to the session, tab-switch logging, and dashboard access control.

## 6. Evaluation and limitations

These points are worth discussing in a report:

- **A User-Agent fingerprint is weak.** It stops casual cookie replay, but an attacker who also copies the User-Agent header gets past it. Stronger options include TLS channel binding, device-bound session credentials, or a signed per-tab token.
- **IP binding causes false positives.** Mobile networks and campus NAT can change a student's IP mid-exam, so it is off by default.
- **Choosing the idle timeout is a trade-off.** A short timeout lets a friend sign in soon after the student goes quiet. A long one locks out a student whose browser crashed. 15 minutes is a starting point to test.
- **Tab-switch events are a signal, not proof.** Notifications, accessibility tools and dual monitors all trigger them, so invigilators should treat them as prompts to look closer.
- **The controls only work on the server.** They cannot detect a second person in the room or a second device used only for searching.

**Possible extensions:** measure the false-positive rate in a pilot exam, compare `block_new` with `terminate_old` in a student survey, add WebSocket push to the dashboard, or rate-limit failed logins.

## 7. Project layout

```
config/            settings (security settings are commented), urls
security/          ActiveSession + SecurityEvent models, policy.py, middleware,
                   login/logout, dashboard views, seed_demo command, tests
exams/             Exam, Question, ExamAttempt; exam list, exam page, tab-switch endpoint
templates/         base, login, dashboard, exam pages
static/            css/app.css (light and dark), js/dashboard.js, vendor/chart.umd.min.js
docs/screenshots/  images used in this README
docs/lab/          interactive in-browser lab (static page, works on GitHub Pages)
```

## 8. Further reading

- OWASP Session Management Cheat Sheet
- OWASP Application Security Verification Standard (ASVS), V3: Session Management
- Django documentation: *How to use sessions* and *Security in Django*

---
Built with Django 5.2 and Chart.js 4.
