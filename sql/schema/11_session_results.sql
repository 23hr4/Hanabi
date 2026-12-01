-- Owner: Fikriye Zeynep Battal · FR-17, FR-18, FR-19

CREATE TABLE session_results(
    session_id  INT NOT NULL,
    user_id     INT NOT NULL,
    score       INT NOT NULL DEFAULT 0,
    final_rank  SMALLINT CHECK(final_rank>=1),
    is_winner   BOOlEAN NOT NULL DEFAULT FALSE,
    points_awarded NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK(points_awarded>=0),
    updated_by INT NOT NULL REFERENCES users (user_id),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    PRIMARY KEY (session_id, user_id),
    CONSTRAINT session_results_seat_fk FOREIGN KEY (session_id, user_id)
        REFERENCES session_seats (session_id, user_id) ON DELETE CASCADE
);

CREATE INDEX session_results_user_idx ON session_results (user_id);

CREATE FUNCTION session_results_guard() RETURNS trigger AS $$
BEGIN

    IF TG_OP IN ('UPDATE', 'DELETE') AND EXISTS (
        SELECT * FROM game_sessions
        WHERE session_id = OLD.session_id AND status = 'finalized'
    )
    THEN 
        RAISE EXCEPTION 'Results of session % are finalized and cannot be changed', OLD.session_id;
    END IF;

    IF TG_OP IN ('INSERT', 'UPDATE') AND EXISTS (
        SELECT * FROM game_sessions
        WHERE session_id = NEW.session_id AND status = 'finalized'
    )
    THEN 
        RAISE EXCEPTION 'Results of session % are finalized and cannot be changed', NEW.session_id;
    END IF;


    IF TG_OP IN ('UPDATE', 'INSERT') AND NOT EXISTS (
        SELECT * FROM session_seats
        WHERE session_id = NEW.session_id AND user_id = NEW.user_id
        AND status = 'reserved' AND attendance = 'checked_in'
    )
    THEN 
        RAISE EXCEPTION 'User % is not checked in to session %', NEW.user_id, NEW.session_id;
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;


END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER session_results_guard_trg
    BEFORE INSERT OR UPDATE OR DELETE ON session_results
    FOR EACH ROW EXECUTE FUNCTION session_results_guard();