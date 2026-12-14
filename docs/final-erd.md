# OpenGym final ERD

This diagram reflects the deployed `opengym` schema after migrations 001–006. `PK`, `FK`, and `UK` mark primary, foreign, and unique keys. The composite key on `gym_equipment` is important: quantity, condition, and update time describe one equipment type at one gym.

![OpenGym final ERD](final-erd.png)

[Download the PNG diagram](final-erd.png)

```mermaid
erDiagram
    municipalities ||--o{ gyms : operates
    municipalities o|--o{ users : employs
    municipalities ||--o{ municipal_subscriptions : subscribes
    subscription_plans ||--o{ municipal_subscriptions : prices
    partners ||--o{ ads : sponsors
    gyms ||--o{ gym_equipment : stocks
    equipment_types ||--o{ gym_equipment : classifies
    users ||--o{ reviews : writes
    users o|--o{ reviews : moderates
    gyms ||--o{ reviews : receives
    users ||--o{ maintenance_requests : reports
    users o|--o{ maintenance_requests : assigned_staff
    gym_equipment ||--o{ maintenance_requests : reported_item

    municipalities {
        integer municipality_id PK
        text name
        text city
        text state
        text contact_email
    }
    users {
        integer user_id PK
        integer municipality_id FK "nullable for residents"
        text first_name
        text last_name
        text email UK
        text password_hash
        text role
    }
    gyms {
        integer gym_id PK
        integer municipality_id FK
        text name
        text address
        numeric latitude
        numeric longitude
        text accessibility_info
        text photo_url "nullable"
    }
    equipment_types {
        integer equipment_type_id PK
        text name
        text category
    }
    gym_equipment {
        integer gym_id PK, FK
        integer equipment_type_id PK, FK
        integer quantity
        text condition_status
        timestamptz updated_at
    }
    reviews {
        integer review_id PK
        integer user_id FK
        integer gym_id FK
        smallint rating
        text comment
        text photo_url "nullable"
        timestamptz created_at
        timestamptz updated_at "nullable"
        timestamptz hidden_at "nullable"
        integer hidden_by FK "nullable"
    }
    maintenance_requests {
        integer request_id PK
        integer user_id FK
        integer gym_id FK
        integer equipment_type_id FK
        text description
        text status
        timestamptz created_at
        timestamptz resolved_at "nullable"
        text resolution_note "nullable"
        text photo_url "nullable"
        timestamptz withdrawn_at "nullable"
        integer assigned_to_user_id FK "nullable"
        timestamptz due_at "nullable"
    }
    subscription_plans {
        integer plan_id PK
        text name UK
        numeric monthly_price
        numeric annual_price
    }
    municipal_subscriptions {
        integer subscription_id PK
        integer municipality_id FK
        integer plan_id FK
        text billing_cycle
        date start_date
        date end_date "nullable"
        text status
    }
    partners {
        integer partner_id PK
        text name
        text partner_type
        text contact_email
        text website "nullable"
    }
    ads {
        integer ad_id PK
        integer partner_id FK
        text image_url
        numeric monthly_fee
        date start_date
        date end_date
        text status
    }
```

## Database rules verified

- `reviews_user_gym_unique` allows at most one review from each resident for each gym. The demo's Hunter's Point review belongs to Evan so Maya can post hers there.
- Other unique keys are municipality `(name, city, state)`, equipment type `(name, category)`, and subscription plan `name`. User email has a case-insensitive unique index.
- `maintenance_requests_equipment_fk` references the composite `(gym_id, equipment_type_id)` key in `gym_equipment`; a request cannot refer to equipment absent from that gym.
- Request status is `open`, `resolved`, or `withdrawn`, with matching timestamp checks. A resolution note is allowed only on a resolved request.
- Review moderation and repair assignment are restricted by triggers to staff in the gym's municipality. Reviews are hidden with metadata rather than deleted.
- The 2NF junction table `gym_equipment` stores `quantity`, `condition_status`, and `updated_at` against its complete two-column key.

## Procedures and triggers

Procedures: `resolve_maintenance_request`, `submit_maintenance_request`, and `withdraw_maintenance_request`.

Triggers: `reviews_resident_only`, `requests_resident_only`, `reviews_stamp_edit_time`, `reviews_local_staff_moderation`, and `maintenance_requests_local_staff_assignee`.

The live Supabase catalog was checked read-only after deployment. It contains 11 tables, 55 constraints (11 primary keys, 13 foreign keys, 4 unique constraints, and 27 checks), all three procedures, and all five triggers. `bash supabase.sh --check` and the rollback-only SQL verification both pass.
