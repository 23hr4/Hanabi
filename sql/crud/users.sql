-- CRUD for users. Owner: Şevval Tüfekçi · FR-01, FR-02, FR-20
-- %s = parameter filled in by psycopg2 (never paste user input into the SQL).
-- Used from routes/users.py

-- C: register a new member (FR-01).
-- password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
-- A duplicate e-mail or username raises psycopg2.errors.UniqueViolation;
-- the constraint name (users_email_uq / users_username_uq) says which field to show the error on.
INSERT INTO users (email, password_hash, username, full_name, birth_date, gender, experience_level)
VALUES (LOWER(%s), %s, %s, %s, %s, %s, %s)
RETURNING user_id;

-- R: find an account for login (by e-mail or username). Suspended / removed accounts cannot log in.
SELECT user_id, username, password_hash, role, account_status
FROM users
WHERE email = LOWER(%s) OR username = %s;

-- R: public profile (FR-02). No e-mail, birth_date or gender here (NFR-02).
SELECT user_id, username, full_name, photo_url, bio, experience_level,
       hosting_enabled, current_streak, longest_streak, created_at
FROM users
WHERE username = %s AND account_status = 'active';

-- U: edit own profile (FR-01). Only the logged-in user's row (user_id from the session).
-- Used by /profile/edit. Turning hosting off is refused while the user still hosts
-- a 'scheduled' or 'ongoing' night (checked before this UPDATE).
UPDATE users
SET full_name = %s, photo_url = %s, bio = %s, birth_date = %s, gender = %s,
    experience_level = %s, hosting_enabled = %s
WHERE user_id = %s;

-- U: change password (new bcrypt hash). /profile/edit checks the current password first.
UPDATE users SET password_hash = %s WHERE user_id = %s;

-- "D": suspend or remove an account (admin, FR-20). Rows are never deleted,
-- so the user's past nights, seats and scores stay valid.
UPDATE users SET account_status = %s   -- 'suspended' | 'removed' | 'active'
WHERE user_id = %s;