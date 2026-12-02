# Online deployment

The root `render.yaml` deploys the existing FastAPI API and built React frontend as one HTTPS web service in Singapore. Python runs in each visitor's browser; Gemini calls run on the server. Other laptops need only a browser, and the development laptop can be switched off after deployment.

## Resources to review

- One paid web service with 0.5 CPU and 512 MB RAM (`0.5c-512mb`).
- One 1 GB persistent disk mounted at `/var/data`.
- SQLite stored at `/var/data/coding_tutor.db`, with a single service instance and worker.
- Manual deployments from `feature/online-deployment`; Git pushes do not automatically redeploy the service.

Review the current total in Render before creating these resources. This configuration is not a free deployment. [Render pricing](https://render.com/pricing) and [persistent disk documentation](https://render.com/docs/disks).

Render's free web service cannot keep a local SQLite database across restarts, redeploys, or idle shutdowns. Do not switch this configuration to a free service and remove its disk for real learner data. A free demonstration would need a separate durable database and corresponding application changes.

## Deploy

1. Sign in to [Render](https://dashboard.render.com/) and create a Blueprint from `sreebhargava-cpu/coding_tutor`.
2. Select `feature/online-deployment` and the root `render.yaml` file.
3. Supply `GEMINI_API_KEY` in Render's secret environment settings. The Blueprint prompts for it; neither the key nor a local `.env` file belongs in Git. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`.
4. Review the service, disk, and charges, then apply the Blueprint. The build installs dependencies, builds React, and checks the bundled Python runtime. Startup creates/migrates the database and seeds all 200 problems.
5. Wait for a successful deploy and open the service's returned HTTPS URL. Create an account, run a problem, and request a concept explanation. Successful live responses show a Gemini source; unavailable or quota-limited AI is labeled as fallback.

The hosted database starts fresh. Local accounts, progress, classrooms, and custom problems are not uploaded automatically. All laptops using the hosted URL share the hosted database. Existing local sessions do not sign you in to the new origin. Do not copy a live SQLite file to the service; plan a stopped-service backup/import separately if local records must be moved.

## Verify and maintain

- `GET /api/health` returns `{"status":"ok"}` after startup and seeding finish. Render uses this path for health checks.
- `GET /api/status` reports whether an AI client is configured; it does not prove the provider has quota. Verify a real authenticated tutoring request as well.
- Register a temporary learner, submit a solution, restart the service, and confirm the account and progress persist before sharing the URL widely.
- Redeploy manually after reviewed Git changes. Keep the persistent disk and `DATABASE_URL` when rebuilding. A code rollback does not roll back database changes.
- Back up SQLite using its backup API or during a stopped-service maintenance window. Disk persistence is not a substitute for an application backup.

To reproduce the build locally, run `python scripts/render_build.py` using an activated virtual environment and Node.js 24. This build does not read `.env`, call Gemini, or initialize a database. The production start command is in `render.yaml`; use a local port such as `8421` in place of `$PORT` when testing.
