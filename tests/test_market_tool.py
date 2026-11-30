import json

from tests.conftest import Call, FakeLeboncoin, error_text


async def test_market_summary(call: Call, leboncoin: FakeLeboncoin) -> None:
    result = await call(
        "search_market", {"text": "vélo cargo", "max_pages": 1, "output": "summary"}
    )
    assert not result.is_error
    content = result.structured_content
    assert "ads" not in content
    assert content["pages_fetched"] == 1
    assert content["statistics"]["priced_count"] > 0
    assert leboncoin.last_search["text"] == "vélo cargo"


async def test_market_json(call: Call) -> None:
    result = await call("search_market", {"max_pages": 1, "output": "json"})
    assert not result.is_error
    content = result.structured_content
    assert len(json.loads(content["export_content"])) == content["statistics"][
        "sample_size"
    ]


async def test_market_ads_and_csv(call: Call) -> None:
    result = await call("search_market", {"max_pages": 1})
    assert not result.is_error
    assert result.structured_content["ads"]
    result = await call("search_market", {"max_pages": 1, "output": "csv"})
    assert not result.is_error
    assert result.structured_content["export_content"].startswith("id;title;price;")


async def test_market_limits_and_errors(call: Call) -> None:
    assert (await call("search_market", {"max_pages": 6})).is_error
    assert (await call("search_market", {"delay_seconds": 0})).is_error
    assert (await call("search_market", {"price_min": -1})).is_error
    assert (await call("search_market", {"price_max": -1})).is_error
    result = await call("search_market", {"price_min": 100, "price_max": 50})
    assert "cannot exceed" in error_text(result)


async def test_zero_price_bound(call: Call, leboncoin: FakeLeboncoin) -> None:
    result = await call("search_ads", {"price_max": 0})
    assert not result.is_error
    assert leboncoin.last_search["price"] == [0, 0]
