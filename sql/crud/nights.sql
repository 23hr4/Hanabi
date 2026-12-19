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


-- Expire a night that was never started -------------------------------------
-- Used by expire_unstarted_nights() in routes/nights.py, when /nights or a night page opens.
-- A 'scheduled' night is cancelled the day after it ends. ONE transaction with the
-- statement below and the seat cancel (same as cancelling a night by hand).
-- 'ongoing' nights are not touched: only their host completes them.
UPDATE game_nights
SET status = 'cancelled'
WHERE status = 'scheduled'
  AND ends_at::date < CURRENT_DATE
RETURNING night_id;

-- their open sessions -- params: list of night_ids from above
UPDATE game_sessions
SET status = 'cancelled'
WHERE night_id = ANY(%s)
  AND status IN ('planned', 'in_progress')
RETURNING session_id;
-- D: delete a session (host or co-host who manages sessions) -----------------
-- Used by delete_session() in routes/nights.py. The one real DELETE for sessions:
-- only a 'planned' session that nobody ever took a seat in. Anything with seats,
-- scores or history is cancelled instead (UPDATE), so no history is lost.
-- Zero rows deleted = not planned, or it has seat rows: tell the user to cancel it.
-- params: session_id
DELETE FROM game_sessions gs
WHERE gs.session_id = %s
  AND gs.status = 'planned'
  AND NOT EXISTS (SELECT 1 FROM session_seats ss
                  WHERE ss.session_id = gs.session_id)
RETURNING gs.session_id;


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


-- Status changes --------------------------------------------------
-- Used by routes/nights.py. Each UPDATE repeats all its rules in the WHERE, so
-- zero rows updated = a rule failed (not the host, wrong status, too early).
--
--   game_nights:   scheduled -> ongoing -> completed   (or scheduled -> cancelled)
--   game_sessions: planned -> in_progress -> finalized (or -> cancelled)

-- Start night: scheduled -> ongoing, only once the start time has come
-- params: night_id, host_id
UPDATE game_nights
SET status = 'ongoing'
WHERE night_id = %s
  AND host_id = %s
  AND status = 'scheduled'
  AND starts_at <= now()
RETURNING night_id;

-- Complete night: ongoing -> completed. ONE transaction with the two statements below.
-- params: night_id, host_id
UPDATE game_nights
SET status = 'completed'
WHERE night_id = %s
  AND host_id = %s
  AND status = 'ongoing'
RETURNING night_id;

-- (same transaction) sessions of a completed night that nobody checked in to -> cancelled.
-- night_id = NULL does it for every completed night (seed step close_past_sessions).
-- then (same transaction) Şevval's streak update for the night's checked-in players.
-- params: night_id
UPDATE game_sessions s
SET status = 'cancelled'
FROM game_nights n
WHERE n.night_id = s.night_id
  AND n.status = 'completed'
  AND (%(night_id)s::int IS NULL OR s.night_id = %(night_id)s::int)
  AND s.status IN ('planned', 'in_progress')
  AND NOT EXISTS (SELECT 1
                  FROM session_seats ss
                  WHERE ss.session_id = s.session_id
                    AND ss.status = 'reserved'
                    AND ss.attendance = 'checked_in');

-- Start session: planned -> in_progress (host or a co-host with manages_sessions;
-- the route checks that). The night must be ongoing and the start time must have come.
-- params: session_id
UPDATE game_sessions s
SET status = 'in_progress'
FROM game_nights n
WHERE s.session_id = %s
  AND n.night_id = s.night_id
  AND n.status = 'ongoing'
  AND s.status = 'planned'
  AND s.starts_at <= now()
RETURNING s.session_id;
