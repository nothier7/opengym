-- Run after the schema, procedure, and demo seed have been applied.
-- All data changes below are rolled back at the end.

BEGIN;

DO $$
BEGIN
    IF (SELECT count(*) FROM municipalities) <> 2
       OR (SELECT count(*) FROM gyms) <> 2
       OR (SELECT count(*) FROM users) <> 3
       OR (SELECT count(*) FROM maintenance_requests) <> 2 THEN
        RAISE EXCEPTION 'The expected demo rows are missing.';
    END IF;
END;
$$;

CALL resolve_maintenance_request(1, 1);

DO $$
DECLARE
    resolved_ok boolean;
    cross_municipality_rejected boolean := false;
    invalid_equipment_rejected boolean := false;
    invalid_rating_rejected boolean := false;
    duplicate_email_rejected boolean := false;
BEGIN
    SELECT status = 'resolved' AND resolved_at IS NOT NULL
      INTO resolved_ok
      FROM maintenance_requests
     WHERE request_id = 1;
    IF resolved_ok IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'The procedure did not resolve request 1.';
    END IF;

    BEGIN
        CALL resolve_maintenance_request(2, 1);
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        cross_municipality_rejected := true;
    END;
    IF NOT cross_municipality_rejected THEN
        RAISE EXCEPTION 'The procedure accepted a request from another municipality.';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM maintenance_requests
         WHERE request_id = 2 AND status = 'open' AND resolved_at IS NULL
    ) THEN
        RAISE EXCEPTION 'The rejected request changed.';
    END IF;

    BEGIN
        INSERT INTO maintenance_requests
            (request_id, user_id, gym_id, equipment_type_id, description)
        VALUES (99, 1, 2, 3, 'invalid gym/equipment pair');
    EXCEPTION WHEN foreign_key_violation THEN
        invalid_equipment_rejected := true;
    END;
    IF NOT invalid_equipment_rejected THEN
        RAISE EXCEPTION 'The composite equipment foreign key accepted an invalid pair.';
    END IF;

    BEGIN
        INSERT INTO reviews (user_id, gym_id, rating, comment)
        VALUES (1, 1, 6, 'rating outside the allowed range');
    EXCEPTION WHEN check_violation THEN
        invalid_rating_rejected := true;
    END;
    IF NOT invalid_rating_rejected THEN
        RAISE EXCEPTION 'The rating check accepted a value outside 1 through 5.';
    END IF;

    BEGIN
        INSERT INTO users
            (municipality_id, first_name, last_name, email, password_hash, role)
        VALUES (NULL, 'Test', 'User', 'MAYA.BROOKS@example.test', '!test-only!', 'resident');
    EXCEPTION WHEN unique_violation THEN
        duplicate_email_rejected := true;
    END;
    IF NOT duplicate_email_rejected THEN
        RAISE EXCEPTION 'The case-insensitive email index accepted a duplicate.';
    END IF;
END;
$$;

ROLLBACK;
