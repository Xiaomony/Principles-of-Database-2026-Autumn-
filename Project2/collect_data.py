import argparse
import asyncio

import httpx
import psycopg
from core import config
from core.crawler import crawl
from core.database import (
    get_existing_ids,
    initialize_database,
    save_to_database,
)
from core.embeddings import (
    generate_embeddings,
    load_embedding_model,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Crawl TMDB movies, generate embeddings, and store in PostgreSQL."
    )
    parser.add_argument(
        "--chinese-only",
        action="store_true",
        help="Only crawl up to 1000 recent Chinese movies and append deduplicated records.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # Read API token.
    with open(config.API_KEY_FILE_PATH) as api_token_file:
        token = api_token_file.read().strip()

    headers = {
        "accept": "application/json",
        "Authorization": f"Bearer {token}",
    }

    # Connect to the database.
    with (
        psycopg.connect(config.PSYCOPG_CONNECTION_INFO) as connection,
        connection.cursor() as cursor,
    ):
        print(f"Loading model: {config.EMBEDDING_MODEL_NAME}")
        embedding_model = load_embedding_model(config.EMBEDDING_MODEL_NAME)

        existing_movie_ids: set[int] = set()
        existing_person_ids: set[int] = set()

        if args.chinese_only:
            existing_movie_ids, existing_person_ids = get_existing_ids(cursor)
            print(
                f"Loaded {len(existing_movie_ids)} existing movies and "
                f"{len(existing_person_ids)} existing people for deduplication."
            )
        else:
            initialize_database(cursor, embedding_model)

        async def run_crawler():
            async with httpx.AsyncClient(
                headers=headers,
                timeout=30,
            ) as client:
                return await crawl(
                    client,
                    chinese_only=args.chinese_only,
                    existing_movie_ids=existing_movie_ids,
                    existing_person_ids=existing_person_ids,
                )

        print("Starting data collection...")
        data = asyncio.run(run_crawler())
        print(f"Collected {len(data['movies'])} movies, {len(data['people'])} people.")

        movies_with_embeddings = generate_embeddings(
            embedding_model,
            data["movies"],
        )

        save_to_database(
            cursor,
            data,
            movies_with_embeddings,
        )

    print("Data collection and database insertion completed.")


if __name__ == "__main__":
    main()
