-- Fictional demo records. IDs 1 and 2 identify the two municipalities' gyms.
-- The rehearsal launcher replaces these placeholders with Argon2 hashes.

INSERT INTO municipalities (municipality_id, name, city, state, contact_email)
VALUES
    (1, 'New York City Parks', 'New York', 'NY', 'parks@nyc.example'),
    (2, 'Troy Parks', 'Troy', 'NY', 'parks@troy.example')
ON CONFLICT (municipality_id) DO UPDATE SET
    name = EXCLUDED.name,
    city = EXCLUDED.city,
    state = EXCLUDED.state,
    contact_email = EXCLUDED.contact_email;

INSERT INTO subscription_plans (plan_id, name, monthly_price, annual_price)
VALUES (1, 'Community', 89.00, 900.00)
ON CONFLICT (plan_id) DO UPDATE SET
    name = EXCLUDED.name,
    monthly_price = EXCLUDED.monthly_price,
    annual_price = EXCLUDED.annual_price;

INSERT INTO users
    (user_id, municipality_id, first_name, last_name, email, password_hash, role)
VALUES
    (1, NULL, 'Maya', 'Brooks', 'maya.brooks@example.test', '!seat5-hash-needed!', 'resident'),
    (2, NULL, 'Evan', 'Reed', 'evan.reed@example.test', '!seat5-hash-needed!', 'resident'),
    (3, 1, 'Sam', 'Patel', 'sam.patel@example.test', '!seat5-hash-needed!', 'staff')
ON CONFLICT (user_id) DO UPDATE SET
    municipality_id = EXCLUDED.municipality_id,
    first_name = EXCLUDED.first_name,
    last_name = EXCLUDED.last_name,
    email = EXCLUDED.email,
    password_hash = EXCLUDED.password_hash,
    role = EXCLUDED.role;

-- Gym 1 is Hunter's Point South Park in Queens. The map pin is approximate.
-- NYC Parks lists fitness equipment and the park's Center Blvd location:
-- https://www.nycgovparks.org/parks/hunterspointsouthpark
INSERT INTO gyms
    (gym_id, municipality_id, name, address, latitude, longitude, accessibility_info, photo_url)
VALUES
    (1, 1, 'Hunter''s Point South Park Fitness Area',
     'Center Blvd between 50 Ave and 2 St, Long Island City, NY 11101',
     40.742630, -73.960814,
     'Waterfront park with a paved route to the fitness area.', NULL),
    (2, 2, 'Prospect Park Fitness Area', '65 Prospect Park Road, Troy, NY',
     42.727900, -73.684000, 'Paved path to the fitness area; benches are nearby.', NULL)
ON CONFLICT (gym_id) DO UPDATE SET
    municipality_id = EXCLUDED.municipality_id,
    name = EXCLUDED.name,
    address = EXCLUDED.address,
    latitude = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude,
    accessibility_info = EXCLUDED.accessibility_info,
    photo_url = EXCLUDED.photo_url;

INSERT INTO equipment_types (equipment_type_id, name, category)
VALUES
    (1, 'Pull-up bars', 'strength'),
    (2, 'Parallel bars', 'strength'),
    (3, 'Sit-up bench', 'strength')
ON CONFLICT (equipment_type_id) DO UPDATE SET
    name = EXCLUDED.name,
    category = EXCLUDED.category;

INSERT INTO gym_equipment (gym_id, equipment_type_id, quantity, condition_status, updated_at)
VALUES
    (1, 1, 2, 'good', '2026-11-18 10:00:00-05'),
    (1, 2, 1, 'fair', '2026-11-18 10:00:00-05'),
    (1, 3, 1, 'good', '2026-11-18 10:00:00-05'),
    (2, 1, 2, 'good', '2026-11-20 14:30:00-05'),
    (2, 2, 1, 'good', '2026-11-20 14:30:00-05')
ON CONFLICT (gym_id, equipment_type_id) DO UPDATE SET
    quantity = EXCLUDED.quantity,
    condition_status = EXCLUDED.condition_status,
    updated_at = EXCLUDED.updated_at;

INSERT INTO reviews (review_id, user_id, gym_id, rating, comment, photo_url, created_at)
VALUES
    (1, 2, 1, 4, 'Good bars and enough room to move around. The parallel bars could use a wipe-down.', NULL,
     '2026-11-21 09:15:00-05'),
    (2, 2, 2, 3, 'Easy to get to from the path. The pull-up bars are solid.', NULL,
     '2026-11-22 16:40:00-05')
ON CONFLICT (review_id) DO UPDATE SET
    user_id = EXCLUDED.user_id,
    gym_id = EXCLUDED.gym_id,
    rating = EXCLUDED.rating,
    comment = EXCLUDED.comment,
    photo_url = EXCLUDED.photo_url,
    created_at = EXCLUDED.created_at;

INSERT INTO maintenance_requests
    (request_id, user_id, gym_id, equipment_type_id, description, status, created_at, resolved_at)
VALUES
    (1, 1, 1, 2, 'The left parallel bar moves when you put weight on it.', 'open',
     '2026-11-23 11:20:00-05', NULL),
    (2, 2, 2, 1, 'One pull-up bar has a sharp edge near the right post.', 'open',
     '2026-11-24 08:05:00-05', NULL)
ON CONFLICT (request_id) DO UPDATE SET
    user_id = EXCLUDED.user_id,
    gym_id = EXCLUDED.gym_id,
    equipment_type_id = EXCLUDED.equipment_type_id,
    description = EXCLUDED.description,
    status = EXCLUDED.status,
    created_at = EXCLUDED.created_at,
    resolved_at = EXCLUDED.resolved_at;

INSERT INTO municipal_subscriptions
    (subscription_id, municipality_id, plan_id, billing_cycle, start_date, end_date, status)
VALUES (1, 1, 1, 'annual', date_trunc('year', CURRENT_DATE)::date, (date_trunc('year', CURRENT_DATE) + interval '1 year - 1 day')::date, 'active')
ON CONFLICT (subscription_id) DO UPDATE SET
    municipality_id = EXCLUDED.municipality_id,
    plan_id = EXCLUDED.plan_id,
    billing_cycle = EXCLUDED.billing_cycle,
    start_date = EXCLUDED.start_date,
    end_date = EXCLUDED.end_date,
    status = EXCLUDED.status;

INSERT INTO partners (partner_id, name, partner_type, contact_email, website)
VALUES (1, 'Hudson Cycle & Repair', 'bike_shop', 'hello@hudsoncycle.example', 'https://hudsoncycle.example')
ON CONFLICT (partner_id) DO UPDATE SET
    name = EXCLUDED.name,
    partner_type = EXCLUDED.partner_type,
    contact_email = EXCLUDED.contact_email,
    website = EXCLUDED.website;

INSERT INTO ads (ad_id, partner_id, image_url, monthly_fee, start_date, end_date, status)
VALUES (1, 1, 'https://placehold.co/1200x400/png?text=Hudson+Cycle+%26+Repair',
        125.00, CURRENT_DATE - 30, CURRENT_DATE + 335, 'active')
ON CONFLICT (ad_id) DO UPDATE SET
    partner_id = EXCLUDED.partner_id,
    image_url = EXCLUDED.image_url,
    monthly_fee = EXCLUDED.monthly_fee,
    start_date = EXCLUDED.start_date,
    end_date = EXCLUDED.end_date,
    status = EXCLUDED.status;

-- Explicit demo IDs do not advance identity sequences on their own.
SELECT setval(pg_get_serial_sequence('municipalities', 'municipality_id'),
              (SELECT max(municipality_id) FROM municipalities), true);
SELECT setval(pg_get_serial_sequence('subscription_plans', 'plan_id'),
              (SELECT max(plan_id) FROM subscription_plans), true);
SELECT setval(pg_get_serial_sequence('users', 'user_id'), (SELECT max(user_id) FROM users), true);
SELECT setval(pg_get_serial_sequence('gyms', 'gym_id'), (SELECT max(gym_id) FROM gyms), true);
SELECT setval(pg_get_serial_sequence('equipment_types', 'equipment_type_id'),
              (SELECT max(equipment_type_id) FROM equipment_types), true);
SELECT setval(pg_get_serial_sequence('reviews', 'review_id'), (SELECT max(review_id) FROM reviews), true);
SELECT setval(pg_get_serial_sequence('maintenance_requests', 'request_id'),
              (SELECT max(request_id) FROM maintenance_requests), true);
SELECT setval(pg_get_serial_sequence('municipal_subscriptions', 'subscription_id'),
              (SELECT max(subscription_id) FROM municipal_subscriptions), true);
SELECT setval(pg_get_serial_sequence('partners', 'partner_id'), (SELECT max(partner_id) FROM partners), true);
SELECT setval(pg_get_serial_sequence('ads', 'ad_id'), (SELECT max(ad_id) FROM ads), true);
