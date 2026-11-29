import os
import textwrap

import config
import psycopg

TARGET_MOVIE_QUERY_COMMAND = """
SELECT
    m.movieid,
    m.title,
    s.summary
FROM
    movie_summary AS s INNER JOIN movies AS m ON m.movieid = s.movieid
WHERE
    m.movieid = %s;
"""
SIMILIAR_MOVIES_QUERY_COMMAND = """
WITH params AS (SELECT %s AS target_movie_id)
SELECT
    m.movieid,
    m.title,
    s.summary,
    s.embedding <=> (SELECT embedding FROM movie_summary WHERE movieid = p.target_movie_id)
    AS cosine_distance
FROM
    movies AS m INNER JOIN movie_summary AS s ON m.movieid = s.movieid
    INNER JOIN
        params AS p
    ON true
WHERE
    m.movieid <> p.target_movie_id
ORDER BY cosine_distance
LIMIT 10;
"""


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def try_int(s: str) -> int | None:
    try:
        return int(s)
    except ValueError:
        return None


def main():
    with psycopg.connect(config.PSYCOPG_CONNECTION_INFO) as con, con.cursor() as cur:
        while True:
            clear_screen()
            movie_id = try_int(
                input("please input movie id to search(input -1 to exit):")
            )
            if movie_id == None:
                continue
            if movie_id < 0:
                break

            cur.execute(
                TARGET_MOVIE_QUERY_COMMAND,
                (movie_id,),
            )

            result = cur.fetchone()
            if result is None:
                print("No summary for this movie")
                input("\n\nPress enter to search next")
                continue
            else:
                print(
                    f"""
{"TARGET MOVIE":=^90}
ID:    {result[0]}
Title: {result[1]}
{"Summary":-<90}
{textwrap.fill(result[2], width=88, initial_indent="  ", subsequent_indent="  ")}
""".strip()
                )

            cur.execute(
                SIMILIAR_MOVIES_QUERY_COMMAND,
                (movie_id,),
            )

            print(f"\n{'TOP 10 SIMILAR MOVIES':=^90}")

            for id, title, summary, cosine_distance in cur:
                print(
                    f"""
[{id}] {title}
    Cosine distance: {cosine_distance:.6f}

    Summary: {textwrap.fill(summary, width=88, subsequent_indent="    ")}
{"":-<90}
""".strip()
                )

            input("\n\nPress enter to search next")


if __name__ == "__main__":
    main()
