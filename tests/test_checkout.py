from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pytest

from src.shop_engine import ShopStorage
from src.report import report


def request(**changes):
    return dict(user_id=14, username="demo", sku="kenya", qty=2, checkout_id="cart-1") | changes


def test_replay_survives_restart_but_changed_order_is_rejected(tmp_path):
    path = tmp_path / "store.db"
    with closing(ShopStorage(path)) as shop:
        first = shop.create_order(**request())
    with closing(ShopStorage(path)) as shop:
        assert shop.create_order(**request()) == first
        for changes in ({"qty": 1}, {"sku": "drip"}, {"provider": "changed"}):
            with pytest.raises(ValueError, match="different order"):
                shop.create_order(**request(**changes))
        other = shop.create_order(**request(user_id=15))
        assert other["order_id"] != first["order_id"]
        assert len(shop.recent_orders(14)) == len(shop.recent_orders(15)) == 1


@pytest.mark.parametrize("qty", [0, -4, 51, True, 1.5])
def test_invalid_quantity(tmp_path, qty):
    with closing(ShopStorage(tmp_path / "shop.db")) as shop:
        with pytest.raises(ValueError):
            shop.create_order(**request(qty=qty))
        assert shop.recent_orders(14) == []


def test_only_owner_can_cancel_and_cancelled_order_cannot_be_paid(tmp_path):
    with closing(ShopStorage(tmp_path / "shop.db")) as shop:
        order = shop.create_order(**request())
        assert not shop.cancel_order(88, order["order_id"])
        assert shop.cancel_order(14, order["order_id"])
        assert not shop.cancel_order(14, order["order_id"])
        assert shop.confirm_payment(order["idempotency_key"]) == (False, "cancelled")
        assert shop.confirm_payment("unknown") == (False, "not_found")
        assert shop.create_order(**request())["status"] == "cancelled"


def test_concurrent_retries_have_one_receipt_and_one_transition(tmp_path):
    path = tmp_path / "store.db"
    barrier = Barrier(4)

    def pay(_):
        with closing(ShopStorage(path)) as shop:
            barrier.wait(timeout=10)
            order = shop.create_order(**request())
            return order["order_id"], shop.confirm_payment(order["idempotency_key"])[1]

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(pay, range(4)))
    assert results.count((1, "marked_paid")) == 1
    assert results.count((1, "already_paid")) == 3
    with closing(ShopStorage(path)) as shop:
        assert not shop.cancel_order(14, 1)
        assert len(shop.recent_orders(14)) == 1


def test_report_preserves_csv_structure_and_handles_formula_like_fields(tmp_path):
    with closing(ShopStorage(tmp_path / "shop.db")) as shop:
        shop.create_order(**request(username="  =1+1", provider="test, offline"))
        path = shop.export_orders_csv(tmp_path / "orders.csv")
    with path.open(encoding="utf-8", newline="") as stream:
        (row,) = csv.DictReader(stream)
    assert row["username"] == "'  =1+1"
    assert row["provider"] == "test, offline"
    assert "idempotency_key" not in row


def test_offline_report_never_creates_a_database_or_overwrites_a_file(tmp_path):
    import sqlite3

    path = tmp_path / "store.db"
    output = tmp_path / "orders.csv"
    with pytest.raises(sqlite3.OperationalError):
        report(path, output)
    assert not path.exists() and not output.exists()
    with closing(ShopStorage(path)) as shop:
        shop.create_order(**request())
        report(path, output)
        assert "kenya" in output.read_text(encoding="utf-8-sig")
        with pytest.raises(FileExistsError):
            report(path, output)
