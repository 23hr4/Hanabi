-- Q-08 (part 2): trending categories – most played categories in the last 90 days.
-- Owner: Zehra Erdem · FR-05
-- Same status filters as q08_trending.sql. A session of a game with two categories
-- counts once for each category (that is what "played in this category" means).
-- The only parameter is how many categories to return.
SELECT c.category_id,
       c.name,
       COUNT(DISTINCT gs.session_id) AS sessions_played,
       COUNT(DISTINCT g.game_id)     AS different_games
FROM game_sessions gs
JOIN game_nights n       ON n.night_id = gs.night_id AND n.status = 'completed'
JOIN owned_games og      ON og.owned_game_id = gs.owned_game_id
JOIN games g             ON g.game_id = og.game_id
JOIN game_categories gc  ON gc.game_id = g.game_id
JOIN categories c        ON c.category_id = gc.category_id
WHERE gs.status = 'finalized'
  AND gs.starts_at >= CURRENT_DATE - INTERVAL '90 days'
GROUP BY c.category_id, c.name
ORDER BY sessions_played DESC, c.name
LIMIT %s;
