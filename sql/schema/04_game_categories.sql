-- game_categories: junction table for the M:N games <-> categories relationship
-- Owner: Zehra Erdem · FR-05
CREATE TABLE game_categories (
    game_id      INT NOT NULL REFERENCES games (game_id) ON DELETE CASCADE,
    category_id  INT NOT NULL REFERENCES categories (category_id) ON DELETE CASCADE,
    PRIMARY KEY (game_id, category_id)
);

CREATE INDEX game_categories_category_idx ON game_categories (category_id);
