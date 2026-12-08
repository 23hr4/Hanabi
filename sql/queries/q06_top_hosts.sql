-- Q-06: Host profile summary and top-rated hosts 
-- Hosts with at least given number of ratings, best average first 
SELECT u.user_id,
       u.username,
       ROUND(AVG(r.stars), 2)       AS avg_stars,
       COUNT(*)                     AS rating_count,
       COUNT(DISTINCT r.night_id)   AS rated_nights
FROM host_ratings r
JOIN game_nights n ON n.night_id = r.night_id
JOIN users u       ON u.user_id  = n.host_id
GROUP BY u.user_id, u.username
HAVING COUNT(*) >= %s
ORDER BY avg_stars DESC, rating_count DESC
LIMIT %s;
