import { chromium, expect } from "@playwright/test";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
});
const page = await browser.newPage({ viewport: { width: 1440, height: 980 } });
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.setDefaultTimeout(30000);
const btn = (name) => page.getByRole("button", { name, exact: true });
const click = (name) => btn(name).click();
const visible = async (text) => {
  await page.getByText(text, { exact: false }).first().waitFor();
  console.log("OK", text);
};
const choose = (label, value) =>
  page.getByLabel(label, { exact: true }).selectOption(value);
try {
  await page.goto(process.env.BASE_URL || "http://127.0.0.1:8100");
  await visible("Revenue trend");
  await choose("Store", "Mumbai");
  await page.waitForSelector(".kpi");
  await choose("Granularity", "Weekly");
  await click("Previous period");
  await click("View all");
  await choose("Category", "Electronics");
  await click("Close");
  await page.getByRole("button", { name: /Nov.*Nov/ }).click();
  await click("Last 7 days");
  await click("Export");
  const save = page.waitForEvent("download");
  await click("Daily metrics CSV");
  expect((await save).suggestedFilename()).toContain("Mumbai");
  await click("Demand forecast");
  await visible("Validation results");
  await choose("Product", "RM-1001");
  await visible("On-demand estimate");
  await choose("Model", "XGBoost");
  await page.waitForTimeout(450);
  await page.screenshot({ path: "docs/forecast.png" });
  await click("Inventory");
  await visible("Reorder simulator");
  await choose("Service level", "99");
  await choose("Status", "Overstock");
  await visible("units recommended");
  await click("Reset assumptions");
  await click("Operations");
  await visible("unusual demand events");
  await choose("Direction", "Spike");
  await click("Store segments");
  await visible("Silhouette score");
  await click("Product segments");
  await visible("Demand CV");
  await click("Warehouses");
  await visible("Warehouse utilisation");
  await click("Demand alerts");
  await choose("Direction", "");
  await page
    .locator(".recharts-bar-rectangle")
    .first()
    .waitFor({ state: "attached" });
  await page.waitForTimeout(400);
  await page.screenshot({ path: "docs/operations.png" });
  await click("Customers");
  await visible("Segment recommendations");
  await visible("Historical validation");
  await click("India prices");
  await visible("Rice · ₹ per kg");
  await choose("Commodity", "Tomatoes");
  await visible("Tomatoes · ₹ per kg");
  await choose("Price history", "6");
  const exportPrices = page.waitForEvent("download");
  await click("Export prices");
  expect((await exportPrices).suggestedFilename()).toContain("Tomatoes");
  await page.locator("nav").getByText("AI analyst").click();
  await visible("Gemini is disabled");
  await choose("Report store", "Mumbai");
  await choose("Group report by", "category");
  await choose("Report metric", "profit");
  await click("Run local report");
  await visible("Profit INR");
  await expect(page.getByText("AI-generated recommendation")).toHaveCount(0);
  const report = page.waitForEvent("download");
  await click("Export report");
  expect((await report).suggestedFilename()).toBe("analyst-report.json");
  await click("Model monitoring");
  await visible("Training history");
  await click("Data imports");
  await click("Details");
  await click("Close");
  await click("Search workspace");
  await page.getByLabel("Search pages").fill("dashboard");
  await page.keyboard.press("Enter");
  await visible("Revenue trend");
  await click("Inventory alerts");
  await click("Review inventory");
  await visible("Reorder simulator");
  if (process.env.ADMIN_PASSWORD) {
    await click("Account");
    await click("Sign out");
    await page.getByLabel("Username").fill("admin");
    await page.getByLabel("Password").fill(process.env.ADMIN_PASSWORD);
    await click("Sign in");
    await click("Administration");
    await visible("Audit log");
    await click("New analyst");
    await click("Close");
    await click("Model monitoring");
    await click("Retrain model");
    await click("Close");
  }
  for (const width of [375, 768, 1140, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const key of [
      "dashboard",
      "forecast",
      "inventory",
      "operations",
      "customers",
      "markets",
      "models",
      "imports",
      "analyst",
    ]) {
      await page.evaluate((k) => {
        location.hash = k;
      }, key);
      await page.waitForTimeout(150);
      await page
        .locator('main [role="status"][aria-label="Loading"]')
        .first()
        .waitFor({ state: "hidden" });
      await expect(page.locator("main [role=alert]"), key).toHaveCount(0);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
        key,
      ).toBeLessThanOrEqual(width + 1);
    }
    console.log("Checked width", width);
  }
  expect(errors).toEqual([]);
} finally {
  await browser.close();
}
