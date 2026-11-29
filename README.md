# Telegram Shop & Booking Bot (YooKassa / SBP / Crypto + CSV Export)

![Tests](https://img.shields.io/badge/pytest-1_passed-2ea44f?style=flat-square&logo=pytest&logoColor=white)
![aiogram 3](https://img.shields.io/badge/aiogram-3.x-26A5E4?style=flat-square&logo=telegram&logoColor=white)
![Payments](https://img.shields.io/badge/YooKassa_%7C_SBP_%7C_USDT-0070F3?style=flat-square)

Turnkey e-commerce & booking engine for Telegram bots (`aiogram 3` + SQLite + YooKassa/SBP/Crypto payment payloads):
- **Order & Cart Engine (`src/shop_engine.py`):** Validates SKU & quantities, computes totals, and generates SHA-256 idempotency keys.
- **YooKassa v3 / SBP Payload Builder:** Produces payment API payloads ready for card, SBP, or Crypto webhook confirmation without double-charging.
- **Admin Reporting:** 1-command export of paid/pending orders to CSV / Excel / Google Sheets.

```bash
pip install -r requirements.txt pytest
pytest -v
```
