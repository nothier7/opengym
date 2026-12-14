-- Additional fictional OpenGym demo listings at real Queens parks.
-- NYC Parks lists fitness equipment at each park. Pins are approximate and
-- inventory quantities/conditions below are rehearsal examples, not city records.
-- https://www.nycgovparks.org/parks/astoria-park
-- https://www.nycgovparks.org/parks/cunningham-park
-- https://www.nycgovparks.org/parks/juniper-valley-park

INSERT INTO gyms
    (gym_id, municipality_id, name, address, latitude, longitude, accessibility_info, photo_url)
VALUES
    (3, 1, 'Astoria Park Fitness Area', '19th Street and Ditmars Boulevard, Astoria, NY 11105',
     40.778435, -73.922915, '', NULL),
    (4, 1, 'Cunningham Park Fitness Area', '81st Avenue and 196th Place, Fresh Meadows, NY 11365',
     40.729627, -73.773736, '', NULL),
    (5, 1, 'Juniper Valley Park Fitness Area', '80th Street and Juniper Boulevard South, Middle Village, NY 11379',
     40.720380, -73.880692, '', NULL)
ON CONFLICT (gym_id) DO NOTHING;

INSERT INTO gym_equipment (gym_id, equipment_type_id, quantity, condition_status)
VALUES
    (3, 1, 2, 'good'),
    (3, 2, 1, 'fair'),
    (4, 1, 2, 'good'),
    (4, 3, 1, 'good'),
    (5, 2, 2, 'good'),
    (5, 3, 1, 'fair')
ON CONFLICT (gym_id, equipment_type_id) DO NOTHING;

SELECT setval(pg_get_serial_sequence('gyms', 'gym_id'), (SELECT max(gym_id) FROM gyms), true);
