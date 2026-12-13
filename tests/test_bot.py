"""Exercise aiogram routing with a local transport, including stale callbacks."""

import asyncio
from contextlib import closing
from unittest.mock import AsyncMock

from aiogram import Bot, Dispatcher
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage

from src.bot import make_router
from src.shop_engine import ShopStorage


def test_private_catalog_order_and_cancellation(tmp_path):
    async def conversation(shop):
        router = Dispatcher()
        router.include_router(make_router(shop))
        transport = AsyncMock(return_value=True)
        bot = Bot("100:OFFLINE", session=transport)
        update_id = 0

        async def send(value, *, actor=42, chat="private", message_id=100):
            nonlocal update_id
            update_id += 1
            sender = {"id": actor, "is_bot": False, "first_name": "Test"}
            message = {
                "message_id": message_id,
                "date": 1710000000,
                "from": sender,
                "chat": {"id": actor, "type": chat},
                "text": value,
            }
            update = {"update_id": update_id}
            if value.startswith("/"):
                update["message"] = message
            else:
                update["callback_query"] = {
                    "id": str(update_id),
                    "chat_instance": "offline",
                    "from": sender,
                    "message": message,
                    "data": value,
                }
            transport.reset_mock()
            await router.feed_raw_update(bot, update)
            return [call.args[1] for call in transport.await_args_list]

        assert not await send("/start", chat="group")
        (menu,) = await send("/start")
        assert isinstance(menu, SendMessage)
        select = menu.reply_markup.inline_keyboard[0][0].callback_data
        ack, product = await send(select)
        assert isinstance(ack, AnswerCallbackQuery) and isinstance(product, EditMessageText)
        _, two = await send(product.reply_markup.inline_keyboard[0][0].callback_data)
        assert "2 300 ₽" in two.text
        checkout = two.reply_markup.inline_keyboard[1][0].callback_data
        for _ in range(2):
            ack, receipt = await send(checkout)
            assert "№1" in ack.text and "2 300 ₽" in receipt.text
        assert len(shop.recent_orders(42)) == 1
        assert "уже оформлен" in (await send("buy:drip:2"))[0].text
        assert "пока нет" in (await send("/orders", actor=43))[0].text
        assert "недоступна" in (await send("cancel:1", actor=43))[0].text
        (orders,) = await send("/orders")
        cancel = orders.reply_markup.inline_keyboard[0][0].callback_data
        _, updated = await send(cancel)
        assert "отменён" in updated.text and updated.reply_markup is None
        assert "отменён" in (await send(checkout))[0].text
        assert "личный чат" in (await send("buy:kenya:2", chat="group"))[0].text
        for invalid in ("buy:kenya:99", "buy:bad:1", "pick:kenya:0", "cancel:Ⅲ", "unknown"):
            assert "/start" in (await send(invalid))[0].text
        assert len(shop.recent_orders(42)) == 1

    with closing(ShopStorage(tmp_path / "shop.db")) as shop:
        asyncio.run(conversation(shop))
