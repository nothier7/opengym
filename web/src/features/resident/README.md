# Resident review and report screens (Seat 3)

| Component | Suggested route | What it does |
| --- | --- | --- |
| `GymReviews` | `/gyms/:gymId/reviews` | Average rating, a review form for residents (`canPost={false}` hides it), and the public list. |
| `ReportProblemForm` | `/gyms/:gymId/report` | Picks from the gym's own equipment, takes a description, and confirms with a link to `/me/requests`. |
| `MyRequests` | `/me/requests` | The resident's reports with Open/Resolved badges. Reloads when the tab regains focus. |

Each screen takes the gym ID as a prop, so it works with any router.

## Run it

```sh
cd web
npm ci
npm run dev
```

Open <http://localhost:5173/resident.html>. With no `VITE_API_BASE_URL`, the screens use `fixtures.js` and keep new reviews and reports in memory until reload.

To use the real API, start it from the repository root (see `api/resident/README.md`):

```sh
uvicorn api.resident.dev_app:app --reload --port 8001
```

Then put `VITE_API_BASE_URL=http://localhost:8001` in `web/.env.local` and restart Vite. Use the "Signed in as" menu to switch between the two residents and the staff account.

## Hand-off notes

- Seat 5: register the three screens, then delete `resident.html` and `devEntry.jsx`. Call `setAuthToken(token)` from `api.js` after sign-in.
- Seat 2: link to `/gyms/{gym_id}/reviews` and `/gyms/{gym_id}/report` from the gym details.
- Styles live in `resident.css`, prefixed `og-res-`, with colors as CSS variables on `.og-res`.
