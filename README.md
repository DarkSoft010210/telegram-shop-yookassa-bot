# «Смена» — магазин в Telegram

**[Открыть магазин](https://darksoft010210.github.io/telegram-shop-yookassa-bot/)** · [Попробовать Mini App](https://darksoft010210.github.io/telegram-shop-yookassa-bot/?mini=1&sku=brazil&qty=2) · [Код бота](src/bot.py) · [English](#english)

Покупатель выбирает сорт кофе и количество упаковок. У магазина появляется заказ с номером. Если Telegram доставит нажатие повторно, номер и сумма сохранятся. Клиент может посмотреть последние пять заказов и отменить свой заказ до оплаты.

[![Две упаковки кофе, повторная отправка и одна запись в журнале](docs/preview.png)](https://darksoft010210.github.io/telegram-shop-yookassa-bot/)

**Как проверить за минуту.** В [демо](https://darksoft010210.github.io/telegram-shop-yookassa-bot/) выберите две упаковки Кении, оформите заказ и нажмите «Повторить отправку». В CSV будет одна строка на 2 300 ₽. Отмените заказ и выгрузите файл снова. Сумма активных заказов станет нулевой, запись сохранится с отметкой `cancelled`.

Оба примера в обычном браузере работают без подключения к Telegram, базе бота и платёжному сервису. После обновления страницы тестовые заказы исчезают.

## Выбор в Mini App

Откройте [две упаковки Бразилии](https://darksoft010210.github.io/telegram-shop-yookassa-bot/?mini=1&sku=brazil&qty=2) и нажмите «Показать ответ бота». Появится сообщение на 1 780 ₽. Добавьте упаковку. Предыдущее подтверждение исчезнет. Запросите расчёт ещё раз и подтвердите заказ в демо. В журнале будет одна запись на 2 670 ₽.

В запущенном боте команда `/mini` показывает кнопку «Выбрать кофе» под полем ввода. Именно [кнопка клавиатуры Telegram](https://core.telegram.org/bots/webapps#keyboard-button-mini-apps) позволяет передать выбор методом `sendData`. Страница загружает клиентский скрипт Telegram только в режиме Mini App с параметрами запуска. Прямая ссылка открывает пример переписки.

Из приложения уходит только `{"sku":"brazil","qty":2}`. [Обработчик](src/storefront.py) проверяет поля, сорт и количество. Сумму бот берёт из своего каталога, покупателя определяет по отправителю в личном чате. Заказ появляется в SQLite только после нажатия «Оформить заказ» в чате. Повторная доставка того же сообщения сохраняет ключ оформления, даже если бот показал две карточки.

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

Для собственного размещения опубликуйте `docs/` по HTTPS и замените `MINI_URL` в [src/storefront.py](src/storefront.py), сохранив параметр `?mini=1`. При недоступности Mini App остаётся обычный каталог по команде `/catalog`.

## Что происходит при повторе

- Одна карточка заказа в личном чате соответствует одному ключу оформления. Уникальный индекс SQLite удерживает одну запись даже при одновременных запросах. Нельзя заменить товар или количество в уже оформленном заказе.
- Отмена проверяет владельца и статус одной операцией. Повторное подтверждение не возвращает отменённый заказ в работу.
- [Тест диалога](tests/test_bot.py) передаёт события через диспетчер aiogram с локальной заменой транспорта. [Тест параллельной обработки](tests/test_checkout.py) запускает четыре независимых подключения к SQLite.

## Проверка витрины

Для проверки модели выбора нужен Node.js 22+. Для браузерного сценария задайте `BROWSER_EXECUTABLE` с путём к локальному Chromium или установите браузер командой `python -m playwright install chromium`.

```bash
node --test tests/storefront.test.mjs
python -m pip install playwright
python tests/browser_flow.py
```

[Браузерный тест](tests/browser_flow.py) подменяет клиент Telegram локально, сверяет 30 сочетаний товара и количества с каталогом Python и проверяет повтор после сбоя. Флаг `--live` открывает публичную страницу с той же подменой. Проверка не требует токена и не отправляет сообщения. Работу в конкретном клиенте Telegram нужно проверить отдельно.

## Границы примера

В боте одна позиция на заказ и до десяти упаковок. [Модуль заказов](src/shop_engine.py) умеет подготовить пример тела запроса ЮKassa. Боевые платежи, проверка уведомлений провайдера и доставка не подключены. Функция `confirm_payment` используется в локальных тестах. Клиенту она недоступна.

## English

[Try the browser demo](https://darksoft010210.github.io/telegram-shop-yookassa-bot/) or run `python -m src.demo` offline. Pick a coffee, increase the quantity, place a test order and replay the submission. The CSV contains a single order. A cancellation keeps the audit row and removes the amount from the active total.

The [Mini App preview](https://darksoft010210.github.io/telegram-shop-yookassa-bot/?mini=1&sku=brazil&qty=2) shows the confirmation step without sending a message. In a private chat, `/mini` opens a reply-keyboard app. The bot takes the SKU and quantity, looks up the price and asks for confirmation before writing to SQLite. The replay key survives both duplicate taps and a second copy of the same service message. Browser tests use a local Telegram stand-in. No live payment gateway is connected.
