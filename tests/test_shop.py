from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.shop_engine import ShopStorage, build_yookassa_payload


def test_order_lifecycle_idempotent_payment_and_export(tmp_path: Path) -> None:
    store = ShopStorage(tmp_path / "shop.db")
    try:
        order = store.create_order(user_id=777, username="client_ru", sku="bot_mvp", qty=2)
        assert order["amount_rub"] == 24000

        payload = build_yookassa_payload(order, "https://t.me/demo_shop_bot")
        assert payload["amount"]["value"] == "24000.00"
        assert payload["amount"]["currency"] == "RUB"

        ok1, st1 = store.confirm_payment(order["idempotency_key"])
        ok2, st2 = store.confirm_payment(order["idempotency_key"])
        assert (ok1, st1) == (True, "marked_paid")
        assert (ok2, st2) == (True, "already_paid")

        csv_file = store.export_orders_csv(tmp_path / "orders.csv")
        text = csv_file.read_text(encoding="utf-8")
        assert "bot_mvp" in text and "paid" in text
    finally:
        store.close()
