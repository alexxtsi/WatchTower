# Sprint 2 · WatchTower MVP

| Item | Status | Scope |
| --- | --- | --- |
| WT-207 Production Cleanup | Implemented; deployment verification pending | Remove the target fixture and demo choices from production. Preserve data and the existing outbound policy. |
| [Image publishing (GitHub #8)](https://github.com/alexxtsi/WatchTower/issues/8) | Open | Publish release-tagged images and document how to pull them. This is separate from production cleanup. |

## Check targets in native development

For manual checks, run the API and scheduler natively so they share the host's
loopback interface. From the repository root, start the test-only fixture:

```sh
python3 apps/api/tests/fixtures/http_target.py
```

Enter `http://127.0.0.1:8000/healthy` or `tcp://127.0.0.1:8000` in the dashboard
to verify successful checks. The same HTTP listener serves `/unavailable`
(503), `/slow` (timeout), and `/unknown` (404) for failure checks. The fixture
binds only to loopback and is excluded from container builds. Automated
checker, dashboard and scheduler tests use mocks and do not require it.
