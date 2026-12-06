import asyncio
import math
from typing import Any

import httpx
from tqdm import tqdm

from core import config
from core.api import (
    fetch_discover_page,
    fetch_genres,
    fetch_movie_details,
    fetch_person_details,
)


def get_year(date: str | None) -> int | None:
    """Extract a year from a TMDB date string."""

    if not date:
        return None

    try:
        return int(date[:4])
    except ValueError:
        return None


def add_unique_movies(
    results: list[dict[str, Any]],
    pending_movies: list[dict[str, Any]],
    seen_movie_ids: set[int],
    progress_bar: tqdm[Any] | None,
    remaining_quota: int | None = None,
) -> int:
    """Append unique movies up to remaining_quota and return added count."""

    count = 0

    for movie in results:
        if remaining_quota is not None and count >= remaining_quota:
            break

        movie_id = int(movie["id"])

        if movie_id in seen_movie_ids:
            continue

        seen_movie_ids.add(movie_id)
        pending_movies.append(movie)
        count += 1

    if progress_bar is not None and count > 0:
        progress_bar.update(count)

    return count


async def process_movie_batch(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    batch: list[dict[str, Any]],
    genre_map: dict[int, str],
    movie_rows: list[tuple[Any, ...]],
    movie_genres_rows: set[tuple[int, int]],
    people_seeds: dict[int, str],
    credits_rows: set[tuple[int, int, str]],
) -> None:
    """Fetch and process details and credits for a movie batch."""

    tasks = [
        fetch_movie_details(
            client,
            semaphore,
            int(movie["id"]),
        )
        for movie in batch
    ]

    details_by_id: dict[int, dict[str, Any]] = {}

    for task in tqdm(
        asyncio.as_completed(tasks),
        total=len(tasks),
        desc="Fetching movie details & credits",
        unit="movie",
        leave=False,
    ):
        movie_id, detail = await task

        if detail is not None:
            details_by_id[movie_id] = detail

    # Process in the original Discover order.
    for movie in batch:
        movie_id = int(movie["id"])
        detail = details_by_id.get(movie_id)

        if detail is None:
            continue

        # Release year
        release_year = get_year(movie.get("release_date"))

        # Genres
        genre_ids: list[int] = movie.get("genre_ids", [])

        movie_genres_rows.update((movie_id, genre_id) for genre_id in genre_ids)

        genre_names = [
            genre_map[genre_id] for genre_id in genre_ids if genre_id in genre_map
        ]

        # Summary
        overview = detail.get("overview") or movie.get("overview") or ""

        summary = f"Genres:{','.join(genre_names)}\nDescription:{overview}"

        # Keep the original single country_code field.
        origin_countries: list[str] = detail.get("origin_country") or []

        country_code = origin_countries[0].lower() if origin_countries else None

        movie_rows.append(
            (
                movie_id,
                movie["title"],
                release_year,
                summary,
                country_code,
                "TMDB",
                str(movie_id),
            )
        )

        # Credits
        credits: dict[str, Any] = detail.get("credits") or {}

        # Main actors only (top MAX_CAST_PER_MOVIE by billing order)
        for person in credits.get("cast", [])[: config.MAX_CAST_PER_MOVIE]:
            person_id = int(person["id"])

            people_seeds.setdefault(
                person_id,
                person.get("name") or "Unknown",
            )

            credits_rows.add((movie_id, person_id, "A"))

        # Directors
        for person in credits.get("crew", []):
            if person.get("job") != "Director":
                continue

            person_id = int(person["id"])

            people_seeds.setdefault(
                person_id,
                person.get("name") or "Unknown",
            )

            credits_rows.add((movie_id, person_id, "D"))


async def collect_people_details(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    people_seeds: dict[int, str],
    existing_person_ids: set[int] | None = None,
) -> list[tuple[int, str, int | None, int | None]]:
    """Fetch details for globally deduplicated person IDs in chunks."""

    skip_ids = existing_person_ids or set()
    person_ids = [pid for pid in people_seeds if pid not in skip_ids]
    people_rows: list[tuple[int, str, int | None, int | None]] = []

    with tqdm(
        total=len(person_ids),
        desc="Fetching people details",
        unit="person",
        leave=False,
    ) as progress_bar:
        for start in range(0, len(person_ids), config.PEOPLE_CHUNK_SIZE):
            chunk = person_ids[start : start + config.PEOPLE_CHUNK_SIZE]
            tasks = [
                fetch_person_details(
                    client,
                    semaphore,
                    person_id,
                )
                for person_id in chunk
            ]

            for task in asyncio.as_completed(tasks):
                person_id, detail = await task

                if detail is None:
                    detail = {}

                name = detail.get("name") or people_seeds[person_id]

                born = get_year(detail.get("birthday"))
                died = get_year(detail.get("deathday"))

                people_rows.append(
                    (
                        person_id,
                        name,
                        born,
                        died,
                    )
                )
                progress_bar.update(1)

    return people_rows


async def discover_and_process_movies(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    genre_map: dict[int, str],
    seen_movie_ids: set[int],
    movie_rows: list[tuple[Any, ...]],
    movie_genres_rows: set[tuple[int, int]],
    people_seeds: dict[int, str],
    credits_rows: set[tuple[int, int, str]],
    *,
    discover_params: dict[str, Any] | None = None,
    max_pages_limit: int = config.MAX_DISCOVER_PAGES,
    max_new_movies: int | None = None,
    desc: str = "Discover pages",
) -> int:
    """Run one Discover pass and process movie batches, returning new movies count."""

    _, first_page_data = await fetch_discover_page(
        client,
        semaphore,
        1,
        extra_params=discover_params,
    )

    max_pages = min(
        int(first_page_data["total_pages"]),
        max_pages_limit,
        500,
    )

    pending_movies: list[dict[str, Any]] = []
    next_page = 2
    first_page_pending = True
    batch_number = 1
    added_total = 0

    with tqdm(
        total=max_pages,
        initial=1,
        desc=desc,
        unit="page",
        position=0,
        leave=False,
    ) as page_bar:
        while True:
            batch_target = config.BATCH_SIZE
            if max_new_movies is not None:
                batch_target = min(config.BATCH_SIZE, max_new_movies - added_total)

            if batch_target <= 0:
                break

            with tqdm(
                total=batch_target,
                desc=f"{desc} batch {batch_number}",
                unit="movie",
                position=1,
                leave=False,
            ) as batch_bar:
                if first_page_pending:
                    quota = (
                        None if max_new_movies is None else max_new_movies - added_total
                    )
                    added_total += add_unique_movies(
                        first_page_data["results"],
                        pending_movies,
                        seen_movie_ids,
                        batch_bar,
                        remaining_quota=quota,
                    )
                    first_page_pending = False

                while (
                    len(pending_movies) < config.BATCH_SIZE and next_page <= max_pages
                ):
                    if max_new_movies is not None and added_total >= max_new_movies:
                        break

                    remaining = config.BATCH_SIZE - len(pending_movies)
                    if max_new_movies is not None:
                        remaining = min(remaining, max_new_movies - added_total)

                    pages_needed = max(
                        1,
                        math.ceil(remaining / config.DISCOVER_PAGE_SIZE),
                    )

                    page_numbers = list(
                        range(
                            next_page,
                            min(
                                next_page + pages_needed,
                                max_pages + 1,
                            ),
                        )
                    )

                    next_page += len(page_numbers)

                    tasks = [
                        fetch_discover_page(
                            client,
                            semaphore,
                            page,
                            extra_params=discover_params,
                        )
                        for page in page_numbers
                    ]

                    page_results: dict[int, dict[str, Any]] = {}

                    for task in asyncio.as_completed(tasks):
                        page, data = await task
                        page_results[page] = data
                        page_bar.update(1)

                    for page in sorted(page_results):
                        quota = (
                            None
                            if max_new_movies is None
                            else max_new_movies - added_total
                        )
                        added_total += add_unique_movies(
                            page_results[page]["results"],
                            pending_movies,
                            seen_movie_ids,
                            batch_bar,
                            remaining_quota=quota,
                        )

            # Process ALL collected movies in this batch without slicing.
            batch = pending_movies
            pending_movies = []

            if not batch:
                break

            await process_movie_batch(
                client,
                semaphore,
                batch,
                genre_map,
                movie_rows,
                movie_genres_rows,
                people_seeds,
                credits_rows,
            )

            batch_number += 1

            if next_page > max_pages or (
                max_new_movies is not None and added_total >= max_new_movies
            ):
                break

    return added_total


async def crawl(
    client: httpx.AsyncClient,
    *,
    chinese_only: bool = False,
    existing_movie_ids: set[int] | None = None,
    existing_person_ids: set[int] | None = None,
) -> dict[str, list[tuple[Any, ...]]]:
    semaphore = asyncio.Semaphore(config.MAX_CONCURRENT_REQUESTS)

    genre_data = await fetch_genres(client, semaphore)
    genres_rows = [(int(g["id"]), str(g["name"])) for g in genre_data["genres"]]
    genre_map = {int(g["id"]): str(g["name"]) for g in genre_data["genres"]}

    movie_rows: list[tuple[Any, ...]] = []
    movie_genres_rows: set[tuple[int, int]] = set()
    people_seeds: dict[int, str] = {}
    credits_rows: set[tuple[int, int, str]] = set()
    seen_movie_ids: set[int] = set(existing_movie_ids) if existing_movie_ids else set()

    if not chinese_only:
        await discover_and_process_movies(
            client,
            semaphore,
            genre_map,
            seen_movie_ids,
            movie_rows,
            movie_genres_rows,
            people_seeds,
            credits_rows,
            discover_params=None,
            max_pages_limit=config.MAX_DISCOVER_PAGES,
            max_new_movies=None,
            desc="Discover pages",
        )

    await discover_and_process_movies(
        client,
        semaphore,
        genre_map,
        seen_movie_ids,
        movie_rows,
        movie_genres_rows,
        people_seeds,
        credits_rows,
        discover_params=config.CHINESE_DISCOVER_PARAMS,
        max_pages_limit=config.CHINESE_MAX_DISCOVER_PAGES,
        max_new_movies=config.CHINESE_MAX_MOVIES,
        desc="Chinese movies",
    )

    people_rows = await collect_people_details(
        client,
        semaphore,
        people_seeds,
        existing_person_ids=existing_person_ids,
    )

    return {
        "genres": genres_rows,
        "movies": movie_rows,
        "movie_genres": list(movie_genres_rows),
        "people": people_rows,
        "credits": list(credits_rows),
    }
