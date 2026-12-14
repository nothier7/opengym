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

These need a migration or a change to the shared Supabase project. Coordinate them with Seat 1.

| Item | Change |
| --- | --- |
| One review per resident per gym | `UNIQUE (user_id, gym_id)` on `reviews`. The seed gives Maya a Hunter's Point review, and the demo has her post another there, so the demo script or the seed must change too. After item 2, the UI can offer "Edit your review" instead. |
| Staff note on a resolved report | A nullable `resolution_note` on `maintenance_requests`, set when resolving and shown on My reports. |
| Hiding reviews (moderation) | `hidden_at` and `hidden_by` on `reviews`, so staff can hide a review at their gyms without deleting it. |
| Photo on a maintenance report | A nullable `photo_url` on `maintenance_requests`, with the same rule as review photos. |
| "Edited" mark on reviews | An `updated_at` on `reviews`, so an edited review can say when it changed. |
| Withdrawing a report | A `withdrawn` status, so a resident can cancel an open report and the history stays. |
| Assigning and scheduling repairs | An assignee and a due date on requests, or a separate work-order table. |
| More gyms | More seed data, or staff entering gyms on the Listings page. |
| Shared database readiness | Migrations 003 and 004 and the demo passwords are still missing on Supabase (`bash supabase.sh --check`). |
| Hosted privileges | The backend role needs the privileges for each new write as it ships. They're listed in the README's Render steps. |
