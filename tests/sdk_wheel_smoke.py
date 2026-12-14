"""Verify a base wheel installation can use the SDK without optional extras."""

from importlib.metadata import metadata
from importlib.util import find_spec

from stock_fetcher import ClientFactory, StockImage


def main() -> None:
    assert metadata("stock-fetcher")["Requires-Python"] == ">=3.10"
    for optional in ("typer", "rich", "mcp"):
        assert find_spec(optional) is None, (
            f"Unexpected optional dependency: {optional}"
        )

    client = ClientFactory.get("wikimedia")
    image = StockImage(
        id="smoke",
        source=client.name,
        url_page="https://example.test/photo",
        url_original="https://example.test/photo.jpg",
    )
    assert image.to_dict()["source"] == "wikimedia"
    print("Base SDK wheel imports and constructs a provider and image.")


if __name__ == "__main__":
    main()
