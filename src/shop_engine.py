"""SQLite order lifecycle, offline YooKassa request example and CSV reports."""

from __future__ import annotations

import csv
import hashlib
import re
import secrets
import sqlite3
import time
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class Product:
    sku: str
    title: str
    price_rub: int
    price_usdt: float | None = None


CATALOG: dict[str, Product] = {
    "kenya": Product("kenya", "Кения, фильтр, 250 г", 1150),
    "brazil": Product("brazil", "Бразилия, эспрессо, 250 г", 890),
    "drip": Product("drip", "Дрип-пакеты, 10 шт.", 740),
    "consult": Product("consult", "Technical Audit & Architecture", 4500, 50.0),
    "bot_mvp": Product("bot_mvp", "Telegram Bot Turnkey (Standard)", 12000, 140.0),
    "vps_pack": Product("vps_pack", "Linux VPS + Docker + SSL Setup", 5000, 60.0),
}


class ShopStorage:
    """Keep order creation and state changes safe to retry."""

    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL DEFAULT '',
                    sku TEXT NOT NULL,
                    qty INTEGER NOT NULL DEFAULT 1,
                    amount_rub INTEGER NOT NULL,
                    provider TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at REAL NOT NULL,
                    paid_at REAL
                )
                """
            )

    def create_order(
        self,
        *,
        user_id: int,
        username: str,
        sku: str,
        qty: int = 1,
        provider: str = "yookassa_sbp",
        checkout_id: str | None = None,
    ) -> dict[str, Any]:
        if sku not in CATALOG:
            raise KeyError(f"Unknown SKU: {sku}")
        if type(qty) is not int or qty < 1 or qty > 50:
            raise ValueError("Quantity must be between 1 and 50")
        if type(user_id) is not int or user_id < 1:
            raise ValueError("A positive customer ID is required")
        if checkout_id is not None and not re.fullmatch(r"[a-zA-Z0-9._:-]{1,100}", checkout_id):
            raise ValueError("Invalid checkout ID")
        prod = CATALOG[sku]
        total = prod.price_rub * qty
        request = checkout_id or secrets.token_hex(16)
        idem = hashlib.sha256(f"checkout:{user_id}:{request}".encode()).hexdigest()[:32]
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO orders (user_id, username, sku, qty, amount_rub, provider, idempotency_key, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                ON CONFLICT(idempotency_key) DO NOTHING
                """,
                (user_id, username, sku, qty, total, provider, idem, time.time()),
            )
            row = self._conn.execute(
                "SELECT * FROM orders WHERE idempotency_key = ?", (idem,)
            ).fetchone()
            if (row["user_id"], row["sku"], row["qty"], row["provider"]) != (
                user_id, sku, qty, provider
            ):
                raise ValueError("Checkout already used for a different order")
        return {
            "order_id": row["id"],
            "sku": sku,
            "title": prod.title,
            "qty": qty,
            "amount_rub": row["amount_rub"],
            "provider": provider,
            "idempotency_key": idem,
            "status": row["status"],
        }

    def recent_orders(self, user_id: int) -> list[sqlite3.Row]:
        """Return the last five checkouts to their owner only."""
        return self._conn.execute(
            "SELECT id, sku, qty, amount_rub, status FROM orders "
            "WHERE user_id = ? ORDER BY id DESC LIMIT 5",
            (user_id,),
        ).fetchall()

    def cancel_order(self, user_id: int, order_id: int) -> bool:
        with self._conn:
            result = self._conn.execute(
                "UPDATE orders SET status = 'cancelled' "
                "WHERE id = ? AND user_id = ? AND status = 'pending'",
                (order_id, user_id),
            )
            return result.rowcount == 1

    def confirm_payment(self, idempotency_key: str) -> tuple[bool, str]:
        """Local demonstration only. This does not verify a payment with a provider."""
        with self._conn:
            result = self._conn.execute(
                "UPDATE orders SET status = 'paid', paid_at = ? "
                "WHERE idempotency_key = ? AND status = 'pending'",
                (time.time(), idempotency_key),
            )
            if result.rowcount == 1:
                return True, "marked_paid"
            row = self._conn.execute(
                "SELECT status FROM orders WHERE idempotency_key = ?", (idempotency_key,)
            ).fetchone()
            if row is None:
                return False, "not_found"
            if row["status"] == "paid":
                return True, "already_paid"
            return False, row["status"]

    def export_orders_csv(self, out_path: Path) -> Path:
        rows = self._conn.execute("SELECT * FROM orders ORDER BY id DESC")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8", newline="") as fh:
            write_orders(rows, csv.writer(fh))
        return out_path

    def close(self) -> None:
        self._conn.close()


def write_orders(rows: Iterable[sqlite3.Row], writer: Any) -> None:
    writer.writerow(["id", "user_id", "username", "sku", "qty", "amount_rub", "provider", "status"])
    for r in rows:
        writer.writerow([
            r["id"], r["user_id"], _cell(r["username"]), _cell(r["sku"]),
            r["qty"], r["amount_rub"], _cell(r["provider"]), r["status"],
        ])


def _cell(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\r", "\n", "\t")):
        return "'" + value
    return value


def build_yookassa_payload(order: dict[str, Any], return_url: str) -> dict[str, Any]:
    """Preview a redirect request without contacting a payment provider."""
    return {
        "amount": {"value": f"{order['amount_rub']:.2f}", "currency": "RUB"},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url": return_url},
        "description": f"Order #{order['order_id']} ({order['title']} x{order['qty']})",
        "metadata": {"order_id": str(order["order_id"])},
    }
