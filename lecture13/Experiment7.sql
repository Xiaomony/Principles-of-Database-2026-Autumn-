CREATE TABLE IF NOT EXISTS my_movies AS SELECT * FROM movies;
CREATE INDEX movies_multi_index ON my_movies USING btree (movieid, year_released, runtime);

EXPLAIN SELECT * FROM my_movies WHERE movieid = 20;
EXPLAIN SELECT * FROM my_movies WHERE movieid < 100 AND year_released = 2000;
EXPLAIN SELECT * FROM my_movies WHERE year_released = 2000;
EXPLAIN SELECT * FROM my_movies WHERE runtime = 200;
