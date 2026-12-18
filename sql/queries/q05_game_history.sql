-- Q-05: one member's game history, newest first, with totals.
-- Owner: Sudenaz Hasret · FR-19 · used by the /history page
--
-- One row per session the member had a seat in, if the session was finalized
-- and its night was not cancelled (TA note 8):
--   attendance = 'checked_in' -> they played: score, rank, win and points come from session_results
--   attendance = 'no_show'    -> they did not come: shown on its own line, no points
-- Cancelled seats, cancelled sessions and sessions not finalized yet are left out.
--
-- Window functions put the totals on every row, so the page needs only this one query:
--   points_so_far   running total of points, oldest session first
--   total_*         totals over all rows (after the game filter)
--
-- Named parameters (game_id = None switches the filter off):
--   query(sql, {"user_id": 42, "game_id": None})
WITH my_sessions AS (
    SELECT s.session_id,
           s.starts_at,
           n.night_id,
           n.title                AS night_title,
           n.venue_name,
           h.username             AS host_username,
           ga.game_id,
           ga.name                AS game,
           ss.attendance,
           r.score,
           r.final_rank,
           COALESCE(r.is_winner, FALSE)    AS is_winner,
           COALESCE(r.points_awarded, 0)   AS points
    FROM session_seats ss
    JOIN game_sessions s  ON s.session_id = ss.session_id
    JOIN game_nights n    ON n.night_id = s.night_id
    JOIN users h          ON h.user_id = n.host_id
    JOIN owned_games og   ON og.owned_game_id = s.owned_game_id
    JOIN games ga         ON ga.game_id = og.game_id
    LEFT JOIN session_results r ON r.session_id = ss.session_id
                               AND r.user_id = ss.user_id
                               AND ss.attendance = 'checked_in'
    WHERE ss.user_id = %(user_id)s
      AND ss.status = 'reserved'
      AND ss.attendance IN ('checked_in', 'no_show')
      AND s.status = 'finalized'
      AND n.status <> 'cancelled'
      AND (%(game_id)s::int IS NULL OR ga.game_id = %(game_id)s::int)
)
SELECT m.*,
       (SELECT COUNT(*) FROM session_results r2
        WHERE r2.session_id = m.session_id)                                    AS players,
       SUM(m.points) OVER (ORDER BY m.starts_at, m.session_id)                 AS points_so_far,
       COUNT(*) FILTER (WHERE m.attendance = 'checked_in') OVER ()             AS total_played,
       COUNT(*) FILTER (WHERE m.is_winner) OVER ()                             AS total_wins,
       COUNT(*) FILTER (WHERE m.attendance = 'no_show') OVER ()                AS total_no_shows,
       SUM(m.points) OVER ()                                                   AS total_points
FROM my_sessions m
ORDER BY m.starts_at DESC, m.session_id DESC;
