from collections.abc import Sequence
from typing import Any, LiteralString

import psycopg
from psycopg import sql
from sentence_transformers import SentenceTransformer

from core import config
from core.embeddings import vector_to_string


def initialize_database(
    cursor: psycopg.Cursor[Any],
    embedding_model: SentenceTransformer,
) -> None:
    """Drop the previous schema and initialize the database."""

    cursor.execute(
        """
        SELECT NULL
        FROM information_schema.schemata
        WHERE schema_name = %s;
        """,
        (config.SCHEMA_NAME,),
    )

    if cursor.fetchone() is not None:
        cursor.execute(
            sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(config.SCHEMA_NAME))
        )

        print("Dropped the previous schema.")

    embedding_dim = embedding_model.get_embedding_dimension()
    if embedding_dim is None:
        raise ValueError("Embedding model returned None for embedding dimension.")

    cursor.execute(config.DATABASE_INIT.format(sql.Literal(embedding_dim)))

    print("Initialized the database.")


def get_existing_ids(cursor: psycopg.Cursor[Any]) -> tuple[set[int], set[int]]:
    """Return existing movie IDs and person IDs from the database."""

    cursor.execute("SELECT movie_id FROM movies;")
    existing_movie_ids = {int(row[0]) for row in cursor.fetchall()}

    cursor.execute("SELECT person_id FROM people;")
    existing_person_ids = {int(row[0]) for row in cursor.fetchall()}

    return existing_movie_ids, existing_person_ids


def insert_in_batches(
    cursor: psycopg.Cursor[Any],
    command: LiteralString,
    rows: Sequence[tuple[Any, ...]],
    description: str,
) -> None:
    """Insert rows in batches."""

    if not rows:
        return

    message = f"{description}..."

    print(message, end="", flush=True)

    try:
        for start in range(0, len(rows), config.BATCH_SIZE):
            cursor.executemany(
                command,
                rows[start : start + config.BATCH_SIZE],
            )
    finally:
        print(
            "\r" + " " * len(message) + "\r",
            end="",
            flush=True,
        )


def save_to_database(
    cursor: psycopg.Cursor[Any],
    data: dict[str, list[tuple[Any, ...]]],
    movies_with_embeddings: list[tuple[Any, ...]],
) -> None:

    # Genres
    insert_in_batches(
        cursor,
        """
        INSERT INTO genres (genre_id, genre_name)
        VALUES (%s, %s)
        ON CONFLICT (genre_id) DO NOTHING;
        """,
        data["genres"],
        "Inserting genres",
    )

    # Movies
    movie_insert_rows = [
        (
            movie_id,
            title,
            release_year,
            summary,
            country_code,
            source,
            external_id,
            vector_to_string(embedding),
        )
        for (
            movie_id,
            title,
            release_year,
            summary,
            country_code,
            source,
            external_id,
            embedding,
        ) in movies_with_embeddings
    ]

    insert_in_batches(
        cursor,
        """
        INSERT INTO movies (
            movie_id,
            title,
            release_year,
            summary,
            country_code,
            source,
            external_id,
            embedding
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)
        ON CONFLICT (movie_id) DO NOTHING;
        """,
        movie_insert_rows,
        "Inserting movies",
    )

    # People
    insert_in_batches(
        cursor,
        """
        INSERT INTO people (
            person_id,
            name,
            born,
            died
        )
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (person_id) DO NOTHING;
        """,
        data["people"],
        "Inserting people",
    )

    # Movie genres
    insert_in_batches(
        cursor,
        """
        INSERT INTO movie_genres (movie_id, genre_id)
        VALUES (%s, %s);
        """,
        data["movie_genres"],
        "Inserting movie genres",
    )

    # Credits
    insert_in_batches(
        cursor,
        """
        INSERT INTO credits (movie_id, person_id, role)
        VALUES (%s, %s, %s);
        """,
        data["credits"],
        "Inserting credits",
    )
