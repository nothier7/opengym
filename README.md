# OpenGym

OpenGym helps people find free outdoor gyms and report broken equipment to the parks department. Residents can see what’s available before a visit and follow a repair afterward. Municipal staff can schedule the work, update equipment conditions, and tell the resident what changed.

**[Explore the live map](https://opengym-csc336.onrender.com/)** · [API documentation](https://opengym-csc336.onrender.com/docs) · [Database diagram](docs/final-erd.png)

Try searching for **Long Island City** and selecting **Hunter’s Point South Park**. The gym page shows equipment counts, condition, accessibility information, and reviews. You can browse without an account. The demo uses sample records, so equipment conditions and repair statuses may differ from what you find at the park.

## Run the full demo locally

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) or Docker Engine with Compose v2. Start Docker, then run these commands in a terminal.

```sh
git clone https://github.com/nothier7/opengym.git
cd opengym
docker compose up --build --wait
```

Open **[localhost:8039](http://127.0.0.1:8039/)** in two separate tabs. Compose starts the app and a private PostgreSQL database with sample data. You don’t need a Supabase account or an `.env` file.

### Follow a repair from both sides

Use the **Rehearsal account** picker and the local-only password `LocalGymDemoOnly`. Leave **Keep me signed in** unchecked so each tab keeps its own session.

| Step | Who | What to do |
| --- | --- | --- |
| 1 | Maya Brooks · resident | In the first tab, find Hunter’s Point South Park. Select **Report a problem**, choose the sit-up bench, and enter “The bench wobbles when I sit down.” Submit the report and open **My reports**. |
| 2 | Sam Patel · NYC Parks staff | In the second tab, open the maintenance queue. Find Maya’s description, choose **Schedule repair**, assign the work to Sam, and set a future deadline. |
| 3 | Maya | Check **My reports** for the deadline. The open maintenance views check for updates every three seconds. |
| 4 | Sam | Resolve the request, set the equipment condition to **Good**, and add “Tightened the bench bolts.” |
| 5 | Maya | Confirm that the report now shows **Resolved** and Sam’s note. |

To try reviews, sign in as **Evan Reed** in another tab. Each resident can leave one review per gym and edit it later. Staff can hide reviews at gyms in their municipality.

**Stopping the demo clears local data.** The database uses temporary storage. Run `docker compose down` when you’re finished. The next startup recreates the sample dataset. To restart only the app and keep the database running, use `docker compose restart app`.

## How a report reaches the staff queue

1. **React** sends the gym, equipment type, and description to `POST /api/maintenance-requests`. **FastAPI** checks the signed-in resident’s identity and calls the PostgreSQL procedure `submit_maintenance_request`.
2. **PostgreSQL** checks that the equipment belongs to the gym and rejects reports for equipment with a quantity of zero. A trigger checks that the author is a resident. The procedure returns the new request ID.
3. **The staff queue** requests updates through the API. Sam sees reports for New York City Parks. Reports for Troy Parks stay in Troy’s queue.
4. **Resolution** calls `resolve_maintenance_request`. The backend saves the resolution, optional staff note, and optional equipment condition in one transaction. If a write fails, the changes roll back together.

A resident can also use `withdraw_maintenance_request` to withdraw their own open report. Once a request is resolved or withdrawn, staff cannot resolve it again.

[Resident API](api/resident/router.py) · [Staff API](api/staff/routes.py) · [SQL procedures and triggers](db/migrations/) · [Database checks](db/tests/verify_demo.sql)

## Database design

[View the final ERD](docs/final-erd.png) · [Read the model and relationships](docs/final-erd.md)

The `opengym` schema has 11 tables, three stored procedures, and five triggers.

| Area | Tables | What they record |
| --- | --- | --- |
| People and places | `users`, `municipalities`, `gyms` | Resident and staff accounts, staff affiliations, and who manages each gym |
| Equipment | `equipment_types`, `gym_equipment` | The equipment catalog and the stock and condition at each gym |
| Community | `reviews`, `maintenance_requests` | Ratings, comments, issue reports, assignments, deadlines, and outcomes |
| Revenue | `subscription_plans`, `municipal_subscriptions`, `partners`, `ads` | Municipal plans and partner advertising contracts |

**Why a junction table?** A gym can have several equipment types, and many gyms can have pull-up bars. In `gym_equipment`, the pair `(gym_id, equipment_type_id)` identifies one row. The quantity and condition depend on both parts of that key. The equipment name depends only on its type, so it lives in `equipment_types`. This avoids a partial dependency and illustrates second normal form (2NF).

### Inspect the local database

From the repository root, open the PostgreSQL shell while Compose is running.

```sh
docker compose exec db psql -U postgres -d opengym_local
```

Run the following inside `psql` to list tables and procedures, then check the latest reports.

```sql
SET search_path TO opengym;
\dt
\dfp

SELECT request_id, description, status, due_at, resolution_note
FROM maintenance_requests
ORDER BY request_id DESC
LIMIT 5;
```

Use `\d reviews` or `\d maintenance_requests` to see the triggers and constraints on each table. Enter `\q` to exit.

## Reports and revenue

As Sam, open **Reports & revenue**. The maintenance report groups requests by gym and status and can be downloaded as a CSV.

The revenue dashboard shows estimated revenue and new orders by month. Filter by service and time period, then download the filtered data as a CSV or a packaged Tableau workbook (`.twbx`).

- **Subscriptions** cover the signed-in staff member’s municipality. Annual prices are divided by 12 to estimate monthly revenue.
- **Advertising** covers partner campaigns across the platform.
- **Orders** count each contract once, in the month it starts. A yearlong subscription contributes one order and up to 12 months of revenue.

These figures are estimates based on sample contracts. OpenGym does not process payments. [See the reporting query and export code](api/reporting/analytics.py).

## Local and hosted environments

| | Local demo | Hosted app |
| --- | --- | --- |
| Application | [Docker Compose](compose.yaml) on port 8039 | [Render](render.yaml) builds the [Dockerfile](Dockerfile) from GitHub |
| Database | PostgreSQL 16 in a second container | Supabase PostgreSQL over TLS through the session pooler |
| Sign-in | Sample account picker and local password | Email and password |
| Data | Resets when the database container stops | Persists independently in Supabase |

The two databases are separate. A report submitted locally appears only in the local staff queue. The Docker build uses Node.js to compile React, then FastAPI serves the compiled frontend and API from one Python container.

<details>
<summary>Deployment and troubleshooting</summary>

- Check local services with `docker compose ps` and inspect startup errors with `docker compose logs --tail 50 app`. Open the [local health check](http://127.0.0.1:8039/healthz) or [local API explorer](http://127.0.0.1:8039/docs).
- To connect to an existing Supabase database, use [the environment template](.env.example) to create a private `.env`. Set `OPENGYM_SCHEMA=opengym` and use a backend-only `DATABASE_URL` with `sslmode=require`. Keep credentials out of Git and frontend code.
- With [uv](https://docs.astral.sh/uv/) installed, run `bash supabase.sh --check` to verify the schema, demo accounts, and permissions. For a new database, see [the setup script](api/supabase.py). Avoid reseeding a shared database.
- The Render Blueprint generates `OPENGYM_SECRET`. Set `DATABASE_URL` privately in Render and deploy manually. Use the Supabase session pooler for IPv4 connectivity. Check [hosted health](https://opengym-csc336.onrender.com/healthz) after deployment.

</details>

## CSC 336 team

| Contributor | Area |
| --- | --- |
| Deb | PostgreSQL schema, migrations, and stored procedures |
| Thierno Diallo | Gym discovery, interactive map, and equipment search |
| Daniel | Resident reviews and maintenance reports |
| Tamim | Staff queue, repair scheduling, and resolution |
| Mohammed | Authentication, Docker, and deployment |
| Ayub | Reporting, revenue, and demo materials |

[Demo visuals](docs/demo/OpenGym-demo-visuals.pdf) · [Sample maintenance report](docs/demo/maintenance.csv) · [Sample revenue report](docs/demo/revenue.csv)
