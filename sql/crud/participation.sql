-- Join a night (FR-13). Execute these separately in one Read Committed transaction.
-- Parameters: night_id, user_id. The night lock keeps the capacity check current.
SELECT night_id, host_id
FROM game_nights
WHERE night_id = %(night_id)s
FOR UPDATE;

INSERT INTO night_participants (night_id, user_id)
SELECT n.night_id, u.user_id
FROM game_nights n
JOIN users u ON u.user_id = %(user_id)s
WHERE n.night_id = %(night_id)s
  AND n.status = 'scheduled'
  AND n.starts_at > CURRENT_TIMESTAMP
  AND u.account_status = 'active'
  -- Check age on the event date.
  AND (n.min_age IS NULL OR EXTRACT(YEAR FROM AGE(n.starts_at::date, u.birth_date)) >= n.min_age)
  AND (n.max_age IS NULL OR EXTRACT(YEAR FROM AGE(n.starts_at::date, u.birth_date)) <= n.max_age)
  AND (n.gender_restriction IS NULL OR u.gender = n.gender_restriction)
  AND (n.min_experience IS NULL OR
       ARRAY_POSITION(ARRAY['beginner', 'intermediate', 'expert'], u.experience_level::text) >=
       ARRAY_POSITION(ARRAY['beginner', 'intermediate', 'expert'], n.min_experience::text))
  AND (SELECT COUNT(*) FROM night_participants p
       WHERE p.night_id = n.night_id AND p.status = 'joined') < n.capacity
-- Reuse the old row when someone rejoins.
ON CONFLICT (night_id, user_id) DO UPDATE
SET status = 'joined', joined_at = CURRENT_TIMESTAMP, left_at = NULL
WHERE night_participants.status = 'left'
RETURNING night_id, user_id, status, joined_at;

-- Record attendance for a player (FR-16).
UPDATE session_seats seat
SET attendance = %(attendance)s,
    checked_in_at = CASE WHEN %(attendance)s = 'checked_in' THEN STATEMENT_TIMESTAMP() END,
    checked_in_by = CASE WHEN %(attendance)s = 'checked_in' THEN %(checked_in_by)s::int END
FROM game_sessions s
JOIN game_nights n ON n.night_id = s.night_id
WHERE seat.session_id = s.session_id
  AND seat.session_id = %(session_id)s
  AND seat.user_id = %(user_id)s
  AND seat.status = 'reserved'
  AND %(attendance)s IN ('checked_in', 'no_show')
  -- A player marked no-show can still arrive late.
  AND (seat.attendance = 'pending' OR (seat.attendance = 'no_show' AND %(attendance)s = 'checked_in'))
  AND s.starts_at <= STATEMENT_TIMESTAMP()
  AND s.status IN ('planned', 'in_progress')
  AND n.status = 'ongoing'
  -- A player who left the night can't be checked in.
  AND EXISTS (SELECT 1 FROM night_participants p
              WHERE p.night_id = s.night_id AND p.user_id = seat.user_id AND p.status = 'joined')
RETURNING seat.session_id, seat.user_id, seat.attendance, seat.checked_in_at, seat.checked_in_by;
