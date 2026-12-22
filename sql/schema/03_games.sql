-- games: public game catalog, one row per board game title
-- Owner: Zehra Erdem · FR-05, FR-07, FR-08, FR-18
CREATE TABLE games (
    game_id            SERIAL PRIMARY KEY,
    bgg_id             INT UNIQUE,                       -- BoardGameGeek id of imported games
    name               VARCHAR(150) NOT NULL,
    description        TEXT,
    release_year       SMALLINT,
    min_players        SMALLINT NOT NULL CHECK (min_players >= 1),
    max_players        SMALLINT NOT NULL,
    avg_play_time_min  SMALLINT NOT NULL CHECK (avg_play_time_min > 0),
    min_age            SMALLINT CHECK (min_age BETWEEN 0 AND 99),
    publisher          VARCHAR(100),
    image_url          VARCHAR(500),
    created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT games_players_ck CHECK (max_players >= min_players),
    CONSTRAINT games_name_year_uq UNIQUE (name, release_year)
);

CREATE INDEX games_name_idx ON games (name);  -- catalog search (NFR-03)

-- Point weight of a game (FR-07, FR-18): play time / 30, at least 0.25.
-- Computed from avg_play_time_min instead of stored, so games has no transitive dependency (3NF).
CREATE FUNCTION point_weight(play_time_min INT) RETURNS NUMERIC
    LANGUAGE sql IMMUTABLE
    AS $$ SELECT GREATEST(0.25, ROUND(play_time_min / 30.0, 2)) $$;
