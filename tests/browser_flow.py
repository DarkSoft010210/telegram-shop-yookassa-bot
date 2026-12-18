"""Check the real storefront against a local Telegram client stand-in. No bot token required."""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shop_engine import CATALOG  # noqa: E402
from src.storefront import MENU, MINI_URL, selection  # noqa: E402

LAUNCH = "#tgWebAppVersion=8.0&tgWebAppPlatform=android"
CLIENT = """
window.records = [];
window.Telegram = { WebApp: {
  platform: "android",
  ready() { window.records.push("ready"); },
  sendData(value) {
    if (window.failOnce) { window.failOnce = false; throw new Error("offline"); }
    window.records.push(value);
  }
}};
"""


def verify(browser, base, width):
    context = browser.new_context(viewport={"width": width, "height": 780}, reduced_motion="reduce")
    scripts, unexpected, errors = [], [], []
    missing = False

    def intercept(route):
        url = route.request.url
        if url.startswith("https://telegram.org/js/telegram-web-app.js"):
            scripts.append(url)
            if missing:
                route.abort()
            else:
                route.fulfill(content_type="text/javascript", body=CLIENT)
        elif url.startswith(base.rsplit("/", 1)[0] + "/") or url.startswith("blob:"):
            route.continue_()
        else:
            unexpected.append(url)
            route.abort()

    context.route("**/*", intercept)
    page = context.new_page()
    page.set_default_timeout(6000)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(base + "?sku=brazil&qty=2", timeout=25000)
    page.wait_for_selector("#order:enabled")
    assert page.inner_text("#amount") == "1 780 ₽"
    page.click("#switch")
    page.wait_for_selector("#chat")
    assert not scripts and page.is_hidden("#register")
    page.click("#order")
    assert page.inner_text("#chat-price") == "2 × 890 ₽ = 1 780 ₽"
    assert page.evaluate("document.activeElement.id") == "confirm"
    page.click("#more")
    assert page.is_hidden("#confirm")
    page.click("#order")
    page.keyboard.press("Enter")
    assert page.inner_text("#total") == "2 670 ₽"
    page.click("#retry")
    assert page.inner_text("#counter") == "1"
    assert not scripts
    page.goto(base + "?mini=1" + LAUNCH, timeout=25000)
    page.wait_for_selector(".telegram #order:enabled")
    assert page.is_hidden("#chat") and page.is_hidden("#register")
    assert page.evaluate("window.records") == ["ready"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for sku in MENU:
        page.click(f'[data-sku="{sku}"]')
        assert page.evaluate("product.title") == CATALOG[sku].title
        for qty in range(1, 11):
            if qty > 1:
                page.click("#more")
            amount = page.inner_text("#amount").replace(" ", "").removesuffix("₽")
            assert int(amount) == CATALOG[sku].price_rub * qty
            raw = page.evaluate("() => Storefront.encode(product.sku, quantity)")
            assert selection(raw) == (sku, qty)
        for _ in range(9):
            page.click("#less")
    assert page.evaluate("window.records") == ["ready"]
    page.click("#more")
    page.evaluate("window.failOnce = true")
    page.click("#order")
    assert "Повторите" in page.inner_text("#notice") and page.is_enabled("#order")
    page.evaluate("() => { const b=document.getElementById('order'); b.click(); b.click(); }")
    assert page.is_disabled("#order")
    assert page.evaluate("window.records") == ["ready", '{"sku":"drip","qty":2}']
    missing = True
    page.goto(base + "?mini=1&sku=kenya" + LAUNCH, timeout=25000)
    page.wait_for_selector("#switch")
    assert page.is_disabled("#order") and "/catalog" in page.inner_text("#notice")
    assert len(scripts) == 2 and not unexpected and not errors, (scripts, unexpected, errors)
    context.close()


if __name__ == "__main__":
    target = MINI_URL.split("?")[0] if "--live" in sys.argv else (ROOT / "docs" / "index.html").as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE"))
        for width in (390, 1366):
            verify(browser, target, width)
            print(f"{width}px: 30 prices, local confirmation, client failure, retry and single send passed")
        browser.close()
