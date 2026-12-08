-- Q-02: per-game ranking – the top 10 players of one game (game detail page).
-- Owner: Zehra Erdem · FR-08
-- Tables: session_results, game_sessions, owned_games, games(via owned_games), users
-- Techniques: 4-table JOIN, GROUP BY, SUM + COUNT FILTER, RANK() window function, ORDER BY + LIMIT
--
-- Only finalized sessions count (points are awarded at finalization, FR-18) and
-- only active accounts are listed. The game of a session is reached through the
-- owned copy that was played: game_sessions.owned_game_id -> owned_games.game_id.
--
-- DRAFT: session_results (Zeynep) and game_sessions (Sudenaz) are not on main yet,
-- so this runs once their tables are merged. The only parameter is the game_id.
SELECT RANK() OVER (ORDER BY SUM(sr.points_awarded) DESC) AS rank,
       u.user_id,
       u.username,
       SUM(sr.points_awarded)                    AS points,
       COUNT(*) FILTER (WHERE sr.is_winner)      AS wins,
       COUNT(*)                                  AS sessions_played
FROM session_results sr
JOIN game_sessions gs ON gs.session_id = sr.session_id AND gs.status = 'finalized'
JOIN owned_games og   ON og.owned_game_id = gs.owned_game_id
JOIN users u          ON u.user_id = sr.user_id
WHERE og.game_id = %s
  AND u.account_status = 'active'
GROUP BY u.user_id, u.username
ORDER BY points DESC, wins DESC, u.username
LIMIT 10;
