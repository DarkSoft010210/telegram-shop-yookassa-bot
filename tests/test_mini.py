"""Exercise a Telegram reply-keyboard Mini App without connecting a Telegram account."""

import asyncio
import csv
from contextlib import closing
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot, Dispatcher
from aiogram.methods import SendMessage
from aiogram.types import ReplyKeyboardMarkup

from src.bot import make_router
from src.shop_engine import ShopStorage
from src.storefront import MINI_URL, product_action, selection


@pytest.mark.parametrize("raw", [
    "not json", "null", "[]", "{}", '{"sku":"kenya"}',
    '{"sku":"brazil","qty":0}', '{"sku":"drip","qty":11}',
    '{"sku":"drip","qty":true}', '{"sku":"drip","qty":"2"}',
    '{"sku":"drip","qty":1.0}', '{"sku":"consult","qty":1}',
    '{"sku":"brazil","qty":1,"price":0}', '{"sku":"drip","qty":1,"user_id":42}',
    '{"sku":"kenya","qty":1,"qty":2}', '{"sku":[],"qty":1}',
    " " * 160 + '{"sku":"kenya","qty":1}',
])
def test_bad_selection_is_rejected(raw):
    with pytest.raises(ValueError):
        selection(raw)


def test_card_origin_format_and_bounds():
    assert selection('{"qty":10,"sku":"drip"}') == ("drip", 10)
    assert product_action("pick:drip:10:m25") == ("pick", "drip", 10, ":m25")
    assert product_action("buy:kenya:1") == ("buy", "kenya", 1, "")
    for suffix in (":m", ":m0", ":m-1", ":42", ":m٠١", ":m1:2", ":m" + 19 * "1"):
        assert product_action("buy:kenya:1" + suffix) is None


def test_private_keyboard_confirmation_and_duplicate_delivery(tmp_path):
    async def conversation(shop):
        dispatcher = Dispatcher()
        dispatcher.include_router(make_router(shop))
        transport = AsyncMock(return_value=True)
        bot = Bot("100:OFFLINE", session=transport)
        sender = {"id": 42, "first_name": "Test", "is_bot": False}
        seq = 0

        async def send(message_id, *, chat="private", chat_id=42, data=None, callback=None):
            nonlocal seq
            seq += 1
            base = {
                "message_id": message_id, "date": 1710000000, "from": sender,
                "chat": {"id": chat_id, "type": chat},
            }
            update = {"update_id": seq}
            if callback is not None:
                update["callback_query"] = {
                    "message": base, "id": str(seq), "chat_instance": "offline",
                    "from": sender, "data": callback,
                }
            elif data is not None:
                update["message"] = {**base, "web_app_data": {"data": data, "button_text": "anything"}}
            else:
                update["message"] = {**base, "text": "/mini"}
            transport.reset_mock()
            await dispatcher.feed_raw_update(bot, update)
            return [call.args[1] for call in transport.await_args_list]

        assert not await send(1, chat="group")
        (start,) = await send(1)
        assert isinstance(start, SendMessage) and isinstance(start.reply_markup, ReplyKeyboardMarkup)
        assert start.reply_markup.keyboard[0][0].web_app.url == MINI_URL
        assert MINI_URL.startswith("https://") and MINI_URL.endswith("/?mini=1")
        raw = '{"sku":"brazil","qty":2}'
        assert not await send(5, chat="group", data=raw)
        assert not await send(5, chat_id=99, data=raw)
        sender["is_bot"] = True
        assert not await send(5, data=raw)
        sender["is_bot"] = False
        assert not await send(0, data=raw)
        invalid, = await send(5, data='{"sku":"drip","qty":2,"price":1}')
        assert "/mini" in invalid.text and invalid.reply_markup is None
        first, = await send(6, data=raw)
        repeated, = await send(6, data=raw)
        assert first.text == repeated.text and "1 780 ₽" in first.text
        assert not shop.recent_orders(42)
        more = first.reply_markup.inline_keyboard[0][1].callback_data
        _, edited = await send(7, callback=more)
        assert "2 670 ₽" in edited.text
        assert not shop.recent_orders(42)
        checkout = edited.reply_markup.inline_keyboard[1][0].callback_data
        for message_id in (7, 7, 8):
            reply, receipt = await send(message_id, callback=checkout)
            assert "№1" in reply.text and "2 670 ₽" in receipt.text
        stale = repeated.reply_markup.inline_keyboard[1][0].callback_data
        assert "уже оформлен" in (await send(8, callback=stale))[0].text
        (order,) = shop.recent_orders(42)
        assert (order["sku"], order["qty"], order["status"]) == ("brazil", 3, "pending")
        path = shop.export_orders_csv(tmp_path / "mini-orders.csv")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            row, = csv.DictReader(stream)
        assert (row["amount_rub"], row["provider"]) == ("2670", "demo")
        new, = await send(9, data=raw)
        await send(10, callback=new.reply_markup.inline_keyboard[1][0].callback_data)
        assert len(shop.recent_orders(42)) == 2

    with closing(ShopStorage(tmp_path / "demo.db")) as shop:
        asyncio.run(conversation(shop))
