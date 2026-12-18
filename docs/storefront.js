"use strict";

// Only a Mini App opened from the bot keyboard needs the Telegram client SDK.
const Storefront = (() => {
  const products = [
    { sku: "kenya", label: "Кения", title: "Кения, фильтр, 250 г", price: 1150, pack: "#ffcc50", sun: "#e35e49",
      hill: "#6a937a", studio: "#dcece3", method: "Для фильтра, 250 г",
      notes: "Чёрная смородина, красный апельсин и лёгкая кислинка." },
    { sku: "brazil", label: "Бразилия", title: "Бразилия, эспрессо, 250 г", price: 890, pack: "#f4a785", sun: "#e18b2e",
      hill: "#b2573b", studio: "#eddcd0", method: "Для эспрессо, 250 г",
      notes: "Молочный шоколад, жареный фундук и карамель." },
    { sku: "drip", label: "Дрипы", title: "Дрип-пакеты, 10 шт.", price: 740, pack: "#8ecbd1", sun: "#ef8f46",
      hill: "#547ca5", studio: "#d7e8ef", method: "10 дрип-пакетов",
      notes: "Персик и бергамот. Для одной чашки достаточно горячей воды." },
  ];

  function fields(sku, qty) {
    if (!products.some(p => p.sku === sku) || !Number.isInteger(qty) || qty < 1 || qty > 10) {
      throw new RangeError("Invalid coffee selection");
    }
    return { sku, qty };
  }

  function encode(sku, qty) {
    return JSON.stringify(fields(sku, qty));
  }

  function start(search, hash) {
    const params = new URLSearchParams(search);
    const launch = new URLSearchParams(hash.replace(/^#/, ""));
    const mini = params.get("mini") === "1";
    const platform = launch.get("tgWebAppPlatform");
    const keyboard = platform && platform !== "unknown" && launch.get("tgWebAppVersion");
    const item = products.find(p => p.sku === params.get("sku"));
    const count = params.get("qty");
    return {
      mode: mini ? (keyboard ? "telegram" : "preview") : "demo",
      item: item || products[0],
      qty: item && /^([1-9]|10)$/.test(count) ? Number(count) : 1,
    };
  }

  function link(mode, sku, qty) {
    const query = new URLSearchParams(fields(sku, qty));
    if (mode === "preview") query.set("mini", "1");
    return "?" + query;
  }

  function loadClient() {
    return new Promise(resolve => {
      const script = document.createElement("script");
      const timeout = setTimeout(() => resolve(null), 8000);
      script.src = "https://telegram.org/js/telegram-web-app.js?65";
      script.referrerPolicy = "no-referrer";
      script.onload = () => {
        clearTimeout(timeout);
        const app = window.Telegram?.WebApp;
        resolve(app?.platform && app.platform !== "unknown" && typeof app.sendData === "function" ? app : null);
      };
      script.onerror = () => { clearTimeout(timeout); resolve(null); };
      document.head.append(script);
    });
  }

  const initial = typeof window === "undefined" ? null : start(location.search, location.hash);
  const client = initial?.mode === "telegram" ? loadClient() : null;
  return { products, encode, start, link, initial, client };
})();

if (typeof module !== "undefined") module.exports = Storefront;
