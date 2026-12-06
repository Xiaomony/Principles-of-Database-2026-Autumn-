from typing import Any

from sentence_transformers import SentenceTransformer
from tqdm import tqdm


def load_embedding_model(model_name: str) -> SentenceTransformer:
    return SentenceTransformer(model_name)


def generate_embeddings(
    model: SentenceTransformer,
    movie_rows: list[tuple[Any, ...]],
) -> list[tuple[Any, ...]]:
    summaries = [str(movie[3]) for movie in movie_rows]

    embeddings: list[list[float]] = []

    embedding_batch_size = 128

    for start in tqdm(
        range(
            0,
            len(summaries),
            embedding_batch_size,
        ),
        desc="Generating embeddings",
        unit="batch",
        leave=False,
    ):
        batch = summaries[start : start + embedding_batch_size]

        batch_embeddings = model.encode(
            batch,
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )

        embeddings.extend(batch_embeddings.tolist())

    return [(*movie, vector) for movie, vector in zip(movie_rows, embeddings)]


def vector_to_string(vector: list[float]) -> str:
    return "[" + ",".join(str(float(value)) for value in vector) + "]"
