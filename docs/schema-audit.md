# OpenGym schema and feature audit

December 13, 2026 · CSC 336 · Final demo

**Staff can resolve a report, and they can now change inventory.** The database already stores equipment types, quantities and conditions. A staff Equipment page and write endpoints add existing types to a gym and update quantity and condition, using the existing `gym_equipment` table. No new table was needed. See [Follow-up](#follow-up-audit-fixes).

## Shared database

The catalog table below is a read-only snapshot of the original `public` schema compared with a fresh PostgreSQL database built from migrations 001–003. The configured shared demo runs in `opengym`, not `public`. A later read-only check confirmed that `opengym` has migrations 003–004, all three demo passwords, and the requested review, user and equipment write privileges. This Seat 1 branch adds migrations 005–006 and a Queens seed; those have not been applied to Supabase.

| Object | Expected | Found on Supabase | Finding |
| --- | ---: | ---: | --- |
| Tables | 11 | 11 | Names match |
| Columns | 66 | 66 | Types, nullability, numeric precision, defaults and identity properties match |
| Constraints | 49 | 49 | Primary, unique, foreign key and check definitions match |
| Indexes | 21 | 21 | Names and definitions match |
| Procedures | 2 | 1 | Resolution is installed. Submission is missing. |
| Trigger functions | 1 | 0 | Missing `require_resident_author` |
| Triggers | 2 | 0 | Missing `reviews_resident_only` and `requests_resident_only` |
| Demo logins ready | 3 | 0 | All three seed records still have placeholder password hashes |

The [submission migration](../db/migrations/003_resident_submissions.sql) contains all four missing database objects. The [resident endpoint](../api/resident/router.py) calls the missing procedure. Opening the map can succeed while signing in and submitting a report still fail. Applying migration 003 alone does not initialize passwords.

Use `bash supabase.sh --check` to check current demo readiness. This quick check tests the expected names and account configuration. It does not repeat the full catalog comparison. Never replay the seed over shared records. Its upserts can reopen requests and overwrite credentials.

## What each feature actually does

| Area | Working behavior in the integrated build | Gap or boundary |
| --- | --- | --- |
| [Gym discovery](../web/src/features/discovery/DiscoveryPage.jsx) · [API](../api/discovery/router.py) | Search by gym name or address, filter by equipment, sort by distance with Near me, choose a map pin and read inventory and accessibility. | Staff register and edit their own municipality's gyms on the [Listings page](../web/src/features/staff/StaffListingsPage.jsx). Photos are links to images hosted elsewhere; there is no upload. |
| Equipment · `equipment_types` and [`gym_equipment`](../api/staff/equipment.py) | The gym details show quantity and overall condition for each listed type. Staff add existing types to their own gyms and edit quantity and condition. Quantity 0 shows as out of service and is left out of the report form. | Staff can create equipment types, which every municipality shares and nobody can rename or delete. Equipment with no reports can be removed from a gym; anything with reports stays at quantity 0. There is no separate materials or repair supplies table. |
| [Reviews](../web/src/features/resident/GymReviews.jsx) | Residents post ratings, comments and an optional photo link, and can edit or delete their own reviews. Other viewers see refreshed reviews with their photos. | Photos are links to images hosted elsewhere; there is no upload and no moderation. An edited review shows no "edited" mark, because there is no column for the edit time. |
| [Maintenance](../api/staff/routes.py) · [resolution SQL](../db/migrations/002_resolve_maintenance_request.sql) | Residents submit a gym and equipment pair. Staff see only their municipality’s queue, and a badge on Queue counts its open reports. A badge on the resident's My reports counts reports resolved since they last looked, and those are marked New. Resolution changes status and time, and can set the equipment's condition after the repair. | No scheduling or work orders. Staff can also change condition separately on the Equipment page. A resolved ticket alone does not certify that every unit is in good condition. |
| [Sign-in](../api/auth/router.py) · `users` and `municipalities` | The server checks password hashes, reads the role and municipality, and enforces access per request. | Residents can [create their own account](../web/src/auth/Signup.jsx). Everyone can change their name and password on the Account page; a new password signs out their other sessions. Staff accounts are still seeded only. No user administration, password reset, email change or municipal onboarding. |
| [Contracts](../api/reporting/routes.py) · [advertising](../api/reporting/campaigns.py) | Staff see the city plan and platform-wide advertising fees. The demo values are $75 plus $125 per month. | No payment ledger, expenses, profit history, plan purchase or campaign editor. Explore shows the active sponsored ad to everyone. Platform ads must be counted only once. |
| [Reporting](../web/src/features/reporting/ReportingPage.jsx) | A CSV export matches the maintenance counts by gym and status. | The export contains maintenance totals. The midpoint pitch also proposed an XLSX workbook, Tableau and premium analytics. Those remain unimplemented. |

## Equipment example for the team

Hunter’s Point has two pull-up bars under one inventory record. A report refers to that group through `(gym_id, equipment_type_id)`. A description like “right grip on the taller bar” identifies the specific problem in prose. The schema cannot give each bar its own condition or service history.

If the team needs equipment management, use the existing junction table first.

1. Let staff select a gym they manage and an existing equipment type. Verify the gym’s municipality server-side from the signed-in account.
2. Insert one inventory row per pair. Let staff explicitly update quantity, overall condition and `updated_at`. Reject negative quantities and duplicate pairs.
3. Hide zero-quantity items from new report options and enforce that rule in the submission procedure. Currently the foreign key checks that the pair exists, so a quantity of zero would still pass.
4. Keep historical reports when an item leaves service. Test that a staff member from NYC cannot edit Troy and that a resident cannot edit either gym.

Steps 1–4 are implemented. See [Follow-up](#follow-up-audit-fixes).

For repair supplies, define the units, stock location and consumption history before changing the schema. For per-machine maintenance, introduce a separate asset identity. Neither is required to add an existing equipment type to a gym.

## Rehearsal evidence

A local Docker rehearsal used three independent tabs. Maya posted a review, Evan saw it, Maya reported a loose grip, Sam resolved that request, and Maya saw the updated status. Sam downloaded the CSV. Signing Evan out left both other sessions intact. A resident opening the staff queue was denied. The test used only the isolated Compose database.

For the final demo, describe equipment as viewable and issues as reportable. Reserve claims about editing equipment, scheduling repairs, tracking profit or live cloud hosting until each has been demonstrated.

## Follow-up: audit fixes

The equipment recommendations above are implemented on the `audit-fixes` branch and tested only against local databases.

- **Staff inventory.** [`api/staff/equipment.py`](../api/staff/equipment.py) lists the signed-in staff member's gyms, adds an existing type to one of them, and updates quantity (0–999) and condition (`good`, `fair`, `poor`) with a fresh `updated_at`. The municipality comes from the account. Another municipality's gym returns 404, the same as a missing gym. A duplicate pair returns 409. Residents get 403. Equipment no report refers to can be removed (later follow-up); the foreign key from `maintenance_requests` blocks the rest with 409. The staff Equipment page is at `#/equipment`.
- **Out of service.** [Migration 004](../db/migrations/004_out_of_service_equipment.sql) replaces `submit_maintenance_request` so quantity 0 cannot be reported. It takes a share lock on the inventory row so the check cannot race a staff update. The report form hides those items, and gym details label them out of service. Past reports stay.
- **Tests.** New tests in [`api/staff/tests/test_equipment_routes.py`](../api/staff/tests/test_equipment_routes.py) and [`api/resident/tests`](../api/resident/tests/test_resident.py) cover the NYC/Troy boundary, resident denial, duplicates, invalid input and out-of-service history.

For the original `public` schema, the findings above remain a snapshot and were not rechecked during this follow-up. The configured `opengym` schema passed `bash supabase.sh --check` before migration 005 was added. The branch's expanded check will require migrations 005–006; until then it reports those follow-up objects as missing. Do not run `--init` or replay the base seed against the existing shared schema.

## Seat 1 database follow-up

Migration 005 adds one review per resident/gym, edit timestamps, staff moderation metadata, maintenance resolution notes and photos, withdrawal, and repair assignee/due date fields. It moves the seeded Hunter's Point review to Evan so Maya can post her demo review. The migration stops with an error if the target schema already contains duplicate reviews. Migration 006 grants the backend role the required write privileges. `db/seeds/queens_gyms.sql` adds three Queens examples without rewriting existing rows. The database changes are local and ready for the feature owners; the branch's [roadmap](roadmap.md) lists the API and screen work still outstanding.
