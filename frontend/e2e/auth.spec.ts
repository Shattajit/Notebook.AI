import { expect, test } from "@playwright/test";
import { PASSWORD, register, uniqueEmail } from "./helpers";

test("unauthenticated visitors are sent to the sign-in page", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/notebooks/00000000-0000-0000-0000-000000000000");
  await expect(page).toHaveURL(/\/login$/);
});

test("registration shows field errors, then creates the account and signs in", async ({ page }) => {
  await page.goto("/register");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Enter your name")).toBeVisible();
  await expect(page.getByText("Enter your email")).toBeVisible();
  await expect(page.getByText(/Use at least 8 characters/)).toBeVisible();

  await page.getByLabel("Name").fill("Ada Lovelace");
  await page.getByLabel("Email").fill(uniqueEmail("ada"));
  await page.getByLabel("Password").fill("short");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(/Use at least 8 characters/).last()).toBeVisible();

  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Your notebooks" })).toBeVisible();
  await expect(page.getByTestId("user-name")).toHaveText("Ada Lovelace");
});

test("duplicate email is reported on the field", async ({ page, context }) => {
  const email = await register(page);
  await context.clearCookies();
  await page.goto("/register");
  await page.getByLabel("Name").fill("Again");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("An account with this email already exists")).toBeVisible();
});

test("sign out ends the session and protected pages redirect again", async ({ page }) => {
  await register(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
});

test("sign in works with the right password and fails clearly with the wrong one", async ({ page, context }) => {
  const email = await register(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("definitely-wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("form").getByRole("alert")).toContainText("Invalid email or password");
  await expect(page).toHaveURL(/\/login$/);

  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Your notebooks" })).toBeVisible();

  // The session survives a reload (HttpOnly cookie, not page state).
  await page.reload();
  await expect(page.getByRole("heading", { name: "Your notebooks" })).toBeVisible();
  const cookies = await context.cookies();
  expect(cookies.find((c) => c.name === "nb_session")?.httpOnly).toBe(true);
});
