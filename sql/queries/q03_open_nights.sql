-- Q-03: upcoming nights that still have open seats, with optional filters.
-- Owner: Sudenaz Hasret · FR-12 · used by the /nights list page
--
-- Named parameters (pass None to switch a filter off):
--   query(sql, {"city": None, "date_from": "2026-12-01", "date_to": None, "game_id": 3})
SELECT n.night_id,
       n.title,
       n.venue_name,
       n.city,
       n.starts_at,
       n.ends_at,
       n.capacity,
       u.username                                AS host_username,
       COALESCE(pc.joined, 0)                    AS joined,
       n.capacity - COALESCE(pc.joined, 0)       AS open_seats
FROM game_nights n
JOIN users u ON u.user_id = n.host_id
LEFT JOIN (SELECT night_id, COUNT(*) AS joined
           FROM night_participants
           WHERE status = 'joined'
           GROUP BY night_id) pc ON pc.night_id = n.night_id
WHERE n.status = 'scheduled'
  AND n.starts_at > NOW()
  AND n.capacity - COALESCE(pc.joined, 0) > 0
  -- "city" also matches the district in the address (sample data is all Istanbul)
  AND (%(city)s::text IS NULL OR n.city ILIKE %(city)s::text
                              OR n.address ILIKE '%%' || %(city)s::text || '%%')
  AND (%(date_from)s::date IS NULL OR n.starts_at >= %(date_from)s::date)
  AND (%(date_to)s::date IS NULL OR n.starts_at < %(date_to)s::date + 1)
  AND (%(game_id)s::int IS NULL OR EXISTS (
          SELECT 1
          FROM game_sessions s
          JOIN owned_games og ON og.owned_game_id = s.owned_game_id
          WHERE s.night_id = n.night_id
            AND s.status <> 'cancelled'
            AND og.game_id = %(game_id)s::int))
ORDER BY n.starts_at;
