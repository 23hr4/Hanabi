-- CRUD for host_ratings. Owner: Şevval Tüfekçi

-- host_ratings CRUD (M2: "Rate a host", C / U / D, FR-04)
-- Raw SQL, values always passed with %s placeholders.

-- CREATE: rate the host of a night.
-- The row is inserted only if:
--   * the night is completed
--   * the rater is not the night's host
--   * the rater has at least one checked-in seat in that night
-- If 0 rows come back, the user is not eligible.
-- If it raises a UNIQUE violation, the user already rated this night.
-- The same rules are also enforced by the trigger trg_check_host_rating
-- (sql/schema/12_host_ratings.sql), so a direct INSERT can't skip them.
INSERT INTO host_ratings (night_id, rater_id, stars, comment)
SELECT n.night_id, %s, %s, %s
FROM game_nights n
WHERE n.night_id = %s
  AND n.status = 'completed'
  AND n.host_id <> %s
  AND EXISTS (
        SELECT 1
        FROM session_seats ss
        JOIN game_sessions gs ON gs.session_id = ss.session_id
        WHERE gs.night_id = n.night_id
          AND gs.status <> 'cancelled'
          AND ss.user_id = %s
          AND ss.status = 'reserved'
          AND ss.attendance = 'checked_in'
  )
RETURNING rating_id;
-- params: (rater_id, stars, comment, night_id, rater_id, rater_id)


-- READ: ratings a host received (profile Host tab)
SELECT r.rating_id, r.stars, r.comment, r.created_at, r.updated_at,
       u.username AS rater_username, n.night_id, n.title AS night_title
FROM host_ratings r
JOIN game_nights n ON n.night_id = r.night_id
JOIN users u       ON u.user_id  = r.rater_id
WHERE n.host_id = %s
ORDER BY r.created_at DESC;
-- params: (host_id,)


-- READ: my rating for a night (show "edit" instead of "rate")
SELECT rating_id, stars, comment
FROM host_ratings
WHERE night_id = %s AND rater_id = %s;
-- params: (night_id, rater_id)


-- UPDATE: edit my rating (rater_id in WHERE = only the owner can edit)
UPDATE host_ratings
SET stars = %s,
    comment = %s,
    updated_at = CURRENT_TIMESTAMP
WHERE rating_id = %s AND rater_id = %s;
-- params: (stars, comment, rating_id, rater_id)


-- DELETE: delete my rating
DELETE FROM host_ratings
WHERE rating_id = %s AND rater_id = %s;
-- params: (rating_id, rater_id)