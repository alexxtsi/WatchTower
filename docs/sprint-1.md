# Sprint 1 · WatchTower v0.1.0

**Local release gate passed.** The Sprint 1 release verified HTTP and TCP
checks and persisted history. For the current workflow, see
[native development check targets](sprint-2.md#check-targets-in-native-development).

## Review order

Each PR targets the previous row's branch. The starting point is
`feature/containerization` at `4cd512c`, which already includes the API
foundation, checker engines, database connectivity and container chart.

| Order | Head | Base | Review focus |
| --- | --- | --- | --- |
| 1 | `feature/WT-105-storage` | `feature/containerization` | Dependency pins, SQLAlchemy tables, constraints, Alembic and chart startup |
| 2 | `feature/WT-109-monitor-api` | `feature/WT-105-storage` | CRUD, target validation, atomic status and result writes, bounded history |
| 3 | `feature/WT-110-dashboard` | `feature/WT-109-monitor-api` | Angular form, monitor list, Run Now and results |
| 4 | `feature/WT-114-release` | `feature/WT-110-dashboard` | Installation, demo, verification and release notes |

## Issue board

| Item | State | Evidence |
| --- | --- | --- |
| WT-101 | Local board ready | Fresh clone had a clean index. Tracked-file checks found no .env, key files or common token signatures. GitHub publication pending. |
| WT-102 | Passed | Fresh Python 3.10 virtual environments installed pinned dependencies. pip check passed. |
| WT-103 | Passed | TestClient and live Uvicorn checks. Both probes, /docs and /openapi.json returned 200. |
| WT-104 | Passed | PostgreSQL 14 application role connected. With the DB port unavailable, readiness and monitor list returned 503 while liveness returned 200. |
| WT-105 | Passed | Alembic upgraded an empty database. Schema comparison was clean. Invalid intervals and duplicate execution IDs failed at the database boundary. |
| WT-106 | Passed | Create, list, get, replace and delete tests cover 404 and 422. Deleting a monitor removes its history. |
| WT-107 | Passed | Live lab returned HTTP 200, HTTP 503 and a timeout. Unit tests also cover redirect and transport errors. |
| WT-108 | Passed | Live TCP connection to the lab succeeded. Unit tests simulated refused connections, timeouts and other socket failures. |
| WT-109 | Passed | Each manual run stores one completed observation. Tests reopen the app against the same database and verify history, ordering and status. |
| WT-110 | Passed | Node 22, npm 10, Angular 20. Clean npm ci and production build passed. Dev proxy returned the API monitor list. |
| WT-111 | Passed | Chromium created, edited and deleted a lab monitor via the dashboard. |
| WT-112 | Passed | Chromium ran four real checks, reloaded the page and verified four history entries. |
| WT-113 | Passed locally | 70 pytest cases including PostgreSQL. Blocked HTTP/TCP targets invoked neither checker. Helm lint passed. |
| WT-114 | Local release | README demo, clean install and local v0.1.0 tag. Remote publication pending. |

## Limits

- Use only in a private lab. Authentication, scheduling and alerts belong to v1.0.
- A new POST requests a new check. A repeated write for the same execution UUID
  is rejected. There is no scheduler, retry queue or recovery of interrupted runs.
- History displays the latest 20 observations. Retention is manual. Deleting a
  monitor cascades to its history, and editing a URL preserves prior observations.
- The check suite covers the supplied acceptance scenarios. The numbered
  TC-001–014 specifications were unavailable for individual mapping.
- The Kubernetes chart was linted. No image was published or deployed to a cluster.
