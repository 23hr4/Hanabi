-- owned_games: a host's personal game library. One row = one physical copy of a
-- catalog game owned by a member (resolves the M:N users <-> games "owns" relationship).
-- Owner: Zehra Erdem · FR-02, FR-06, FR-08, FR-11
--
-- Notes
-- * A session (game_sessions.owned_game_id) points at one specific copy, which also
--   tells us who brings the game, so sessions don't store game_id / brought_by again.
-- * A member can list a catalog game only once (owned_games_owner_game_uq).
-- * Removing a copy that was already used in a session is blocked by the
--   ON DELETE RESTRICT on game_sessions, so the app sets is_active = FALSE instead
--   (see sql/crud/catalog.sql). Unused copies are really deleted.
-- * Deleting a user deletes their library (CASCADE); deleting a catalog game that is
--   still in someone's library is blocked (RESTRICT).
CREATE TABLE owned_games (
    owned_game_id  SERIAL PRIMARY KEY,
    owner_id       INT          NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    game_id        INT          NOT NULL REFERENCES games (game_id) ON DELETE RESTRICT,
    condition      VARCHAR(10)  NOT NULL DEFAULT 'good',
    notes          VARCHAR(300),
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,   -- FALSE = removed from library, kept for past sessions
    added_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT owned_games_owner_game_uq UNIQUE (owner_id, game_id),
    CONSTRAINT owned_games_condition_ck  CHECK (condition IN ('new', 'good', 'worn', 'incomplete'))
);

-- owner_id is already indexed by the UNIQUE (owner_id, game_id) constraint.
CREATE INDEX owned_games_game_idx ON owned_games (game_id);   -- "who owns this game" on the game page (FR-08)
