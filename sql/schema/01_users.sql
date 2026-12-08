-- users: registered members (players, hosts, admins): login, profile,
-- eligibility data (birth date, gender, experience), role, hosting flag
-- and attendance-streak state.
-- Owner: Şevval Tüfekçi · FR-01, FR-02, FR-03 · NFR-01, NFR-02
--
-- Notes
-- * password_hash only ever holds a bcrypt hash, never the plain password (NFR-01).
-- * birth_date and gender are private: used only for night conditions, not
--   shown on a public page (NFR-02).
-- * Users are not deleted, rather "soft-deleted"; account_status is set to 'suspended' or 'removed'
--   so past nights, seats and scores stay consistent.
-- * The streak columns are updated when a night is marked completed (FR-03).
CREATE TABLE users (
    user_id           SERIAL PRIMARY KEY,
    email             VARCHAR(255)  NOT NULL,
    password_hash     VARCHAR(255)  NOT NULL,
    username          VARCHAR(50)   NOT NULL,
    full_name         VARCHAR(100)  NOT NULL,
    photo_url         VARCHAR(500),
    bio               VARCHAR(1000),
    birth_date        DATE          NOT NULL,
    gender            VARCHAR(10)   NOT NULL,
    experience_level  VARCHAR(12)   NOT NULL DEFAULT 'beginner',
    role              VARCHAR(10)   NOT NULL DEFAULT 'member',
    hosting_enabled   BOOLEAN       NOT NULL DEFAULT FALSE,
    account_status    VARCHAR(10)   NOT NULL DEFAULT 'active',
    current_streak    INT           NOT NULL DEFAULT 0,
    longest_streak    INT           NOT NULL DEFAULT 0,
    last_attended_on  DATE,                                  -- last checked-in completed night
    created_at        TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT users_email_uq        UNIQUE (email),
    CONSTRAINT users_username_uq     UNIQUE (username),
    CONSTRAINT users_birth_date_ck   CHECK (birth_date > DATE '1900-01-01'),
    CONSTRAINT users_gender_ck       CHECK (gender IN ('female', 'male', 'other')),
    CONSTRAINT users_experience_ck   CHECK (experience_level IN ('beginner', 'intermediate', 'expert')),
    CONSTRAINT users_role_ck         CHECK (role IN ('member', 'admin')),
    CONSTRAINT users_status_ck       CHECK (account_status IN ('active', 'suspended', 'removed')),
    CONSTRAINT users_current_streak_ck CHECK (current_streak >= 0),
    CONSTRAINT users_longest_streak_ck CHECK (longest_streak >= current_streak)
);