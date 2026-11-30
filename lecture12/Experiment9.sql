SELECT pg_size_pretty(pg_table_size('movies'));
SELECT pg_size_pretty(pg_indexes_size('movies'));
SELECT pg_size_pretty(pg_total_relation_size('movies'));
