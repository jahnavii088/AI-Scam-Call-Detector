import { test, expect } from "@playwright/test";
test("public page and mobile layout", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Hear beyond/ }),
  ).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "test-results/landing.png" });
  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
  }
});
test("private analysis from registration to deletion", async ({ page }) => {
  page.on("pageerror", (e) => console.log(e));
  const click = async (name: string) =>
    page.getByText(name, { exact: true }).first().click();
  await page.goto("/");
  await click("Sign up");
  await page.getByLabel("Full name").fill("Rowan");
  await page
    .getByLabel("Email address")
    .fill("test" + Date.now() + "@example.com");
  for (const field of await page.locator("input[type=password]").all())
    await field.fill("test-pass-" + new Date().getFullYear());
  await click("Sign up");
  await expect(page.getByText("Upload audio", { exact: true })).toBeVisible();
  await page.screenshot({ path: "test-results/dashboard.png" });
  await click("Upload audio");
  const input = page.locator("input[type=file]");
  await input.setInputFiles({
    name: "bad.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("bad"),
  });
  await expect(page.getByRole("alert")).toBeVisible();
  await input.setInputFiles("public/example.wav");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await click("Start AI analysis");
  await expect(page.getByText("Call analysis report")).toBeVisible({
    timeout: 140000,
  });
  await expect(page.getByText("High risk", { exact: true })).toBeVisible();
  await page.screenshot({ path: "test-results/report.png", fullPage: true });
  const download = page.waitForEvent("download");
  await click("Download PDF");
  expect(await (await download).failure()).toBeNull();
  await click("Back to history");
  await page.getByLabel("Search").fill("other");
  await expect(page.getByText(/No matching/)).toBeVisible();
  await page.getByLabel("Search").fill("example");
  await click("View report");
  await page.setViewportSize({ width: 390, height: 850 });
  await expect(page.getByText("Transcript evidence")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await click("Privacy & settings");
  page.on("dialog", (dialog) => dialog.accept());
  await click("Delete account");
  await expect(page.getByText("Sign up")).toBeVisible();
});

test("profile, preferences, password change and sign-in", async ({ page }) => {
  const email = "settings" + Date.now() + "@example.com";
  const initial = crypto.randomUUID(),
    changed = crypto.randomUUID();
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const input = (name: string) => page.locator('input[name="' + name + '"]');
  await page.goto("/register");
  await input("full_name").fill("Review");
  await input("email").fill(email);
  await input("password").fill(initial);
  await input("confirm").fill(initial);
  await button("Sign up").click();
  await page.getByText("Privacy & settings", { exact: true }).click();
  await input("full_name").fill("Reviewer");
  await button("Save profile").click();
  await expect(page.getByText("Changes saved.")).toBeVisible();
  await input("retain_audio").check();
  await input("retain_reports").uncheck();
  const save = page.waitForResponse(
    (r) => r.url().endsWith("/settings") && r.request().method() === "PATCH",
  );
  await button("Save preferences").click();
  expect((await save).ok()).toBeTruthy();
  await input("current_password").fill(initial);
  await input("password").fill(changed);
  await input("confirm").fill(changed);
  await button("Change password").click();
  await expect(input("password")).toHaveValue("");
  await button("Sign out").click();
  await page.getByText("Sign in", { exact: true }).click();
  await input("email").fill(email);
  await input("password").fill(changed);
  await button("Sign in").click();
  await expect(page.getByText(/Welcome back, Reviewer/)).toBeVisible();
  await page.getByText("Privacy & settings", { exact: true }).click();
  await expect(input("retain_audio")).toBeChecked();
  await expect(input("retain_reports")).not.toBeChecked();
  page.on("dialog", (d) => d.accept());
  await button("Delete account").click();
  await expect(page.getByText("Sign up")).toBeVisible();
});
