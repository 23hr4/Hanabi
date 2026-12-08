-- game_sessions: individual play sessions inside a game night
-- (which owned copy is played, so who brings it; timing; seat capacity; result status)
-- Owner: Sudenaz Hasret · FR-11
CREATE TABLE game_sessions (
    session_id     SERIAL PRIMARY KEY,
    night_id       INT NOT NULL REFERENCES game_nights (night_id) ON DELETE CASCADE,
    owned_game_id  INT NOT NULL REFERENCES owned_games (owned_game_id) ON DELETE RESTRICT,
    created_by     INT NOT NULL REFERENCES users (user_id),   -- host or co-host who opened it
    starts_at      TIMESTAMP NOT NULL,
    est_end_at     TIMESTAMP NOT NULL,
    capacity       SMALLINT NOT NULL,
    status         VARCHAR(12) NOT NULL DEFAULT 'planned',
    finalized_at   TIMESTAMP,
    finalized_by   INT REFERENCES users (user_id),            -- must be the night's host

    CONSTRAINT game_sessions_time_ck         CHECK (est_end_at > starts_at),
    CONSTRAINT game_sessions_capacity_ck     CHECK (capacity >= 1),
    CONSTRAINT game_sessions_status_ck       CHECK (status IN ('planned', 'in_progress', 'finalized', 'cancelled')),
    CONSTRAINT game_sessions_final_time_ck   CHECK ((status = 'finalized') = (finalized_at IS NOT NULL)),
    CONSTRAINT game_sessions_final_by_ck     CHECK ((status = 'finalized') = (finalized_by IS NOT NULL))
);

-- Not enforced here (checked in the insert transaction, M2 Table 7):
--   * capacity <= the game's max_players
--   * the owned copy belongs to the night's host, or to a co-host of that night with brings_games = TRUE
--   * once status = 'finalized' the results are locked (Zeynep's trigger on session_results, NFR-09)

CREATE INDEX game_sessions_night_idx ON game_sessions (night_id);
CREATE INDEX game_sessions_owned_game_idx ON game_sessions (owned_game_id);
