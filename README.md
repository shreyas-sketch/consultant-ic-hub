# Consultant's Office (repo: Practice OS)

An employee-run office for Indian consultants, organised as three engines: Authority (be seen), Revenue (be chosen) and Client Success (be trusted). Leads, three-level proposals, contracts, invoices, booking, inbox, book outreach, weekly content, published proof, engagement plans, weekly updates and a 10-step client journey in one place. Clients pay by UPI or bank transfer; the consultant confirms. Employees draft, the consultant approves.

Users only see the name Consultant's Office. The code keeps the old name.

The bare domain (`/`) shows the public sales page (`frontend/landing.html`) to visitors who aren't signed in; signed-in consultants get the app. `/welcome` always shows the sales page.

Login is a WhatsApp code (SMS as backup). New consultants sign up at /signup with their mobile number (set `SIGNUP_OPEN=false` for invitation only).

**Stack:** FastAPI + MongoDB (Motor) · React 19 + Vite + TanStack Query + Tailwind · one Docker image, deployed on Railway as a web service and a worker service.

## Try it in 2 minutes (QA mode)

QA mode runs the whole app on sample data. No database, no keys, no internet. Every outside service is faked.

```bash
cd frontend && npm ci && npm run build
```

```bash
cd backend && pip install -r requirements-dev.txt && python ../scripts/qa_server.py   # http://localhost:8765
```

- Log in with any persona from the QA bar at the top, or with `+919000000001` and code `000000`.
- Personas: owner, admin, manager, member, collaborator, new (fresh account, goes through setup), staff (our Admin screen).
- "Run background work" in the QA bar runs automations, reminders and employees now instead of waiting.
- The demo practice (Mehta Growth Advisory) has a client at every journey step and all three engines filled in.
- Client pages: `http://localhost:8765/c/mehta-growth/book/discovery-call` and the proof page `http://localhost:8765/c/mehta-growth/proof`
- Frontend with live reload: `cd frontend && npm run dev` (port 5173, API proxied to 8765).

## Tests

```bash
cd backend && python -m pytest -q          # 216 tests, about 45 seconds
```

```bash
cd frontend && npm run check               # lint + build
```

```bash
CHROME_PATH=/path/to/chrome node scripts/crawl.mjs   # every screen at phone and desktop width (QA server running)
```

## Deploy

On Railway: see **[docs/DEPLOY_RAILWAY.md](docs/DEPLOY_RAILWAY.md)**. In short, one image, two services:

| Service | Start | Notes |
|---|---|---|
| web | `uvicorn app.main:app` (image default) | pre-deploy `python -m app.db.migrate`, healthcheck `/api/health/ready` |
| worker | `python -m app.workers` | no public domain |

plus MongoDB and a Railway Storage Bucket (or any S3-compatible bucket). Service settings are made on the services in Railway (the guide lists every value); Railway no longer reads `railway.json` for new services. Anywhere else with Docker:

```bash
docker build -t practice-os .
```

```bash
docker run --env-file backend/.env practice-os python -m app.db.migrate
```

```bash
docker run --env-file backend/.env -p 8000:8000 practice-os
```

```bash
docker run --env-file backend/.env -e RUN_JOBS=true practice-os python -m app.workers
```

All settings are in `backend/.env.example`. Production refuses to boot with unsafe values.

## Where things are

| Path | What |
|---|---|
| `backend/app/api` | HTTP layer: routers, request context, middleware, error shape |
| `backend/app/core/engines.py` | the three engines, 15 outcomes and employee names: the one place they are defined |
| `backend/app/domain` | business actions by bounded context: sales, documents, billing, engagement, workspace, automation, analytics, and the office ones: authority, revenue, success, journey |
| `backend/app/auth` | OTP login, sessions, accounts |
| `backend/app/agents`, `backend/app/automations` | employee (agent) runtime and plans, automation engine |
| `backend/app/integrations` | WhatsApp, SMS, email, calendar, video, notetaker, file storage, LinkedIn, AI |
| `backend/app/db` | Mongo client, collections, indexes, tenant scoping, locks, migrations |
| `backend/app/workers` | scheduled jobs and the worker process |
| `frontend/src/app` | consultant app: `features/`, `ui/`, `widgets/`, `layout/`, route table |
| `frontend/src/client` | client pages bundle (forms, booking, files, invoices, portal) |
| `frontend/src/shared` | API client and hooks, formatting, styles |
| `scripts/` | QA server, crawl, load scenarios, Locust file, doc generator |
| `docs/` | architecture, Railway deploy, handover, backend design, screen map, API and agent specs, QA and load reports |

Start with **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.
