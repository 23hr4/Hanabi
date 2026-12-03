-- CRUD for game_nights. Owner: Sudenaz Hasret · FR-09, FR-10

-- C: create a night ---------------------------------------------------------
--
--   conn = get_db()
--   with conn:
--       with conn.cursor() as cur:
--           cur.execute(<create night>, (...))
--           night_id = cur.fetchone()["night_id"]
--           cur.execute(<add host as participant>, (night_id, host_id))
--
-- params: host_id, title, description, venue_name, address, city, starts_at, ends_at,
--         capacity, min_age, max_age, gender_restriction, min_experience
INSERT INTO game_nights (host_id, title, description, venue_name, address, city,
                         starts_at, ends_at, capacity,
                         min_age, max_age, gender_restriction, min_experience)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
RETURNING night_id;

-- add host as participant (same transaction) -- params: night_id, host_id
INSERT INTO night_participants (night_id, user_id) VALUES (%s, %s);


-- R: one night with its host ------------------------------------------------
-- params: night_id
SELECT n.*, u.username AS host_username, u.full_name AS host_name
FROM game_nights n
JOIN users u ON u.user_id = n.host_id
WHERE n.night_id = %s;


-- U: edit a scheduled night (only its host) ----------------------------------
-- The NOT EXISTS stops capacity from going below the number of joined participants.
-- Zero rows updated = not the host, not 'scheduled', or capacity too low: tell the user.
-- params: title, description, venue_name, address, city, starts_at, ends_at, capacity,
--         min_age, max_age, gender_restriction, min_experience,
--         night_id, host_id, capacity (again, for the check)
UPDATE game_nights
SET title = %s, description = %s, venue_name = %s, address = %s, city = %s,
    starts_at = %s, ends_at = %s, capacity = %s,
    min_age = %s, max_age = %s, gender_restriction = %s, min_experience = %s
WHERE night_id = %s
  AND host_id = %s
  AND status = 'scheduled'
  AND (SELECT COUNT(*) FROM night_participants p
       WHERE p.night_id = game_nights.night_id AND p.status = 'joined') <= %s
RETURNING night_id;


-- "D": cancel a night (only its host, only while it's scheduled) -------------
-- params: night_id, host_id
UPDATE game_nights
SET status = 'cancelled'
WHERE night_id = %s
  AND host_id = %s
  AND status = 'scheduled'
RETURNING night_id;


-- Finalize a session (FR-18) ------------------------------------------------
-- Used by mark_session_finalized() in routes/nights.py
-- Only the night's host can finalize, and only a session
-- that is 'planned' or 'in_progress'.
-- Zero rows updated = not the host, or already finalized / cancelled.
-- params: finalized_by (host_id), finalized_at (NULL = now), session_id, host_id
UPDATE game_sessions s
SET status = 'finalized',
    finalized_by = %s,
    finalized_at = COALESCE(%s::timestamp, CURRENT_TIMESTAMP)
FROM game_nights n
WHERE s.session_id = %s
  AND n.night_id = s.night_id
  AND n.host_id = %s
  AND s.status IN ('planned', 'in_progress')
RETURNING s.session_id;
