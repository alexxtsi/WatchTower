# WatchTower

WatchTower manages HTTP/HTTPS monitors and continues checking existing allowlisted TCP monitors. Angular talks to FastAPI, and
PostgreSQL stores monitors, check history, incidents and notification delivery
state. See the [Sprint 2 backlog](docs/sprint-2.md) and the
[Compose architecture](docs/decisions/wt-206-compose.md).

## Run the full stack with Compose (WT-206)

Use Docker with a current Compose v2 plugin. From the repository root, create
the root `.env` if you don't already have one:

```sh
test -f .env || (umask 077; cp .env.example .env)
```

Set distinct `POSTGRES_USER` and `POSTGRES_APP_USER` names and fill in both
passwords. For an existing volume, keep the database name, roles, passwords and
Compose project name that created it. The new bootstrap runs only on an empty
volume. It does not change existing passwords or copy a native database.

The example uses loopback HTTP at `http://127.0.0.1:8080` and explicitly sets
`WT_SESSION_SECURE=false` for local HTTP. Add those settings if reusing an older
`.env`. If changing `WT_TRAEFIK_PORT`, update `WT_TRUSTED_ORIGINS` and use that
exact origin in the browser. For [production HTTPS](docs/decisions/wt-208-auth.md#https-and-local-http),
set `WT_SESSION_SECURE=true` and use the exact public HTTPS origin. Leave both
Telegram values blank to disable delivery, or set both to enable it. The full stack reads the root `.env`;
`apps/api/.env` is for native development.

```sh
docker compose config --quiet
docker compose config --services
docker compose build
docker run --rm --network none --entrypoint sh watchtower-api:local \
   -ec 'test ! -e /app/labs && test ! -e /app/tests'
docker compose up -d --wait --wait-timeout 120
docker compose ps -a
```

The configured services should be `db`, `migrate`, `api`, `scheduler`,
`notifications`, `frontend` and `traefik`. The image check should exit silently
with status `0`. `migrate` should be `Exited (0)` and the other services healthy.
PostgreSQL must be healthy before Alembic runs, and FastAPI, the scheduler and
the notification processor wait for Alembic to succeed. If startup fails, check
`docker compose logs db migrate` before proceeding.

If an older volume may have been initialized without the app role, check for it:

```sh
docker compose up -d --wait db
docker compose exec db sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\du"'
```

Only if the configured app role is absent, apply the bootstrap and retry startup:

```sh
docker compose exec db sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /docker-entrypoint-initdb.d/01-watchtower-app.sql'
docker compose up -d --wait --wait-timeout 120
```

For a new database, provision the `operator` administrator once. The CLI
prompts twice without echoing the password. Existing operator credentials
remain valid:

```sh
docker compose exec api python -m watchtower.provision_operator
```

To reset the password from the repository root, run
`docker compose exec api python -m watchtower.provision_operator --reset`.
This signs out all current sessions. Provisioning and reset require terminal
access and a password of 15–1024 characters.

Open [WatchTower](http://127.0.0.1:8080). A signed-out browser is redirected to
`/login`. Verify routing and host port bindings
from the repository root (adjust the port if configured differently):

```sh
curl -fsS http://127.0.0.1:8080/ -o /dev/null
curl -fsS http://127.0.0.1:8080/login -o /dev/null
curl -fsS http://127.0.0.1:8080/health/live
curl -fsS http://127.0.0.1:8080/health/ready
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/api/v1/auth/session
docker inspect --format '{{.Name}} {{json .HostConfig.PortBindings}}' $(docker compose ps -q)
```

Expect the dashboard HTML, liveness `ok`, readiness `ready`, and `401` for an
unauthenticated session. Only Traefik should have a host port binding.

1. Sign in and confirm the monitor form starts with an empty **Target URL**
   field. If an allowed target is reachable from the check processes, verify
   **Run Now** and a scheduled run in **View details** after one interval.
2. With the browser signed in, run
   `fetch('/api/v1/auth/logout', {method: 'POST'}).then(r => r.status)` in the
   browser console. Expect `403` and a still-valid session. Use the dashboard's
   logout button to verify the CSRF-protected request succeeds.
3. If Telegram is configured, click **Send test notification**. The API queues
   one row; the notification processor should mark it Sent and deliver one
   message to the configured chat.
4. Verify that an existing monitor and its history survive a database restart
   and a full shutdown/recreation. In a fresh deployment, use a temporary
   paused monitor to verify the configuration persists.

   ```sh
   docker compose restart db
   curl -fsS --retry 10 --retry-delay 2 http://127.0.0.1:8080/health/ready
   ```

   Reload the dashboard and verify the same monitor and prior history. Then run:

   ```sh
   docker compose down
   docker compose up -d --wait --wait-timeout 120
   ```

   Verify the same monitor and history again. `docker compose down` removes
   containers and networks while preserving `watchtower_postgres`. Do not add
   `--volumes`. For an upgrade, use `docker compose down --remove-orphans`, then
   `docker compose up -d --build --wait --wait-timeout 120` so Alembic runs
   before the new application containers start. `--remove-orphans` also removes
   retired containers from this Compose project. Existing monitor data is
   preserved; pause monitors that depend on the retired fixture before the
   upgrade if you want to avoid failed checks and incident alerts.

Run the auth regression suite from `apps/api` with the virtual environment active
and connection settings for a [disposable test database](#api-and-verification).
The auth and scheduler suites create isolated schemas in that database:

```sh
WT_TEST_POSTGRES=1 python -m pytest -q \
  tests/unit/test_passwords.py tests/unit/test_provision_operator.py \
  tests/integration/test_auth_api.py tests/integration/test_auth_repository.py \
  tests/integration/test_auth_storage.py tests/integration/test_dashboard.py \
  tests/integration/test_scheduler.py tests/integration/test_notifications.py
```

## Run locally

### Local PostgreSQL container

To run the API and dashboard natively with containerized PostgreSQL, use the
same root `.env` and run only `db` with the development overlay. Stop the full
stack with `docker compose down` first if it's running. The default localhost
port is `5432`; set `WT_DEV_DB_PORT=5433` in the root `.env` if native PostgreSQL
already uses `5432`.

```sh
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml up -d --wait db
docker compose -f compose.yaml -f compose.dev.yaml port db 5432
```

The last command should show `127.0.0.1:5432` or the configured development port.

Set the following in `apps/api/.env`, using your selected host port and
the application role credentials:

```text
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=watchtower
DB_USER=watchtower_app
DB_PASSWORD=<container app password>
```

`DATABASE_URL`, if set, takes precedence over `DB_*`. Apply migrations from
the native API environment as described below. When done with PostgreSQL-only
development, remove its container without deleting data:

```sh
docker compose -f compose.yaml -f compose.dev.yaml down
```

### Authentication setup (WT-208)

After migrating the database, provision the local operator once:

```sh
cd apps/api
python -m watchtower.provision_operator
```

For native password reset, run `python -m watchtower.provision_operator --reset`
from the same environment. PostgreSQL persists the operator password hash
across restarts.

The API uses an HttpOnly, SameSite=Lax session cookie and synchronizer-token
CSRF protection:

- `WT_SESSION_SECURE=true` (default) uses `__Host-wt_session` and HTTPS cookies.
- For loopback HTTP development only, set `WT_SESSION_SECURE=false`; this uses
  `wt_session` instead.
- `WT_TRUSTED_ORIGINS` is a comma-separated exact-origin allowlist, for example
  `http://127.0.0.1:4200`. Login accepts requests only from those origins.

Monitor configuration and history, incidents, and notifications require a
session. Mutations and logout also require `X-CSRF-Token`. Health liveness
and readiness probes remain public.

The auth contract is:

- `POST /api/v1/auth/login` — JSON login; returns
  `{"username":"operator","csrf_token":"..."}` and sets the HttpOnly cookie.
  The instance allows ten credential attempts per minute across all API
  processes; excess attempts return `429` with `Retry-After`.
- `GET /api/v1/auth/session` — returns the same username/CSRF shape; 401 means no valid session.
- `POST /api/v1/auth/logout` — requires `X-CSRF-Token`; revokes only the current session.
- `PUT /api/v1/monitors/{id}` — use `enabled=false` to pause and `enabled=true` to resume.
  A paused Run Now request returns `409`.

Sessions expire 24 hours after creation or 60 minutes after last activity,
whichever comes first. Invalid or missing sessions return 401; failed CSRF
validation returns 403. See the [auth design](docs/decisions/wt-208-auth.md)
for the rate-limit tradeoff and HTTPS setup.

1. If using native PostgreSQL instead of the container, create a dedicated
   login and database from a PostgreSQL administrator account:

   ```sh
   createuser --pwprompt watchtower_app
   createdb --owner=watchtower_app watchtower
   ```

2. From the repository root, set up the API. Edit the ignored `.env` file to
   match the connection and password. Set `WT_SESSION_SECURE=false` and
   `WT_TRUSTED_ORIGINS=http://127.0.0.1:4200` for local HTTP development.

   ```sh
   cd apps/api
   python3 -m venv .venv
   . .venv/bin/activate
   python -m pip install -r requirements-dev.txt
   cp -n .env.example .env
   # Set DB_HOST, DB_PORT, DB_NAME, DB_USER and DB_PASSWORD in .env.
   python -m alembic upgrade head
   # Run once from an admin shell; enter the password at hidden prompts.
   python -m watchtower.provision_operator
   python -m uvicorn watchtower.main:app --port 8001 --no-access-log
   ```

3. In a second terminal at the repository root, start the dashboard.

   ```sh
   cd apps/frontend
   npm ci
   npm run build
   npm start -- --host 127.0.0.1
   ```

Open [WatchTower](http://127.0.0.1:4200) and [API docs](http://127.0.0.1:8001/docs).
The proxy forwards `/api/**` to port 8001. The build output is in
`apps/frontend/dist/watchtower/browser`.

See [native development check targets](docs/sprint-2.md#check-targets-in-native-development)
for a way to exercise the checkers locally.

## API and verification

The collection is `/api/v1/monitors`. GET lists monitors and POST creates one
from `name` and `url` fields. GET, PUT (full replacement)
and DELETE operate on `/{id}`. POST `/{id}/check` starts a new execution on
each request. A unique execution UUID identifies its single persisted result.
GET `/{id}/history?limit=20` returns 1–100 results at most. Timestamps use UTC.
Enabled monitors run automatically at their configured interval (10–3600 seconds)
when the separate scheduler is running. Run Now remains available independently.

New and retargeted monitors must use HTTP or HTTPS and exactly match the
[server allowlist](apps/api/watchtower/services/monitor_service.py).
The worker and manual checks independently enforce that same list. Existing TCP
and off-list monitors are retained. See [monitor management](docs/wt-209-monitors.md)
for the form, API, migration and Compose acceptance checks.
The current policy only allows specific loopback URLs on port 8000. The full
Compose stack supplies no listener there; without a reachable allowed target,
checks cannot succeed. Redirects are disabled. A blocked Run Now request returns
403 without opening a connection or recording a result. Missing monitors return
404, invalid input 422 and unavailable storage 503. Errors use FastAPI's `detail`
field. A completed unhealthy check returns 200 with `healthy: false`.

Run the backend checks from `apps/api` with the virtual environment active and
the DB variables configured for a **disposable test database**. The scheduler
suite creates isolated PostgreSQL schemas, so use a test role that owns the
test database or has `CREATE` on it. Access to the `public` schema alone is
insufficient.

For the Compose PostgreSQL service, create a separate test database once
from the repository root while `db` is running:

```sh
docker compose exec db sh -ec 'createdb -U "$POSTGRES_USER" -O "$POSTGRES_APP_USER" watchtower_test'
```

For native PostgreSQL, run `createdb --owner=watchtower_app watchtower_test`
as a PostgreSQL administrator on the same server the API uses. In `apps/api`,
keep `DB_HOST`, `DB_PORT`, `DB_USER` and `DB_PASSWORD` set for that server.
This command overrides `DATABASE_URL` and `DB_NAME` for the migration and
tests only:

```sh
(
  export DATABASE_URL= DB_NAME=watchtower_test
  python -m alembic upgrade head &&
    WT_TEST_POSTGRES=1 python -m pytest -xq --tb=short \
      tests/integration/test_dashboard.py tests/integration/test_scheduler.py
)
```

For full backend verification, point your connection settings at the
disposable database before running:

```sh
python -m alembic upgrade head
python -m alembic check
WT_TEST_POSTGRES=1 python -m pytest -q tests/unit/test_due_slot.py tests/unit/test_pause_repository.py tests/unit/test_incident_policy.py tests/unit/test_telegram_notifications.py tests/integration/test_scheduler.py tests/integration/test_incidents.py tests/integration/test_notifications.py
WT_TEST_POSTGRES=1 python -m pytest -q
curl -f http://127.0.0.1:8001/health/live
curl -f http://127.0.0.1:8001/health/ready
curl -f http://127.0.0.1:8001/openapi.json -o /dev/null
```

Without `WT_TEST_POSTGRES=1`, pytest skips the live database test. The API
still reads connection settings at import. To simulate an outage safely,
start a separate Uvicorn process with an unused DB port. Readiness should
return 503 while liveness returns 200.

## Pause and resume monitors (WT-203)

Pause is a persisted monitor state, exposed by `enabled=false` and `paused_at`.
Pause and resume use authenticated `PATCH /api/v1/monitors/{id}` with
`{"enabled":false}` or `{"enabled":true}` and require `X-CSRF-Token`.
Full configuration replacement with `PUT` still supports `enabled`.

- Paused monitors have no `next_due_at` and the scheduler does not claim them.
  A paused Run Now request returns `409 Monitor is paused`.
- The existing `status` remains the latest check result (`pending`, `up` or `down`)
  and is not changed to unhealthy by pausing. The UI prioritizes `Paused` over
  that status so pause is distinguishable from an unhealthy result.
- A stale monitor is one that is active and whose backend `next_due_at` timestamp
  is overdue. It is not the same as paused. WT-203 does
  not require stale thresholds and does not invent a stale status for paused
  monitors.
- Resume sets `paused_at` to null and creates a fresh due time one interval
  after resume. It does not replay missed slots.
- Pausing after an in-flight claim cancels that claim or prevents its result
  from being persisted. Concurrent resume starts a future cadence only.

## Run the scheduler (WT-202)

Use the same PostgreSQL configuration as the API. From `apps/api`, with the
API virtual environment active, apply the migration before restarting the API
and starting any schedulers:

```sh
python -m alembic upgrade head
python -m alembic check
python -m watchtower.scheduler --poll-seconds 1
```

Each process runs one check at a time and polls when idle. The scheduler
applies the same target allowlist and HTTP/TCP timeouts as Run Now. Ctrl-C or
SIGTERM finishes in-flight work before exit. Uvicorn does not start a scheduler.

* **Cadence:** New, migrated and re-enabled monitors first run one interval
  later. Changing the interval or URL starts a fresh cadence. A name edit or
  Run Now leaves the next slot alone. Disabled monitors have no next due time.
* **Catch-up:** The worker claims the latest due slot and advances by one
  interval from that slot, not from completion. For a one-minute monitor due
  at 10:00 and restarted at 10:03:20 UTC, it runs 10:03, skips 10:00–10:02
  without creating history for them, and is next due at 10:04.
* **Recovery:** PostgreSQL permits one running slot per monitor. Claiming
  commits before network I/O. After 60 seconds without completion another
  worker can retry once with the same execution UUID. If the second claim
  also times out, the slot becomes `interrupted` and regular scheduling resumes.
  A retry may contact the target twice; only the current attempt can commit a
  result. Disabling or retargeting a monitor, or changing its interval,
  cancels the outstanding claim; an already-started request cannot be recalled.
* **Results:** A completed check, including an unhealthy response or timeout,
  appears in ordinary history. A blocked target or checker exception marks
  the execution `failed` without inventing a target observation. Inspect
  `scheduled_executions` for slot time, latest attempt start, finish and state.
  Monitor responses add `next_due_at`; history adds `scheduled_at` (null for
  manual checks). Reload the dashboard to refresh due times, or click View details
  for the latest results.

### Frontend pause, resume and stale states

The dashboard refreshes monitor status every five seconds while authenticated. Use
Pause and Resume in the monitor row; each request is sent once and requires the
existing CSRF header. Paused monitors show no next due time and do not expose a
Run Now action. Stale active monitors show `Next scheduled check overdue` whenever the
backend's `next_due_at` timestamp is already behind the browser clock. Last-check
timestamps come directly from `last_checked_at`.

Manual browser verification:

1. Pause an active monitor and confirm `Paused` and `Automatic monitoring suspended`.
2. Wait past the interval and confirm no history entry or status change occurs.
3. Resume and confirm a new next due time appears; no missed catch-up check runs.
4. Let an active monitor’s due time pass without a scheduler and confirm the overdue notice.
5. Run Now, then confirm history, last check and status refresh without reloading.

## Incident management (WT-204)

Each monitor has a consecutive-failure threshold from 1 to 100, defaulting to 3.
An incident opens when that threshold is reached, remains active through further
failures, and resolves after one successful check. Paused monitors and stale
status alone do not create incidents.

The authenticated incident API exposes:

- `GET /api/v1/incidents` — active count and incident history.
- `GET /api/v1/incidents/active` — active incidents only.
- `GET /api/v1/incidents/history` — resolved incidents only.

Incident state is persisted with the opening and recovery execution UUIDs. The
opening failure group records all triggering checks. Reprocessing one execution
is idempotent; out-of-order results are evaluated by `checked_at` and protected
by monitor row locks and active-incident partial uniqueness.

The dashboard refreshes incident data every five seconds and shows active count,
monitor, status, start, recovery, duration and failure reason.

Manual verification:

1. Set a monitor threshold to 3 and run three failing checks; verify one active incident.
2. Run another failure; verify no duplicate active incident.
3. Run one success; verify the incident resolves.
4. Pause the monitor and confirm no incident opens for pause or stale state.
5. Reload and verify active/resolved incident history remains persistent.

## Incident management (WT-204)

Each monitor has a consecutive-failure threshold from 1 to 100, defaulting to 3.
An incident opens at the threshold, remains active through later failures and
resolves after one successful check. Pause and stale state alone do not create
incidents.

Authenticated incident endpoints:

- `GET /api/v1/incidents` — active count and incident history.
- `GET /api/v1/incidents/active` — active incidents only.
- `GET /api/v1/incidents/history` — resolved incidents only.

The migration adds `incidents`, `incident_failures`, `consecutive_failures` and
`failure_threshold`. Each check result is processed once by execution UUID.
Out-of-order results are evaluated by UTC check time; only the active incident
per monitor can be open. Paused monitors are excluded from incident evaluation.

The dashboard polls incidents every five seconds and shows monitor, status,
opening time, recovery time, duration and failure reason.

## Telegram notifications (WT-205)

Configure the optional Telegram integration in the root `.env` for Compose or
`apps/api/.env` for native development:

```text
TELEGRAM_BOT_TOKEN=<bot token>
TELEGRAM_CHAT_ID=<chat id>
```

Leave both values blank to disable Telegram. The bot token is never stored in
notification rows or returned by API/UI responses.

Incident opening, resolution and authenticated test requests create pending
notification rows. The sender is separate from Uvicorn and the scheduler.
Compose starts `notifications` automatically. To run the sender natively:

```sh
cd apps/api
python -m alembic upgrade head
python -m alembic check
python -m watchtower.notification_delivery --poll-seconds 5
```

The Notifications section shows configured status and history. Use the
authenticated **Send test notification** button while Telegram is configured.
History states are Pending, Sent or Failed, with attempts and sanitized errors.
A notification has at most three delivery attempts.

Manual verification:

1. Configure a test bot and chat ID, migrate, restart the API, and start the sender.
2. Send a test notification and confirm one Pending row becomes Sent.
3. Fail delivery by using a temporary invalid chat ID and confirm one row remains Failed after three attempts.
4. Open and resolve an incident and confirm exactly one pending row for each transition.
5. Repeat the same transition; confirm no duplicate notification row is created.
6. Confirm neither bot token nor token-shaped text appears in UI, logs or notification errors.

Automated verification:

```sh
cd apps/api
WT_TEST_POSTGRES=1 python -m pytest -q tests/unit/test_telegram_notifications.py tests/integration/test_notifications.py
```

## Deploy the API on RKE2

Use a kubeconfig pointing to your RKE2 cluster and a PostgreSQL database
reachable from its Pods. Run these commands from the repository root.
Replace the example registry with one your nodes can pull from and use a new
image tag for this build. The chart expects the API image to listen on port 8001.

```bash
IMAGE=alextsi037/team/watchtower:wt-207
docker build -t "$IMAGE" apps/api
docker push "$IMAGE"
kubectl create namespace watchtower
```

Prepare a private file outside the repository using the five keys in
[apps/api/.env.example](apps/api/.env.example). Set DB_HOST to the PostgreSQL
service DNS name or external hostname. Use plain KEY=value lines without quotes.

```bash
kubectl -n watchtower create secret generic watchtower-db \
  --from-env-file="$HOME/watchtower-db.env"
helm upgrade --install watchtower ./charts/watchtower -n watchtower \
  --set-string image="$IMAGE" --wait
helm test watchtower -n watchtower
kubectl -n watchtower port-forward svc/watchtower 8000:80
```

Open [the API docs](http://localhost:8000/docs) or check
[readiness](http://localhost:8000/health/ready). The Service is cluster-only.
For a private registry, add `--set 'imagePullSecrets[0].name=regcred'` to
Helm using an existing pull Secret in the same namespace. To reuse a database
Secret with another name, set `--set databaseSecret=my-secret`.

The chart runs the Alembic upgrade as an init container before starting the
API. Use a database role with schema creation rights. The chart deploys the API
only; the full application runs under Compose.
