EXPLAIN
SELECT
    *
FROM
    movies AS m INNER JOIN credits AS c ON m.movieid = c.movieid
WHERE
    c.credited_as = 'D' AND m.movieid < 2000;
