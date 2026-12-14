# Database and API contract

This is the Seat 1 handoff for the OpenGym database. It follows the final ERD and the routes already listed in the project README. The backend uses PostgreSQL through `psycopg` and handwritten SQL. There is no ORM.

## Files

- `db/migrations/001_schema.sql` creates the 11 tables, keys, checks, and query indexes.
- `db/migrations/002_resolve_maintenance_request.sql` creates the staff resolution procedure.
- `db/migrations/003_resident_submissions.sql` adds the submission procedure and both author checks.
- `db/migrations/004_out_of_service_equipment.sql` replaces the submission procedure so equipment with quantity 0 (out of service) cannot be reported.
- `db/migrations/005_request_review_followups.sql` adds the review uniqueness rule and edit/moderation fields, maintenance photos, resolution notes, withdrawal, and repair assignment/scheduling fields.
- `db/migrations/006_backend_write_privileges.sql` grants the connected backend role the write access needed by the account, review, and equipment routes.
- `db/seeds/demo_seed.sql` inserts repeatable fictional demo records.
- `db/seeds/queens_gyms.sql` adds three sample Queens gyms and equipment without replacing existing rows.
- `db/Deb API contract.md` describes the database fields and the HTTP contracts that use them.

Copy `.env.example` to `.env` and put your own database URI in it. From the repository root, load it into the shell and run the files in this order against a fresh database:

```sh
set -a
. ./.env
set +a
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrations/001_schema.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrations/002_resolve_maintenance_request.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrations/003_resident_submissions.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrations/004_out_of_service_equipment.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrations/005_request_review_followups.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/migrations/006_backend_write_privileges.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/seeds/demo_seed.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/seeds/queens_gyms.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/tests/verify_demo.sql
```

Keep `DATABASE_URL` in a local `.env` file. Each developer should use their own database connection details. Do not commit `.env` or put the database password in frontend code. The Supabase anon/publishable key is not used for a direct PostgreSQL connection. The verification script checks seeded rows, successful and rejected resolutions, the composite equipment foreign key, rating limits, and case-insensitive email uniqueness. It rolls back its test changes.

## Database rules the API can rely on

- IDs are integers. Resident users have a null `municipality_id`; staff users have one.
- User emails are unique without regard to letter case. Roles are `resident` or `staff`.
- `gym_equipment` has the composite primary key `(gym_id, equipment_type_id)`. Its quantity and condition describe that gym/equipment pair.
- A maintenance request references that same composite key, so it cannot report equipment that the gym does not have.
- Quantity 0 means out of service. The row stays so past reports keep their equipment, but `submit_maintenance_request` raises `P0001` for it (migration 004).
- Ratings range from 1 to 5. Prices and quantities cannot be negative. Coordinates and subscription/ad date ranges are checked.
- A resident may have one review per gym. `updated_at` is null until the review is edited. Staff moderation uses `hidden_at` and `hidden_by`; hiding does not delete a review.
- Request statuses are `open`, `resolved`, and `withdrawn`. Open requests have no `resolved_at`; resolved requests have one and may include a `resolution_note`. Residents can withdraw only their own open requests through `withdraw_maintenance_request`.
- Requests may include a `photo_url`, `assigned_to_user_id`, and `due_at`. Assignment is restricted to staff in the gym's municipality.
- Gym IDs 1 and 2 are the original cross-municipality demo rows. IDs 3–5 are additional Queens samples in `queens_gyms.sql`; their inventory is illustrative rehearsal data.
- The review seed assigns the Hunter's Point review to Evan, leaving Maya free to post the review used in the demo under the one-review-per-gym rule.

## Resolution procedure

Seat 4 calls this after the API confirms that the signed-in user is staff:

```sql
CALL resolve_maintenance_request(request_id, municipality_id);
```

Pass the municipality ID from the authenticated staff user's `/api/me` record. The procedure resolves only an open request whose gym belongs to that municipality. It raises a database error for a missing, already resolved, or out-of-municipality request. After `CALL`, select the request again to return the updated row.

The procedure trusts the municipality ID supplied by the backend. The API must derive it from the authenticated staff account; it must not accept a municipality ID from the request body.

## HTTP endpoints using these tables

These paths and JSON field names match the README. Feature owners implement their own routes; Seat 1 supplies the tables, seed rows, and procedure.

| Owner | Method and path | Database fields used |
| --- | --- | --- |
| 5 | `POST /api/auth/login` | `users.email`, `users.password_hash`, `users.role`, `users.municipality_id` |
| 5 | `GET /api/me` | `users.user_id`, `users.role`, `users.municipality_id` |
| 2 | `GET /api/gyms` | `gyms.gym_id`, `name`, `address`, `latitude`, `longitude` |
| 2 | `GET /api/gyms/{gym_id}` | Gym details plus `gym_equipment` joined to `equipment_types` |
| 3 | `GET /api/gyms/{gym_id}/reviews` | `reviews.review_id`, `user_id`, `rating`, `comment`, `created_at` |
| 3 | `POST /api/gyms/{gym_id}/reviews` | Accept `rating` and `comment`; return the created review row |
| 3 | `POST /api/maintenance-requests` | Accept `gym_id`, `equipment_type_id`, `description`; set `user_id` from the signed-in resident |
| 3 | `GET /api/me/maintenance-requests` | Return the signed-in resident's request rows |
| 4 | `GET /api/staff/maintenance-requests` | Filter requests by the signed-in staff member's municipality |
| 4 | `POST /api/staff/maintenance-requests/{request_id}/resolve` | Call the procedure with the signed-in staff member's municipality. Optionally accept `condition_status` (`good`, `fair`, or `poor`) and update the linked `gym_equipment` row in the same transaction. |
| 4 | `GET /api/staff/gyms` | The staff member's gyms with their `gym_equipment` rows |
| 4 | `GET /api/staff/equipment-types` | Types staff can add to a gym |
| 4 | `POST /api/staff/gyms/{gym_id}/equipment` | Insert one `gym_equipment` row for a gym in the staff member's municipality |
| 4 | `PATCH /api/staff/gyms/{gym_id}/equipment/{equipment_type_id}` | Update quantity and/or condition and stamp `updated_at` |
| 6 | `GET /api/staff/reports/maintenance` | Group request counts by gym and status |
| 6 | `GET /api/staff/reports/maintenance.csv` | Export the same report rows as CSV |
| 6 | `GET /api/staff/revenue` | Join `municipal_subscriptions` to `subscription_plans` for the staff member's municipality |
| 6 | `GET /api/ads/active` | Return active ads joined to `partners` |

Review JSON uses `review_id`, `user_id`, `rating`, `comment`, `created_at`, and nullable `updated_at`; hidden reviews should not appear in resident lists. A duplicate review returns HTTP 409 and the resident can edit their existing row. Maintenance requests use `request_id`, `gym_id`, `equipment_type_id`, `description`, `status`, `created_at`, nullable `resolved_at`, `resolution_note`, `photo_url`, `assigned_to_user_id`, and `due_at`. Existing app routes do not yet expose all migration 005 fields: this migration is the database contract for follow-up work, not a claim that each screen is implemented. The staff queue returns the current equipment `condition_status`. Staff routes must apply the municipality filter in SQL as well as checking the role.

## Migration and shared database status

The configured Supabase `opengym` schema was checked read-only during this work: migrations 003 and 004 and all three demo passwords are present, and the backend connection role already has the listed review, user, and equipment write permissions. No shared database writes were made. Migrations 005 and 006 and the additional gym seed still need to be applied to `opengym` before routes using those new columns and rules can run there. Do not rerun the full seed on the shared database.

## Demo records and auth handoff

Gym 1 is Hunter's Point South Park in Queens; its map pin is approximate. NYC Parks lists the park's fitness equipment and location [on the park page](https://www.nycgovparks.org/parks/hunterspointsouthpark). Gym 2 remains in Troy so the seed still covers two municipalities. Review and report text is short and specific to the equipment. Names and contact addresses use fictional `.example` domains. The SQL seed contains placeholder hashes. The rehearsal launcher replaces them with Argon2 hashes of a temporary password in its own database. The demo records are for development only.

## 2NF note for the demo

`gym_equipment` uses `(gym_id, equipment_type_id)` as its full key. `quantity`, `condition_status`, and `updated_at` describe that complete pair. Plan prices live in `subscription_plans`, partner details live in `partners`, and the agreement tables store their own dates and status.
