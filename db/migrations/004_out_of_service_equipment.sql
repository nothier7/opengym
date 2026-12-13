-- Equipment with quantity 0 is out of service: keep its row (and its report
-- history), but accept no new maintenance reports for it.
-- The composite FK still rejects equipment the gym never had.
-- FOR SHARE makes a concurrent staff update to quantity 0 wait for this insert,
-- or this insert see the update, so the rule cannot be raced.
CREATE OR REPLACE PROCEDURE submit_maintenance_request(
    p_user_id integer, p_gym_id integer, p_equipment_type_id integer,
    p_description text, OUT new_request_id integer
)
LANGUAGE plpgsql AS $$
DECLARE
    v_quantity integer;
BEGIN
    SELECT quantity INTO v_quantity
      FROM gym_equipment
     WHERE gym_id = p_gym_id AND equipment_type_id = p_equipment_type_id
       FOR SHARE;
    IF v_quantity = 0 THEN
        RAISE EXCEPTION 'Equipment % at gym % is out of service.', p_equipment_type_id, p_gym_id
            USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO maintenance_requests (user_id, gym_id, equipment_type_id, description)
    VALUES (p_user_id, p_gym_id, p_equipment_type_id, trim(p_description))
    RETURNING request_id INTO new_request_id;
END;
$$;
