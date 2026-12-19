-- CRUD for owned_games (a host's game library). Owner: Zehra Erdem · FR-06
-- %s = parameter filled in by psycopg2 (never paste user input into the SQL).
-- Every statement also checks owner_id = the logged-in user, so nobody can edit
-- someone else's library by changing an id in the URL.

-- C: add a catalog game to my library (FR-06).
-- First check: is this game already in my library?  (the route shows a message if it is active)
SELECT is_active FROM owned_games WHERE owner_id = %s AND game_id = %s;
-- If I owned it before and removed it (is_active = FALSE), the old row is re-activated
-- instead of failing on UNIQUE (owner_id, game_id). An active copy is never overwritten.
INSERT INTO owned_games (owner_id, game_id, condition, notes)
VALUES (%s, %s, %s, %s)
ON CONFLICT (owner_id, game_id)
DO UPDATE SET is_active = TRUE, condition = EXCLUDED.condition, notes = EXCLUDED.notes
WHERE NOT owned_games.is_active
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

-- ---------------------------------------------------------------------------
-- Catalog administration (FR-07, admins only). Run in routes/catalog.py.
-- point_weight is always derived from the play time: minutes / 30, at least 0.25.

-- C: add a game, then its categories (same transaction).
INSERT INTO games (name, release_year, min_players, max_players, avg_play_time_min,
                   point_weight, min_age, publisher, description)
VALUES (%s, %s, %s, %s, %s, GREATEST(0.25, ROUND(%s / 30.0, 2)), %s, %s, %s)
RETURNING game_id;

INSERT INTO game_categories (game_id, category_id)
SELECT %s, category_id FROM categories WHERE category_id = %s;

-- U: edit a game; its categories are replaced (DELETE + INSERT above) in the same transaction.
UPDATE games
SET name = %s, release_year = %s, min_players = %s, max_players = %s,
    avg_play_time_min = %s, point_weight = GREATEST(0.25, ROUND(%s / 30.0, 2)),
    min_age = %s, publisher = %s, description = %s
WHERE game_id = %s
RETURNING game_id;

DELETE FROM game_categories WHERE game_id = %s;

-- D: delete a game. Its game_categories rows go with it (CASCADE); a game that is in
-- someone's library is protected by owned_games.game_id ON DELETE RESTRICT.
DELETE FROM games WHERE game_id = %s RETURNING name;
