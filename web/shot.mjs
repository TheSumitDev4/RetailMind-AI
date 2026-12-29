import { chromium } from "playwright";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
});
const page = await browser.newPage();
page.on("pageerror", (e) => console.log(String(e)));
await page.goto(process.env.BASE_URL || "http://127.0.0.1:8100/");
await page.waitForSelector(".kpi", { timeout: 10000 });
for (const width of [1440, 390]) {
  await page.setViewportSize({ width, height: 1020 });
  await page.waitForTimeout(650);
  await page.screenshot({
    path: "docs/" + (width > 600 ? "dashboard" : "mobile") + ".png",
  });
}
await browser.close();
