-- Owner: Mahmut Kartal · FR-14
CREATE TABLE co_hosts (
    night_id          INT NOT NULL,
    user_id           INT NOT NULL,
    provides_venue    BOOLEAN NOT NULL DEFAULT FALSE,
    brings_games      BOOLEAN NOT NULL DEFAULT FALSE,
    manages_sessions  BOOLEAN NOT NULL DEFAULT TRUE,
    promoted_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (night_id, user_id),
    FOREIGN KEY (night_id, user_id) REFERENCES night_participants (night_id, user_id) ON DELETE CASCADE
);
