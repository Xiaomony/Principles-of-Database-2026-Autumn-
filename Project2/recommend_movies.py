import argparse
import textwrap
from typing import Any

import psycopg
from core import config

POSITIVE_WEIGHT = 1.0
NEGATIVE_WEIGHT = 0.5

USER_FEEDBACK_QUERY = """
SELECT
    f.movie_id,
    m.title,
    f.liked
FROM
    user_feedback AS f
    INNER JOIN movies AS m ON m.movie_id = f.movie_id
WHERE
    f.user_id = %s
ORDER BY f.liked DESC, f.movie_id ASC;
"""

RECOMMEND_MOVIES_QUERY = """
WITH user_rated AS (
    SELECT
        f.movie_id,
        f.liked,
        m.embedding
    FROM
        user_feedback AS f
        INNER JOIN movies AS m ON m.movie_id = f.movie_id
    WHERE
        f.user_id = %s
        AND m.embedding IS NOT NULL
),
candidates AS (
    SELECT
        m.movie_id,
        m.title,
        m.release_year,
        m.country_code,
        m.summary,
        COALESCE(AVG(1.0 - (m.embedding <=> r.embedding)) FILTER (WHERE r.liked), 0.0) AS pos_sim,
        COALESCE(AVG(1.0 - (m.embedding <=> r.embedding)) FILTER (WHERE NOT r.liked), 0.0) AS neg_sim
    FROM
        movies AS m
        LEFT JOIN user_rated AS r ON true
    WHERE
        m.embedding IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM user_feedback AS uf
            WHERE uf.user_id = %s AND uf.movie_id = m.movie_id
        )
    GROUP BY m.movie_id, m.title, m.release_year, m.country_code, m.summary
)
SELECT
    movie_id,
    title,
    release_year,
    country_code,
    pos_sim,
    neg_sim,
    (%s * pos_sim - %s * neg_sim) AS score,
    summary
FROM
    candidates
ORDER BY
    score DESC,
    pos_sim DESC,
    neg_sim ASC,
    release_year DESC NULLS LAST,
    movie_id ASC
LIMIT %s;
"""

COLD_START_QUERY = """
WITH global_stats AS (
    SELECT
        COALESCE(AVG(CASE WHEN liked THEN 1.0 ELSE 0.0 END), 0.5) AS global_rate
    FROM user_feedback
),
movie_stats AS (
    SELECT
        movie_id,
        COUNT(*) AS total,
        COUNT(*) FILTER (WHERE liked) AS likes
    FROM user_feedback
    GROUP BY movie_id
)
SELECT
    m.movie_id,
    m.title,
    m.release_year,
    m.country_code,
    0.0 AS pos_sim,
    0.0 AS neg_sim,
    (COALESCE(s.likes, 0) + 5.0 * g.global_rate)
        / (COALESCE(s.total, 0) + 5.0) AS score,
    m.summary
FROM
    movies AS m
    LEFT JOIN movie_stats AS s USING (movie_id)
    CROSS JOIN global_stats AS g
ORDER BY
    score DESC,
    pos_sim DESC,
    neg_sim ASC,
    release_year DESC NULLS LAST,
    movie_id ASC
LIMIT %s;
"""


def get_user_name(cur: psycopg.Cursor[Any], user_id: int) -> str | None:
    cur.execute("SELECT user_name FROM users WHERE user_id = %s;", (user_id,))
    row = cur.fetchone()
    return str(row[0]) if row is not None else None


def get_user_feedback(
    cur: psycopg.Cursor[Any],
    user_id: int,
) -> list[tuple[int, str, bool]]:
    cur.execute(USER_FEEDBACK_QUERY, (user_id,))
    return [(int(r[0]), str(r[1]), bool(r[2])) for r in cur.fetchall()]


def recommend_movies(
    cur: psycopg.Cursor[Any],
    user_id: int,
    *,
    pos_weight: float = POSITIVE_WEIGHT,
    neg_weight: float = NEGATIVE_WEIGHT,
    limit: int = 10,
) -> list[tuple[Any, ...]]:
    cur.execute(
        "SELECT EXISTS (SELECT 1 FROM user_feedback WHERE user_id = %s)",
        (user_id,),
    )
    has_feedback = bool(cur.fetchone()[0])
    if has_feedback:
        cur.execute(
            RECOMMEND_MOVIES_QUERY,
            (user_id, user_id, pos_weight, neg_weight, limit),
        )
    else:
        cur.execute(COLD_START_QUERY, (limit,))
    return cur.fetchall()


def print_recommendations(
    cur: psycopg.Cursor[Any],
    user_id: int,
    pos_weight: float = POSITIVE_WEIGHT,
    neg_weight: float = NEGATIVE_WEIGHT,
) -> None:
    user_name = get_user_name(cur, user_id)
    if user_name is None:
        print(f"User {user_id} does not exist.")
        return

    feedback = get_user_feedback(cur, user_id)
    liked = [f"{title} ({mid})" for mid, title, is_liked in feedback if is_liked]
    disliked = [f"{title} ({mid})" for mid, title, is_liked in feedback if not is_liked]

    print(f"{'=' * 90}")
    print(f"User [{user_id}] {user_name}")
    print(f"  Liked    ({len(liked)}): {', '.join(liked) if liked else 'None'}")
    print(f"  Disliked ({len(disliked)}): {', '.join(disliked) if disliked else 'None'}")
    print(f"{'-' * 90}")

    recs = recommend_movies(
        cur,
        user_id,
        pos_weight=pos_weight,
        neg_weight=neg_weight,
        limit=10,
    )

    for rank, (mid, title, year, country, pos_sim, neg_sim, score, summary) in enumerate(
        recs, start=1
    ):
        print(
            f"{rank:>2}. [{mid}] {title} ({year}, {country}) | "
            f"score={score:.4f} (pos={pos_sim:.4f}, neg={neg_sim:.4f})"
        )
        summary_preview = (summary or "").replace("\n", " ")
        print(
            textwrap.fill(
                summary_preview,
                width=88,
                initial_indent="    ",
                subsequent_indent="    ",
            )
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recommend 10 distinct movies for a user using a linear similarity model."
    )
    parser.add_argument(
        "--user-id",
        type=int,
        help="Target user_id. If omitted, runs recommendations for all users in the database.",
    )
    parser.add_argument(
        "--pos-weight",
        type=float,
        default=POSITIVE_WEIGHT,
        help="Weight for average positive similarity (default: 1.0).",
    )
    parser.add_argument(
        "--neg-weight",
        type=float,
        default=NEGATIVE_WEIGHT,
        help="Penalty weight for average negative similarity (default: 0.5).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with psycopg.connect(config.PSYCOPG_CONNECTION_INFO) as con, con.cursor() as cur:
        if args.user_id is not None:
            print_recommendations(cur, args.user_id, args.pos_weight, args.neg_weight)
            return

        cur.execute("SELECT user_id FROM users ORDER BY user_id;")
        user_ids = [int(row[0]) for row in cur.fetchall()]
        for uid in user_ids:
            print_recommendations(cur, uid, args.pos_weight, args.neg_weight)


if __name__ == "__main__":
    main()
