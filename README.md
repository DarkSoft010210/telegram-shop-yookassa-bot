# «Смена» — магазин в Telegram

**[Открыть демо в браузере](https://darksoft010210.github.io/telegram-shop-yookassa-bot/)** · [Код бота](src/bot.py) · [Что проверяют тесты](tests/test_checkout.py) · [English](#english)

Покупатель выбирает сорт кофе и количество упаковок. У магазина появляется заказ с номером. Если Telegram доставит нажатие повторно, номер и сумма сохранятся. Клиент может посмотреть последние пять заказов и отменить свой заказ до оплаты.

[![Две упаковки кофе, повторная отправка и одна запись в журнале](docs/preview.png)](https://darksoft010210.github.io/telegram-shop-yookassa-bot/)

**Как проверить за минуту.** В [демо](https://darksoft010210.github.io/telegram-shop-yookassa-bot/) выберите две упаковки Кении, оформите заказ и нажмите «Повторить отправку». В CSV будет одна строка на 2 300 ₽. Отмените заказ и выгрузите файл снова. Сумма активных заказов станет нулевой, запись сохранится с отметкой `cancelled`.

Страница на GitHub Pages воспроизводит сценарий в браузере. В ней нет подключения к Telegram, базе бота или платёжному сервису. После обновления страницы демонстрационные данные исчезают.

## Автономный запуск

Из корня проекта с Python 3.11+ можно запустить пример без токена и установки библиотек.

```bash
python -m src.demo
```

Команда создаёт временную базу SQLite, дважды оформляет один заказ, дважды имитирует подтверждение оплаты и печатает CSV. Обе попытки оформления вернут номер 1. Первое подтверждение вернёт `marked_paid`, второе — `already_paid`. Временные файлы удаляются при выходе.

## Бот на aiogram 3

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q
```

Укажите `TELEGRAM_BOT_TOKEN` в окружении процесса тестового бота и выполните `python -m src.bot`. Запустится опрос Telegram. В личном чате откройте /start, выберите позицию и количество. Команда /orders показывает заказы отправителя. Бот игнорирует команды из групп.

База `data/orders.db` содержит идентификаторы Telegram. Храните её и отчёты вне публичного доступа. Для локальной выгрузки заказов после первого запуска бота используйте `python -m src.report data/report.csv`. Команда не перезаписывает существующий файл.

## Что происходит при повторе

- Одна карточка заказа в личном чате соответствует одному ключу оформления. Уникальный индекс SQLite удерживает одну запись даже при одновременных запросах. Нельзя заменить товар или количество в уже оформленном заказе.
- Отмена проверяет владельца и статус одной операцией. Повторное подтверждение не возвращает отменённый заказ в работу.
- [Тест диалога](tests/test_bot.py) передаёт события через диспетчер aiogram с локальной заменой транспорта. [Тест параллельной обработки](tests/test_checkout.py) запускает четыре независимых подключения к SQLite.

## Границы примера

В боте одна позиция на заказ и до десяти упаковок. [Модуль заказов](src/shop_engine.py) умеет подготовить пример тела запроса ЮKassa. Боевые платежи, проверка уведомлений провайдера и доставка не подключены. Функция `confirm_payment` используется в локальных тестах. Клиенту она недоступна.

## English

[Try the browser demo](https://darksoft010210.github.io/telegram-shop-yookassa-bot/) or run `python -m src.demo` offline. Pick a coffee, increase the quantity, place a test order and replay the submission. The CSV contains a single order. A cancellation keeps the audit row and removes the amount from the active total.

The Python bot runs in private Telegram chats with aiogram 3 and SQLite. A unique checkout key handles duplicate taps across restarts. Automated tests cover concurrent submissions, cancellation ownership and payment simulation. The browser preview uses in-memory sample data. No live payment gateway is connected.
