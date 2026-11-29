import config
import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg import sql
from sentence_transformers import SentenceTransformer


def main():
    with psycopg.connect(config.PSYCOPG_CONNECTION_INFO) as con:
        register_vector(con)

        with con.cursor() as cur:
            print(f"Loading model: {config.MODEL_NAME}")
            model = SentenceTransformer(config.MODEL_NAME)

            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute(
                f"ALTER TABLE {config.TABLE_NAME} DROP COLUMN IF EXISTS embedding;"
            )
            cur.execute(
                sql.SQL("ALTER TABLE {} ADD COLUMN embedding vector({})").format(
                    sql.Identifier(config.TABLE_NAME),
                    sql.Literal(model.get_sentence_embedding_dimension()),
                )
            )
            cur.execute("SELECT movieid, summary FROM movie_summary;")

            # generating embedding
            rows = cur.fetchall()
            embeddings = model.encode(
                [row[1] for row in rows],
                prompt=config.EMBEDDING_INSTRUCTION,
                normalize_embeddings=True,
                batch_size=config.EMBEDDING_BATCH_SIZE,
                show_progress_bar=True,
            )

            # update database
            values = [
                (Vector(embedding.tolist()), row[0])
                for row, embedding in zip(rows, embeddings)
            ]
            cur.executemany(
                f"UPDATE {config.TABLE_NAME} SET embedding = %s WHERE movieid = %s;",
                values,
            )

    print("Embedding generation completed!")


if __name__ == "__main__":
    main()
