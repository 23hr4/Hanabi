-- 12_host_ratings.sql
-- FR-04: after a game night ends, each checked-in participant can rate the
-- host (1-5 stars, optional comment) once per night, and edit/delete it.

DROP TABLE IF EXISTS host_ratings CASCADE;

CREATE TABLE host_ratings(
    rating_id SERIAL PRIMARY KEY,
    night_id INT NOT NULL,
    rater_id INT NOT NULL, 
    stars SMALLINT NOT NULL CHECK(start BETWEEN 1 AND 5),
    comment VARCHAR(500),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    FOREIGN KEY (night_id) REFERENCES game_nights(night_id)
    ON DELETE CASCADE,
    FOREIGN KEY (rater_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE (night_id, rater_id)
);
