-- Q-06: top-rated hosts – best average stars first (leaderboard page, host profile).
-- Owner: Şevval Tüfekçi · FR-04
-- Tables: host_ratings, game_nights, users
-- Techniques: 3-table JOIN, GROUP BY, AVG + COUNT + COUNT(DISTINCT), HAVING, ORDER BY + LIMIT
--
-- A rating belongs to a night, so the host is reached through the night:
-- host_ratings.night_id -> game_nights.host_id. Only active accounts with hosting
-- turned on are listed (a suspended host's profile can't be opened, and the Host
-- tab only exists while hosting is on). Ties on the average go to the host with
-- more ratings.
-- Parameters: the minimum number of ratings, then how many hosts to return
-- (LIMIT NULL = all). The leaderboard passes (5, 10); the profile page passes
-- (1, NULL) and filters on one host's user_id.
SELECT u.user_id,
       u.username,
       ROUND(AVG(r.stars), 2)       AS avg_stars,
       COUNT(*)                     AS rating_count,
       COUNT(DISTINCT r.night_id)   AS rated_nights
FROM host_ratings r
JOIN game_nights n ON n.night_id = r.night_id
JOIN users u       ON u.user_id  = n.host_id
WHERE u.account_status = 'active' AND u.hosting_enabled
GROUP BY u.user_id, u.username
HAVING COUNT(*) >= %s
ORDER BY avg_stars DESC, rating_count DESC
LIMIT %s;
