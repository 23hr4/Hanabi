-- Q-04 (FR-12, FR-13): nights the selected user can join. Parameter: user_id.
-- Owner: Mahmut Kartal
WITH joined_counts AS (
    SELECT night_id, COUNT(*) AS joined
    FROM night_participants
    WHERE status = 'joined'
    GROUP BY night_id
)
SELECT n.night_id,
       n.title,
       n.venue_name,
       n.city,
       n.starts_at,
       n.capacity,
       COALESCE(c.joined, 0) AS joined,
       n.capacity - COALESCE(c.joined, 0) AS open_seats
FROM game_nights n
JOIN users u ON u.user_id = %(user_id)s
LEFT JOIN joined_counts c ON c.night_id = n.night_id
WHERE n.status = 'scheduled'
  AND n.starts_at > CURRENT_TIMESTAMP
  AND u.account_status = 'active'
  AND (n.min_age IS NULL OR EXTRACT(YEAR FROM AGE(n.starts_at::date, u.birth_date)) >= n.min_age)
  AND (n.max_age IS NULL OR EXTRACT(YEAR FROM AGE(n.starts_at::date, u.birth_date)) <= n.max_age)
  AND (n.gender_restriction IS NULL OR u.gender = n.gender_restriction)
  AND (n.min_experience IS NULL OR
       ARRAY_POSITION(ARRAY['beginner', 'intermediate', 'expert'], u.experience_level::text) >=
       ARRAY_POSITION(ARRAY['beginner', 'intermediate', 'expert'], n.min_experience::text))
  AND COALESCE(c.joined, 0) < n.capacity
  AND NOT EXISTS (
      SELECT 1
      FROM night_participants p
      WHERE p.night_id = n.night_id AND p.user_id = u.user_id AND p.status = 'joined'
  )
ORDER BY n.starts_at, n.night_id;
