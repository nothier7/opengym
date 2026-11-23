# OpenGym

OpenGym is a CSC 336 Database Systems group project for discovering free outdoor gyms, checking available equipment, reading reviews, and reporting maintenance issues. Municipal staff manage gym listings and maintenance requests.

## Project status

This repository starts with the final data model and project documentation. Application code, SQL migrations, and setup instructions will be added as implementation progresses.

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

## Team workflow

Use branches and pull requests for application and diagram changes. Keep diagrams under docs/ and update this README when the schema changes. Use the same diagram tool or a shared editable diagram format across the team.

For HW9, also commit the original mid-pitch ERD as the before version. Only the final ERD is included in this initial commit. Confirm the required GitHub Classroom repository and give teammates and the instructor access before using this repository as the course submission.
