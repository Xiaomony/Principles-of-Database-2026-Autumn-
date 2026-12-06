import os
import textwrap
from typing import Any

import psycopg
from core import config

TARGET_MOVIE_QUERY_COMMAND = """
SELECT
    movie_id,
    title,
    release_year,
    country_code,
    summary
FROM
    movies
WHERE
    movie_id = %s
    AND embedding IS NOT NULL;
"""

SIMILAR_MOVIES_QUERY_COMMAND = """
WITH params AS (SELECT %s::int AS target_movie_id)
SELECT
    m.movie_id,
    m.title,
    m.release_year,
    m.country_code,
    m.summary,
    m.embedding <=> (SELECT embedding FROM movies WHERE movie_id = p.target_movie_id) AS cosine_distance,
    1.0 - (m.embedding <=> (SELECT embedding FROM movies WHERE movie_id = p.target_movie_id)) AS similarity
FROM
    movies AS m
    INNER JOIN params AS p ON true
WHERE
    m.movie_id <> p.target_movie_id
    AND m.embedding IS NOT NULL
ORDER BY cosine_distance ASC
LIMIT %s;
"""


def clear_screen() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def try_int(s: str) -> int | None:
    try:
        return int(s)
    except ValueError:
        return None


def get_target_movie(
    cur: psycopg.Cursor[Any],
    movie_id: int,
) -> tuple[Any, ...] | None:
    cur.execute(TARGET_MOVIE_QUERY_COMMAND, (movie_id,))
    return cur.fetchone()


def search_similar_movies(
    cur: psycopg.Cursor[Any],
    movie_id: int,
    limit: int = 10,
) -> list[tuple[Any, ...]]:
    cur.execute(SIMILAR_MOVIES_QUERY_COMMAND, (movie_id, limit))
    return cur.fetchall()


def main() -> None:
    with psycopg.connect(config.PSYCOPG_CONNECTION_INFO) as con, con.cursor() as cur:
        while True:
            clear_screen()
            movie_id = try_int(
                input("please input movie id to search(input -1 to exit):")
            )
            if movie_id is None:
                continue
            if movie_id < 0:
                break

            result = get_target_movie(cur, movie_id)
            if result is None:
                print("Movie not found or no embedding for this movie")
                input("\n\nPress enter to search next")
                continue

            print(
                f"""
{"TARGET MOVIE":=^90}
ID:      {result[0]}
Title:   {result[1]} ({result[2]}, {result[3]})
{"Summary":-<90}
{textwrap.fill(result[4] or "", width=88, initial_indent="  ", subsequent_indent="  ")}
""".strip()
            )

            rows = search_similar_movies(cur, movie_id, limit=10)
            print(f"\n{'TOP 10 SIMILAR MOVIES':=^90}")

            for mid, title, year, country, summary, cosine_distance, similarity in rows:
                print(
                    f"""
[{mid}] {title} ({year}, {country})
    Similarity: {similarity:.6f}  |  Cosine distance: {cosine_distance:.6f}

    Summary: {textwrap.fill(summary or "", width=88, subsequent_indent="    ")}
{"":-<90}
""".strip()
                )

            input("\n\nPress enter to search next")


if __name__ == "__main__":
    main()
