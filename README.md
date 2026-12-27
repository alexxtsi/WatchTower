# WatchTower

WatchTower v0.1.0 is a local dashboard for manual HTTP and TCP monitoring.
Angular talks to FastAPI through a development proxy. PostgreSQL stores monitor
settings, the latest status and check history. See the [Sprint 1 board](docs/sprint-1.md).

## Run locally

### Local PostgreSQL container

The repository includes an optional standalone PostgreSQL 17 development service.
It does not alter or copy the native PostgreSQL database.

From the repository root, initialize the example environment:

```sh
cp .env.example .env
```

Replace both example passwords in `.env`. Then start and verify the database:

```sh
docker compose up -d db
docker compose ps
docker compose exec db pg_isready -U watchtower_admin -d watchtower
```

The last command should report `accepting connections`. The bootstrap creates
`watchtower_app` as a non-superuser role with database and public-schema access
for Alembic migrations and application CRUD.

Configure native API access from `apps/api/.env` by setting:

```text
DB_HOST=127.0.0.1
DB_PORT=5433
DB_NAME=watchtower
DB_USER=watchtower_app
DB_PASSWORD=<container app password>
```

Alternatively, use one `DATABASE_URL` value in `apps/api/.env`:

```text
DATABASE_URL=postgresql+psycopg://watchtower_app:<container app password>@127.0.0.1:5433/watchtower
```

`DATABASE_URL` takes precedence over `DB_*`. Native PostgreSQL configuration
remains available by removing `DATABASE_URL` and restoring the native host,
port and credentials. No existing database is copied automatically.

Run migrations and start the native API separately:

```sh
cd apps/api
python -m alembic upgrade head
python -m uvicorn watchtower.main:app
```

Stop the container without deleting data:

```sh
docker compose stop db
```

Start it again with:

```sh
docker compose start db
```

To remove the container but preserve data:

```sh
docker compose down
```

To verify persistence, create or update a monitor, stop/start the database,
restart the API, and confirm the data remains through the dashboard. The named
volume `watchtower_postgres` stores the container database data.

To completely delete local container data, the explicit destructive command is:

```sh
docker compose down -v
```

Do not run it unless containerized test data is disposable.

Tested with Python 3.10, PostgreSQL 14, Node 22 and npm 10. Keep both servers
on loopback. Login is not wired yet; setup provisions the operator account for
the upcoming auth slice. Anyone with API access can change or delete all
monitors. Use only lab data and keep credentials out of URLs.

### Authentication setup

After migrating the database, provision the local operator once:

```sh
cd apps/api
python -m watchtower.provision_operator
```

Authentication is a local operator login. The API uses an HttpOnly session
cookie and synchronizer-token CSRF protection:

- `WT_SESSION_SECURE=true` (default) uses `__Host-wt_session` and HTTPS cookies.
- For explicit local HTTP development, set `WT_SESSION_SECURE=false`; this uses
  `wt_session` instead.
- `WT_TRUSTED_ORIGINS` is a comma-separated exact-origin allowlist, for example
  `http://127.0.0.1:4200`. Login accepts requests only from those origins.

Authenticated monitor routes require `X-CSRF-Token` on POST, PUT, DELETE and
logout requests. Health liveness and readiness probes remain public.

The auth contract is:

- `POST /api/v1/auth/login` — JSON login; returns
  `{"username":"operator","csrf_token":"..."}` and sets the HttpOnly cookie.
- `GET /api/v1/auth/session` — returns the same username/CSRF shape; 401 means no valid session.
- `POST /api/v1/auth/logout` — requires `X-CSRF-Token`; revokes only the current session.
- `PUT /api/v1/monitors/{id}` — use `enabled=false` to pause and `enabled=true` to resume.
  A paused Run Now request returns `409`.

Sessions expire 24 hours after creation or 60 minutes after last activity,
whichever comes first. Invalid or missing sessions return 401; failed CSRF
validation returns 403.

1. From a PostgreSQL administrator account, create a dedicated login and empty
   database. The password prompt keeps the password out of shell history.

   ```sh
   createuser --pwprompt watchtower_app
   createdb --owner=watchtower_app watchtower
   ```

2. From the repository root, set up the API. Edit the ignored `.env` file to
   match the connection and password. The database owner runs migrations.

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
   python -m uvicorn watchtower.main:app
   ```

3. In a second terminal at the repository root, run the fixture.

   ```sh
   python3 apps/api/labs/http_target.py
   ```

4. In a third terminal at the repository root, start the dashboard.

   ```sh
   cd apps/frontend
   npm ci
   npm run build
   npm start
   ```

Open [WatchTower](http://localhost:4200) and [API docs](http://127.0.0.1:8000/docs).
The proxy forwards `/api/**` to port 8000. The build output is in
`apps/frontend/dist/watchtower/browser`.

## Five-minute demo

1. Name a monitor **Lab**, choose the healthy endpoint, click **Add monitor**,
   then **Run Now**. Expect **up**, HTTP 200, a duration and a timestamp.
2. Use **Edit** and **Save changes** to switch to each target below, then run
   once per target. A changed URL resets the current status to pending.
3. Reload and select **History**. Each run has one row, newest first, including
   its original URL. Stop and restart Uvicorn to check persistence.
4. **Delete** asks for confirmation and permanently removes the monitor and
   its history together.

| Allowed target | Expected result |
| --- | --- |
| `http://127.0.0.1:8081/healthy` | Up, HTTP 200 |
| `http://127.0.0.1:8081/unavailable` | Down, HTTP 503 |
| `http://127.0.0.1:8081/slow` | Down, timeout after about 3 seconds |
| `http://127.0.0.1:8081/unknown` | Down, HTTP 404 |
| `tcp://127.0.0.1:8081` | Up with the fixture running, connection refused when stopped |

## API and verification

The collection is `/api/v1/monitors`. GET lists monitors and POST creates one
from `{"name":"Lab","url":"tcp://127.0.0.1:8081"}`. GET, PUT (full replacement)
and DELETE operate on `/{id}`. POST `/{id}/check` starts a new execution on
each request. A unique execution UUID identifies its single persisted result.
GET `/{id}/history?limit=20` returns 1–100 results at most. Timestamps use UTC.
Enabled monitors run automatically at their configured interval (10–3600 seconds)
when the separate scheduler is running. Run Now remains available independently.

The API accepts HTTP, HTTPS and TCP settings. Only the exact normalized lab
targets above can run. Redirects are disabled. A blocked target returns 403
without opening a connection or recording a result. Missing monitors return
404, invalid input 422 and unavailable storage 503. Errors use FastAPI's
`detail` field. A completed unhealthy check returns 200 with `healthy: false`.

From `apps/api` with the virtual environment active and the five DB variables
configured for a **disposable test database**, run the following checks.

```sh
python -m alembic upgrade head
python -m alembic check
WT_TEST_POSTGRES=1 python -m pytest -q tests/unit/test_due_slot.py tests/unit/test_pause_repository.py tests/unit/test_incident_policy.py tests/unit/test_telegram_notifications.py tests/integration/test_scheduler.py tests/integration/test_incidents.py tests/integration/test_notifications.py
WT_TEST_POSTGRES=1 python -m pytest -q
curl -f http://127.0.0.1:8000/health/live
curl -f http://127.0.0.1:8000/health/ready
curl -f http://127.0.0.1:8000/openapi.json -o /dev/null
```

Without `WT_TEST_POSTGRES=1`, pytest skips the live database test. The API
still reads connection settings at import. To simulate an outage safely,
start a separate Uvicorn process with an unused DB port. Readiness should
return 503 while liveness returns 200.

## Pause and resume monitors (WT-203)

Pause is a persisted monitor state, exposed by `enabled=false` and `paused_at`.
Pause and resume use the existing authenticated `PUT /api/v1/monitors/{id}` action
and require the `X-CSRF-Token` header.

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

Each process runs one check at a time and polls when idle. Run the lab fixture
on the scheduler's loopback interface; the same exact target allowlist and
HTTP/TCP timeouts apply as for Run Now. Ctrl-C or SIGTERM finishes in-flight
work before exit. Uvicorn does not start a scheduler.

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
  manual checks). Reload the dashboard to refresh due times, or click History
  for the latest results.

### Frontend pause, resume and stale states

The dashboard refreshes monitor status every five seconds while authenticated. Use
Pause and Resume in the monitor row; each request is sent once and requires the
existing CSRF header. Paused monitors show no next due time and do not expose a
Run Now action. Stale active monitors show `Stale · check overdue` whenever the
backend's `next_due_at` timestamp is already behind the browser clock. Last-check
timestamps come directly from `last_checked_at`.

Manual browser verification:

1. Pause an active monitor and confirm `Paused` and `Automatic monitoring suspended`.
2. Wait past the interval and confirm no history entry or status change occurs.
3. Resume and confirm a new next due time appears; no missed catch-up check runs.
4. Let an active monitor’s due time pass without a scheduler and confirm `Stale`.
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

Configure the optional Telegram integration in `apps/api/.env`:

```text
TELEGRAM_BOT_TOKEN=<bot token>
TELEGRAM_CHAT_ID=<chat id>
```

Leave both values blank to disable Telegram. The bot token is never stored in
notification rows or returned by API/UI responses.

Incident opening and resolution create pending notification rows. The sender
process is separate from Uvicorn and scheduler execution:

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
Replace the example registry with one your nodes can pull from.

```bash
IMAGE=alextsi037/team/watchtower:0.1.0
docker build -t "$IMAGE" apps/api
docker push "$IMAGE"
kubectl create namespace watchtower
```

Prepare a private file outside the repository using the five keys in
[apps/api/.env.example](apps/api/.env.example). Set DB_HOST to the PostgreSQL
service DNS name or external hostname. Use plain KEY=value lines without
quotes. The lab server shares the API Pod and listens only on loopback.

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
API. Use a database role with schema creation rights. The chart serves only
the API and fixture. Keep this unauthenticated deployment private.
