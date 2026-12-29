/** Simulate the two HTTPS origins locally, without a live ChatGPT account. */
import { chromium, expect } from "@playwright/test";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
});
const service = process.env.BASE_URL || "http://127.0.0.1:3000";
const host = "https://retailmind--3000--preview.chatgpt.site";
try {
  for (const origin of ["https://chatgpt.com", "https://outside.example"]) {
    const page = await browser.newPage();
    const errors = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    await page.route("**/*", async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.origin === origin)
        return route.fulfill({
          contentType: "text/html",
          body:
            '<iframe width="1100" height="800" src="' + host + '/"></iframe>',
        });
      if (url.origin !== host) return route.abort();
      const headers = await request.allHeaders();
      const response = await page.request.fetch(
        service + url.pathname + url.search,
        {
          method: request.method(),
          headers: { ...headers, host: url.host, "x-forwarded-proto": "https" },
          data: request.postDataBuffer() || undefined,
          maxRedirects: 0,
        },
      );
      return route.fulfill({ response });
    });
    await page.goto(origin);
    const frame = page.frameLocator("iframe");
    if (origin === "https://chatgpt.com") {
      await expect(
        frame.getByText("Revenue trend", { exact: true }),
      ).toBeVisible();
      const revenue = frame.locator(".kpi .amount").first();
      const before = await revenue.innerText();
      await frame.getByLabel("Store", { exact: true }).selectOption("Mumbai");
      await expect(revenue).toBeVisible();
      await expect(revenue).not.toHaveText(before);
      await frame.getByRole("button", { name: "Account" }).click();
      await frame.getByText("Sign out", { exact: true }).click();
      await expect(frame.getByText("Open demo workspace")).toBeVisible();
      await frame.getByText("Open demo workspace").click();
      await expect(
        frame.getByText("Revenue trend", { exact: true }),
      ).toBeVisible();
      console.log("Embedded dashboard, filter, logout and demo sign-in passed");
    } else {
      await expect.poll(() => errors.join(" ")).toContain("frame-ancestors");
      console.log("Untrusted embed blocked");
    }
    await page.close();
  }
} finally {
  await browser.close();
}
