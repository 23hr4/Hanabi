-- game_nights: game nights organised by a host (schedule, venue, capacity,
-- optional participation conditions, lifecycle status)
-- Owner: Sudenaz Hasret · FR-09, FR-10, FR-12
CREATE TABLE game_nights (
    night_id            SERIAL PRIMARY KEY,
    host_id             INT NOT NULL REFERENCES users (user_id) ON DELETE RESTRICT,
    title               VARCHAR(120) NOT NULL,
    description         TEXT,
    venue_name          VARCHAR(120) NOT NULL,
    address             VARCHAR(255) NOT NULL,
    city                VARCHAR(60) NOT NULL,
    starts_at           TIMESTAMP NOT NULL,
    ends_at             TIMESTAMP NOT NULL,
    capacity            SMALLINT NOT NULL,
    -- participation conditions: NULL = no restriction
    min_age             SMALLINT,
    max_age             SMALLINT,
    gender_restriction  VARCHAR(10),
    min_experience      VARCHAR(12),
    status              VARCHAR(10) NOT NULL DEFAULT 'scheduled',
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT game_nights_time_ck       CHECK (ends_at > starts_at),
    CONSTRAINT game_nights_capacity_ck   CHECK (capacity BETWEEN 2 AND 200),
    CONSTRAINT game_nights_min_age_ck    CHECK (min_age >= 0),
    CONSTRAINT game_nights_age_range_ck  CHECK (max_age IS NULL OR min_age IS NULL OR max_age >= min_age),
    CONSTRAINT game_nights_gender_ck     CHECK (gender_restriction IN ('female', 'male')),
    CONSTRAINT game_nights_experience_ck CHECK (min_experience IN ('beginner', 'intermediate', 'expert')),
    CONSTRAINT game_nights_status_ck     CHECK (status IN ('scheduled', 'ongoing', 'completed', 'cancelled'))
);

-- Not enforced here (application checks, M2 Table 6):
--   * capacity can't be lowered below the number of joined participants
--   * nights are never deleted, only cancelled (status = 'cancelled')

CREATE INDEX game_nights_city_starts_idx ON game_nights (city, starts_at);  -- night list filters (Q-03)
CREATE INDEX game_nights_starts_idx ON game_nights (starts_at);
CREATE INDEX game_nights_host_idx ON game_nights (host_id);
