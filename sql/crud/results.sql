--CRUD for session_results and player_reports, 
--Owner: Fikriye Zeynep Battal · FR-17, FR-19, FR-20
--%s = a parameter filled in by psycopg2 (never paste user input into the SQL).

-- C/U: enter or update one player's score in a session (FR-17). only checked in players get a score.
-- Params: score, editor_id, session_id, user_id
INSERT INTO session_results (session_id, user_id, score, updated_by)
-- check if the player is checked in, find their seat
SELECT seats.session_id, seats.user_id, %s, %s
FROM session_seats seats
WHERE seats.session_id = %s AND seats.user_id = %s
  AND seats.status = 'reserved' AND seats.attendance = 'checked_in'
-- if the player already have a score, the old one is updated
ON CONFLICT (session_id, user_id)
DO UPDATE SET score = EXCLUDED.score,
              updated_by = EXCLUDED.updated_by,
              updated_at = CURRENT_TIMESTAMP
RETURNING session_id, user_id, score;

-- R: score sheet of one session, best score first (FR-19).
-- Params: session_id
SELECT username, score, final_rank, is_winner, points_awarded 
FROM session_results r JOIN users u 
ON  u.user_id = r.user_id
WHERE r.session_id = %s 
ORDER BY r.score DESC;              

-- D: remove a score entered by mistake. Only works before finalization.
-- Params: session_id, user_id
DELETE FROM session_results
WHERE session_id = %s AND user_id = %s;

-- C: report a player from the same night (FR-20).
-- Params: night_id, reporter_id, reported_id, reason, description, night_id, reporter_id, night_id, reported_id
INSERT INTO player_reports (night_id, reporter_id, reported_id, reason, description) 
-- both users must be participants in the night. if at leaast one isn't then nothing is inserted
SELECT %s, %s, %s, %s, %s
WHERE EXISTS (SELECT 1 FROM night_participants WHERE night_id = %s AND user_id = %s)
  AND EXISTS (SELECT 1 FROM night_participants WHERE night_id = %s AND user_id = %s)
RETURNING report_id;
