# Staff maintenance queue screen (Seat 4)

Staff see maintenance requests for their municipality's gyms, switch between Open and Resolved, and mark an open request resolved after a confirmation step.

## Run it

```sh
cd web
npm ci
npm run dev
```

Open <http://localhost:5173/staff.html>. With no `VITE_API_BASE_URL`, the screen uses `requests.json` (one open and one resolved request) and keeps resolutions in memory until reload.

To use the real API, start it from the repository root (see `api/staff/README.md`):

```sh
.venv/bin/uvicorn api.staff.dev_app:app --reload
```

Then put `VITE_API_BASE_URL=http://localhost:8000` in `web/.env.local` and restart Vite.

## Hand-off notes for Seat 5

- `staff.html` and `devEntry.jsx` are temporary. Register `StaffQueuePage` in the app's routes for staff users, then delete both.
- Call `setAuthToken(token)` from `staffApi.js` after sign-in so staff requests send the bearer token.
- The page imports `../discovery/discovery.css` for the shared colors and header. Move those into a shared stylesheet if one is added.
