-- Owner: Mahmut Kartal · FR-15, FR-16
CREATE TABLE session_seats (
    session_id     INT NOT NULL REFERENCES game_sessions (session_id) ON DELETE CASCADE,
    user_id        INT NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    status         VARCHAR(10) NOT NULL DEFAULT 'reserved',
    reserved_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    attendance     VARCHAR(10) NOT NULL DEFAULT 'pending',
    checked_in_at  TIMESTAMP,
    checked_in_by  INT REFERENCES users (user_id),

    PRIMARY KEY (session_id, user_id),
    CONSTRAINT session_seats_status_ck CHECK (status IN ('reserved', 'cancelled')),
    CONSTRAINT session_seats_attendance_ck CHECK (attendance IN ('pending', 'checked_in', 'no_show')),
    CONSTRAINT session_seats_cancelled_attendance_ck CHECK (status <> 'cancelled' OR attendance = 'pending'),
    CONSTRAINT session_seats_check_in_ck CHECK (
        (attendance = 'checked_in') = (checked_in_at IS NOT NULL)
        AND (attendance = 'checked_in') = (checked_in_by IS NOT NULL)
    )
);
