"use strict";

// Keep the browser example separate from the real Telegram transport.
const products = [
  { sku: "kenya", label: "Кения", price: 1150, pack: "#ffcc50", sun: "#e35e49",
    hill: "#6a937a", studio: "#dcece3", method: "Для фильтра, 250 г",
    notes: "Чёрная смородина, красный апельсин и лёгкая кислинка." },
  { sku: "brazil", label: "Бразилия", price: 890, pack: "#f4a785", sun: "#e18b2e",
    hill: "#b2573b", studio: "#eddcd0", method: "Для эспрессо, 250 г",
    notes: "Молочный шоколад, жареный фундук и карамель." },
  { sku: "drip", label: "Дрипы", price: 740, pack: "#8ecbd1", sun: "#ef8f46",
    hill: "#547ca5", studio: "#d7e8ef", method: "10 дрип-пакетов",
    notes: "Персик и бергамот. Для одной чашки достаточно горячей воды." },
];
const byId = id => document.getElementById(id);
const rub = value => String(value).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " ₽";
const orders = new Map();
let product = products[0];
let quantity = 1;
let submitted = false;

function updateAmount() {
  submitted = false;
  byId("order").textContent = "Оформить тестовый заказ";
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
    document.querySelector("aside").scrollIntoView({block: "nearest"});
  }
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
choose(product);
