# WT-209 · Monitor management

Sign in as `operator` and use **Create monitor** on the dashboard. **Edit**
loads a copy of the configuration; **Cancel** discards that draft. Search
matches the name or target and combines with the status filter. **View details**
shows the current configuration and the most recent 20 checks. Pause keeps
the last result and history, suspends scheduling and disables Run Now. Deleting
a monitor after confirmation also deletes its related history.

## API and storage

`POST /api/v1/monitors` creates a monitor; `PUT /api/v1/monitors/{id}` replaces
its configuration. `name` (1–100 characters after trimming) and `url` are required.

| Field | Accepted values | Default |
| --- | --- | --- |
| `description` | Up to 1000 characters | Empty string |
| `method` | `GET`, `HEAD` | `GET` |
| `interval_seconds` | Integer, 10–3600 | 60 |
| `timeout_seconds` | Integer, 1–30; HTTP client timeout | 3 |
| `expected_status_code` | Integer, 100–599, or `null` for any 2xx | `null` |
| `enabled` | Boolean | `true` |
| `failure_threshold` | Integer, 1–100 | 3 |

`GET` on the collection or a monitor returns the configuration and status,
including `last_elapsed_ms` (`null` before a result). **PAUSED** takes display
precedence over the last known `status`. `PATCH /api/v1/monitors/{id}` with
`{"enabled": false}` or `{"enabled": true}` changes only scheduling state.
`POST /{id}/check`, `GET /{id}/history`, and `DELETE /{id}` under the same
collection keep their contracts. All monitor routes require a session;
mutations require the CSRF token. A completed unhealthy check returns `200`
with `healthy: false`; a paused check returns `409`.

New or changed targets must exactly match an existing allowed HTTP/HTTPS URL
or the write returns `403`. No HTTPS URL is currently allowlisted. Invalid
configuration returns `422` without echoing the submitted values. Legacy TCP
targets can continue running if previously allowed; off-list targets cannot
run. Query strings and fragments on old targets are redacted in responses.
Use Pause/Resume or Delete to manage these without re-entering the URL.

Migration `f91a273dc650` adds settings to `monitors` and backfills the elapsed
time from the check matching each monitor's last result. It preserves monitor
IDs, history, due times, and the previous GET/3-second/any-2xx behavior.

## Verification

For backend validation, use the native virtual environment and the **disposable**
`watchtower_test` database described in the [README](../README.md#api-and-verification).
From `apps/api`:

```sh
(
  export DATABASE_URL= DB_NAME=watchtower_test WT_TEST_POSTGRES=1
  .venv/bin/python -m alembic upgrade head &&
  .venv/bin/python -m alembic check &&
  .venv/bin/python -m pytest -q
)
```

Expected: migration at `f91a273dc650`, no schema drift. Monitor API tests exercise
create/edit/delete, rejected targets, auth/CSRF, state changes, HTTP settings and
persistence. Scheduler tests use isolated schemas.

From `apps/frontend`, using Node 24 and the locked dependencies:

```sh
npm ci
node --test tests/monitor-form.test.mjs
npm run build
```

For the full-stack check, use a **disposable** Compose project with the root
environment and loopback HTTP settings described in the README. From the repo root:

```sh
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 120
docker compose ps -a
curl -fsS http://127.0.0.1:8080/health/ready
```

Expect `migrate` to exit 0, long-running services to be healthy, and readiness
to report `ready`. On a new volume, run
`docker compose exec api python -m watchtower.provision_operator` once.

With Chrome and a matching ChromeDriver installed locally, start
`chromedriver --port=9515` in a separate terminal. From `apps/frontend`, run:

```sh
node tests/monitor-workflow.mjs
```

Sign in manually in the window it opens. The test uses only the dashboard to
reject an off-list URL, create, edit, pause, reload, view, resume, run a
check, and delete its uniquely named monitor. It does not read credentials.
If interrupted, delete the `WT-209 smoke` monitor from the dashboard. The
production stack does not contain a fixture listening on port 8000: a completed
**DOWN** check with a duration and a history entry is expected there.

For a manual scheduler check, create a temporary monitor for
`http://127.0.0.1:8000/healthy` with a 10-second interval. After one interval,
open **View details** and verify a scheduled result is present. Pause, wait
another interval, and reopen details: there should be no new check. Resume,
verify a fresh due time, then delete the temporary monitor.
