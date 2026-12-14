-- Run after the schema, procedure, and demo seed have been applied.
-- All data changes below are rolled back at the end.

BEGIN;

DO $$
BEGIN
    IF (SELECT count(*) FROM municipalities) <> 2
       OR (SELECT count(*) FROM gyms) <> 5
       OR (SELECT count(*) FROM users) <> 3
       OR (SELECT count(*) FROM reviews) <> 2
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
    duplicate_review_rejected boolean := false;
    invalid_moderator_rejected boolean := false;
    wrong_city_assignee_rejected boolean := false;
    unauthorized_withdraw_rejected boolean := false;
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

    BEGIN
        INSERT INTO reviews (user_id, gym_id, rating, comment)
        VALUES (2, 1, 5, 'Second review for this gym');
    EXCEPTION WHEN unique_violation THEN
        duplicate_review_rejected := true;
    END;
    IF NOT duplicate_review_rejected THEN
        RAISE EXCEPTION 'A resident posted two reviews for one gym.';
    END IF;

    UPDATE reviews SET rating = 5 WHERE review_id = 1;
    IF NOT EXISTS (SELECT 1 FROM reviews WHERE review_id = 1 AND updated_at IS NOT NULL) THEN
        RAISE EXCEPTION 'An edited review did not receive an updated_at timestamp.';
    END IF;

    UPDATE maintenance_requests
       SET assigned_to_user_id = 3, due_at = now() + interval '2 days'
     WHERE request_id = 1;
    BEGIN
        UPDATE maintenance_requests SET assigned_to_user_id = 3 WHERE request_id = 2;
    EXCEPTION WHEN check_violation THEN
        wrong_city_assignee_rejected := true;
    END;
    IF NOT wrong_city_assignee_rejected THEN
        RAISE EXCEPTION 'A staff member was assigned to a request in another municipality.';
    END IF;

    BEGIN
        UPDATE reviews SET hidden_at = now(), hidden_by = 1 WHERE review_id = 1;
    EXCEPTION WHEN check_violation THEN
        invalid_moderator_rejected := true;
    END;
    IF NOT invalid_moderator_rejected THEN
        RAISE EXCEPTION 'A resident was allowed to hide a review.';
    END IF;

    UPDATE reviews SET hidden_at = now(), hidden_by = 3 WHERE review_id = 1;
    IF NOT EXISTS (SELECT 1 FROM reviews WHERE review_id = 1 AND hidden_by = 3) THEN
        RAISE EXCEPTION 'The local staff member could not hide a review.';
    END IF;
    UPDATE reviews SET hidden_at = NULL, hidden_by = NULL WHERE review_id = 1;

    BEGIN
        CALL withdraw_maintenance_request(2, 1);
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        unauthorized_withdraw_rejected := true;
    END;
    IF NOT unauthorized_withdraw_rejected THEN
        RAISE EXCEPTION 'A different resident withdrew the report.';
    END IF;
    CALL withdraw_maintenance_request(2, 2);
    IF NOT EXISTS (
        SELECT 1 FROM maintenance_requests
         WHERE request_id = 2 AND status = 'withdrawn' AND withdrawn_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'The report was not withdrawn.';
    END IF;
END;
$$;

ROLLBACK;
