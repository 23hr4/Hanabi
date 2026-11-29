-- CRUD for owned_games (a host's game library). Owner: Zehra Erdem · FR-06
-- %s = parameter filled in by psycopg2 (never paste user input into the SQL).
-- Every statement also checks owner_id = the logged-in user, so nobody can edit
-- someone else's library by changing an id in the URL.

-- C: add a catalog game to my library (FR-06).
-- If I owned it before and removed it (is_active = FALSE), the old row is re-activated
-- instead of failing on UNIQUE (owner_id, game_id).
INSERT INTO owned_games (owner_id, game_id, condition, notes)
VALUES (%s, %s, %s, %s)
ON CONFLICT (owner_id, game_id)
DO UPDATE SET is_active = TRUE, condition = EXCLUDED.condition, notes = EXCLUDED.notes
RETURNING owned_game_id;

-- R: my library (active copies), with game details.
SELECT og.owned_game_id, og.condition, og.notes, og.added_at,
       g.game_id, g.name, g.min_players, g.max_players, g.avg_play_time_min
FROM owned_games og
JOIN games g ON g.game_id = og.game_id
WHERE og.owner_id = %s AND og.is_active
ORDER BY g.name;

-- R: who owns this game (game detail page, FR-08).
SELECT u.user_id, u.username, og.condition
FROM owned_games og
JOIN users u ON u.user_id = og.owner_id
WHERE og.game_id = %s AND og.is_active AND u.account_status = 'active'
ORDER BY u.username;

-- U: change the condition / notes of one of my copies.
UPDATE owned_games
SET condition = %s, notes = %s
WHERE owned_game_id = %s AND owner_id = %s
RETURNING owned_game_id;

-- D: remove a copy from my library, in two steps (run in Python):
-- 1) try to really delete it ...
DELETE FROM owned_games
WHERE owned_game_id = %s AND owner_id = %s;
-- 2) ... if step 1 fails with psycopg2.errors.ForeignKeyViolation, the copy was
--    used in a game session (game_sessions has ON DELETE RESTRICT), so keep the
--    row for history and only hide it:
UPDATE owned_games
SET is_active = FALSE
WHERE owned_game_id = %s AND owner_id = %s;
