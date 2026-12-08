-- 12_host_ratings.sql
-- FR-04: after a game night ends, each checked-in participant can rate the
-- host (1-5 stars, optional comment) once per night, and edit/delete it.
-- Owner: Şevval Tüfekçi

DROP TABLE IF EXISTS host_ratings CASCADE;

CREATE TABLE host_ratings(
    rating_id SERIAL PRIMARY KEY,
    night_id INT NOT NULL,
    rater_id INT NOT NULL,
    stars SMALLINT NOT NULL CHECK(stars BETWEEN 1 AND 5),
    comment VARCHAR(500),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    FOREIGN KEY (night_id) REFERENCES game_nights(night_id)
    ON DELETE CASCADE,
    FOREIGN KEY (rater_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE (night_id, rater_id)
);

-- The rules below need other tables (game_nights, session_seats), so a CHECK
-- constraint cannot express them; this trigger enforces them in the database
-- even if someone INSERTs directly, without the app:
--   * the night must be completed
--   * the host can't rate their own night
--   * the rater must have a checked-in seat (not cancelled) in a session of that
--     night that was not cancelled
-- On UPDATE it also sets updated_at.
CREATE OR REPLACE FUNCTION check_host_rating() RETURNS TRIGGER AS $$
DECLARE
    v_host   INT;
    v_status VARCHAR;
BEGIN
    SELECT host_id, status INTO v_host, v_status
    FROM game_nights WHERE night_id = NEW.night_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'night % does not exist', NEW.night_id;
    END IF;

    IF NEW.rater_id = v_host THEN
        RAISE EXCEPTION 'host cannot rate their own night';
    END IF;

    IF v_status <> 'completed' THEN
        RAISE EXCEPTION 'night % is not completed yet', NEW.night_id;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM session_seats ss
        JOIN game_sessions gs ON gs.session_id = ss.session_id
        WHERE gs.night_id = NEW.night_id
          AND gs.status <> 'cancelled'
          AND ss.user_id = NEW.rater_id
          AND ss.status = 'reserved'
          AND ss.attendance = 'checked_in'
    ) THEN
        RAISE EXCEPTION 'user % did not check in to night %', NEW.rater_id, NEW.night_id;
    END IF;

    IF TG_OP = 'UPDATE' THEN
        NEW.updated_at := CURRENT_TIMESTAMP;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_host_rating
BEFORE INSERT OR UPDATE ON host_ratings
FOR EACH ROW EXECUTE FUNCTION check_host_rating();
