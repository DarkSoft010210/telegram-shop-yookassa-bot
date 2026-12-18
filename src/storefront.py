"""The coffee storefront accepts a product and a count, never a price or a customer ID."""

from __future__ import annotations

import json
import re

MENU = ("kenya", "brazil", "drip")
MINI_URL = "https://darksoft010210.github.io/telegram-shop-yookassa-bot/?mini=1"


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated field")
    return result


def selection(raw: str) -> tuple[str, int]:
    """Parse the service message. Even valid selections still require confirmation."""
    if len(raw) > 160:
        raise ValueError("Unexpected selection size")
    data = json.loads(raw, object_pairs_hook=_unique_fields)
    if not isinstance(data, dict) or set(data) != {"sku", "qty"}:
        raise ValueError("Expected sku and qty")
    sku, qty = data["sku"], data["qty"]
    if sku not in MENU or type(qty) is not int or not 1 <= qty <= 10:
        raise ValueError("Unknown coffee or invalid quantity")
    return sku, qty


def product_action(raw: str) -> tuple[str, str, int, str] | None:
    """Preserve the originating Mini App message across quantity edits and retries."""
    match = re.fullmatch(r"(pick|buy):([a-z]+):([1-9]|10)(:m[1-9][0-9]{0,17})?", raw)
    if not match or match[2] not in MENU:
        return None
    return match[1], match[2], int(match[3]), match[4] or ""
