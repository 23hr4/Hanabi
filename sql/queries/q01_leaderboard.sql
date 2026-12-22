-- Q-01: global leaderboard – top 20 members by total points (leaderboard page).
-- Owner: Fikriye Zeynep Battal · FR-19
-- Tables: session_points (view over session_results), game_sessions, users
-- Techniques: 3-table JOIN, GROUP BY, SUM + COUNT FILTER, RANK() window function, ORDER BY + LIMIT
--
-- Only finalized sessions count (points are awarded at finalization, FR-18) and
-- only active accounts are listed. RANK() gives members with equal points the
-- same rank (1, 2, 2, 4, ...). No parameters.

SELECT RANK() OVER (ORDER BY SUM(r.points_awarded) DESC) AS rank,
       u.user_id,
       u.username,
       SUM(r.points_awarded)                     AS points,
       COUNT(*) FILTER (WHERE r.is_winner)       AS wins,
       COUNT(*)                                  AS games_played
FROM session_points r
JOIN game_sessions gs ON gs.session_id = r.session_id AND gs.status = 'finalized'
JOIN users u          ON r.user_id = u.user_id
WHERE u.account_status = 'active'
GROUP BY u.user_id, u.username
ORDER BY points DESC, wins DESC, u.username
LIMIT 20;
