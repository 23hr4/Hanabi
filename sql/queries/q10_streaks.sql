-- Q-10: Attendance streaks (FR-03), computed from the check-in history
-- Owner: Şevval Tüfekçi
--
-- Streaks are derived data, so they are not stored in users.
-- This query is the single place where they come from; the profile page runs it for one member.
--
-- Rules
-- * A member "attended" a night when they had a checked-in seat (seat not cancelled) in a
--   session (not cancelled) of a completed night. The night's date is ends_at::date, and two
--   nights on the same day count once.
-- * A streak is a run of attended nights with at most 30 days between two of them;
--   a longer gap starts a new streak.
-- * current_streak = length of the last run, or 0 if the member has not attended any night in
--   the last 30 days (the streak resets after inactivity). longest_streak = the longest run.
--
-- Technique: "gaps and islands" with window functions (LAG marks where a new run starts,
-- a running SUM numbers the runs), then GROUP BY to measure them. No parameters: run it as it is
-- in pgAdmin to see every member; the app wraps it with  WHERE user_id = ...  for one member.

WITH attended AS (                 -- one row per member and day they attended
    SELECT DISTINCT ss.user_id, n.ends_at::date AS d
    FROM session_seats ss
    JOIN game_sessions gs ON gs.session_id = ss.session_id
    JOIN game_nights n    ON n.night_id = gs.night_id
    WHERE n.status = 'completed'
      AND gs.status <> 'cancelled'
      AND ss.status = 'reserved'
      AND ss.attendance = 'checked_in'
),
marked AS (                        -- new_run = 1 on the first day of a run (first day ever, or gap > 30 days)
    SELECT user_id, d,
           CASE WHEN d - LAG(d) OVER (PARTITION BY user_id ORDER BY d) <= 30 THEN 0 ELSE 1 END AS new_run
    FROM attended
),
runs AS (                          -- running total of new_run gives every run a number: 1, 2, 3, ...
    SELECT user_id, d,
           SUM(new_run) OVER (PARTITION BY user_id ORDER BY d) AS run_no
    FROM marked
),
run_lengths AS (
    SELECT user_id, run_no, COUNT(*) AS len, MAX(d) AS run_end
    FROM runs
    GROUP BY user_id, run_no
),
per_member AS (
    SELECT user_id,
           (ARRAY_AGG(len ORDER BY run_no DESC))[1] AS last_run,
           MAX(len)                                 AS longest_streak,
           MAX(run_end)                             AS last_attended_on,
           SUM(len)::int                            AS nights_attended
    FROM run_lengths
    GROUP BY user_id
)
SELECT u.user_id,
       u.username,
       CASE WHEN p.last_attended_on >= CURRENT_DATE - 30 THEN p.last_run ELSE 0 END AS current_streak,
       COALESCE(p.longest_streak, 0)  AS longest_streak,
       p.last_attended_on,
       COALESCE(p.nights_attended, 0) AS nights_attended
FROM users u
LEFT JOIN per_member p ON p.user_id = u.user_id
WHERE u.account_status = 'active'
ORDER BY longest_streak DESC, current_streak DESC, u.user_id;
