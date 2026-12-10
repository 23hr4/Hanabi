-- Q-07 (FR-15): check availability for session_id and user_id.
-- Recheck inside the reservation transaction before writing a seat.
WITH seat_checks AS (
    SELECT s.session_id,
           (s.status = 'planned' AND n.status IN ('scheduled', 'ongoing')
            AND s.starts_at > STATEMENT_TIMESTAMP()) AS session_open,
           EXISTS (
               SELECT 1 FROM night_participants p
               WHERE p.night_id = s.night_id AND p.user_id = %(user_id)s
                 AND p.status = 'joined'
           ) AS joined_night,
           (SELECT COUNT(*) FROM session_seats r
            WHERE r.session_id = s.session_id AND r.status = 'reserved') < s.capacity AS has_space,
           EXISTS (
               SELECT 1 FROM session_seats r
               WHERE r.session_id = s.session_id AND r.user_id = %(user_id)s
                 AND r.status = 'reserved'
           ) AS already_reserved,
           EXISTS (
               SELECT 1
               FROM session_seats r
               JOIN game_sessions other USING (session_id)
               WHERE r.user_id = %(user_id)s AND r.status = 'reserved'
                 AND other.night_id = s.night_id AND other.session_id <> s.session_id
                 AND other.status <> 'cancelled'
                 -- Back-to-back sessions are allowed.
                 AND other.starts_at < s.est_end_at AND s.starts_at < other.est_end_at
           ) AS has_overlap
    FROM game_sessions s
    JOIN game_nights n USING (night_id)
    WHERE s.session_id = %(session_id)s
)
SELECT session_id, session_open, joined_night, has_space, already_reserved, has_overlap,
       session_open AND joined_night AND has_space AND NOT already_reserved AND NOT has_overlap AS can_reserve
FROM seat_checks;
