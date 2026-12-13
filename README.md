# OpenGym

OpenGym is a CSC 336 Database Systems group project for discovering free outdoor gyms, checking available equipment, reading reviews, and reporting maintenance issues. Municipal staff manage gym listings and maintenance requests.

## Project status

The gym discovery screen runs locally with demo data. The database migrations and remaining features are planned below.

## Final data model

![OpenGym final ERD](docs/final-erd.png)

[Open the full-size final ERD](docs/final-erd.png)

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

### Revenue streams

- Municipal subscriptions: municipalities select a plan with monthly or annual billing.
- Paid advertising: partners pay fees for advertisements displayed during a campaign period.

The current model represents subscription and advertising agreements. It does not include a ledger of actual payment transactions.

### Changes from the pitch model

The original pitch model contained seven tables. The final model adds subscription_plans, municipal_subscriptions, partners, and ads. The original municipalities.plan field is replaced by subscription relationships. User names are split into first_name and last_name, location and timestamp fields are shown individually, and equipment condition is labeled condition_status. The single users.role field is retained.

## Planned technology stack

- Frontend: React, Vite, Leaflet, and OpenStreetMap
- Backend: Python and FastAPI
- Database: PostgreSQL, accessed through psycopg with raw SQL
- Reporting: Excel exports and Tableau
- Packaging and deployment: Docker and Render

## Implementation decisions to enforce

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
| (Deb). 1. Database and stored procedure | Own `db/`, migrations, demo seed data, the [Deb API contract](<db/Deb API contract.md>), and the [final ERD](docs/final-erd.png). Implement `resolve_maintenance_request` as a PostgreSQL stored procedure. Coordinate migration changes and explain how the junction table meets 2NF. | A fresh database loads the same demo records. The procedure updates the request status and resolution time and rejects requests outside the staff member's municipality. |
| 2. Gym discovery (Thierno Diallo) | Own `web/src/features/discovery/` and `api/discovery/`. Build the gym list, Leaflet map, and gym details with equipment, condition, and accessibility. Provide links into the review and report screens. | A visitor can find a seeded gym from the map or list and open its equipment details. |
| (Daniel) 3. Resident reviews and reports | Own `web/src/features/resident/` and `api/resident/`. Build review posting, the public reviews list, maintenance report submission, and the resident's own request history. | Resident A posts a review and Resident B sees it. Resident A submits a report for equipment at the gym and later sees its updated status. |
| (Tamim) 4. Staff queue and resolution | Own `web/src/features/staff/` and `api/staff/`. Show requests for the signed-in staff member's municipality and call Seat 1's procedure to resolve a request. | Staff resolves a local request. A request for another municipality never appears in the queue, and the API blocks an attempt to resolve it directly. |
| 5. Sign-in, app setup, and demo environment | Own `web/src/auth/`, `api/auth/`, shared route registration, environment setup, Docker, and deployment. Provide the common auth dependency and a single setup command for teammates. | Two resident accounts and one staff account can sign in. The team can start the app locally with the same seed data and has a working backup if hosting fails. |
| 6. Reporting, revenue, and rehearsal (Ayub) | Own `web/src/features/reporting/`, `api/reporting/`, and `docs/demo/`. Build a staff report of request counts by gym and status, export it for Excel, and show a seeded subscription and sponsored ad. Own the speaking order, timing, and GitHub Classroom asset links. | The export matches the database after the live resolution. The team can explain both revenue streams and locate the slides, ERDs, SQL, and report in the course repo. |

### Run the discovery screen

Use Node.js 22.12 or newer, then run:

```sh
cd web
npm ci
npm run dev
```

The app uses sample listings from `web/src/features/discovery/gyms.json` by default. You can search, pick a gym from the list or map, and inspect its equipment and accessibility. The map tiles need internet access.

To connect the live API, set `VITE_API_BASE_URL` to the FastAPI origin in `web/.env.local` and restart Vite. The API needs to allow requests from the Vite origin in its CORS configuration.

### Interfaces to agree on first

Use integer IDs and the field names below in both fixtures and live JSON. Agree on these contracts in the first team check-in. Seat 5 registers the feature routers and the React routes. Each feature owner keeps their sample responses in their own folder and switches to the live API once it is ready.

| Owner | Route or call | Minimum contract |
| --- | --- | --- |
| 5 | `POST /api/auth/login`, `GET /api/me` | Login accepts `email` and `password` and returns `access_token`. Protected routes accept a bearer token. `/api/me` returns `user_id`, `role` (`resident` or `staff`) and `municipality_id` (null for residents). |
| 2 | `GET /api/gyms`, `GET /api/gyms/{gym_id}` | List items contain `gym_id`, `name`, `address`, `latitude`, and `longitude`. Detail adds `accessibility_info` and an `equipment` array with `equipment_type_id`, `name`, `quantity`, and `condition_status`. |
| 3 | `GET/POST /api/gyms/{gym_id}/reviews` | POST accepts `rating` and `comment` and returns the created row. GET returns an array of rows with `review_id`, `user_id`, `rating`, `comment`, and `created_at`. |
| 3 | `POST /api/maintenance-requests`, `GET /api/me/maintenance-requests` | POST accepts `gym_id`, `equipment_type_id`, and `description`. It returns the created request. GET returns the resident's requests. A request has `request_id`, `gym_id`, `equipment_type_id`, `description`, `status`, `created_at`, and nullable `resolved_at`. |
| 4 and 1 | `GET /api/staff/maintenance-requests`, `POST /api/staff/maintenance-requests/{request_id}/resolve` | GET returns an array using Seat 3's request fields. Resolve calls `CALL resolve_maintenance_request(request_id, municipality_id)` with the signed-in staff member's municipality and returns the updated request. Use `open` and `resolved` for demo request statuses. |
| 6 | `GET /api/staff/reports/maintenance`, `GET /api/staff/reports/maintenance.csv`, `GET /api/staff/revenue`, `GET /api/ads/active` | Report rows contain `gym_id`, `gym_name`, `status`, and `request_count`. CSV uses the same rows as JSON. Staff revenue returns the municipality's plan, billing cycle, and price. Public ads return the partner name and image URL for active campaigns. |

Seat 1 seeds two municipalities with gyms, valid equipment for each gym, two residents, one staff account for the first municipality, an open request in each municipality, an active subscription, and an active ad. Use gym IDs `1` and `2` for the two municipalities. The team shares dummy credentials privately. Every developer runs their own local database. Seat 5 keeps one resettable demo database for rehearsal.

UI work can start with local JSON fixtures. API work can start with the agreed seed rows and an injected test user until real sign-in lands. Seat 4 can build the queue against an `open` and a `resolved` sample response while Seat 1 writes the procedure. Seat 6 can build aggregate queries against seeded requests while the resident and staff screens are underway. Test identities and mock writes stay in local development. The live demo uses the real API and database.

### Merge and rehearse

1. **First check-in.** Pick seats, agree on the routes and data shapes above, and list any changes to the ERD before writing SQL. Seat 1 opens the schema and seed PR. Seat 5 opens the app setup PR. Everyone else branches from `main` and starts in their feature folders.
2. **When features are ready.** Merge the shared setup and schema, then wire and review each feature through its own PR. Ask Seat 1 to review schema changes and Seat 5 to review shared route or auth changes. Keep one reviewer per feature PR so one person does not have to review all six.
3. **Before the presentation.** Reset the demo data and run the whole flow with separate resident and staff browser sessions. Check that the second resident sees the new review, the procedure changes the request, and the report reflects it. Rehearse the handoffs in this order. Seat 5 starts the app and introduces the use case. Seats 2 and 3 show discovery and the resident interaction. Seat 4 resolves the report. Seat 1 explains the procedure and 2NF design. Seat 6 shows the report, revenue, and course repo assets. Keep a local app and a sample export ready.

Put the live demo URL, slides, final and mid-pitch ERDs, SQL migrations and procedure, and a sample report in the required GitHub Classroom repo or link them from its README. Confirm teammate and instructor access before the demo.

## Team workflow

Use branches and pull requests for application and diagram changes. Keep diagrams under docs/ and update this README when the schema changes. Use the same diagram tool or a shared editable diagram format across the team.

