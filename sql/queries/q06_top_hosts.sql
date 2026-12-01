-- Q-06: Host profile summary and top-rated hosts (FR-02, FR-04)
-- Hosts with at least %s ratings, best average first (ties: more ratings first)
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
-- params: (min_ratings, limit)  e.g. (5, 10)