# Digital Reach Company Workflows

## Scope

Company Digital Reach supports website and digital properties, marketing
budgets, SEO observations, competitor observations, and growth initiatives.
These workflows are separate from the normalized digital account, campaign,
content, analytics, review, and approval entities.

Workflow records remain in the existing `companies.metadata.digital_reach`
JSON field. This preserves current company metadata and legacy Digital Reach
records without adding a database migration. External platform data is not
connected or fabricated; authorized users record verified observations.

## API

All endpoints require the existing Super CEO authorization guard and an
explicit company ID:

```text
GET    /api/super-ceo/companies/{company_id}/digital-reach/workflow-scopes
GET    /api/super-ceo/companies/{company_id}/digital-reach/workflows/{section}
POST   /api/super-ceo/companies/{company_id}/digital-reach/workflows/{section}
PUT    /api/super-ceo/companies/{company_id}/digital-reach/workflows/{section}/{record_id}
DELETE /api/super-ceo/companies/{company_id}/digital-reach/workflows/{section}/{record_id}
```

The supported sections are `properties`, `budget`, `seo`, `competitors`, and
`strategy`. Mutations use the existing `{ "data": { ... } }` request envelope.
List responses include the section records and their total count.

## Validation and tenancy

- The company must exist and must not be deleted.
- Optional Brand and Branch IDs must belong to the requested Company. When
  both are supplied, the Branch must belong to that Brand.
- The scope-list endpoint returns only active Brands and active, non-deleted
  Branches belonging to the requested Company.
- Each section has a strict input schema: unknown fields are rejected, text
  has length limits, amounts and counts cannot be negative, URLs must be HTTP
  or HTTPS without embedded credentials, and strategy dates must be ordered.
- Each Company is limited to 500 records in each workflow section.
- Existing records without IDs are exposed with stable legacy IDs until the
  first mutation assigns persistent IDs.

## Persistence and audit

Every create, update, and delete locks the Company row, changes only the
requested Digital Reach section, and writes a signed `CeoAuditLog` event with
the Company ID, resource ID, and before/after record data where applicable.
Other Company metadata and Digital Reach sections are preserved. A database
transaction commits the metadata change and audit record together.

The Company Digital Reach interface uses these APIs for workflow reads and
mutations. Other normalized Digital Reach modules continue to use their
existing endpoints.
