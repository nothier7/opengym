-- The API must pass the municipality_id belonging to the authenticated staff user.
-- A row is changed only when its gym belongs to that municipality and is still open.

CREATE OR REPLACE PROCEDURE resolve_maintenance_request(
    p_request_id integer,
    p_municipality_id integer
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE maintenance_requests AS request
    SET status = 'resolved',
        resolved_at = now()
    FROM gyms AS gym
    WHERE request.request_id = p_request_id
      AND request.gym_id = gym.gym_id
      AND gym.municipality_id = p_municipality_id
      AND request.status = 'open';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Request % cannot be resolved for municipality %.',
            p_request_id, p_municipality_id
            USING ERRCODE = 'P0001';
    END IF;
END;
$$;
