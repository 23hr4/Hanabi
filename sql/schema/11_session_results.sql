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