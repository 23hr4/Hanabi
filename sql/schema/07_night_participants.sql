-- Owner: Mahmut Kartal · FR-12, FR-13
CREATE TABLE night_participants (
    night_id   INT NOT NULL REFERENCES game_nights (night_id) ON DELETE CASCADE,
    user_id    INT NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    status     VARCHAR(10) NOT NULL DEFAULT 'joined',
    joined_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    left_at    TIMESTAMP,

    PRIMARY KEY (night_id, user_id),
    CONSTRAINT night_participants_status_ck CHECK (status IN ('joined', 'left')),
    CONSTRAINT night_participants_left_at_ck CHECK ((status = 'left') = (left_at IS NOT NULL))
);
