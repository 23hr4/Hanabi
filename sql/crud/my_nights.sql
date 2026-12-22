-- My upcoming nights (helper read for FR-12/FR-13, owner: Mahmut Kartal; not one of the Q-queries).
-- Nights the user hosts, co-hosts or joined as a player, with the user's role in each.
-- Used by the "My nights" block on /nights and by the home page. Parameter: uid.
SELECT n.night_id, n.title, n.starts_at, n.ends_at, n.venue_name, n.status, n.capacity,
       (SELECT COUNT(*) FROM night_participants p
        WHERE p.night_id = n.night_id AND p.status = 'joined') AS joined,
       CASE WHEN n.host_id = %(uid)s THEN 'host'
            WHEN EXISTS (SELECT 1 FROM co_hosts c
                         WHERE c.night_id = n.night_id AND c.user_id = %(uid)s) THEN 'co-host'
            ELSE 'player' END AS role
FROM game_nights n
WHERE n.status IN ('scheduled', 'ongoing')
  AND (n.host_id = %(uid)s
       OR EXISTS (SELECT 1 FROM night_participants p
                  WHERE p.night_id = n.night_id AND p.user_id = %(uid)s AND p.status = 'joined'))
ORDER BY n.starts_at;
