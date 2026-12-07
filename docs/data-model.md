# Data model

PostgreSQL is the production database. The first migration creates these tables and installs the append-only trigger on `appliance_events`. Tests create the same tables on SQLite.

Money is integer minor units (`*_cents`) plus a currency code. Quantities on charge lines are decimals.

## Identity and access

- `users` — phone, name, `phone_verified_at`, `is_support_admin`.
- `otp_challenges` — hashed dev code, expiry, consumed time.
- `refresh_tokens` — hashed refresh token.
- `companies` — a service company.
- `company_memberships` — one row per user, company, and role. Roles: `manager`, `dispatcher`, `technician`, `onboarding_specialist`.
- `properties` — `kind` (`house`, `complex`, `building`, `unit`), `parent_id`, name, unit label, postal address, `normalized_address`, `status` (`draft` or `active`), `created_by_company_id` for onboarding drafts.
- `property_memberships` — `owner`, `manager`, or `resident`, status `invited` or `active`. A property may have managers and zero owners.
- `ownership_claims` — `pending`, `confirmed`, or `rejected`. Confirming creates the owner membership.
- `property_company_links` — the hire roster. Not a grant of access.
- `invites` — manager invite, or the owner claim invite for a draft.

Normalized address is unique under the same parent. Two partial unique indexes enforce that, one for roots and one for children.

## Catalog

- `appliance_models` — one row per product. Manufacturer plus model number is unique. Holds specifications, average repair difficulty, and average quote.
- `model_documents` — `user_manual` or `repair_manual`.
- `model_parts` — part number, name, notes, optional list price.
- `model_issues` — common issue, difficulty, optional typical quote.

## The physical unit

- `appliances` — one unit. Optional `appliance_model_id`. Make, model, serial, status, rotatable `qr_token`, `attributes`, `replaced_appliance_id`.
- `installations` — `appliance_id`, `property_id`, `installed_at`, `removed_at`. A partial unique index allows one open stay (`removed_at` is null).
- `pictures` — file on an appliance. Optional `event_id` and `service_request_id`.
- `appliance_events` — insert only. Optional `installation_id`, `service_request_id`, `company_id`, `source` (`owner` or `company`), `supersedes_event_id`. A partial unique index allows one `service_completed` event per request. A database trigger rejects UPDATE and DELETE.
- `transfer_requests` — a move to a property the caller does not already manage. `pending` until an owner or manager there accepts.

## Jobs

- `service_requests` — the job and the company's private record after completion. Status `pending_approval`, `open`, `assigned`, `in_progress`, `completed`, `cancelled`. Snapshots of the address and the appliance identity are copied at creation. `total_cents` is saved at completion. `internal_note` is company-only.
- `service_lines` — `labor`, `part`, `fee`, or `discount`, with quantity, unit amount, and the line amount saved at completion.

## What not to add casually

- Do not store the current property only as a column on `appliances`. The open installation is that fact.
- Do not give a company a standing foreign key that means "can read this house."
- Do not update an event row. Insert a `correction`.
- Do not split a `jobs` table until one request must become several visits. The request is the job.
