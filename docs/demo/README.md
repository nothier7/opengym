# Demo script

Target: about 8 minutes. This is a proposed length, so check it against the course limit.

| # | Who | Time | What to show |
| --- | --- | --- | --- |
| 1 | Seat 5 | 1:00 | Start the app, introduce the use case |
| 2 | Seat 2 | 1:00 | Find a gym on the map, open its equipment |
| 3 | Seat 3 | 1:45 | Resident A posts a review and reports a problem; Resident B sees the review |
| 4 | Seat 4 | 1:15 | Staff sees the report in the queue and resolves it; resident sees the new status |
| 5 | Seat 1 | 1:30 | The stored procedure and why `gym_equipment` is in 2NF |
| 6 | Seat 6 | 1:30 | Report, CSV export, revenue streams, course repo |

## Seat 6 talking points

1. Refresh the report. The request just resolved now counts as `resolved`.
2. Export for Excel and open the file next to the screen.
3. Revenue stream one: municipalities subscribe to a plan, billed monthly or annually. The demo city pays $900 a year for Community.
4. Revenue stream two: partners pay for ads during a campaign. The demo ad is Hudson Cycle & Repair at $125 a month.
5. The database records these agreements, not actual payments.

## Before presenting

- [ ] Reload `db/seeds/demo_seed.sql`
- [ ] Sign in with separate resident and staff browser sessions
- [ ] Run the whole flow once and time it
- [ ] Check the subscription is still in date (the seed ends it on 2026-12-31)
- [ ] Keep a local app and a sample export ready as backup

## GitHub Classroom assets

Fill in each link, then confirm teammate and instructor access.

| Asset | Link |
| --- | --- |
| Live demo URL | TODO |
| Slides | TODO |
| Final ERD | `docs/final-erd.png` |
| Mid-pitch ERD | TODO |
| SQL migrations and procedure | `db/migrations/` |
| Sample report | `docs/demo/sample-report.csv` |
