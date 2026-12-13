# OpenGym schema and feature audit

December 13, 2026 · CSC 336 · Final demo

**Staff can resolve a report, but they cannot change inventory.** The database already stores equipment types, quantities and conditions. Adding an existing type to a gym would require a staff form and a write endpoint. No new table is needed for that action.

## Shared database

I compared the public schema in the team’s Supabase project with a fresh PostgreSQL database built from the [three migrations](../db/migrations). The shared connection was read-only. This snapshot describes the state before any shared deployment changes.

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
| [Gym discovery](../web/src/features/discovery/DiscoveryPage.jsx) · [API](../api/discovery/router.py) | Search by gym name or address, choose a map pin and read inventory and accessibility. | No equipment filter. Staff cannot add a gym, edit its listing or manage its photo. |
| Equipment · `equipment_types` and `gym_equipment` | The gym details show quantity and overall condition for each listed type. The report form uses the same list. | No route creates types, assigns them to gyms, edits quantities or changes condition. There is no separate materials or repair supplies table. |
| [Reviews](../web/src/features/resident/GymReviews.jsx) | Residents post ratings and comments. Other viewers see refreshed reviews. | The optional `reviews.photo_url` field has no upload or display flow. |
| [Maintenance](../api/staff/routes.py) · [resolution SQL](../db/migrations/002_resolve_maintenance_request.sql) | Residents submit a gym and equipment pair. Staff see only their municipality’s queue. Resolution changes status and time. | No scheduling, work orders or condition update. A resolved ticket alone does not certify that every unit is in good condition. |
| [Sign-in](../api/auth/router.py) · `users` and `municipalities` | The server checks password hashes, reads the role and municipality, and enforces access per request. | Seeded accounts only. No self-registration, user administration or municipal onboarding. |
| [Contracts](../api/reporting/routes.py) · [advertising](../api/reporting/campaigns.py) | Staff see the city plan and platform-wide advertising fees. The demo values are $75 plus $125 per month. | No payment ledger, expenses, profit history, plan purchase or campaign editor. The UI shows no resident-facing ad placement. Platform ads must be counted only once. |
| [Reporting](../web/src/features/reporting/ReportingPage.jsx) | A CSV export matches the maintenance counts by gym and status. | The export contains maintenance totals. The midpoint pitch also proposed an XLSX workbook, Tableau and premium analytics. Those remain unimplemented. |

## Equipment example for the team

Hunter’s Point has two pull-up bars under one inventory record. A report refers to that group through `(gym_id, equipment_type_id)`. A description like “right grip on the taller bar” identifies the specific problem in prose. The schema cannot give each bar its own condition or service history.

If the team needs equipment management, use the existing junction table first.

1. Let staff select a gym they manage and an existing equipment type. Verify the gym’s municipality server-side from the signed-in account.
2. Insert one inventory row per pair. Let staff explicitly update quantity, overall condition and `updated_at`. Reject negative quantities and duplicate pairs.
3. Hide zero-quantity items from new report options and enforce that rule in the submission procedure. Currently the foreign key checks that the pair exists, so a quantity of zero would still pass.
4. Keep historical reports when an item leaves service. Test that a staff member from NYC cannot edit Troy and that a resident cannot edit either gym.

For repair supplies, define the units, stock location and consumption history before changing the schema. For per-machine maintenance, introduce a separate asset identity. Neither is required to add an existing equipment type to a gym.

## Rehearsal evidence

A local Docker rehearsal used three independent tabs. Maya posted a review, Evan saw it, Maya reported a loose grip, Sam resolved that request, and Maya saw the updated status. Sam downloaded the CSV. Signing Evan out left both other sessions intact. A resident opening the staff queue was denied. The test used only the isolated Compose database.

For the final demo, describe equipment as viewable and issues as reportable. Reserve claims about editing equipment, scheduling repairs, tracking profit or live cloud hosting until each has been demonstrated.
