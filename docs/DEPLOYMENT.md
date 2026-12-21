# Deploy the full web application

This repository supports a single Linux server and a public HTTPS domain. GitHub stores the source and runs the test workflow. GitHub Pages serves static files and cannot host the API, database, queue or background processes.

## First deployment

1. Choose a dedicated Linux server with Docker Engine, BuildKit, Docker Compose 2.24.4 or newer, Git and Python 3.10 or newer. The deploy command needs Docker access. Budget disk space for building Node and Python images as well as persistent data.
2. Point a DNS name you control at that server. Open inbound TCP ports 80 and 443 for Caddy. Check IPv6 as well as IPv4 if the name has an AAAA record. Keep SSH restricted to your administrative network.
3. Clone your private repository on the server with read-only access. Keep credentials out of the clone URL. Use the repository root as the working directory. Replace `review.example.org` below with the real name. A fresh checkout has no passwords. The first check writes a private `.env` and preserves it on subsequent runs.

```sh
python3 scripts/deploy.py review.example.org --check
```

4. Decide who can register before exposing the application. The default local account mode permits self-registration. For an internal installation restrict access at the perimeter or configure approved users through Supabase with sign-ups disabled. Read [account and data controls](OPERATIONS.md) before processing private material. Keep an encrypted backup of the generated secrets separate from the application host.
5. Launch the stack.

```sh
python3 scripts/deploy.py review.example.org
```

The script verifies the merged port bindings, HTTPS origin and worker isolation. It builds two application images, starts the database, runs migrations and starts Redis, FastAPI, the worker, the scheduler, Next.js and Caddy. Caddy obtains and renews the certificate. The deployment command checks the public health endpoint before reporting success. Only the gateway publishes ports. Client requests to the API stay on the web origin.

## Verify and maintain

Visit your HTTPS URL. Confirm account access, upload the labeled fixture in `tests/fixtures/review.sarif`, wait for the worker to finish and export a PDF. Remove that test project afterward. The health endpoint checks PostgreSQL and Redis. A worker still needs a functional check.

The production project name is `vulnex-live`. To check service status or certificate errors, substitute the same hostname.

```sh
export SITE_HOST=review.example.org
export COMPOSE_PROJECT_NAME=vulnex-live
export COMPOSE_FILE=docker-compose.yml:compose.app.yml:compose.production.yml
docker compose ps
docker compose logs --tail=80 gateway worker
```

For updates, back up the database, verify the intended Git revision, fetch the reviewed changes with `git pull --ff-only`, then rerun the deployment command. The server retains its own `.env`, PostgreSQL volume, Redis volume and certificate state. Do not remove volumes as part of an upgrade. Restore a compatible database backup if a rollback crosses an incompatible migration.

The supplied GitHub workflow runs tests and builds on push and pull request. It has read-only repository permissions. It has no access to the deployment host and cannot publish changes there automatically. This avoids placing server credentials in GitHub. External authentication and AI providers need their own configuration. Review [operations and limitations](OPERATIONS.md) before production use.
