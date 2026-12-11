// Full account journey against the real stack (docker compose) with Mailpit catching the mail.
// Needs: `docker compose up -d --build`. Sends no research query, so no model is called.
// Each run registers one account, and sign-up is limited to 5 per hour per IP: a 6th run within
// the hour fails with 429. Wait, or clear the limit keys in Redis, before re-running.
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const MAILPIT = "http://127.0.0.1:8025/api/v1";

async function mailedLink(request: APIRequestContext, to: string, path: string): Promise<string> {
  let link = "";
  await expect.poll(async () => {
    const found = await (await request.get(`${MAILPIT}/search`, { params: { query: `to:${to}` } })).json();
    for (const m of found.messages ?? []) {
      const { Text } = await (await request.get(`${MAILPIT}/message/${m.ID}`)).json();
      link = Text.match(new RegExp(`https?://[^\\s]+/${path}#token=[^\\s]+`))?.[0] ?? link;
    }
    return link;
  }, { message: `no ${path} email for ${to}`, timeout: 20_000 }).not.toBe("");
  return link;
}

async function signIn(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("sign up, verify, sign in, reset password, delete account", async ({ page, request }) => {
  const email = `e2e-${Date.now()}@example.com`;
  const first = "first-password-123";
  const second = "second-password-456";

  await page.goto("/register");
  await page.getByLabel("Name").fill("E2E");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(first);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();

  await signIn(page, email, first);
  await expect(page.getByRole("alert")).toContainText("confirm your email");

  await page.goto(await mailedLink(request, email, "verify-email"));
  await expect(page.getByRole("status")).toContainText("Your email is confirmed");

  await signIn(page, email, first);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();

  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Send reset link" }).click();
  await expect(page.getByRole("status")).toBeVisible();

  await page.goto(await mailedLink(request, email, "reset-password"));
  await page.getByLabel("New password").fill(second);
  await page.getByLabel("Repeat password").fill(second);
  await page.getByRole("button", { name: "Save new password" }).click();
  await expect(page.getByRole("status")).toContainText("password is changed");

  await signIn(page, email, first);
  await expect(page.getByRole("alert")).toContainText("Invalid credentials");

  await signIn(page, email, second);
  await page.getByRole("button", { name: "Account settings" }).click();
  await page.getByLabel("Confirm with your password").fill(second);
  await page.getByLabel("I understand this cannot be undone.").check();
  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page).toHaveURL(/\/login$/);

  await signIn(page, email, second);
  await expect(page.getByRole("alert")).toContainText("Invalid credentials");
});
