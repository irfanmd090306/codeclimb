# CodeClimb — Professional Upgrade Plan

Live frontend: https://irfanmd090306.github.io/codeclimb/
Repository: https://github.com/irfanmd090306/codeclimb

This document covers: existing disadvantages, the improvement plan, the
updated architecture, installation, testing, deployment, and the external
keys/services required. Honest status up front:

- **Frontend:** live on GitHub Pages (single static page, progress in the
  learner's browser via localStorage).
- **Backend:** Flask API code is ready in `backend/` (this upgrade) but is
  **not deployed yet**. GitHub Pages cannot run Flask or MySQL, so the
  backend needs a separate host (options below). Nothing has been signed up
  for or deployed as part of writing this plan.

---

## 1. Existing website disadvantages

1. **No real accounts or cross-device sync.** Profiles/progress live in
   `localStorage`; switching phones or clearing the browser loses them, and
   the leaderboard only sees profiles on the same device.
2. **Certificates are not publicly verifiable.** The ID check only works in
   the same browser that issued it; an employer cannot verify it.
3. **AI features depend on the learner's own API key** (browser-only) or a
   labelled simulated mode. There is no server-side AI tutor, and putting a
   shared key in frontend JavaScript would expose it to anyone.
4. **Code checking is limited in-browser** (Python via Pyodide CDN, JS/HTML
   real; Java/C++/SQL simulated). No true sandboxed multi-language runner.
5. **Single-file frontend.** One large `index.html` is hard to maintain,
   cache, and lazy-load; no per-page URLs for courses/dashboard/SEO.
6. **No server-side validation, rate limiting, or abuse protection** —
   everything trusts the browser.
7. **No password reset, email, or account recovery** (local profiles only).
8. **Analytics/feedback are manual** — no server record of doubts, progress,
   or completions to improve content with.
9. **Performance headroom:** the full topic/lesson dataset ships in one page;
   splitting data and lazy-loading would speed first load on slow phones.

What is already strong and must be kept: 100% free, Telugu/Roman Telugu/Hindi
explanations with Listen-in-Telugu, 5 levels, 12 trending AI courses,
16 languages, Python DSA track, 919 topics with open lessons, assessment with
test-out, daily challenge, roadmap, job-readiness score, dark/light themes,
mobile-first layout, honest labelling of simulated parts, no fake stats or
testimonials.

## 2. Improvement plan

### Phase A — Backend foundation (done in this upgrade, not yet deployed)
- Flask app factory, env-based config, MySQL via `DATABASE_URL` with SQLite
  fallback for local development.
- Auth: register/login/logout, werkzeug password hashing, JWT, profile,
  forgot/reset password with hashed, expiring, single-use tokens (email
  sending is a clearly marked stub until a provider is connected).
- Courses/progress API, certificate issue only after real completion, public
  certificate verification by ID (QR-code friendly).
- AI tutor proxy (explain/debug/practice/interview/code; English + Telugu),
  keys server-side only, input validation, per-user rate limiting; clean 503
  when no key is configured instead of fake answers.
- Code execution proxy to an external sandbox (Piston default, Judge0
  optional) for Python/Java/C/C++/JavaScript with allowlist, size limits and
  timeouts. Student code never runs on the API server.
- Security: parameterized SQL everywhere, CORS restricted by env, security
  headers, request-size cap, generic auth errors (no email enumeration).
- Admin API (`routes/admin.py`, admin JWT only, non-admins get 403):
  overview with real counts (users, completions, certificates, revocations,
  announcements; doubts counted automatically if/when a doubts table exists),
  user search/pagination/detail (never password hashes), promote/demote with
  self- and last-admin guards, certificate list + revoke (public verify then
  reports invalid), announcements create/list/deactivate, audit log of every
  mutating admin action, and a users CSV export. First admin is bootstrapped
  only via the `ADMIN_EMAILS` server-env allowlist (promoted on
  register/login) or a manual SQL update on the server — no hardcoded admin
  account or password. The admin *page* UI is frontend work (Phase B); this
  is the API it will call.

### Phase B — Frontend professionalization (next, on GitHub Pages)
- Split the single page into organized static files (HTML/CSS/JS modules,
  course data as JSON, lazy-loaded) while keeping the same live URL and all
  existing content/features.
- Premium EdTech UI pass: consistent design system, typography, course
  cards, navigation, footer, dashboard views (profile, enrolled courses,
  completion %, streak, recent activity, saved courses, achievements,
  certificates) reading from the backend when available and localStorage
  when offline/not logged in.
- Homepage: hero "Climb from Zero to AI Engineer", Start Learning / Explore
  Courses, featured courses, learning paths, Why CodeClimb, real platform
  numbers only (919 topics, 16 languages, ₹0), popular languages, FAQ.
  Testimonials only when genuine ones exist — none invented.
- Wire login/register/dashboard/AI tutor/code playground/certificate verify
  pages to the backend API; keep guest learning free with no login wall.
- SEO: per-page titles/descriptions, OG tags, semantic HTML, sitemap.
- Accessibility + performance: focus states, contrast, lazy images,
  minified assets, responsive checks at phone/tablet/desktop widths.

### Phase C — Content & practice depth
- Structured paths: Programming Fundamentals, Python, Java, C, DSA, Web
  Development, DBMS, AI, ML, Deep Learning, Generative AI, NLP — each
  beginner→advanced with topic lessons, notes/examples, coding exercises,
  MCQ quizzes, assignments, interview questions, completion tracking.
- Video lessons: embed (e.g. YouTube) per topic where genuinely useful;
  never block the interactive lesson on video.
- Practice: daily challenges, topic quizzes, DSA problems (easy/medium/hard)
  with test cases, score tracking, server-backed leaderboard.

### Phase D — Launch hardening
- Connect a real email provider for password reset (and optional welcome mail).
- Move rate limiting to Redis/gateway if running multiple workers.
- Backups for MySQL, uptime monitoring, error logging, dependency updates.
- Privacy/terms pages updated for real accounts and data stored server-side.

## 3. Updated architecture

```
Browser (student phone/laptop)
   |
   |  Static frontend (HTML/CSS/JS)  --->  GitHub Pages
   |  https://irfanmd090306.github.io/codeclimb/
   |
   |  HTTPS JSON API calls (JWT in Authorization header)
   v
Flask backend (deployed separately)  --->  MySQL database
   |                                        (users, progress, certificates)
   +--> AI provider API (Gemini or OpenAI)  [key in server env only]
   +--> Sandboxed code execution (Piston or Judge0)
   +--> Email provider (password reset)     [to be connected]
```

- **GitHub Pages** serves only static files. It cannot run Flask, MySQL, or
  any server code — that is why the backend must live elsewhere. The
  frontend keeps working on Pages exactly as today; the API is an addition,
  and guest/localStorage learning remains as the offline fallback.
- **Project structure (current repo):**

```
index.html          Live static frontend (GitHub Pages entry point)
README.md
backend/
  app.py  config.py  database.py  requirements.txt  .env.example
  routes/    auth, courses, certificates, ai_tutor, code_execution, admin
  models/    user, progress, certificate, announcement, audit_log
  services/  security, ai_service, execution_service, email_service (stub)
  tests/     smoke tests
docs/
  UPGRADE_PLAN.md   This file
```

  A future frontend split (`frontend/` with courses/dashboard/login pages,
  `css/`, `js/`, `assets/`) should be done carefully so the Pages URL and
  existing links keep working — adjust to the repo, don't break paths.

## 4. Installation (local development)

```bash
git clone https://github.com/irfanmd090306/codeclimb.git
cd codeclimb/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # optional locally; SQLite fallback needs no MySQL
python app.py            # API at http://127.0.0.1:5000, check /api/health
```

Frontend locally: open `index.html` via any static server, e.g.
`python3 -m http.server 8000` from the repo root, then
http://localhost:8000 (already in the default CORS allowlist).

Optional local MySQL: create a database and set
`DATABASE_URL=mysql://user:password@localhost:3306/codeclimb` in `.env`;
tables are created automatically on startup.

## 5. Testing

```bash
cd backend
python3 -m py_compile app.py config.py database.py routes/*.py models/*.py services/*.py
python3 -m unittest discover -s tests -v
```

Admin tests (`tests/test_admin.py`) cover allowlist promotion at register,
non-admin 403 / unauthenticated 401, overview counts, user search without
password hashes, certificate revoke → public verify invalid, promote/demote
guards, announcements, CSV export, and audit-log entries. Smoke tests cover
register → login → certificate refused before completion →
progress to 100% → certificate issued → public verify → AI endpoint returns a
clean 503 with no key configured → unauthenticated request rejected. They use
a temporary SQLite DB and need no network or API keys.

Manual checks before any launch: register/login on the live frontend against
the deployed API, complete a lesson, refresh (progress persists from server),
issue + verify a certificate in a private/incognito window, AI tutor in
English and Telugu, run Python/Java/C/C++/JS samples, phone-width layout.

## 6. Deployment

Frontend: already deployed — pushing to the repo's `main` branch updates
GitHub Pages at https://irfanmd090306.github.io/codeclimb/.

Backend: needs a host that runs Python + provides MySQL (or use a separate
managed MySQL). Free, no-card options to evaluate at deploy time (terms and
free tiers change — verify before choosing; nothing is signed up yet):

- **PythonAnywhere** (free tier: Flask + MySQL included; limited CPU/outbound
  access on free plan — check AI/execution API egress rules).
- **Render** free web service (sleeps when idle; free Postgres, not MySQL —
  would need a code/config change or external MySQL). Note: Render previously
  asked Mohammad for card verification for MathFriend, so re-check.
- **Railway / Fly.io / Koyeb** — historically had free allowances; verify
  current card requirements before committing.
- **A small VPS** later, once there are real users (paid; not required now).

Deploy steps (any host):
1. Create the service from this repo, start command:
   `gunicorn app:app --bind 0.0.0.0:$PORT` (working directory `backend/`).
2. Provision MySQL; set environment variables from `backend/.env.example`:
   `FLASK_ENV=production`, strong `SECRET_KEY`, `DATABASE_URL`,
   `CORS_ORIGINS=https://irfanmd090306.github.io`, `ADMIN_EMAILS` (your
   email, for first-admin bootstrap), one AI key, execution provider
   settings. Never commit real values.
3. Confirm `GET /api/health` on the public API URL.
4. Point the frontend at the API base URL (single config constant), test the
   manual checklist above, then announce.

## 7. External API keys / services required

| Service | Needed for | Notes |
|---|---|---|
| MySQL database | Accounts, progress, certificates | Via `DATABASE_URL`; SQLite only for local dev |
| Gemini API key **or** OpenAI API key | AI tutor | Server env only; without one the tutor returns a clean "not configured" error. Watch free-tier quotas/costs and keep rate limits on |
| Piston (default) or Judge0 | Sandboxed code runs | Piston public API needs no key but has usage limits; self-hosted/paid Judge0 for scale |
| Email provider (SMTP/Resend/SendGrid) | Password-reset emails | Currently a stub — required before real users rely on reset |
| Backend host | Running Flask | See options above; GitHub Pages cannot do this |

No keys belong in frontend JavaScript, the repo, or chat. Keys are set only
in the backend host's environment settings.

## 8. Priorities

1. Professional UI/UX and working functionality (frontend split + dashboard).
2. Deploy backend + connect frontend (accounts, sync, verifiable certificates).
3. AI tutor with a server key; sandboxed code playground for all 5 languages.
4. Content depth per path; practice/challenges with server scores.
5. Security, performance, accessibility, scalability hardening.

No fake statistics, no fake testimonials, no non-functional buttons: anything
not ready is labelled honestly, as the platform does today.
