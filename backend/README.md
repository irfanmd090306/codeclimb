# CodeClimb Backend (Flask API)

Secure API for CodeClimb: accounts, course progress, certificates, AI tutor
proxy, and sandboxed code execution. The static frontend stays on GitHub
Pages (https://irfanmd090306.github.io/codeclimb/); this backend is deployed
separately and called over HTTPS. **Status: code ready, not yet deployed.**

## Structure

```
backend/
  app.py               Flask app factory, CORS + security headers, /api/health
  config.py            Environment-based config (no secrets in code)
  database.py          MySQL (DATABASE_URL) with SQLite fallback for local dev
  requirements.txt
  .env.example         Placeholder variable names only
  routes/
    auth.py            Register/login/logout/profile/forgot+reset password
    courses.py         Course catalogue, enrolment & progress
    certificates.py    Issue (only after completion) + public verify by ID
    ai_tutor.py        AI tutor endpoint (explain/debug/practice/interview/code)
    code_execution.py  Run code via external sandbox (Piston/Judge0)
  models/              user.py, progress.py, certificate.py
  services/
    security.py        JWT auth, validation, rate limiting
    ai_service.py      Gemini/OpenAI proxy — keys from server env only
    execution_service.py  Piston/Judge0 proxy — code never runs on this server
    email_service.py   STUB: connect a real email provider before launch
  tests/test_smoke.py  Register/login/progress/certificate/AI-error smoke tests
```

## Run locally

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # optional locally; SQLite fallback works without MySQL
python app.py          # http://127.0.0.1:5000/api/health
```

Without `DATABASE_URL`, a local SQLite file (`codeclimb_dev.db`) is used —
development only. In production set
`DATABASE_URL=mysql://user:password@host:3306/codeclimb`.

## API summary

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/health` | – | Health check |
| POST | `/api/auth/register` | – | Create account, returns JWT |
| POST | `/api/auth/login` | – | Login, returns JWT |
| POST | `/api/auth/logout` | JWT | Client discards token |
| GET/PUT | `/api/auth/profile` | JWT | View/update profile |
| POST | `/api/auth/forgot-password` | – | Creates hashed reset token (email stub) |
| POST | `/api/auth/reset-password` | – | Reset with token |
| GET | `/api/courses` | – | Learning-path catalogue |
| GET/POST | `/api/progress` | JWT | List/save enrolment progress |
| POST | `/api/certificates` | JWT | Issue certificate (completed courses only) |
| GET | `/api/certificates` | JWT | My certificates |
| GET | `/api/certificates/verify/<id>` | – | Public verification (QR-friendly) |
| POST | `/api/ai/tutor` | JWT | AI tutor: mode, message, code, language en/te |
| GET | `/api/code/languages` | – | Supported run languages |
| POST | `/api/code/run` | JWT | Run python/java/c/cpp/javascript in sandbox |

## Security notes

- Passwords stored only as werkzeug hashes; JWT (HS256) with expiry.
- All SQL is parameterized — no string interpolation of user input.
- CORS restricted to `CORS_ORIGINS`; security headers on every response.
- AI keys (`GEMINI_API_KEY` / `OPENAI_API_KEY`) and DB credentials come from
  server environment variables only — never put them in frontend code or git.
- Student code runs only on the external sandbox (Piston by default, or
  Judge0 via `CODE_EXECUTION_PROVIDER=judge0`), with language allowlist,
  size limits, timeouts, and per-user rate limits.
- Rate limiting is in-memory (single process). Use Redis/a gateway at scale.
- Forgot-password email is a stub (`services/email_service.py`) until a real
  provider is connected; tokens are hashed, expiring, and single-use.

## Tests

```bash
cd backend
python3 -m py_compile app.py config.py database.py routes/*.py models/*.py services/*.py
python3 -m unittest discover -s tests -v   # needs Flask installed; uses temp SQLite
```

## Production

```bash
gunicorn app:app --bind 0.0.0.0:$PORT
```

Set `FLASK_ENV=production`, a strong `SECRET_KEY`, `DATABASE_URL` (MySQL),
`CORS_ORIGINS=https://irfanmd090306.github.io`, and one AI key in the host's
environment settings. See `../docs/UPGRADE_PLAN.md` for hosting options —
GitHub Pages cannot run Flask/MySQL, so the backend needs its own host.
