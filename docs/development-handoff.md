# FoodSrijan ERP Development Handoff

## Current development state

- Repository: `sujitsinghds54970/foodsrijan`
- Branch: `development`
- Existing local commits: `c315340` and `ca54a60`
- Production deployment: not performed
- Main branch: not modified

## Windows setup

1. Install PostgreSQL 17, Node.js 18 or newer, and Python 3.11 or 3.12.
2. Create `backend/.venv` and install `backend/requirements.txt`.
3. Run `npm ci` in `frontend/vaidya-vihar-frontend`.
4. Copy `backend/.env.example` to `backend/.env` and set local-only secrets.
5. Set `DATABASE_URL` to an isolated development PostgreSQL database owned by a
   non-superuser application role.
6. Never commit `.env`, database dumps, private keys, or credentials.

The repository requires PostgreSQL. `backend/init_tables.py` imports registered
models and calls `Base.metadata.create_all`; it does not replace Alembic
migrations. Use migrations for schema changes.

## Mac setup

Use the same PostgreSQL 17, Python, and Node.js major/minor requirements. On
macOS, keep a separate virtual environment and `frontend/node_modules`. Put
`DATABASE_URL` and all secrets in the ignored `backend/.env`. Start PostgreSQL
on a loopback-only port for local development, and use a dedicated database and
application role rather than a superuser or production credentials.

Do not merge `digital-reach-clean` as an unrelated history. Recover only the
exact migration artifact and verified dependencies first.

## Migration status

`20261129_add_digital_reach.py` references
`20261127_phase_h_passkey_recovery_codes` as its down revision. The referenced
revision is absent from all currently accessible Git refs and unreachable
candidate objects. Do not reparent, add a placeholder, or stamp the database.
The authoritative Mac recovery file is still required.

## Digital Reach

Properties, Budget, SEO, Competitors, and Strategy are implemented with
company-scoped CRUD, strict Pydantic validation, hierarchy checks, and audit
logging. Existing records use the company metadata compatibility structure and
must not be duplicated or replaced.

Normalized Digital Reach accounts, team assignments, campaigns, content,
metrics, reviews, websites, and approvals support company-scoped list/create,
update/delete, and audit operations where applicable. No external provider
results or publication success are fabricated.

## Talent & HR

The Super CEO personnel registry uses persisted `User` and `StaffProfile`
records with company, brand, branch, department, and manager assignments.
Payroll figures are not exposed unless an authorized payroll scope is defined.
Legacy CEO People endpoints no longer emit fabricated health, retention,
engagement, compensation, demographic, or what-if values.

## Security status

- WebSocket access tokens are sent only in the first authenticated WebSocket
  message, never in the URL.
- WebSocket `Origin` values are allowlisted.
- Legacy `/ws` subscriptions are restricted to private and assigned-branch
  channels.
- Theme and outlet sockets derive tenant scope from the authenticated user.
- Protected media accepts bearer headers or an HTTP-only path-scoped media
  cookie; staff and attendance media are no longer public.
- SVG uploads and SVG static serving are rejected.
- The biometric challenge token remains audience/scope/type restricted.

## Test commands

Run from `backend`:

```powershell
.\\.venv\\Scripts\\python.exe -m pytest -q
```

Run from `frontend/vaidya-vihar-frontend`:

```powershell
& 'C:\\Program Files\\nodejs\\npm.cmd' run build
& 'C:\\Program Files\\nodejs\\npm.cmd' test
& 'C:\\Program Files\\nodejs\\npm.cmd' exec tsc -- --noEmit
& 'C:\\Program Files\\nodejs\\npm.cmd' audit --omit=dev
```

## Actual validation snapshot

- Complete backend suite: **569 passed**.
- Talent & HR focused company suite: **57 passed**.
- Frontend tests: **11 passed**.
- Frontend TypeScript check: passed.
- Vite production build: passed in 7.28 seconds.
- Vitest: 2 test files, 11 tests passed.
- Frontend migrated from CRA to Vite; React Router 7.18.8, Vitest 5.1.2,
  Vite 8.4.6, and Tailwind 4 Vite integration are in use.
- Frontend npm audit: **0 vulnerabilities**.
- Windows local Vite proxy: `/api` and `/uploads` proxy to
  `127.0.0.1:8001`; unrelated services on port 8000 are not used.
- PostgreSQL 17.6 isolated loopback cluster: SQLAlchemy and psycopg connected
  successfully; application role is not a superuser and has `pg_catalog`
  /`pg_type` access.
- Browser acceptance: synthetic Super CEO login passed; Departments create,
  edit, inactive status, duplicate prevention, delete, refresh, and 375/768/
  1280/1440 viewport overflow checks passed. Talent & HR loaded real persisted
  data and empty states. Digital Reach property create/delete passed on Vite.
- Python requirements audit could not complete because `dlib` build dependency
  resolution for `cmake` failed. An installed-environment audit was also
  network-blocked by PyPI timeout. No backend audit result is claimed.
- Migration graph: blocked until the Mac migration file is supplied.
- Browser viewport testing: authenticated Digital Reach page passed at 375px,
  768px, 1280px, and 1440px; property create/edit/delete passed at 1280px.
- PostgreSQL/ORM compatibility: boolean `server_default` values now use
  `false` instead of SQLite-style integer `0`.

## Remaining blockers

1. Recover `20261127_phase_h_passkey_recovery_codes.py` and all verified
   dependencies from the authoritative Mac workspace.
2. Validate the complete Alembic graph and rehearse upgrades in disposable
   PostgreSQL databases.
3. Recheck the complete backend suite and PostgreSQL-backed integration suite
   after migration recovery.

## Next milestone

Restore migration integrity first, then run PostgreSQL-backed end-to-end
validation and security regression suites before any release candidate is
considered.
