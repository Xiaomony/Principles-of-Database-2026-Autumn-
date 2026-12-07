SELECT * FROM flights WHERE duration = 505 LIMIT 20;
CREATE INDEX IF NOT EXISTS flight_index ON flights USING btree (duration);
SELECT
    pg_size_pretty(pg_catalog.pg_table_size('flights')),
    pg_size_pretty(pg_catalog.pg_indexes_size('flights')),
    pg_size_pretty(pg_catalog.pg_total_relation_size('flights'));
-- DROP INDEX flight_index;
