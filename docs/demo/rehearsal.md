# OpenGym rehearsal

[Read the word-for-word presentation script and instructor Q&A](presentation-script.md)

Use one laptop and three tabs for the live demo. Each computer running the launcher gets a separate database.

## Before the clock starts

1. From the repo root, run `bash rehearse.sh` on macOS with Node 22.12+ and uv. The launcher builds React, starts PostgreSQL, loads the migrations and seed, verifies the database, and starts FastAPI on [localhost](http://127.0.0.1:8036/). Leave the terminal running. Each restart begins with fresh data.
2. Open [Sign in](http://127.0.0.1:8036/#/login) in three separate tabs. Pick Maya, Evan and Sam respectively. Use the temporary password printed by the launcher. Each tab keeps its own session. Keep the password off the projector.
3. Leave Maya on Explore, Evan on [Hunter's Point reviews](http://127.0.0.1:8036/#/gyms/1/reviews) and Sam on [Queue](http://127.0.0.1:8036/#/queue). Use Hunter's Point in Queens throughout. The Troy gym is outside Sam's jurisdiction.
4. Have the [final ERD](../final-erd.md), [schema](../../db/migrations/001_schema.sql), [resolution procedure](../../db/migrations/002_resolve_maintenance_request.sql), [submission procedure and author triggers](../../db/migrations/003_resident_submissions.sql), and [Seat 1 follow-up migration](../../db/migrations/005_request_review_followups.sql) open. Copy the inspection command printed at startup into a second terminal in this repo.
5. Verify network access for map tiles. If tiles fail, use the searchable gym list. The app and data run locally. Keep the [sample export](maintenance.csv) available as backup.

## Seven minutes

| Time | Speaker | Show and say |
| --- | --- | --- |
| 0:00–0:35 | Poetence (Seat 5) | Introduce the team, the broken pull-up bar problem, the tech stack and the two revenue streams. |
| 0:35–1:00 | Thierno | Preview the two journeys. A visitor checks and reviews a gym. A resident reports a problem and sees the city's response. |
| 1:00–1:40 | Deb | Point to the gym and equipment tables on the ERD. The same type can appear at different gyms. Quantity and condition depend on both IDs, which is why they belong in the junction table. |
| 1:40–2:30 | Thierno | Search for Long Island City. Select Hunter's Point and show the pin, pull-up bars, quantities and accessibility. Open Reviews. |
| 2:30–3:55 | Daniel | As Maya, post a short review. Switch to Evan so the audience sees it appear. Return to Maya, choose Report a problem, select the pull-up bars and describe a loose grip. Open My reports and note the new ID. |
| 3:55–5:00 | Tamim | As Sam, find that same ID in Queue. Choose Schedule repair, select Sam Patel, set tomorrow at 3 PM and save. Show the deadline in Maya’s My reports. Back as Sam, choose Mark resolved and Confirm. Show Maya’s updated status. Leave the original parallel-bar request open. |
| 5:00–6:10 | Ayub | Open Reports & revenue. The city's $900 annual plan equals $75 per month. The platform ad pays $125 per month. These are contract values. Choose Export for Excel to download the maintenance CSV and compare the one open and one resolved row with the UI. |
| 6:10–6:40 | Poetence | Show the merged PRs. Highlight the interactive map, CSV export and protection against double resolution for extra-credit consideration. |
| 6:40–7:00 | Poetence | Explain the gym and bench example, then invite the instructor to test the app. |

## Instructor checks

- **Dynamic updates.** The review list, queue, resident history and reporting screen poll every three seconds. Ask for a new report description so the instructor can follow the same row across views.
- **Live data.** Run the inspection command again after the demo. It reads the current database and shows the 11 table names, inventory, accounts without hashes, reviews, reports, contracts, procedures and triggers.
- **Submission.** [The resident route](../../api/resident/router.py) calls `submit_maintenance_request`. The composite foreign key rejects equipment absent from that gym. The author triggers reject staff-authored reviews and requests even if someone bypasses the UI.
- **Resolution.** [The staff route](../../api/staff/routes.py) gets the municipality from the signed-in account, locks the row, checks that it is open, calls `resolve_maintenance_request`, reads back the row and commits. A second resolution returns 409. A request outside the municipality returns 404.
- **Transactions.** [The database checks](../../db/tests/verify_demo.sql) exercise success and rejection inside a transaction and roll back. [The integrated test](../../api/tests/test_rehearsal.py) creates and resolves a report inside one transaction, rolls back, and checks that no row remains. Run `bash rehearse.sh --test` in another terminal for these checks on a separate disposable cluster.
- **Submission assets.** Confirm the final slides, original pitch model, updated ERD, code and sample export are accessible through the instructor's GitHub Classroom repository. This local rehearsal does not publish a hosted app or a course submission.
