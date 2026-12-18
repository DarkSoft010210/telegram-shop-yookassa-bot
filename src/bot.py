"""Run a private-chat coffee counter. No payment or notification is sent."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from .shop_engine import CATALOG, ShopStorage
from .storefront import MENU, MINI_URL, product_action, selection

STATES = {"pending": "принят", "paid": "оплачен", "cancelled": "отменён"}


def keyboard(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=text, callback_data=data) for text, data in row] for row in rows]
    )


def rub(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " ₽"


def catalog() -> InlineKeyboardMarkup:
    return keyboard(*[[(f"{CATALOG[key].title} · {rub(CATALOG[key].price_rub)}", f"pick:{key}:1")] for key in MENU])


def confirm_card(sku: str, count: int, source: str) -> tuple[str, InlineKeyboardMarkup]:
    item = CATALOG[sku]
    buttons = []
    if count > 1:
        buttons.append(("− 1", f"pick:{sku}:{count - 1}{source}"))
    if count < 10:
        buttons.append(("+ 1", f"pick:{sku}:{count + 1}{source}"))
    return (
        f"{item.title}\n{count} × {rub(item.price_rub)} = {rub(count * item.price_rub)}"
        "\n\nЗаказ тестовый. Деньги не списываются.",
        keyboard(buttons, [("Оформить заказ", f"buy:{sku}:{count}{source}")], [("К каталогу", "catalog")]),
    )


def order_summary(store: ShopStorage, user_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    lines = []
    actions = []
    for order in store.recent_orders(user_id):
        number = order["id"]
        name = CATALOG[order["sku"]].title if order["sku"] in CATALOG else order["sku"]
        amount = rub(order["amount_rub"])
        lines.append(f"№{number} · {name} × {order['qty']}\n{amount} · {STATES[order['status']]}")
        if order["status"] == "pending":
            actions.append([(f"Отменить №{number}", f"cancel:{number}")])
    return (
        "\n\n".join(lines) or "Заказов пока нет. Откройте каталог командой /start.",
        keyboard(*actions) if actions else None,
    )


async def replace_screen(message: Message, text: str, reply_markup: InlineKeyboardMarkup | None = None) -> None:
    """Two quick taps can deliver the same update before the screen refreshes."""
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" not in exc.message.lower():
            raise


def make_router(store: ShopStorage) -> Router:
    router = Router()
    router.message.filter(F.chat.type == ChatType.PRIVATE)

    @router.message(Command("start", "catalog"))
    async def start(message: Message) -> None:
        await message.answer(
            "Кофейная лавка «Смена»\n\nВыберите кофе и количество упаковок. "
            "Это демонстрация, оплата и доставка отключены.\n\nВитрина в Mini App — /mini. Ваши заказы — /orders.",
            reply_markup=catalog(),
        )

    @router.message(Command("mini"))
    async def open_shop(message: Message) -> None:
        button = KeyboardButton(text="Выбрать кофе", web_app=WebAppInfo(url=MINI_URL))
        await message.answer(
            "Откройте витрину кнопкой под полем ввода. После выбора вернитесь в чат и проверьте сумму. "
            "До подтверждения заказ не попадёт в журнал. Обычный каталог — /catalog.",
            reply_markup=ReplyKeyboardMarkup(keyboard=[[button]], resize_keyboard=True, one_time_keyboard=True),
        )

    @router.message(F.web_app_data)
    async def receive_selection(message: Message) -> None:
        sender = message.from_user
        if not sender or sender.is_bot or message.chat.id != sender.id or message.message_id <= 0:
            return
        try:
            sku, count = selection(message.web_app_data.data)
        except ValueError:
            await message.answer("Не удалось прочитать выбор. Откройте витрину заново через /mini.")
            return
        text, markup = confirm_card(sku, count, f":m{message.message_id}")
        await message.answer(text, reply_markup=markup)

    @router.message(Command("orders"))
    async def orders(message: Message) -> None:
        if message.from_user:
            text, markup = order_summary(store, message.from_user.id)
            await message.answer(text, reply_markup=markup)

    @router.callback_query()
    async def action(query: CallbackQuery) -> None:
        msg, actor = query.message, query.from_user
        if not isinstance(msg, Message) or msg.chat.type != ChatType.PRIVATE or msg.chat.id != actor.id:
            await query.answer("Откройте личный чат с ботом.")
            return
        parts = (query.data or "").split(":")
        if parts == ["catalog"]:
            await query.answer()
            await replace_screen(msg, "Выберите кофе. Это тестовый заказ без оплаты.", catalog())
            return
        if len(parts) == 2 and parts[0] == "cancel" and parts[1].isascii() and parts[1].isdigit():
            if len(parts[1]) <= 18 and store.cancel_order(actor.id, int(parts[1])):
                await query.answer("Заказ отменён")
                text, markup = order_summary(store, actor.id)
                await replace_screen(msg, text, markup)
            else:
                await query.answer("Отмена недоступна. Обновите список через /orders.")
            return
        choice = product_action(query.data or "")
        if choice is None:
            await query.answer("Откройте каталог заново через /start.")
            return
        verb, sku, count, source = choice
        item = CATALOG[sku]
        if verb == "pick":
            text, markup = confirm_card(sku, count, source)
            await query.answer()
            await replace_screen(msg, text, markup)
            return
        try:
            order = store.create_order(
                user_id=actor.id,
                username="",
                sku=sku,
                qty=count,
                provider="demo",
                checkout_id=f"tg{source}" if source else f"tg:{msg.message_id}",
            )
        except ValueError:
            await query.answer("Этот заказ уже оформлен. Новый заказ — через /start.")
            return
        number = order["order_id"]
        await query.answer(f"Заказ №{number} · {STATES[order['status']]}")
        receipt = (
            f"Заказ №{number} · {STATES[order['status']]}\n{item.title} × {count}\n"
            f"Сумма — {rub(order['amount_rub'])}\n\n"
            "Это демо. Оплата и доставка отключены.\nВаши заказы — /orders. Новый заказ — /start."
        )
        if msg.text != receipt:
            await replace_screen(msg, receipt)

    return router


async def run() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN or run the offline example: python -m src.demo")
    store = ShopStorage(Path("data/orders.db"))
    try:
        dispatcher = Dispatcher()
        dispatcher.include_router(make_router(store))
        async with Bot(token=token) as bot:
            await dispatcher.start_polling(bot, close_bot_session=False, handle_as_tasks=False)
    finally:
        store.close()


if __name__ == "__main__":
    asyncio.run(run())
