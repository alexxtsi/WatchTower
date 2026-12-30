# WT-210 · Target Security

**Settings → Target Security** controls which private origins WatchTower may contact. Enter an exact hostname (ASCII DNS labels, including punycode) or IP literal, protocol and port. Use bare IPv6 addresses in approvals and brackets in monitor URLs. Case and a final DNS root dot are normalized. Pick a service you control: approval covers **every path** on the origin and **every private address** that hostname resolves to. An IP approval does not approve aliases. No wildcard, CIDR, credentials, query, fragment or proxy is supported.

| Class | Decision |
|---|---|
| Public, globally routable HTTP(S) | Allowed without an approval, subject to special-address exclusions |
| Private: RFC 1918 or IPv6 ULA | Requires the matching enabled instance approval |
| Loopback, link-local, metadata, unspecified, multicast, other special/reserved or transition ranges, unsupported scheme, unresolved or mixed-class answers | No request. Approval cannot override this decision |

The monitor form opens settings in a separate tab. Save the approval there, then return to the original tab and submit the existing draft. Expand the associated monitor list before changing an origin, disabling it, or deleting it. Revocation does not delete monitors, history or incidents. A policy-blocked monitor keeps its last actual result and failure count. Re-enabling approval restores eligibility at the next authorization; paused monitors remain paused. A request already admitted may finish.

```mermaid
flowchart TD
    A[Create or edit] --> V[Validate URL and normalize origin]
    M[Manual check] --> R{Legacy review required?}
    S[Scheduler claim or retry] --> R
    R -->|No| V
    R -->|Yes| B[Policy blocked: no observation or incident]
    V --> D[Resolve A and AAAA addresses with system resolver]
    D --> C{Class of all addresses}
    C -->|Private| P{Enabled exact approval in PostgreSQL?}
    P -->|No| B
    C -->|Blocked, unresolved or mixed| B
    C -->|Public| OK[Authorized]
    P -->|Yes| OK
    OK -->|Configuration| SAVE[Save monitor]
    OK -->|Execution| H[Connect to one numeric IP with original Host and TLS name]
    H --> O[Record actual check; never follow redirects]
```

`security/targets.py` separates origin parsing, address classification, and authorization. The latter takes an `ApprovalLookup` and optional trusted `ExecutionContext`. The API and worker supply the monitor ID for existing monitors; neither trusts identity from request JSON. In this release all authenticated sessions are verified by the existing auth service as the configured operator. All approval writes also require the session CSRF token. If login is opened to additional users, introduce an administrator dependency **before** allowing those sessions to use the approval endpoints. Future ownership, team scope and audit records can use server-derived identity in the policy context and repository. No such roles or records exist today.

`/api/v1/approved-targets`: GET list, POST create; GET/PUT/PATCH/DELETE `/{id}`; GET `/{id}/monitors`. PATCH accepts only `enabled`. Duplicate origin: 409. Policy denial: 403 with a readable `detail` and machine-readable `code`. Monitor responses add `requires_review` and nullable `policy_blocked`; `status` remains the last observation. Scheduler denials close the execution attempt without recording a check or advancing incident thresholds.

## Upgrade

Stop the old scheduler and API before migrating. Back up the database. Migration `0a2100000001` creates an **empty** approvals table and marks all existing monitors for review, including previously off-list public URLs. No URLs, check results, incidents or pause settings are rewritten. An authenticated, policy-valid full monitor save clears review. Merely restarting, enabling an approval, or pausing/resuming a monitor does not. Replace loopback and legacy TCP targets with an authorized HTTP(S) service before saving. The sole previously executable TCP origin was loopback and is now permanently blocked.

The shipped allowlist was a Python constant, not a deployment environment setting. `WT_TRUSTED_ORIGINS` governs browser requests, not monitor destinations. Custom installations with an environment-based list must manually review each entry; do **not** import path entries as host-wide approvals. No boot-time seeding runs, so deleted approvals stay deleted. Downgrade removes approval and review metadata and reinstates the old application's security semantics.

## Security limits

The policy uses the system resolver's IPv4/IPv6 stream addresses on each authorization. DNS timeouts follow system resolver settings. Monitor list rendering also evaluates policy, so many slow DNS names may delay the dashboard. A fresh HTTP client uses only a validated numeric IP, with proxies and redirects disabled and the original host for certificate verification. The first allowed address is used; there is no automatic fallback. Ingress routing, DNS, NAT and private services that themselves proxy requests remain operator trust boundaries. Keep infrastructure-specific control planes unreachable from the checker network. See the [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

## Acceptance

Use an existing disposable PostgreSQL database owned by the test role, installed API and frontend dependencies, and Node 24. From the repository root:

```sh
(cd apps/api && export DATABASE_URL= DB_NAME=watchtower_test WT_TEST_POSTGRES=1 &&
 .venv/bin/python -m alembic upgrade head && .venv/bin/python -m alembic check &&
 .venv/bin/python -m pytest -q)
(cd apps/frontend && node --test tests/monitor-form.test.mjs && npm run build)
```

Expect head `0a2100000001`, no schema drift and passing suites. In a **disposable** Compose project with local settings configured, run:

```sh
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 120
docker compose ps -a
curl -fsS http://127.0.0.1:8080/health/ready
```

Expect migration exit 0, healthy services and `ready`. Sign in, approve a controlled private origin, create a monitor for it, and run a manual and a scheduled check. Disable its approval and retry: expect a blocked state and no new observation or outage incident. Restore the approval; check again. Repeat restoration with a paused monitor and verify it stays paused. Restart the API and scheduler after deleting the approval and verify it stays absent.
