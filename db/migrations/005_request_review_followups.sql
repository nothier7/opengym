-- Database support for the Seat 1 follow-up roadmap.
-- Stop instead of deleting review data if an older database has duplicates.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
          FROM reviews
         GROUP BY user_id, gym_id
        HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION 'Cannot add reviews_user_gym_unique: remove duplicate reviews for the same resident and gym first.'
            USING ERRCODE = '23505';
    END IF;
END;
$$;

ALTER TABLE reviews
    ADD CONSTRAINT reviews_user_gym_unique UNIQUE (user_id, gym_id),
    ADD COLUMN updated_at timestamptz,
    ADD COLUMN hidden_at timestamptz,
    ADD COLUMN hidden_by integer REFERENCES users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT reviews_hidden_actor_pair_check
        CHECK ((hidden_at IS NULL) = (hidden_by IS NULL));

-- The seeded Hunter's Point review belongs to Evan so Maya can post the demo
-- review there without creating a second row for the same resident and gym.
UPDATE reviews
   SET user_id = 2
 WHERE review_id = 1 AND user_id = 1 AND gym_id = 1;

ALTER TABLE maintenance_requests
    ADD COLUMN resolution_note text,
    ADD COLUMN photo_url text,
    ADD COLUMN withdrawn_at timestamptz,
    ADD COLUMN assigned_to_user_id integer REFERENCES users(user_id) ON DELETE SET NULL,
    ADD COLUMN due_at timestamptz,
    DROP CONSTRAINT maintenance_requests_status_check,
    DROP CONSTRAINT maintenance_requests_resolution_time_check,
    ADD CONSTRAINT maintenance_requests_status_check
        CHECK (status IN ('open', 'resolved', 'withdrawn')),
    ADD CONSTRAINT maintenance_requests_resolution_time_check CHECK (
        (status = 'open' AND resolved_at IS NULL AND withdrawn_at IS NULL)
        OR (status = 'resolved' AND resolved_at IS NOT NULL AND withdrawn_at IS NULL)
        OR (status = 'withdrawn' AND resolved_at IS NULL AND withdrawn_at IS NOT NULL)
    ),
    ADD CONSTRAINT maintenance_requests_resolution_note_status_check
        CHECK (resolution_note IS NULL OR status = 'resolved'),
    ADD CONSTRAINT maintenance_requests_photo_url_length_check
        CHECK (photo_url IS NULL OR length(photo_url) <= 2048);

CREATE INDEX maintenance_requests_assignee_due_idx
    ON maintenance_requests (assigned_to_user_id, due_at)
    WHERE assigned_to_user_id IS NOT NULL;

CREATE OR REPLACE FUNCTION stamp_review_edit_time() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.rating IS DISTINCT FROM NEW.rating
       OR OLD.comment IS DISTINCT FROM NEW.comment
       OR OLD.photo_url IS DISTINCT FROM NEW.photo_url THEN
        NEW.updated_at := now();
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER reviews_stamp_edit_time
BEFORE UPDATE OF rating, comment, photo_url ON reviews
FOR EACH ROW EXECUTE FUNCTION stamp_review_edit_time();

CREATE OR REPLACE FUNCTION require_local_staff_review_moderator() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    moderator_role text;
    moderator_municipality_id integer;
    gym_municipality_id integer;
BEGIN
    IF NEW.hidden_at IS NULL AND NEW.hidden_by IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT role, municipality_id
      INTO moderator_role, moderator_municipality_id
      FROM users
     WHERE user_id = NEW.hidden_by;
    SELECT municipality_id
      INTO gym_municipality_id
      FROM gyms
     WHERE gym_id = NEW.gym_id;

    IF moderator_role IS DISTINCT FROM 'staff'
       OR moderator_municipality_id IS DISTINCT FROM gym_municipality_id THEN
        RAISE EXCEPTION 'Only staff from the gym municipality may moderate its reviews.'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER reviews_local_staff_moderation
BEFORE INSERT OR UPDATE OF hidden_at, hidden_by, gym_id ON reviews
FOR EACH ROW EXECUTE FUNCTION require_local_staff_review_moderator();

CREATE OR REPLACE FUNCTION require_local_staff_assignee() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    assignee_role text;
    assignee_municipality_id integer;
    gym_municipality_id integer;
BEGIN
    IF NEW.assigned_to_user_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT role, municipality_id
      INTO assignee_role, assignee_municipality_id
      FROM users
     WHERE user_id = NEW.assigned_to_user_id;
    SELECT municipality_id
      INTO gym_municipality_id
      FROM gyms
     WHERE gym_id = NEW.gym_id;

    IF assignee_role IS DISTINCT FROM 'staff'
       OR assignee_municipality_id IS DISTINCT FROM gym_municipality_id THEN
        RAISE EXCEPTION 'A repair can only be assigned to staff from the gym municipality.'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER maintenance_requests_local_staff_assignee
BEFORE INSERT OR UPDATE OF assigned_to_user_id, gym_id ON maintenance_requests
FOR EACH ROW EXECUTE FUNCTION require_local_staff_assignee();

CREATE OR REPLACE PROCEDURE withdraw_maintenance_request(
    p_request_id integer,
    p_user_id integer
)
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE maintenance_requests
       SET status = 'withdrawn',
           withdrawn_at = now()
     WHERE request_id = p_request_id
       AND user_id = p_user_id
       AND status = 'open';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Request % cannot be withdrawn by user %.', p_request_id, p_user_id
            USING ERRCODE = 'P0001';
    END IF;
END;
$$;
