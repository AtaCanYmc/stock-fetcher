"""Check that SDK consumers can rely on the public types described in the guide."""

from typing_extensions import assert_type

from stock_fetcher import (
    BaseFetcher,
    ClientFactory,
    PaginatedResult,
    ProviderSearchOutcome,
    ProviderSearchStatus,
    StockImage,
    decode_cursor,
)


async def check_public_types() -> None:
    client = assert_type(ClientFactory.get("wikimedia"), BaseFetcher)
    assert_type(client.search("cliff"), list[StockImage])
    result = assert_type(await client.asearch_paginated("cliff"), PaginatedResult)
    assert_type(decode_cursor(result.pagination.next_cursor), tuple[int, int])
    for image in result.items:
        assert_type(image.url_page, str)
        assert_type(image.license, str | None)

    outcomes = await ClientFactory.asearch_all_detailed(
        "cliff", providers=["wikimedia"]
    )
    assert_type(outcomes, dict[str, ProviderSearchOutcome])
    assert_type(outcomes["wikimedia"].status, ProviderSearchStatus)
    assert_type(outcomes["wikimedia"].images, list[StockImage])
