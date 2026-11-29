"""E-commerce cart, YooKassa/SBP/Crypto invoice builder, idempotent payment confirmation, and CSV export."""

from __future__ import annotations

import csv
import hashlib
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class Product:
    sku: str
    title: str
    price_rub: int
    price_usdt: float


CATALOG: dict[str, Product] = {
    "consult": Product("consult", "Technical Audit & Architecture", 4500, 50.0),
    "bot_mvp": Product("bot_mvp", "Telegram Bot Turnkey (Standard)", 12000, 140.0),
    "vps_pack": Product("vps_pack", "Linux VPS + Docker + SSL Setup", 5000, 60.0),
}


class ShopStorage:
    """SQLite order repository with idempotent payment webhook handling."""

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
    ) -> dict[str, Any]:
        if sku not in CATALOG:
            raise KeyError(f"Unknown SKU: {sku}")
        if qty < 1 or qty > 50:
            raise ValueError("Quantity must be between 1 and 50")
        prod = CATALOG[sku]
        total = prod.price_rub * qty
        idem = hashlib.sha256(f"{user_id}:{sku}:{qty}:{time.time_ns()}".encode()).hexdigest()[:24]
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO orders (user_id, username, sku, qty, amount_rub, provider, idempotency_key, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (user_id, username, sku, qty, total, provider, idem, time.time()),
            )
            order_id = int(cur.lastrowid)
        return {
            "order_id": order_id,
            "sku": sku,
            "title": prod.title,
            "qty": qty,
            "amount_rub": total,
            "provider": provider,
            "idempotency_key": idem,
            "status": "pending",
        }

    def confirm_payment(self, idempotency_key: str) -> tuple[bool, str]:
        """Idempotently transition an order from pending -> paid."""
        row = self._conn.execute(
            "SELECT id, status FROM orders WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        if not row:
            return False, "not_found"
        if row["status"] == "paid":
            return True, "already_paid"
        with self._conn:
            self._conn.execute(
                "UPDATE orders SET status = 'paid', paid_at = ? WHERE id = ?",
                (time.time(), int(row["id"])),
            )
        return True, "marked_paid"

    def export_orders_csv(self, out_path: Path) -> Path:
        rows = self._conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8", newline="") as fh:
            w_csv = csv.writer(fh)
            w_csv.writerow(["id", "user_id", "username", "sku", "qty", "amount_rub", "provider", "status"])
            for r in rows:
                w_csv.writerow([r["id"], r["user_id"], r["username"], r["sku"], r["qty"], r["amount_rub"], r["provider"], r["status"]])
        return out_path

    def close(self) -> None:
        self._conn.close()


def build_yookassa_payload(order: dict[str, Any], return_url: str) -> dict[str, Any]:
    """Construct YooKassa v3 /payments API payload supporting bank cards & SBP."""
    return {
        "amount": {"value": f"{order['amount_rub']:.2f}", "currency": "RUB"},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url": return_url},
        "description": f"Order #{order['order_id']} ({order['title']} x{order['qty']})",
        "metadata": {"order_id": order["order_id"], "idempotency_key": order["idempotency_key"]},
    }
