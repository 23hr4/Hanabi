-- Q-09: players with repeated reports or a high no-show rate
-- Owner: Fikriye Zeynep Battal, FR-20

-- cte table report_counts
WITH report_counts AS (
    -- how many reports each player got (dismissed ones don't count)
    SELECT reported_id AS user_id, COUNT(*) AS reports
    FROM player_reports
    WHERE status <> 'dismissed'
    GROUP BY reported_id
),
attendance AS (
    -- for each player: no-shows and (checked_in + no_show), only for finalized sessions and reserved seats
    -- no-show rate = no-shows / (checked_in + no_show).
    SELECT ss.user_id,
           COUNT(*) FILTER (WHERE ss.attendance = 'no_show') AS no_shows,
           COUNT(*) FILTER (WHERE ss.attendance IN ('checked_in', 'no_show')) AS counted_seats
    FROM session_seats ss
    JOIN game_sessions gs ON gs.session_id = ss.session_id
    WHERE gs.status = 'finalized' AND ss.status = 'reserved'
    GROUP BY ss.user_id
)

-- a player with 0 counted seats would make it 0 / 0, which is an error
-- with NULLIF it becomes / NULL, which gives NULL instead of an error
SELECT u.user_id, u.username,
       COALESCE(rc.reports, 0) AS reports,  -- if num of reports is null, write 0
       a.no_shows,
       -- if counted_seats is 0, it becomes NULL
       ROUND(100.0 * a.no_shows / NULLIF(a.counted_seats, 0), 1) AS no_show_pct
FROM users u
LEFT JOIN report_counts rc ON rc.user_id = u.user_id
LEFT JOIN attendance a     ON a.user_id  = u.user_id
WHERE COALESCE(rc.reports, 0) >= 2  -- has as least 2 reports
    OR ROUND(100.0 * a.no_shows / NULLIF(a.counted_seats, 0), 1) >= 30 -- or no-show rate is 30 percent or more
ORDER BY reports DESC, no_show_pct DESC NULLS LAST;