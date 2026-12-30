import { chromium, expect } from "@playwright/test";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
});
try {
  const p = await browser.newPage({ viewport: { width: 1360, height: 890 } });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("response", (r) => {
    if (r.status() >= 400 || r.url().includes("/api/")) errors.push(r.url());
  });
  p.setDefaultTimeout(10000);
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  const select = (name, value) =>
    p.getByLabel(name, { exact: true }).selectOption(value);
  const visible = (text) =>
    p.getByText(text, { exact: false }).first().waitFor();
  await p.goto("http://127.0.0.1:8125");
  await visible("Revenue trend");
  await select("Store", "New Delhi");
  await p.getByRole("button", { name: /Nov.*Nov/ }).click();
  await click("Last 90 days");
  await visible("Top products");
  await click("Export");
  const file = p.waitForEvent("download");
  await click("Daily metrics CSV");
  expect((await file).suggestedFilename()).toContain("New Delhi");
  await click("Demand forecast");
  await select("Store", "Pune");
  await select("Product", "RM-1001");
  await visible("Saved estimate");
  await select("Model", "XGBoost");
  await visible("Validation results");
  await click("Inventory");
  await select("Lead time", "30");
  await select("Review period", "7");
  await select("Service level", "99");
  await select("Store", "Mumbai");
  await visible("20 items");
  await click("Customers");
  await visible("Segment recommendations");
  await click("Operations");
  await select("Store", "New Delhi");
  await visible("unusual demand events");
  await click("Store segments");
  await visible("Silhouette score");
  await click("India prices");
  await select("Commodity", "Tomatoes");
  await visible("Tomatoes · ₹ per kg");
  await p.setViewportSize({ width: 375, height: 812 });
  await click("Open navigation");
  await click("Dashboard");
  await visible("Revenue trend");
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(376);
  expect(errors).toEqual([]);
  console.log(
    "Verified six reports, mobile navigation, CSV export and absence of API calls",
  );
} finally {
  await browser.close();
}
