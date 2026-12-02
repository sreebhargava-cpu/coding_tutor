# Free online deployment

The root `render.yaml` deploys the FastAPI API and built React frontend as one free Render HTTPS web service in Singapore. A separate Neon Free PostgreSQL database keeps accounts and progress when Render restarts or sleeps. Python runs in each visitor's browser; Gemini calls run on the server. Other laptops need only a browser, and the development laptop can be switched off after deployment.

## Free resources and limits

- One Render web service on the **Free** compute plan, with a single worker and no disk.
- One database in a **Neon Free** organization, preferably in AWS Singapore.
- Manual deployments from `feature/online-deployment`; Git pushes do not automatically redeploy the service.
- The existing Gemini API key and free-tier text model. Provider quotas still apply.

Keep both providers on their Free plans and do not add paid upgrades. Render sleeps after 15 minutes without inbound requests; waking it can take about a minute. Its included compute hours, bandwidth, and build minutes are limited. Neon Free currently includes 100 CU-hours and 1 GB of PostgreSQL storage per project; its compute sleeps after five minutes of inactivity and wakes on connection. Exhausted free allowances can suspend service. These are hobby/demo tiers, not an always-on production SLA. Check [Render's free limits](https://render.com/docs/free), [Neon pricing](https://neon.com/pricing), and [Neon plan limits](https://neon.com/docs/introduction/plans) before sharing with a large group.

The hosted configuration sets `REQUIRE_EXTERNAL_DATABASE=true`: missing PostgreSQL settings cause startup to fail instead of silently saving progress to Render's temporary filesystem. Local development still defaults to SQLite. PostgreSQL URLs using `postgres://`, `postgresql://`, or `postgresql+psycopg://` are supported; hosted connections require TLS. The small connection pool checks for stale connections after the database sleeps.

## Deploy

1. Sign in to [Neon](https://console.neon.tech/) and create a project in a **Free** organization. Select Singapore if available. Keep scale-to-zero enabled.
2. Obtain the project's pooled PostgreSQL connection string. Keep `sslmode=require` (or stricter) and any channel-binding setting. Treat the URL as a password; do not paste it into Git, chat, frontend code, or logs.
3. Sign in to [Render](https://dashboard.render.com/) and create a Blueprint from `sreebhargava-cpu/coding_tutor`. Select `feature/online-deployment` and the root `render.yaml` file. If a previous draft still shows paid compute or a disk, reload the plan from the updated branch.
4. Supply `DATABASE_URL` and `GEMINI_API_KEY` in Render's secret environment settings. The Blueprint prompts for both. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`. If AI is intentionally disabled, leave its key empty; custom AI question generation then remains unavailable.
5. Confirm the service uses **Free** compute and has **no disk**, then deploy. The build installs dependencies, builds React, and checks the bundled Python runtime. Startup creates a fresh PostgreSQL schema and seeds all 200 problems. Never point an unreviewed deployment at a database used by another app.
6. Wait for a successful deploy and open the service's returned HTTPS URL. Create an account, run a problem, and request a concept explanation. Successful live responses show a Gemini source; unavailable or quota-limited AI is labeled as fallback.

The hosted database starts fresh. Local accounts, progress, classrooms, and custom problems are not uploaded automatically. All laptops using the hosted URL share the hosted database. Existing local sessions do not sign you in to the new origin. Plan an explicit SQLite-to-PostgreSQL import separately if local records must be moved; copying the SQLite file to Render does not migrate it.

## Verify and maintain

- `GET /api/health` returns `{"status":"ok"}` after startup and seeding finish. Render uses this path for health checks.
- `GET /api/status` reports whether an AI client is configured; it does not prove the provider has quota. Verify a real authenticated tutoring request as well.
- Register a temporary learner, submit a solution, restart the service, and confirm the account and progress persist before sharing the URL widely.
- Redeploy manually after reviewed Git changes. Keep the Neon project and secret `DATABASE_URL` when rebuilding. A code rollback does not roll back database changes.
- Back up PostgreSQL using a database export. Data persistence and free restore windows are not substitutes for an independent backup.

To reproduce the build locally, run `python scripts/render_build.py` using an activated virtual environment and Node.js 24. This build does not read `.env`, call Gemini, or initialize a database. The production start command is in `render.yaml`; use a local port such as `8421` in place of `$PORT` when testing.

CI runs account, catalog, progress, learning, and classroom API tests against both SQLite and a disposable PostgreSQL 17 service. To run the PostgreSQL cases locally, set `TEST_POSTGRES_URL` to a test database before running `pytest backend/tests/test_api.py`. Each PostgreSQL case creates and removes only its own randomly named `tutor_test_...` schema; it does not use the application's public tables.
