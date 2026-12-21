# Verification record

## Executed here

- Built the Next.js production bundle and type-checked the web client. Reviewed the landing page at 1440, 1280 and 390 CSS pixels. Inspected the upload form, findings editor, mobile dashboard and a three-page synthetic PDF. The PDF rendering check prompted a switch to embedded fonts.
- Applied the Alembic migration to PostgreSQL 17. Alembic reported no additional schema changes. Confirmed forced row policies on 17 tables. A second clean PostgreSQL container successfully initialized the application's non-superuser role without BYPASSRLS.
- Built the backend image with the environment's CA bundle provided as a temporary build secret. Ran the database, Redis, migration, FastAPI, Celery worker and Beat scheduler with Compose and the built Next.js app on the host. Confirmed UID 10001, a read-only worker filesystem, dropped capabilities and an internal-only network. During concurrent testing a worker health probe hit its 12-second timeout. A manual Celery ping and the subsequent scheduled health check passed. The Compose file now allows 25 seconds for the probe.
- The final Python suite passed 34 tests. Checks include account isolation, cross-user denials for events, reports and evidence, re-opening reviewed drafts, default-deny authorization, rejection of unsupported verification, rate limits, CSRF checks, cancellation, dropped artifacts, offline ZIP processing, completed and partial jobs, malformed input, duplicate consolidation, five export formats, and provider schema validation. Starlette warned that its httpx test client integration is deprecated.
- Tested web flows in headless Chromium with real HTTP requests. The workflow registered an account, created a project, uploaded the synthetic SARIF file, completed a queued job, saved a human review, downloaded a PDF, checked mobile dashboard width, and deleted the test account. The database then held zero profiles, scans and uploaded artifacts.
- Verified the application and health endpoint on the machine's non-loopback interface. The external hosted preview and restart after sleep have not been independently exercised.

## Domain deployment checks

Validated the rendered public HTTPS Compose configuration and the Caddyfile. Tests cover installation key generation, preserving the original keys, invalid domain inputs and closed service ports. A public DNS name and a hosting account were not provided. Certificate issuance and a live production deployment remain unverified.

## Measurement boundaries

[Benchmark JSON](benchmark.json) records a single run of six simple, synthetic requirements.txt cases. Its labels concern flexible dependency declarations only. These cases do not measure security detection quality, verification accuracy, or performance at scale.

OpenAI, Anthropic, Gemini, and Ollama responses were mocked for contract tests. No live AI request, OAuth session, recovery email or hosted Supabase integration was exercised. No third-party assessment, external disclosure, Vercel deployment, remote CI execution, frontend Docker build, penetration test, sustained load test, or independent security audit was performed. Use the operations guide to plan those checks appropriate to your environment.
