-- Reserve a seat after Q-07 passes (FR-15).
INSERT INTO session_seats (session_id, user_id, reserved_at)
VALUES (%(session_id)s, %(user_id)s, STATEMENT_TIMESTAMP())
ON CONFLICT (session_id, user_id) DO UPDATE
SET status = 'reserved', reserved_at = EXCLUDED.reserved_at,
    attendance = 'pending', checked_in_at = NULL, checked_in_by = NULL
WHERE session_seats.status = 'cancelled'
RETURNING session_id;

-- Cancel the user's reservation before the session starts (FR-15).
UPDATE session_seats seat
SET status = 'cancelled', checked_in_at = NULL, checked_in_by = NULL
FROM game_sessions s
JOIN game_nights n ON n.night_id = s.night_id
WHERE seat.session_id = s.session_id
  AND seat.session_id = %(session_id)s
  AND seat.user_id = %(user_id)s
  AND seat.status = 'reserved'
  AND seat.attendance = 'pending'
  AND s.status = 'planned'
  AND s.starts_at > STATEMENT_TIMESTAMP()
  AND n.status IN ('scheduled', 'ongoing')
RETURNING seat.session_id;
