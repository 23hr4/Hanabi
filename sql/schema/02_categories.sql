-- categories: lookup table of game categories (Strategy, Party, Family, ...)
-- Owner: Zehra Erdem · FR-05
CREATE TABLE categories (
    category_id  SERIAL PRIMARY KEY,
    name         VARCHAR(60)  NOT NULL UNIQUE,
    description  VARCHAR(255)
);
