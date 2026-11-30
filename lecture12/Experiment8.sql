SELECT pg_tablespace_size('pg_default') / 1024 / 1024 AS "size in M";
SELECT pg_size_pretty(pg_tablespace_size('pg_default'));
