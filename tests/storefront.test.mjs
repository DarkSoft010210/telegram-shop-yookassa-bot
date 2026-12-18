import assert from "node:assert/strict";
import test from "node:test";
import store from "../docs/storefront.js";

const launch = "#tgWebAppVersion=8.0&tgWebAppPlatform=android";

test("the public page and browser preview do not load a Telegram client", () => {
  assert.equal(store.start("", launch).mode, "demo");
  assert.equal(store.start("?mini=1", "").mode, "preview");
  assert.equal(store.start("?mini=1", "#tgWebAppVersion=8.0").mode, "preview");
  assert.equal(store.start("?mini=1", launch.replace("android", "unknown")).mode, "preview");
  assert.equal(store.start("?mini=1", launch).mode, "telegram");
  assert.equal(store.client, null);
});

test("links preserve one product and count without copying other fields or a launch fragment", () => {
  for (const product of store.products) {
    for (let count = 1; count <= 10; count++) {
      const query = store.link("preview", product.sku, count);
      const state = store.start(query, "");
      assert.equal(state.mode, "preview");
      assert.equal(state.item, product);
      assert.equal(state.qty, count);
      assert.deepEqual(JSON.parse(store.encode(state.item.sku, state.qty)), { sku: product.sku, qty: count });
    }
  }
  const picked = store.start("?sku=drip&qty=2&price=0&user_id=1", launch);
  assert.equal(store.link("demo", picked.item.sku, picked.qty), "?sku=drip&qty=2");
});

test("malformed links cannot preload an unknown item or an invalid quantity", () => {
  assert.equal(store.start("?sku=bad&qty=10", "").qty, 1);
  assert.equal(store.start("?sku=bad", "").item.sku, "kenya");
  for (const qty of ["00", "01", "0", "11", "-1", "2.5", "1e1", "2%20"]) {
    assert.equal(store.start("?sku=drip&qty=" + qty, "").qty, 1);
  }
});

test("the outgoing selection contains neither customer data nor prices", () => {
  assert.equal(store.encode("kenya", 2), '{"sku":"kenya","qty":2}');
  for (const value of [true, null, "2", 0, 11, 1.5, Infinity, NaN]) {
    assert.throws(() => store.encode("brazil", value), RangeError);
  }
  assert.throws(() => store.encode("consult", 2), RangeError);
});
