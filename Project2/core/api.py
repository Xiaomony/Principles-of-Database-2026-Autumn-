import asyncio
from typing import Any, Literal, overload

import httpx

from core import config


@overload
async def get_json(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    url: str,
    params: dict[str, Any] | None = None,
    allow_404: Literal[False] = False,
) -> dict[str, Any]: ...


@overload
async def get_json(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    url: str,
    params: dict[str, Any] | None = None,
    *,
    allow_404: Literal[True],
) -> dict[str, Any] | None: ...


async def get_json(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    url: str,
    params: dict[str, Any] | None = None,
    allow_404: bool = False,
) -> dict[str, Any] | None:
    """Send an HTTP request with concurrency control and retries."""

    for attempt in range(5):
        async with semaphore:
            response = await client.get(url, params=params)

        if allow_404 and response.status_code == 404:
            return None

        if response.status_code == 429 or response.status_code >= 500:
            if attempt == 4:
                response.raise_for_status()

            retry_after = response.headers.get("Retry-After")

            try:
                delay = float(retry_after) if retry_after else float(2**attempt)
            except ValueError:
                delay = float(2**attempt)

            await asyncio.sleep(delay)
            continue

        response.raise_for_status()
        return response.json()

    raise RuntimeError(f"Failed to fetch: {url}")


async def fetch_genres(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
) -> dict[str, Any]:
    return await get_json(
        client,
        semaphore,
        config.GENRE_LIST_URL,
    )


async def fetch_discover_page(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    page: int,
    extra_params: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    params: dict[str, Any] = {
        "page": page,
        "sort_by": "popularity.desc",
    }
    if extra_params:
        params.update(extra_params)

    data = await get_json(
        client,
        semaphore,
        config.DISCOVER_URL,
        params=params,
    )

    return page, data


async def fetch_movie_details(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    movie_id: int,
) -> tuple[int, dict[str, Any] | None]:
    detail = await get_json(
        client,
        semaphore,
        config.MOVIE_DETAILS_URL.format(movie_id),
        params={
            "append_to_response": "credits",
        },
        allow_404=True,
    )

    return movie_id, detail


async def fetch_person_details(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    person_id: int,
) -> tuple[int, dict[str, Any] | None]:
    detail = await get_json(
        client,
        semaphore,
        config.PERSON_DETAILS_URL.format(person_id),
        allow_404=True,
    )

    return person_id, detail
