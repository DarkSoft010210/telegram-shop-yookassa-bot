"use strict";

const { products, initial, client } = Storefront;
const byId = id => document.getElementById(id);
const rub = value => String(value).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " ₽";
const orders = new Map();
let product = initial.item;
let quantity = initial.qty;
let mode = initial.mode;
let telegram = null;
let sent = false;
let submitted = false;
const defaultNotice = byId("notice").textContent;
const actionLabels = {
  demo: "Оформить тестовый заказ",
  preview: "Показать ответ бота",
  telegram: "Передать выбор боту",
};

function showMode() {
  const demo = mode === "demo";
  const preview = mode === "preview";
  document.body.classList.toggle("telegram", mode === "telegram");
  byId("mode-label").textContent = demo ? "Демо магазина в Telegram" : preview ? "Демо Mini App" : "Выбор кофе";
  byId("register").hidden = !demo;
  byId("chat").hidden = !preview;
  byId("regular-help").hidden = !demo;
  byId("mini-help").hidden = !preview;
  byId("switch").textContent = demo ? "Посмотреть Mini App" : "Открыть обычное демо";
  byId("switch").hidden = mode === "telegram";
  byId("notice").textContent = demo ? defaultNotice : preview
    ? "Это пример. В Telegram ничего не отправится." : "Подключаемся к Telegram…";
}

function updateAmount() {
  submitted = false;
  byId("order").textContent = actionLabels[mode];
  byId("order").disabled = mode === "telegram" && (!telegram || sent);
  byId("switch").href = Storefront.link(mode === "demo" ? "preview" : "demo", product.sku, quantity);
  byId("chat-hint").hidden = false;
  byId("chat-draft").hidden = true;
  byId("qty").value = quantity;
  byId("less").disabled = quantity === 1;
  byId("more").disabled = quantity === 10;
  byId("amount").textContent = rub(product.price * quantity);
}

function choose(item) {
  product = item;
  for (const [id, value] of Object.entries({
    product: item.label, "pack-name": item.label, method: item.method, tasting: item.notes,
  })) byId(id).textContent = value;
  for (const color of ["pack", "sun", "hill", "studio"]) {
    document.querySelector(".picture").style.setProperty("--" + color, item[color]);
  }
  for (const button of byId("options").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.sku === item.sku));
  }
  updateAmount();
}

function element(tag, label, style) {
  const node = document.createElement(tag);
  node.textContent = label;
  if (style) node.className = style;
  return node;
}

function render(status) {
  let total = 0;
  const rows = byId("rows");
  rows.replaceChildren();
  for (const [id, row] of [...orders].reverse()) {
    const active = row.status === "pending";
    if (active) total += row.amount;
    const line = element("div", "", active ? "line" : "line cancelled");
    line.append(element("strong", "№" + id + " " + row.item.label + " × " + row.qty),
      element("span", rub(row.amount)));
    const meta = element("div", "", "line-meta");
    meta.append(element("span", active ? "Принят" : "Отменён"));
    if (active) {
      const cancel = element("button", "Отменить");
      cancel.setAttribute("aria-label", "Отменить заказ №" + id);
      cancel.onclick = () => {
        row.status = "cancelled";
        render("Заказ №" + id + " отменён. Он останется в журнале с отметкой об отмене.");
        byId("retry").focus({preventScroll: true});
      };
      meta.append(cancel);
    }
    rows.append(line, meta);
  }
  rows.scrollTop = 0;
  byId("total").textContent = rub(total);
  byId("counter").textContent = orders.size;
  byId("status").textContent = status;
  byId("switch").target = orders.size ? "_blank" : "_self";
  byId("switch").textContent = orders.size ? "Открыть Mini App в новой вкладке" : "Посмотреть Mini App";
  for (const id of ["retry", "export", "reset"]) byId(id).disabled = orders.size === 0;
}

function submit(id) {
  if (orders.has(id)) {
    render("Заказ №" + id + " уже в журнале. Повторная отправка не добавила строку и не изменила сумму.");
    return;
  }
  orders.set(id, { item: product, qty: quantity, amount: product.price * quantity, status: "pending" });
  render("Заказ №" + id + " принят. Повторите отправку, чтобы проверить защиту от дублей.");
}

for (const item of products) {
  const button = element("button", item.label);
  button.dataset.sku = item.sku;
  button.onclick = () => choose(item);
  byId("options").append(button);
}
byId("less").onclick = () => { quantity = Math.max(1, quantity - 1); updateAmount(); };
byId("more").onclick = () => { quantity = Math.min(10, quantity + 1); updateAmount(); };
byId("order").onclick = () => {
  if (mode === "telegram") {
    if (!telegram || sent) return;
    sent = true;
    byId("order").disabled = true;
    try {
      telegram.sendData(Storefront.encode(product.sku, quantity));
      byId("notice").textContent = "Проверьте сумму в чате с ботом. Заказ появится только после подтверждения.";
    } catch {
      sent = false;
      byId("order").disabled = false;
      byId("notice").textContent = "Не удалось передать выбор. Повторите попытку или откройте /catalog в чате.";
    }
    return;
  }
  if (mode === "preview") {
    byId("chat-hint").hidden = true;
    byId("chat-draft").hidden = false;
    byId("chat-item").textContent = product.title;
    byId("chat-price").textContent = quantity + " × " + rub(product.price) + " = " + rub(quantity * product.price);
    byId("confirm").focus({preventScroll: true});
    byId("chat").scrollIntoView({block: "nearest"});
    return;
  }
  if (submitted) {
    quantity = 1;
    updateAmount();
    byId("options").querySelector("[aria-pressed=true]").focus();
    return;
  }
  submit(orders.size + 1);
  submitted = true;
  byId("order").textContent = "Собрать новый заказ";
  byId("retry").focus({preventScroll: true});
  if (matchMedia("(max-width: 890px)").matches) {
    byId("register").scrollIntoView({block: "nearest"});
  }
};
byId("confirm").onclick = () => {
  if (mode !== "preview" || byId("chat-draft").hidden) return;
  mode = "demo";
  showMode();
  updateAmount();
  byId("order").click();
};
byId("retry").onclick = () => submit(orders.size);
byId("export").onclick = () => {
  const lines = ["id,user_id,username,sku,qty,amount_rub,provider,status"];
  for (const [id, row] of [...orders].reverse()) {
    lines.push([id, 42, "demo", row.item.sku, row.qty, row.amount, "demo", row.status].join(","));
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\ufeff" + lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }));
  link.download = "coffee-orders.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
const hint = byId("status").textContent;
byId("reset").onclick = () => {
  orders.clear();
  quantity = 1;
  choose(products[0]);
  render(hint);
  byId("options").querySelector("button").focus();
};
showMode();
choose(product);
if (client) {
  document.querySelector(".wordmark").removeAttribute("href");
  document.querySelector(".wordmark").removeAttribute("aria-label");
  client.then(app => {
    try {
      if (!app) throw new Error("Telegram is unavailable");
      app.ready();
      telegram = app;
      byId("notice").textContent = "Бот получит сорт и количество. Проверьте сумму и подтвердите заказ в чате. Оплата отключена.";
      updateAmount();
    } catch {
      byId("notice").textContent = "Не удалось открыть Telegram. Вернитесь в чат и выберите кофе через /catalog.";
      byId("switch").hidden = false;
    }
  });
}
