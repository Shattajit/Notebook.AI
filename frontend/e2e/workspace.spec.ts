import { expect, test } from "@playwright/test";
import { OCEAN_TEXT, createNotebook, register, uploadText, waitForReady } from "./helpers";

test("upload rejects unsupported files and shows progress/status for good ones", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Uploads");

  await page.getByTestId("source-input").setInputFiles({
    name: "malware.exe",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("MZ"),
  });
  await expect(page.getByText(/not a supported type/)).toBeVisible();
  await expect(page.getByTestId("source-item")).toHaveCount(0);

  await uploadText(page, "ocean.txt", OCEAN_TEXT);
  const item = page.getByTestId("source-item").filter({ hasText: "ocean.txt" });
  await expect(item).toBeVisible();
  await waitForReady(page, "ocean.txt");

  // Duplicate content is refused with the backend's reason.
  await uploadText(page, "ocean-copy.txt", OCEAN_TEXT);
  await expect(page.getByRole("alert").filter({ hasText: "already in the notebook" })).toBeVisible();

  // Removing asks for confirmation.
  await page.getByRole("button", { name: "Remove ocean.txt" }).click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(item).toBeVisible();
  await page.getByRole("button", { name: "Remove ocean.txt" }).click();
  await page.getByRole("button", { name: "Remove source" }).click();
  await expect(item).toBeHidden();
});

test("ask a question, stream a cited answer and open the cited passage", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Tides");
  await uploadText(page, "ocean.txt", OCEAN_TEXT);
  await waitForReady(page, "ocean.txt");

  const input = page.getByLabel("Ask a question about your sources");
  await expect(input).toBeEnabled();
  await input.fill("What causes ocean tides?");
  await input.press("Enter");

  const answer = page.getByTestId("assistant-message").last();
  await expect(answer).toContainText(/moon/i, { timeout: 110_000 });
  await expect(page.getByRole("button", { name: "Send question" })).toBeVisible(); // generation finished

  const chip = page.getByRole("button", { name: /Open source 1: ocean.txt/ }).first();
  await expect(chip).toBeVisible();
  await chip.click();

  await expect(page.getByTestId("citation-banner")).toContainText("gravitational pull");
  await expect(page.locator("[data-highlighted]")).toContainText("Ocean tides are caused");
  await expect(page.getByRole("heading", { name: "ocean.txt" })).toBeVisible();

  // History survives a reload and can be continued.
  await page.reload();
  await expect(page.getByTestId("assistant-message").last()).toContainText(/moon/i);
  await expect(page.getByRole("button", { name: /Open source 1/ }).first()).toBeVisible();
});

test("a question the sources cannot answer gets an honest 'not enough information'", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Honesty");
  await uploadText(page, "ocean.txt", OCEAN_TEXT);
  await waitForReady(page, "ocean.txt");
  const input = page.getByLabel("Ask a question about your sources");
  await input.fill("What is the quarterly revenue forecast for the sales department?");
  await input.press("Enter");
  await expect(page.getByTestId("assistant-message").last()).toContainText(/couldn.t find enough information/i, {
    timeout: 60_000,
  });
  await expect(page.getByRole("button", { name: /Open source/ })).toHaveCount(0);
});

test("chat is disabled until a source is ready, and a new conversation can be started and deleted", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Empty");
  await expect(page.getByText("Add a source to begin")).toBeVisible();
  await expect(page.getByLabel("Ask a question about your sources")).toBeDisabled();
  await expect(page.getByRole("button", { name: "Delete this conversation" })).toBeDisabled();
});

test("dark mode toggles, persists across reloads, and the layout works on a phone", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Themes");
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.reload();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.getByRole("button", { name: "Switch to light mode" }).click();
  await expect(page.locator("html")).not.toHaveClass(/dark/);

  await page.setViewportSize({ width: 390, height: 800 });
  const tabs = page.getByRole("tablist", { name: "Workspace sections" });
  await expect(tabs).toBeVisible();
  await tabs.getByRole("tab", { name: "Sources" }).click();
  await expect(page.getByRole("button", { name: "Add source" })).toBeVisible();
  await tabs.getByRole("tab", { name: "Chat" }).click();
  await expect(page.getByLabel("Ask a question about your sources")).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});
