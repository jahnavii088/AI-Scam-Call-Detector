import { chromium } from "@playwright/test";
const browser = await chromium.launch({ channel: "chrome" });
const size = { width: 1440, height: 960 };
const page = await browser.newPage({
  viewport: size,
  recordVideo: { dir: "test-results", size },
});
const wait = (ms) => page.waitForTimeout(ms);
const click = async (t) => {
  await page.getByText(t, { exact: true }).first().click();
  await wait(1200);
};
await page.goto("http://localhost:5177/");
await wait(2600);
await click("Sign up");
await page.getByLabel("Full name").fill("Rowan");
await page
  .getByLabel("Email address")
  .fill("demo" + Date.now() + "@example.com");
const pass = crypto.randomUUID();
for (const field of await page.locator("input[type=password]").all())
  await field.fill(pass);
await click("Sign up");
await click("Privacy & settings");
await page.getByLabel(/Keep audio/).check();
await click("Save preferences");
await click("Analyze a call");
await page.locator("input[type=file]").setInputFiles("public/example.wav");
await page
  .getByLabel("Call description (optional)")
  .fill("Synthetic example · password request");
await page.getByRole("checkbox").check();
await wait(1200);
await page.getByRole("button", { name: "Play", exact: true }).click();
await wait(2700);
await click("Start AI analysis");
await page.getByText("Call analysis report").waitFor({ timeout: 120000 });
await wait(3600);
await page.mouse.wheel(0, 570);
await wait(1500);
await page
  .getByText(/00:0\d –/)
  .last()
  .click();
await wait(2800);
await click("All acoustic features");
await page.mouse.wheel(0, 650);
await wait(3000);
await click("Back to history");
await click("Overview");
await wait(2100);
await click("Privacy & settings");
page.on("dialog", (d) => d.accept());
await click("Delete account");
await page.close();
await page.video().saveAs("../docs/demo.webm");
await browser.close();
