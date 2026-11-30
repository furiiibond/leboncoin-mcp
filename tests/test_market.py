import csv
import io
import json
from typing import Any

import pytest

from leboncoin_mcp.market import collect_pages, export_ads, price_stats


def test_statistics_and_exports() -> None:
    ads = [
        {"id": 1, "title": "=1+1", "price": 100},
        {"id": 2, "title": "Vélo", "price": 200},
        {"id": 3, "price": 0},
        {"id": 4, "price": None},
    ]
    stats = price_stats(ads)
    assert stats["median"] == 150
    assert stats["q1"] == 125
    assert stats["q3"] == 175
    assert stats["excluded_count"] == 2
    assert stats["zero_price_count"] == 1
    assert price_stats([])["median"] is None
    assert price_stats([{"price": 10}])["q1"] == 10
    assert json.loads(export_ads(ads, "json")) == ads
    rows = list(csv.DictReader(io.StringIO(export_ads(ads, "csv")), delimiter=";"))
    assert rows[0]["title"] == "'=1+1"
    assert rows[1]["title"] == "Vélo"
    with pytest.raises(ValueError, match="Expected csv or json"):
        export_ads(ads, "xml")


async def test_pagination_deduplicates_and_stops() -> None:
    async def fetch(page: int) -> dict[str, Any]:
        return {
            "ads": [{"id": page}, {"id": 5}],
            "total": 10,
            "has_next_page": page < 2,
        }

    result = await collect_pages(fetch, 1, 5, 100, 0, (RuntimeError,))
    assert [ad["id"] for ad in result["ads"]] == [1, 5, 2]
    assert result["pages_fetched"] == 2
    assert result["stop_reason"] == "last_page"
    assert result["next_page"] is None


async def test_partial_error_and_first_error() -> None:
    async def fetch(page: int) -> dict[str, Any]:
        if page == 2:
            raise RuntimeError("blocked")
        return {"ads": [{"id": 1}], "total": 100, "has_next_page": True}

    result = await collect_pages(fetch, 1, 5, 100, 0, (RuntimeError,))
    assert result["stop_reason"] == "upstream_error"
    assert result["warning"] == "blocked"
    assert result["next_page"] == 2
    with pytest.raises(RuntimeError, match="blocked"):
        await collect_pages(fetch, 2, 5, 100, 0, (RuntimeError,))


async def test_caps_and_repeated_pages() -> None:
    async def fetch(page: int) -> dict[str, Any]:
        return {"ads": [{"id": 1}, {"id": 2}], "total": None, "has_next_page": True}

    result = await collect_pages(fetch, 1, 5, 1, 0, (RuntimeError,))
    assert result["stop_reason"] == "ad_limit"
    assert result["next_page"] == 1
    result = await collect_pages(fetch, 1, 5, 2, 0, (RuntimeError,))
    assert result["stop_reason"] == "ad_limit"
    assert result["next_page"] == 2
    result = await collect_pages(fetch, 1, 5, 100, 0, (RuntimeError,))
    assert result["stop_reason"] == "duplicate_page"
    result = await collect_pages(fetch, 1, 1, 100, 0, (RuntimeError,))
    assert result["stop_reason"] == "page_limit"
    assert result["next_page"] == 2


async def test_empty_page() -> None:
    async def fetch(page: int) -> dict[str, Any]:
        return {"ads": [], "total": 0, "has_next_page": False}

    result = await collect_pages(fetch, 1, 5, 100, 0, (RuntimeError,))
    assert result["stop_reason"] == "empty_page"
