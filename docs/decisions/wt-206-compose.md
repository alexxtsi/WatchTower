# WT-206 · WatchTower on Docker Compose

Traefik replaces Nginx as the Compose entry point. Kubernetes Gateway API is
deferred to Sprint 5.

| Service | Role |
| --- | --- |
| `traefik` | Only published listener, bound to host loopback. File-based routers send `/api` and `/api/*`, `/health/live` and `/health/ready` unchanged to FastAPI. Other paths go to Caddy. Traefik's own `/ping` is bound to its container loopback. |
| `frontend` | Node 24 builds Angular from the lockfile. The runtime image serves only the built assets with non-root Caddy. |
| `api` | FastAPI serves the relative `/api/v1` URLs used by the dashboard. The browser uses one origin; existing session-cookie, trusted-origin and CSRF rules apply. |
| `scheduler` | Runs `python -m watchtower.scheduler` continuously in its own container. |
| `notifications` | Runs one `python -m watchtower.notification_delivery` polling process. The API queues test sends with HTTP 202. Keep one sender per database since pending deliveries aren't claimed across senders. |
| `migrate` | A one-shot `alembic upgrade head`, after PostgreSQL is healthy. FastAPI and both workers wait for a successful exit. |
| `db` | PostgreSQL 17 keeps the existing `watchtower_postgres` volume at `/var/lib/postgresql/data`. The application role owns its migrated objects; bootstrap runs only on an empty volume. |
| `lab` | Loopback-only HTTP/TCP fixture on `127.0.0.1:8000`, using the existing exact target allowlist. |

FastAPI, the scheduler, the notification sender, the fixture and Alembic all
reuse the existing non-root Python image. FastAPI and the scheduler have
separate processes and filesystems but share the lab's network namespace
so both can reach the same allowed targets. Traefik reaches FastAPI on
`api:8001` using the lab's `api` DNS alias on the edge network. The backend
uses `db:5432` on the data network. The fixture and database have no published
ports in the full stack. Traefik uses no Docker socket or Docker provider.

The local Compose deployment uses HTTP on loopback; the environment template
sets the exact browser origin and opts into the existing local HTTP cookie
mode. PostgreSQL credentials and optional Telegram configuration are supplied at
runtime. Telegram delivery configuration also reaches the API so it can
report configured state and accept test requests.

Database, API, Caddy, Traefik and the fixture have service probes. Worker probes
check the expected process is running; verify a scheduled check and a delivered
message to confirm each loop is doing work. Long-running containers restart
on exit unless stopped. Compose health checks report health and gate startup;
an unhealthy result alone does not trigger a restart. Use the full
`down`/`up` sequence when upgrading or replacing the lab namespace.

See the [README](../../README.md#run-the-full-stack-with-compose-wt-206)
for startup, persistence verification and the PostgreSQL-only development
overlay.
