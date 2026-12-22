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

-- Load the co-host's current duties for the edit form.
SELECT n.night_id, n.title, n.host_id, n.status, u.username,
       c.provides_venue, c.brings_games, c.manages_sessions
FROM game_nights n
LEFT JOIN co_hosts c ON c.night_id = n.night_id AND c.user_id = %(user_id)s
LEFT JOIN night_participants p ON p.night_id = c.night_id AND p.user_id = c.user_id
                              AND p.status = 'joined'
LEFT JOIN users u ON u.user_id = p.user_id
WHERE n.night_id = %(night_id)s;

-- Is a game this co-host brings used in a planned session of the night?
SELECT 1
FROM co_hosts c
JOIN owned_games og ON og.owner_id = c.user_id
JOIN game_sessions s ON s.owned_game_id = og.owned_game_id AND s.night_id = c.night_id
WHERE c.night_id = %(night_id)s
  AND c.user_id = %(user_id)s
  AND c.brings_games
  AND s.status = 'planned'
LIMIT 1;
