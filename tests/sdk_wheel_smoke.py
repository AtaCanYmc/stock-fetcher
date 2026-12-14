"""Verify a base wheel installation can use the SDK without optional extras."""

from importlib.metadata import distribution
from importlib.util import find_spec

from stock_fetcher import ClientFactory, StockImage, __version__


def main() -> None:
    dist = distribution("stock-fetcher")
    assert dist.metadata["Requires-Python"] == ">=3.10"
    assert dist.version == __version__
    assert dist.locate_file("stock_fetcher/py.typed").is_file()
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
    assert image["url"] == image.url_page
    print(
        "Base SDK imports, exposes its type marker, and constructs a provider and image."
    )


if __name__ == "__main__":
    main()
