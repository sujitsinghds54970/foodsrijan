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
& 'C:\\Program Files\\nodejs\\npm.cmd' run test -- --watchAll=false
npx tsc --noEmit
npm audit --omit=dev
```

## Actual validation snapshot

- Complete backend suite: **566 passed**.
- Affected staff, managed-attendance, and derived-metrics suites:
  **165 passed**.
- WebAuthn and company suites: 67 tests passed.
- Frontend tests: **11 passed**.
- Complete backend suite: **568 passed**.
- Talent & HR focused company suite: **57 passed**.
- Frontend tests: **11 passed**.
- Frontend production build: passed, with existing ESLint/CSS-order warnings.
  The latest retry stalled in CRA optimization and was stopped; TypeScript
  and frontend tests completed successfully.
- Frontend TypeScript check: passed.
- Windows local frontend proxy: `/api` and local realtime paths proxy to
  `127.0.0.1:8000`.
- PostgreSQL 17.6 isolated loopback cluster: SQLAlchemy and psycopg connected
  successfully; application role is not a superuser and has `pg_catalog`
  /`pg_type` access.
- Frontend dependency audit: 67 vulnerabilities reported (9 low, 13 moderate,
  41 high, 4 critical), including `xlsx`; breaking/major updates require
  separate dependency review.
- Non-forced npm remediation reduced the frontend audit to 46 vulnerabilities
  (9 low, 12 moderate, 24 high, 1 critical). The critical finding remains in
  the legacy CRA toolchain; `npm audit fix --force` was not used.
- Python dependency audit: `pip-audit` was installed but the audit process
  remained unconfirmed before the validation window ended.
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
