CREATE TABLE host_ratings(
    rating_id SERIAL PRIMARY KEY,
    night_id INT NOT NULL,
    rater_id INT NOT NULL, 
    stars SMALLINT NOT NULL CHECK(start BETWEEN 1 AND 5),
    comment VARCHAR(500),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    FOREIGN KEY (night_id) REFERENCES game_nights(night_id)
    ON DELETE CASCADE,
    FOREIGN KEY (rater_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE (night_id, rater_id)
);

CREATE OR REPLACE FUNCTION check_host_rating() RETURNS TRIGGER AS $$
DECLARE
    v_host   INT;
    v_status VARCHAR;
BEGIN
    SELECT host_id, status INTO v_host, v_status
    FROM game_nights WHERE night_id = NEW.night_id;

    IF NEW.rater_id = v_host THEN
        RAISE EXCEPTION 'host cannot rate their own night';
    END IF;

    IF v_status <> 'completed' THEN
        RAISE EXCEPTION 'night % has not finished yet', NEW.night_id;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM session_seats ss
        JOIN game_sessions gs ON gs.session_id = ss.session_id
        WHERE gs.night_id = NEW.night_id
          AND ss.user_id = NEW.rater_id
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