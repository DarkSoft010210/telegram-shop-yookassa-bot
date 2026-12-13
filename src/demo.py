"""Reproduce a repeated checkout, payment event and CSV report with no credentials."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .shop_engine import ShopStorage


def main() -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        with closing(ShopStorage(root / "demo.db")) as shop:
            request = dict(user_id=42, username="demo", sku="kenya", qty=2, provider="demo", checkout_id="cart-7")
            order = shop.create_order(**request)
            retry = shop.create_order(**request)
            print(f"Checkout #{order['order_id']} / retry #{retry['order_id']}")
            for _ in range(2):
                print("Simulated payment:", shop.confirm_payment(order["idempotency_key"])[1])
            report = shop.export_orders_csv(root / "demo.csv")
            print(report.read_text(encoding="utf-8").rstrip())


if __name__ == "__main__":
    main()
