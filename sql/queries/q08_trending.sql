-- Q-08: trending games – most played games in the last 90 days (catalog page).
-- Owner: Zehra Erdem · FR-05, FR-08
-- Tables: game_sessions, game_nights, owned_games, games, session_seats
-- Techniques: multi-table JOIN, COUNT(DISTINCT), conditional COUNT ... FILTER,
--             date filter with INTERVAL, GROUP BY, ORDER BY + LIMIT
--
-- Status filters (TA note): only sessions that were really played count, i.e.
--   * the session is 'finalized' (cancelled / planned sessions are not "played"),
--   * its night is 'completed' (a cancelled night never happened),
--   * a player counts only if the seat was not cancelled and they checked in.
-- Without these filters cancelled sessions would be counted as played games.
-- The only parameter is how many games to return.
SELECT g.game_id,
       g.name,
       COUNT(DISTINCT gs.session_id)                                   AS sessions_played,
       COUNT(ss.user_id) FILTER (WHERE ss.attendance = 'checked_in')   AS players
FROM game_sessions gs
JOIN game_nights n    ON n.night_id = gs.night_id AND n.status = 'completed'
JOIN owned_games og   ON og.owned_game_id = gs.owned_game_id
JOIN games g          ON g.game_id = og.game_id
LEFT JOIN session_seats ss ON ss.session_id = gs.session_id AND ss.status = 'reserved'
WHERE gs.status = 'finalized'
  AND gs.starts_at >= CURRENT_DATE - INTERVAL '90 days'
GROUP BY g.game_id, g.name
ORDER BY sessions_played DESC, players DESC, g.name
LIMIT %s;
