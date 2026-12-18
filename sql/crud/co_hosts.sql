-- Make a joined member a co-host (FR-14).
INSERT INTO co_hosts (night_id, user_id, provides_venue, brings_games, manages_sessions)
SELECT p.night_id, p.user_id, %(provides_venue)s, %(brings_games)s, %(manages_sessions)s
FROM night_participants p
JOIN game_nights n ON n.night_id = p.night_id
WHERE p.night_id = %(night_id)s
  AND p.user_id = %(user_id)s
  AND p.status = 'joined'
  AND p.user_id <> n.host_id
  AND n.status IN ('scheduled', 'ongoing')
ON CONFLICT (night_id, user_id) DO NOTHING
RETURNING user_id;

-- Remove the co-host role. The member stays in the night.
DELETE FROM co_hosts c
USING game_nights n
WHERE c.night_id = n.night_id
  AND c.night_id = %(night_id)s
  AND c.user_id = %(user_id)s
  AND n.status IN ('scheduled', 'ongoing')
RETURNING c.user_id;

-- Update the duties of a joined co-host (FR-14).
UPDATE co_hosts c
SET provides_venue = %(provides_venue)s,
    brings_games = %(brings_games)s,
    manages_sessions = %(manages_sessions)s
FROM night_participants p
JOIN game_nights n ON n.night_id = p.night_id
WHERE c.night_id = %(night_id)s
  AND c.user_id = %(user_id)s
  AND p.night_id = c.night_id
  AND p.user_id = c.user_id
  AND p.status = 'joined'
  AND n.status IN ('scheduled', 'ongoing')
RETURNING c.user_id;
