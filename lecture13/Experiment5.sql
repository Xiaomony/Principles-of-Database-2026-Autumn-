EXPLAIN
SELECT
    *
FROM
    movies AS m INNER JOIN countries AS c ON m.country = c.country_code
WHERE
    c.country_code = 'cn';
