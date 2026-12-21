# CodeClimb — Climb from Zero to AI, 100% Free

A Telugu-first, 100% free learning platform: 5 levels from Python to AI, 12 trending AI courses (Agentic AI, RAG, MCP, Evals and more), 16 programming languages, a Python DSA flagship track, and 919 topics — every topic opens an interactive lesson with English/Telugu explanations, Predict → Play → Fix → Build → Recall, an AI tutor, daily challenges, a personalized roadmap, and verifiable certificates.

**Live:** https://irfanmd090306.github.io/codeclimb/

Built by Mohammad Irfan, B.Tech AI & ML student at BITS Warangal.

## Structure

- `index.html` — the live static frontend, served by GitHub Pages. Guest progress saves in the learner's browser (localStorage) — no account or payment needed.
- `backend/` — Flask API for real accounts, cross-device progress, publicly verifiable certificates, a server-side AI tutor, and sandboxed code execution (Python/Java/C/C++/JavaScript). See [`backend/README.md`](backend/README.md).
- `docs/UPGRADE_PLAN.md` — disadvantages of the current site, improvement plan, architecture, installation/testing/deployment instructions, and required external services.

## Honest status

- **Frontend:** live on GitHub Pages.
- **Backend:** code ready, **not yet deployed**. GitHub Pages cannot run Flask/MySQL, so the backend needs a separate host (options in the upgrade plan). Until it is deployed, the live site works fully as a static app with browser-local progress, and AI features use the learner's own browser-only API key or clearly labelled simulated mode.
- No fake statistics or testimonials; simulated parts are labelled in the UI.
