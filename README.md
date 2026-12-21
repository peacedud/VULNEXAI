# VULNEX AI

**Discover. Verify. Secure.** A private workspace for offline software inventory, existing security evidence, human review, and report exports.

## Deploy on a domain

Run the full application from a private Git checkout on a Linux server with Docker Compose 2.24.4+ and Python 3.10+. Point your domain to that host and follow the [HTTPS deployment guide](docs/DEPLOYMENT.md) to configure access and storage. Replace the example hostname with your domain.

```sh
python3 scripts/deploy.py review.example.org --check
python3 scripts/deploy.py review.example.org
```

Caddy provides automatic HTTPS. The API, database, Redis and analysis workers remain private. GitHub Actions checks changes without requiring access to your server.

## What you can do

1. Register, name a project, and confirm your authorization.
2. Upload a source file, dependency manifest, CycloneDX JSON, ZIP export, or SARIF 2.1.0 report. Use a website or repository URL as an exact reference for an attached export. No target is contacted.
3. Watch real Celery events. Inspect language counts and dependency declarations, imported findings, duplicate counts, and evidence checks. A flexible version is an informational reproducibility note.
4. Add a human review and supporting note. Choose findings and researcher information, save a redacted draft, and download PDF, Markdown, CSV, JSON, or SARIF.

The review edition does not discover vulnerabilities in live websites or repositories. It does not fetch code, run vulnerability scanners, execute code, validate exploits, or submit reports. See [scope, limitations and operational guidance](docs/OPERATIONS.md) before handling real data.

## Local development

Use Linux, Python 3.12, libseccomp.so.2, Node.js 24 and Docker Compose v2. Start in the repository root. On macOS or Windows run the Linux containers instead of a native worker.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r apps/api/requirements.txt pytest pypdf
python scripts/setup.py
chmod 644 database/init.sh
docker compose up -d --wait
alembic upgrade head
npm ci --prefix apps/web
```

Run the following foreground commands in separate terminals from the repository root. Activate the Python environment in each Python terminal.

```sh
uvicorn main:app --app-dir apps/api --host 127.0.0.1 --port 8100
PYTHONPATH=apps/api:services/analysis-worker celery -A jobs worker -c 2 --loglevel INFO
PYTHONPATH=apps/api:services/analysis-worker celery -A jobs beat -s /tmp/vulnex-schedule
npm run dev --prefix apps/web
```

Open [localhost:3000](http://localhost:3000). Use **Get started** to register with a password of 12 or more characters. The local mode uses Argon2id and an eight-hour session. It does not send email. Enabling Supabase authentication requires project credentials and redirect setup.

For a first test, upload [the synthetic SARIF fixture](tests/fixtures/review.sarif) or [the sample manifest](tests/fixtures/requirements.txt) in File upload mode. The former contains one artificial documentation review item. The latter has a flexible dependency declaration. Nothing is seeded into a user's projects.

## Docker

Run `python scripts/setup.py` to generate a private local .env. It preserves an existing file. Use the following command with BuildKit enabled.

```sh
chmod 644 database/init.sh
docker compose -f docker-compose.yml -f compose.app.yml up --build -d
```

The base Compose file runs PostgreSQL and Redis. The overlay adds migrations, the API, an internal worker, the retention scheduler, and the web service. Use the same pair of files with `ps`, `logs`, or `down`. Retain the database volume and generated credentials together. Do not use the host and container versions of a service on the same port.

## Verification

Run these commands against a dedicated test database and Redis instance with the worker running. The browser test also requires the UI and API and a local-mode account flow. It creates and deletes a temporary account.

```sh
python -m pytest -q tests
python scripts/benchmark.py
npm run check --prefix apps/web
npm run build --prefix apps/web
python -m pip install playwright
CHROMIUM=/usr/bin/chromium python tests/e2e/workflow.py
```

Read the [architecture and checklist](docs/ARCHITECTURE.md), [operations guide](docs/OPERATIONS.md) and [test notes](docs/VERIFICATION.md). The gateway serves [OpenAPI JSON](http://localhost:3000/api/v1/openapi.json). Local FastAPI also offers Swagger at http://127.0.0.1:8100/api/v1/docs.
