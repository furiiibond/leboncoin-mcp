"""Bounded market sampling and safe, in-memory exports."""

import csv
import io
import json
import math
from collections.abc import Awaitable, Callable
from statistics import mean, median, quantiles
from typing import Any

import anyio

FIELDS = (
    "id",
    "title",
    "price",
    "city",
    "zipcode",
    "department",
    "published_at",
    "seller_type",
    "shippable",
    "url",
)


async def collect_pages(  # noqa: PLR0913, PLR0917, PLR0912
    fetch: Callable[[int], Awaitable[dict[str, Any]]],
    start_page: int,
    max_pages: int,
    max_ads: int,
    delay_seconds: float,
    errors: tuple[type[Exception], ...],
) -> dict[str, Any]:
    """Sequential sampling; stop on errors, duplicate or empty pages, or limits."""
    seen: dict[int, dict[str, Any]] = {}
    pages = 0
    total = None
    error = None
    reason = "page_limit"
    next_page = None
    for page in range(start_page, start_page + max_pages):
        if pages:
            await anyio.sleep(delay_seconds)
        try:
            result = await fetch(page)
        except errors as exc:
            if not pages:
                raise
            error = str(exc)
            reason = "upstream_error"
            next_page = page
            break
        pages += 1
        if total is None:
            total = result["total"]
        before = len(seen)
        omitted = False
        for ad in result["ads"]:
            if ad["id"] in seen:
                continue
            if len(seen) >= max_ads:
                omitted = True
                break
            seen[ad["id"]] = ad
        if omitted:
            reason = "ad_limit"
            next_page = page  # Replay this page to avoid skipping unseen ads.
            break
        next_page = None
        if not result["ads"]:
            reason = "empty_page"
            break
        if len(seen) == before:
            reason = "duplicate_page"
            break
        if not result["has_next_page"]:
            reason = "last_page"
            break
        next_page = page + 1
        if len(seen) >= max_ads:
            reason = "ad_limit"
            break
    return {
        "total_reported": total,
        "pages_fetched": pages,
        "stop_reason": reason,
        "next_page": next_page,
        "warning": error,
        "ads": list(seen.values()),
    }


def price_stats(ads: list[dict[str, Any]]) -> dict[str, Any]:
    """Only finite positive asking prices; zero and missing prices are counted."""
    prices = [
        float(ad["price"])
        for ad in ads
        if isinstance(ad.get("price"), (int, float))
        and not isinstance(ad["price"], bool)
        and math.isfinite(ad["price"])
        and ad["price"] > 0
    ]
    zeros = sum(ad.get("price") == 0 for ad in ads)
    result: dict[str, Any] = {
        "currency": "EUR",
        "sample_size": len(ads),
        "priced_count": len(prices),
        "zero_price_count": zeros,
        "excluded_count": len(ads) - len(prices),
        "minimum": None,
        "maximum": None,
        "mean": None,
        "median": None,
        "q1": None,
        "q3": None,
        "note": "Sample of asking prices, not completed sales or an appraisal.",
    }
    if prices:
        q1, _, q3 = (
            quantiles(prices, n=4, method="inclusive")
            if len(prices) > 1
            else [prices[0]] * 3
        )
        result.update(
            minimum=round(min(prices), 2),
            maximum=round(max(prices), 2),
            mean=round(mean(prices), 2),
            median=round(median(prices), 2),
            q1=round(q1, 2),
            q3=round(q3, 2),
        )
    return result


def _csv_cell(value: Any) -> Any:
    # Prevent formulas when untrusted listing text is opened in a spreadsheet.
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@"))
        or value.startswith(("\t", "\r", "\n"))
    ):
        return "'" + value
    return value


def export_ads(ads: list[dict[str, Any]], format_name: str) -> str:
    """Return content rather than writing to the read-only container filesystem."""
    if format_name == "json":
        return json.dumps(ads, ensure_ascii=False, allow_nan=False, indent=2)
    if format_name != "csv":
        raise ValueError("Expected csv or json")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter=";")
    writer.writeheader()
    for ad in ads:
        writer.writerow({key: _csv_cell(ad.get(key)) for key in FIELDS})
    return stream.getvalue()
