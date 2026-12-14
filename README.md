# OpenGym

OpenGym is a CSC 336 Database Systems group project for discovering free outdoor gyms, checking available equipment, reading reviews, and reporting maintenance issues. Municipal staff review and resolve maintenance requests for their own city.

## Project status

The rehearsal build connects React, FastAPI and PostgreSQL. It includes resident sign-up, gym discovery with an equipment filter and Near me sorting, resident reviews with optional photo links, maintenance reports, the municipal queue with an open-request badge, staff equipment and gym listings, revenue reporting and CSV export.

The web app uses the Trail Topo design. On phones, Explore switches between a list and a full-screen map instead of showing both.

### Seat 5 setup

Run **`docker compose up --build --wait`** from the repo root for the self-contained backup. Open [OpenGym on port 8039](http://127.0.0.1:8039/) in three tabs. Choose Maya, Evan and Sam, and leave **Keep me signed in** unchecked so each tab keeps its own account. The local-only password is `LocalGymDemoOnly`. The database is private to Compose. It uses temporary storage and resets when the database container stops. Stopping only the web app preserves data while the database keeps running.

Use the [schema and feature audit](docs/schema-audit.md) to see which pitch features work, and the [user-facing roadmap](docs/roadmap.md) for what comes next. The app supports discovery, reviews, issue reporting and resolution. Staff can add existing equipment types to their own gyms and change quantity and condition on the Equipment page. Quantity 0 marks equipment out of service, so residents can’t report it. Staff register and edit gyms in their own municipality on the Listings page. They can create new equipment types, shared by every municipality, and remove equipment listed by mistake when no report refers to it.

### Render deployment

The [Dockerfile](Dockerfile) builds React and serves it with FastAPI. The [Render Blueprint](render.yaml) uses a free Docker web service with manual deploys. It needs the Git branch containing these files, a working shared database and an authorized Render account.

1. Run `bash supabase.sh --check` first. Confirm all three accounts can sign in. The hosted app stops on missing database dependencies and never seeds or resets the team database.
2. In Render, create a Blueprint from this repository and choose the integration branch or merged main. Set the private `DATABASE_URL` in Render. Use a backend-only database role with the required table, sequence and procedure privileges. Prefer the Supabase session pooler when the host needs IPv4. The Blueprint generates the session signing secret. Sign-up and gym listings need `INSERT` on `users` and `gyms` and `UPDATE` on `gyms`. Editing and deleting reviews needs `UPDATE` and `DELETE` on `reviews`. The Account page needs `UPDATE` on `users`. Equipment admin needs `INSERT` on `equipment_types` and `DELETE` on `gym_equipment`. Their identity columns need no sequence grants.
3. Verify `/healthz` returns `{"status":"ok"}`, then sign in with the three demo email addresses. The hosted image uses the email field. The account picker and local password are for rehearsal only.

| Account | Email | Access |
| --- | --- | --- |
| Maya | maya.brooks@example.test | Resident |
| Evan | evan.reed@example.test | Resident |
| Sam | sam.patel@example.test | NYC Parks staff |

### Supabase demo

Keep the shared PostgreSQL URI in the repository root's ignored `.env` file. Use [Supabase Connect](https://supabase.com/docs/guides/database/connecting-to-postgres) to copy the direct or session pooler URI. Encode special characters in the password and require TLS. The database password belongs only on the backend.

The team's Supabase demo runs in the `opengym` schema, so set `OPENGYM_SCHEMA=opengym` (the default in `.env.example` and `render.yaml`). The configured `opengym` schema already has migrations 003–004 and demo passwords. `public` is the original Seat 1 schema and may not have those updates. If the direct `db.<project>.supabase.co` host doesn't resolve on your network, use the session pooler URI. Run these commands from the repository root.

| Command | Purpose |
| --- | --- |
| `PORT=8038 bash supabase.sh --preview` | Preview the existing gyms and reviews with read-only transactions, even before sign-in is configured. |
| `bash supabase.sh --check` | Check all 11 tables, three procedures, five triggers, the follow-up columns and backend privileges. |
| `bash supabase.sh` | Serve the integrated app at [localhost:8037](http://127.0.0.1:8037/) once the checks pass. Changes persist across restarts. |
| `bash supabase.sh --inspect` | Show the current data and database objects without displaying password hashes. |

Migrations 005–006 and the additional Queens seed are applied to shared Supabase's `opengym` schema. The original `public` schema was left alone. Never rerun the base seed on a shared project to fix sign-in; its upserts can replace existing data. Keep the local rehearsal available on port 8036.

For a **new database only**, use `OPENGYM_SCHEMA=opengym` and set a private `OPENGYM_DEMO_PASSWORD` of at least 12 characters. Run `bash supabase.sh --init` once. It creates a separate schema and stops if that schema already exists. Remove the setup password from the environment afterwards.

### Run the complete local demo

From the repository root on macOS, use Node.js 22.12+ and uv.

```sh
bash rehearse.sh
```

Open [OpenGym](http://127.0.0.1:8036/). Sign in as Maya, Evan and Sam in three tabs using the temporary password printed in the terminal. Use Hunter's Point for the demo. The launcher creates a new local PostgreSQL database, ignoring any configured database URL. Stop with Ctrl+C. Starting again resets the rehearsal.

### Seven-minute presentation

[Speaking script and instructor Q&A](docs/demo/presentation-script.md) · [Printable script](docs/demo/OpenGym-presentation-script.pdf) · [Demo visuals](docs/demo/OpenGym-demo-visuals.pdf) · [Setup and verification](docs/demo/rehearsal.md)

| Time | Speaker | Part |
| --- | --- | --- |
| 0:00–0:35 | Poetence (Seat 5) | Introduce the team and OpenGym |
| 0:35–1:00 | Thierno | Preview both user journeys |
| 1:00–1:40 | Deb | Explain the final model and 2NF |
| 1:40–2:30 | Thierno | Find Hunter’s Point and show equipment |
| 2:30–3:55 | Daniel | Post a review and submit a maintenance report |
| 3:55–5:00 | Tamim | Resolve the report and confirm Maya sees it |
| 5:00–6:10 | Ayub | Show revenue and export maintenance counts |
| 6:10–7:00 | Poetence | Cover teamwork, extra-credit candidates and the takeaway |

[Sample maintenance CSV](docs/demo/maintenance.csv) · [Dec 14 rehearsal snapshot](docs/demo/revenue.csv)

Run `bash rehearse.sh --test` for the SQL, resident, staff, reporting, discovery and full-flow checks in a separate disposable database. The launcher needs internet on the first run for dependencies. OpenStreetMap tiles and the fonts need a network connection; without the fonts the app falls back to system fonts.

## Final data model

![OpenGym final ERD](docs/final-erd.png)

[Download the ERD image](docs/final-erd.png) · [View the editable ERD source](docs/final-erd.md)

The final design contains 11 tables:

| Table | Purpose |
| --- | --- |
| users | User accounts, a single role per user, and municipality association |
| municipalities | Municipal organization and contact details |
| gyms | Gym locations, accessibility information, and photos |
| equipment_types | Equipment names and categories |
| gym_equipment | Equipment types available at each gym, including quantity and overall condition |
| reviews | User ratings and comments for gyms |
| maintenance_requests | Reports about equipment at a gym and their resolution status |
| subscription_plans | Plan names and monthly/annual prices |
| municipal_subscriptions | Municipality subscriptions, billing cycles, dates, and status |
| partners | Businesses participating in advertising partnerships |
| ads | Paid advertisements, fees, campaign dates, and status |

### Relationships and normalization

Each municipality can manage multiple gyms and have multiple associated users. Users submit reviews and maintenance requests. The gym_equipment junction table connects gyms and equipment_types using the composite primary key (gym_id, equipment_type_id).

The design targets at least second normal form (2NF): non-key attributes depend on the entire key. In gym_equipment, quantity, condition_status, and updated_at describe the complete gym/equipment-type combination. Plan details and partner details are stored separately from subscriptions and ads.

### Revenue demo

Sign in as Sam and open **Reports & revenue**. Filter by service and choose 3, 6 or 12 months, switch to **Orders by month**, then expand **Monthly figures by service** for exact counts. **Download Tableau workbook** bundles four views with the same aggregate data as **Revenue CSV**. Open the .twbx locally in Tableau. Download again after changes to refresh the snapshot. The web view refreshes automatically.

An order is a new contract, counted once in its start month. Estimated revenue sums month-end contract values through today, with annual plans divided by 12. This covers the staff member’s municipality and platform-wide advertising. The report uses current plan prices and excludes paused or cancelled contracts because the database has no status history. It cannot reconcile cash receipts. Fresh Docker and local rehearsals add historical campaigns and prior monthly plans to disposable PostgreSQL only.

### Revenue streams

- Municipal subscriptions: municipalities select a plan with monthly or annual billing.
- Paid advertising: partners pay fees for advertisements displayed during a campaign period.

The current model represents subscription and advertising agreements. It does not include a ledger of actual payment transactions.

### Changes from the pitch model

The original pitch model contained seven tables. The final model adds subscription_plans, municipal_subscriptions, partners, and ads. The original municipalities.plan field is replaced by subscription relationships. User names are split into first_name and last_name, location and timestamp fields are shown individually, and equipment condition is labeled condition_status. The single users.role field is retained.

## Rehearsal technology stack

- Frontend: React, Vite, Leaflet, and OpenStreetMap, with the Archivo and IBM Plex Mono fonts from Google Fonts
- Backend: Python and FastAPI
- Database: PostgreSQL, accessed through psycopg with raw SQL
- Reporting: in-app subscription and advertising values, Excel-compatible maintenance CSV
- Local environment: uv and pgserver with a temporary PostgreSQL instance

## Implementation decisions

- Restrict municipal staff to managing gyms belonging to their municipality. A role field alone does not enforce access control.
- Reference gym_equipment from maintenance_requests with a composite foreign key on (gym_id, equipment_type_id).
- Treat condition_status as an overall condition for a gym/equipment-type group. Tracking individual damaged items would require a more detailed inventory model.
- Define required fields, unique account emails, valid rating ranges, nonnegative quantities/prices, and valid date ranges in SQL migrations.
- Keep credentials and connection strings out of Git. Store secrets in local environment files or deployment configuration.

## Final demo plan

Build one complete flow on the existing React, FastAPI, and PostgreSQL stack. A resident finds a gym, checks its equipment, posts a review, and reports a problem. A second resident sees the review. A municipal staff member sees the report in their queue and resolves it. The resident sees the new status, and staff exports a report that includes the updated request. Show an active municipal subscription or paid partner ad and explain how OpenGym earns revenue.

### Six owners

Add your name beside your seat when you claim it. Each feature owner builds their screen, API routes, and SQL queries. Owners 1 and 5 handle the shared setup so feature owners can work in separate folders.

| Seat | Owns | Ready for the demo when |
| --- | --- | --- |
| (Deb). 1. Database and stored procedure | Own `db/`, migrations, demo seed data, the [Deb API contract](<db/Deb API contract.md>), and the [final ERD](docs/final-erd.md). Implement `resolve_maintenance_request` as a PostgreSQL stored procedure. Coordinate migration changes and explain how the junction table meets 2NF. | A fresh database loads the same demo records. The procedure updates the request status and resolution time and rejects requests outside the staff member's municipality. |
| 2. Gym discovery (Thierno Diallo) | Own `web/src/features/discovery/` and `api/discovery/`. Build the gym list, Leaflet map, and gym details with equipment, condition, and accessibility. Provide links into the review and report screens. | A visitor can find a seeded gym from the map or list and open its equipment details. |
| (Daniel) 3. Resident reviews and reports | Own `web/src/features/resident/` and `api/resident/`. Build review posting, the public reviews list, maintenance report submission, and the resident's own request history. | Resident A posts a review and Resident B sees it. Resident A submits a report for equipment at the gym and later sees its updated status. |
| (Tamim) 4. Staff queue and resolution | Own `web/src/features/staff/` and `api/staff/`. Show requests for the signed-in staff member's municipality and call Seat 1's procedure to resolve a request. | Staff resolves a local request. A request for another municipality never appears in the queue, and the API blocks an attempt to resolve it directly. |
| 5. Sign-in, app setup, and demo environment (Poetence) | Own `web/src/auth/`, `api/auth/`, shared route registration, environment setup, Docker, and deployment. Provide the common auth dependency and a single setup command for teammates. | Two resident accounts and one staff account can sign in. The team can start the app locally with the same seed data and has a working backup if hosting fails. |
| 6. Reporting, revenue, and rehearsal (Ayub) | Own `web/src/features/reporting/`, `api/reporting/`, and `docs/demo/`. Build a staff report of request counts by gym and status, export it for Excel, and show a seeded subscription and sponsored ad. Own the speaking order, timing, and GitHub Classroom asset links. | The export matches the database after the live resolution. The team can explain both revenue streams and locate the slides, ERDs, SQL, and report in the course repo. |

### Run discovery alone with fixtures

Use Node.js 22.12 or newer, then run:

```sh
cd web
npm ci
npm run dev
```

The app uses sample listings from `web/src/features/discovery/gyms.json` by default. You can search, pick a gym from the list or map, and inspect its equipment and accessibility. The map tiles need internet access.

To connect the live API, set `VITE_API_BASE_URL` to the FastAPI origin in `web/.env.local` and restart Vite. The API needs to allow requests from the Vite origin in its CORS configuration.

### API contracts

The integrated entry points are `api/main.py` and `web/src/main.jsx`. The launcher builds the UI with `VITE_API_BASE_URL=same-origin`. The standalone feature previews remain available for development.

| Owner | Route or call | Minimum contract |
| --- | --- | --- |
| 5 | `POST /api/auth/login`, `GET /api/me` | Login accepts `email`, `password` and an optional `remember` (default false) and returns `access_token`. Protected routes accept a bearer token. `/api/me` returns `user_id`, `first_name`, `last_name`, `email`, `role` (`resident` or `staff`) and `municipality_id` (null for residents). A token lasts 8 hours, or 30 days with `remember`, and ends early when the account's password changes. The web app keeps a normal session per tab and a remembered one for the whole browser. |
| 5 | `PATCH /api/me`, `POST /api/me/password` | PATCH accepts `first_name` and `last_name` and returns the updated account; email, role and municipality can't be changed. The password change accepts `current_password` and `new_password` (8–128 characters). A wrong current password returns 403. Success returns a new `access_token` and signs out the account's other sessions. |
| 5 | `POST /api/auth/register` | Accepts `first_name`, `last_name`, `email` and `password` (8–128 characters) and returns `access_token` with 201. Always creates a resident. A role or municipality in the request is refused (422). An email already in use, ignoring case, returns 409. |
| 2 | `GET /api/gyms`, `GET /api/gyms/{gym_id}`, `GET /api/equipment-types` | List items contain `gym_id`, `name`, `address`, `latitude`, `longitude`, `average_rating`, and `review_count`. Optional `equipment_type_id` or `category` keeps gyms with that equipment in service (quantity above 0). Optional `lat` and `lng` (both or neither) sort nearest first and add `distance_km`. Detail adds `accessibility_info`, a nullable `photo_url` and an `equipment` array with `equipment_type_id`, `name`, `category`, `quantity`, and `condition_status`. Equipment types lists types in service somewhere, with `category`, for the filter. |
| 3 | `GET/POST /api/gyms/{gym_id}/reviews` | POST accepts `rating`, `comment` and an optional `photo_url` (an absolute https link to a named host, with no spaces, username or password; blank or null means no photo) and returns the created row. A resident gets one review per gym: a second POST returns 409. GET returns an array of rows with `review_id`, `user_id`, `rating`, `comment`, `photo_url`, `created_at` and nullable `updated_at` (set when the review is edited), newest first, leaving out reviews hidden by staff. An optional `limit` (1–50) returns only the newest rows; gym details uses it for its recent reviews. |
| 3 | `GET /api/me/gyms/{gym_id}/reviews` | Signed-in residents see public reviews and their own hidden review marked `hidden`. Editing a hidden review keeps it hidden until staff restore it. |
| 3 | `PUT /api/reviews/{review_id}`, `DELETE /api/reviews/{review_id}` | Only the resident who wrote the review. PUT takes the same body as POST and replaces the rating, comment and photo; it returns the updated row. DELETE returns 204. Someone else's review or a missing one returns 404; staff get 403. |
| 3 | `POST /api/maintenance-requests`, `GET /api/me/maintenance-requests` | POST accepts `gym_id`, `equipment_type_id`, `description` and an optional `photo_url` (same rules as review photos). It returns the created request. GET returns the resident's requests. A request has `request_id`, `gym_id`, `equipment_type_id`, `description`, `status` (`open`, `resolved` or `withdrawn`), `created_at`, and nullable `resolved_at`, `withdrawn_at` and `photo_url`. |
| 3 | `POST /api/maintenance-requests/{request_id}/withdraw` | Only the resident who sent the report, while it is open. Calls `withdraw_maintenance_request` and returns the updated request. Someone else's report or a missing one returns 404; a resolved or already withdrawn one returns 409. Staff see withdrawn reports under Withdrawn in the queue and cannot resolve them (Seat 4). |
| 4 | `POST /api/staff/gyms`, `PATCH /api/staff/gyms/{gym_id}` | Register or edit a gym in the signed-in staff member's municipality: `name`, `address`, `latitude`, `longitude`, `accessibility_info` and an optional https `photo_url` (same rule as review photos). PATCH changes only the fields sent; a null `photo_url` removes the photo. A gym in another municipality returns 404. `GET /api/staff/gyms` returns the same fields. |
| 4 | `GET /api/staff/assignees`, `PATCH /api/staff/maintenance-requests/{request_id}/schedule` | Staff can assign open repairs to staff in their municipality and set a future deadline. Send `assigned_to_user_id` and/or `due_at` (ISO 8601 with time zone). Send null to clear a field. Residents see the deadline in My reports. |
| 4 | `GET /api/staff/maintenance-requests/summary` | Returns `{open, resolved, withdrawn}` counts for the signed-in staff member's municipality. The header's Queue badge polls it. |
| 4 and 1 | `GET /api/staff/maintenance-requests`, `POST /api/staff/maintenance-requests/{request_id}/resolve` | GET returns Seat 3's request fields plus the current equipment condition. Resolve calls `CALL resolve_maintenance_request(request_id, municipality_id)` for the signed-in staff member's municipality. It may also accept `condition_status` (`good`, `fair`, or `poor`) and update the linked equipment in the same transaction. |
| 6 | `GET /api/staff/reports/maintenance`, `GET /api/staff/reports/maintenance.csv`, `GET /api/staff/revenue`, `GET /api/staff/advertising`, `GET /api/ads/active` | Report rows contain `gym_id`, `gym_name`, `status`, and `request_count`. CSV uses the same rows as JSON. Staff revenue returns the municipality's plan, billing cycle, and price. Staff advertising returns platform-wide fees. Public ads return the partner name and image URL for active campaigns; discovery displays an active sponsored ad. |

The base seed creates two municipalities, Hunter's Point (gym `1`) and Troy (gym `2`), two residents, one staff account for the first municipality, an open request in each municipality, an active subscription, and an active ad. The additive Queens seed adds gyms `3`–`5` to the first municipality. The team shares dummy credentials privately. Every developer runs their own local database. Poetence keeps one resettable demo database for rehearsal.

### Merge and rehearse

The integrated demo runs from `main`. Use the [timed walkthrough](docs/demo/rehearsal.md) to practice the handoffs and verify the database. Keep standalone preview apps and development logins out of the live demo.

Put the live demo URL, slides, final and mid-pitch ERDs, SQL migrations and procedure, and a sample report in the required GitHub Classroom repo or link them from its README. Confirm teammate and instructor access before the demo.

## Team workflow

Use branches and pull requests for application and diagram changes. Keep diagrams under docs/ and update this README when the schema changes. Use the same diagram tool or a shared editable diagram format across the team.

