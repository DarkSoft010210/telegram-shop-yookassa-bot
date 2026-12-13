"""Local-only operator command. Never send order data over Telegram."""

import argparse
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

from .shop_engine import write_orders


def report(database: Path, destination: Path) -> None:
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT * FROM orders ORDER BY id DESC")
        with destination.open("x", encoding="utf-8-sig", newline="") as stream:
            write_orders(rows, csv.writer(stream))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        report(Path("data/orders.db"), args.destination)
    except FileExistsError:
        parser.error("Choose a new report filename. Existing files are preserved.")
    except (OSError, sqlite3.Error):
        parser.error("Check the bot database and output directory.")
