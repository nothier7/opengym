# User-facing roadmap

December 13, 2026 · Follows the user-experience review of the integrated build.

The demo flows work end to end. This roadmap covers the gaps a real resident or staff member would hit. Items are split by who can do them. App work changes only `api/` and `web/`. Database work changes `db/` and the shared Supabase project, which Seat 1 owns.

## App work, in order

| # | Item | Size | Status |
| --- | --- | --- | --- |
| 1 | **Recent reviews on gym details.** Show the three newest reviews under the equipment, with a link to all of them. The reviews route accepts an optional `limit`. | Small | Done (#17) |
| 2 | **Edit and delete your own review.** A resident can change the rating, comment or photo of a review they wrote, or delete it. Nobody else can. | Medium | Done (#18) |
| 3 | **Resolved-report alert.** A badge on My reports counts reports resolved since the resident last opened the page. | Small | Done (#19) |
| 4 | **Account page.** Change your name and password. Changing the password signs out your other sessions. | Medium | Done (#20) |
| 5 | **Keep me signed in.** An opt-in that keeps the session across browser restarts. The default stays per tab so the three-tab demo still works. | Small | Done (#21) |
| 6 | **Equipment admin for staff.** Create a new equipment type, and remove an equipment type from a gym when no report refers to it. | Medium | Done (#22) |

Each item ships as its own pull request with API tests and a browser check. On the hosted database, new writes need privileges for the backend role. Those are listed under [Database work](#database-work).

## Needs a decision or a service

| Item | What's needed |
| --- | --- |
| Photo upload instead of links | A file storage service (for example Supabase Storage) and a size and moderation policy. |
| Password reset and email verification | An email-sending service and a sender address. |
| Staff account management | A decision on who may create staff accounts. Today they're seeded only. |
| Hosting | The shared database fixes below, then the Render steps in the README. |

## Database work

Seat 1 has added the database fields and rules below on this branch and applied them to shared Supabase's `opengym` schema. The resident and staff screens/API routes still need work by their feature owners where noted.

| Item | Change |
| --- | --- |
| One review per resident per gym | **Schema and seed added** in migration 005. Evan owns the seeded Hunter's Point review so Maya can post once in the demo. The API returns 409 for a duplicate. **Done (Seat 3):** once a resident has reviewed a gym, the form is replaced by “Edit your review.” |
| Staff note on a resolved report | **Column added** (`resolution_note`). **Done (Seat 4):** staff add a note when resolving, and My reports shows it. |
| Hiding reviews (moderation) | **Columns and same-municipality database guard added** (`hidden_at`, `hidden_by`). **Done (Seat 3):** hidden reviews are left out of the public list and the gym ratings. **Done (Seat 4):** staff hide and restore reviews from the Reviews page. |
| Photo on a maintenance report | **Column added** (`photo_url`). **Done (Seat 3):** the report form and API accept an optional photo link, and My reports shows it. |
| “Edited” mark on reviews | **Column and timestamp trigger added** (`updated_at`). **Done (Seat 3):** reviews return `updated_at` and show “Edited” with the date. |
| Withdrawing a report | **Database status and procedure added** (`withdrawn`, `withdraw_maintenance_request`). **Done (Seat 3):** `POST /api/maintenance-requests/{id}/withdraw`, a Withdraw button and a Withdrawn filter in My reports. Staff see withdrawn reports under Withdrawn in the queue and cannot resolve them (Seat 4). |
| Assigning and scheduling repairs | **Fields and same-municipality assignee guard added** (`assigned_to_user_id`, `due_at`). The staff API/UI still need to assign and schedule requests. |
| More gyms | **Three sample Queens gyms and illustrative equipment added** in `db/seeds/queens_gyms.sql`. |
| Shared database readiness | Migrations 003–006, demo passwords, and the Queens seed are present in configured schema `opengym`; `bash supabase.sh --check` passes. Do not replay the base seed on shared data. |
| Hosted privileges | **Migration added** for review update/delete, user update, maintenance update, equipment type insert, and gym equipment delete. Configured `opengym` already had the requested review, user, and equipment permissions when checked. |
