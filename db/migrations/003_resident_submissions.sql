-- The composite FK checks that this gym has the equipment.
-- The caller supplies the authenticated user, never a client-selected author.
CREATE OR REPLACE PROCEDURE submit_maintenance_request(
    p_user_id integer, p_gym_id integer, p_equipment_type_id integer,
    p_description text, OUT new_request_id integer
)
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO maintenance_requests (user_id, gym_id, equipment_type_id, description)
    VALUES (p_user_id, p_gym_id, p_equipment_type_id, trim(p_description))
    RETURNING request_id INTO new_request_id;
END;
$$;

-- Enforce resident authorship even for writes outside the HTTP API.
CREATE OR REPLACE FUNCTION require_resident_author() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM users WHERE user_id = NEW.user_id AND role = 'resident') THEN
        RAISE EXCEPTION 'Only residents may submit reviews or maintenance requests.'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER reviews_resident_only
BEFORE INSERT OR UPDATE OF user_id ON reviews
FOR EACH ROW EXECUTE FUNCTION require_resident_author();

CREATE TRIGGER requests_resident_only
BEFORE INSERT OR UPDATE OF user_id ON maintenance_requests
FOR EACH ROW EXECUTE FUNCTION require_resident_author();
