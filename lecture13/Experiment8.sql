-- CREATE INDEX IF NOT EXISTS movies_title_index ON my_movies USING btree (title);
-- EXPLAIN SELECT * FROM my_movies WHERE title = 'Armaan';
-- EXPLAIN SELECT * FROM my_movies WHERE upper(title) = 'ARMAAN';
CREATE INDEX IF NOT EXISTS movies_upper_title_index ON my_movies USING btree ((upper(title)));
EXPLAIN SELECT * FROM my_movies WHERE upper(title) = 'ARMAAN';
