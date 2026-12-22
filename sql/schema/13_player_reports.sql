-- Owner: Fikriye Zeynep Battal · FR-20, NFR-02


CREATE TABLE player_reports (
    report_id SERIAL PRIMARY KEY,
    night_id INT NOT NULL REFERENCES game_nights(night_id) ON DELETE CASCADE,
    reporter_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    reported_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    reason VARCHAR(20) NOT NULL CHECK (reason IN ('no_show', 'cheating', 'harassment', 'rude_behavior', 'other')),
    description TEXT NOT NULL CHECK (char_length(description) BETWEEN 10 AND 1000),
    status VARCHAR(10) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'reviewing', 'resolved', 'dismissed')),
    action_taken VARCHAR(12) CHECK (action_taken IN ('none', 'warning', 'suspension', 'removal')),
    reviewed_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    admin_note TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,

    --a user can't report themselves
    CONSTRAINT player_reports_not_self_ck CHECK ( reporter_id <> reported_id),

    --max only one complaint from one user to another during one night
    CONSTRAINT player_reports_once_uq UNIQUE (night_id,reporter_id, reported_id),

    --closed reports have a resolved at time
    CONSTRAINT player_reports_closed_time_ck CHECK ((status IN ('resolved', 'dismissed')) = (resolved_at IS NOT NULL)),

    --the action matches the status: none yet while open, 'none' if dismissed, required if resolved
    CONSTRAINT player_reports_action_ck CHECK (
        (status IN ('open', 'reviewing') AND action_taken IS NULL)
        OR (status = 'dismissed' AND action_taken = 'none')
        OR (status = 'resolved'  AND action_taken IS NOT NULL)
    )
);

--to find a user with multiple reports faster
CREATE INDEX player_reports_reported_idx ON player_reports (reported_id);
--to find all open reports for example
CREATE INDEX player_reports_status_idx ON player_reports (status);