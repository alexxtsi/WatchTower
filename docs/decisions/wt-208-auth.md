# WT-208 · Single-administrator authentication

- The only administrator is `operator`, the account created by the existing
  provisioning CLI. There is no registration, default password, or external
  identity provider. The migration adds only a login budget table. Existing
  account rows and monitoring data are retained; other usernames cannot sign in.
- PostgreSQL stores the Argon2id password hash and a SHA-256 digest of each
  random session token. The browser receives the cookie via `Set-Cookie`.
  The API returns the username and CSRF token, which Angular keeps in memory.
  Sessions expire after 24 hours or 60 minutes without an authenticated request,
  whichever comes first. Dashboard polling counts as activity.
- `/api/v1/auth/session` is the current-user endpoint. Angular's route guard
  checks it before showing the dashboard. A `401` on a dashboard request
  redirects to `/login`. The backend enforces authorization independently of
  the UI. Monitor configuration and history, incidents, and notifications
  require a session. Mutations and logout require CSRF validation; login checks
  the exact configured browser origin. Health probes are public.
- The rate limit is a shared budget of ten credential attempts in a one-minute
  window, reserved atomically in PostgreSQL before password verification. It
  applies to every username and to successful attempts, survives restarts, and
  needs no client IP headers. Someone who exhausts the shared budget can delay
  a legitimate login until the window expires. Existing sessions are unaffected.
- Password reset updates the hash and revokes all operator sessions in the same
  transaction. Session issuance rechecks the verified hash under a row lock so
  a login racing with reset cannot create a new session using the old hash.
  Use the interactive CLI; no password is accepted through command-line arguments.

## HTTPS and local HTTP

Keep the Compose Traefik listener on loopback. For remote access, put it behind
an HTTPS terminator on the host that forwards requests to `127.0.0.1:8080`.
Serve the dashboard and API from the same public origin. Set these values in
the root `.env`, then recreate the API container:

```dotenv
WT_SESSION_SECURE=true
WT_TRUSTED_ORIGINS=https://watchtower.example.com
```

The browser then gets a host-only `__Host-wt_session` cookie with `Secure`,
`HttpOnly`, `SameSite=Lax` and `Path=/`. Use `WT_SESSION_SECURE=false` only for
local loopback HTTP and set the trusted origin to the exact local URL, including
its port. That mode uses `wt_session` with `HttpOnly` and `SameSite=Lax`.
The Compose deployment does not provision TLS certificates.

In a signed-out browser, open `/` and verify it redirects to `/login`. Reload
that URL, sign in as `operator`, then reload the dashboard to verify the
session is restored. Reset the password from the CLI while the dashboard is
open; its next protected request should redirect to `/login`. Sign in with
the new password and verify that **Log out** returns to `/login` as well.

See the [README setup and verification](../../README.md#authentication-setup-wt-208)
for provisioning, password reset, and test commands.
