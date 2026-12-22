-- Leave a night (FR-13). Run both statements in the same transaction.
-- Parameters: night_id, user_id.
SELECT night_id
FROM game_nights
WHERE night_id = %(night_id)s
FOR UPDATE;

WITH left_member AS (
    UPDATE night_participants p
    SET status = 'left', left_at = CURRENT_TIMESTAMP
    FROM game_nights n
    WHERE p.night_id = n.night_id
      AND p.night_id = %(night_id)s
      AND p.user_id = %(user_id)s
      AND p.status = 'joined'
      AND n.host_id <> p.user_id
      AND n.status IN ('scheduled', 'ongoing')
    RETURNING p.night_id, p.user_id
),
cancelled_seats AS (
    UPDATE session_seats seat
    SET status = 'cancelled'
    FROM game_sessions s
    JOIN left_member p ON p.night_id = s.night_id
    WHERE seat.session_id = s.session_id
      AND seat.user_id = p.user_id
      AND seat.status = 'reserved'
      -- Keep attendance and finalized session history.
      AND seat.attendance = 'pending'
      AND s.status IN ('planned', 'in_progress')
    RETURNING seat.session_id
),
removed_co_host AS (
    DELETE FROM co_hosts ch
    USING left_member p
    WHERE ch.night_id = p.night_id AND ch.user_id = p.user_id
    RETURNING ch.user_id
)
SELECT night_id, user_id,
       (SELECT COUNT(*) FROM cancelled_seats) AS cancelled_seat_count,
       EXISTS (SELECT 1 FROM removed_co_host) AS co_host_removed
FROM left_member;
