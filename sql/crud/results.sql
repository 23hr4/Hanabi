--CRUD for session_results and player_reports, 
--Owner: Fikriye Zeynep Battal · FR-17, FR-19, FR-20
--%s = a parameter filled in by psycopg2 (never paste user input into the SQL).
--the guard trigger already rejects scores for players who aren't checked in and for finalized sessions, 
--so the statements below don't repeat those checks


-- C/U: enter or update one player's score in a session (FR-17).
-- Params: session_id, user_id, score, editor_id
INSERT INTO session_results (session_id, user_id, score, updated_by)
-- if the player has no score, a new row is inserted
VALUES (%s, %s, %s, %s)
-- if they already have a score, the old one is updated
ON CONFLICT (session_id, user_id)
DO UPDATE SET score = EXCLUDED.score,
              updated_by = EXCLUDED.updated_by,
              updated_at = CURRENT_TIMESTAMP;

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
-- Params: night_id, reporter_id, reported_id, reason, description
INSERT INTO player_reports (night_id, reporter_id, reported_id, reason, description) 
VALUES (%s, %s, %s, %s, %s) 
RETURNING report_id;
