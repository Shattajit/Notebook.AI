import { expect, test } from "@playwright/test";
import { EARTH_PAGES, createNotebook, makePdf, register, waitForReady } from "./helpers";

test("PDF citations open the original at the cited page", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Earth");
  await page.getByTestId("source-input").setInputFiles({
    name: "earth.pdf",
    mimeType: "application/pdf",
    buffer: makePdf(EARTH_PAGES),
  });
  await waitForReady(page, "earth.pdf");
  await expect(page.getByText("2 pages")).toBeVisible();

  const input = page.getByLabel("Ask a question about your sources");
  await input.fill("What are glaciers and what do they store?");
  await input.press("Enter");
  await expect(page.getByTestId("assistant-message").last()).toContainText(/ice|glacier/i, { timeout: 110_000 });
  await expect(page.getByRole("button", { name: "Send question" })).toBeVisible();

  await page.getByRole("button", { name: /Open source 1: earth.pdf, page 2/ }).first().click();
  await expect(page.getByTestId("citation-banner")).toContainText("page 2");
  await expect(page.locator("iframe[title='earth.pdf (original)']")).toHaveAttribute("src", /#page=2$/);
  await page.getByRole("tab", { name: "Text" }).click();
  await expect(page.locator("[data-highlighted]")).toContainText("Glaciers are slow moving rivers");
});

test("a file just under the size limit uploads through the proxy", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Big file");
  const pdf = makePdf(["A large but valid document about volcanoes and lava flows."]);
  const padding = Buffer.alloc(9.6 * 1024 * 1024, "%"); // trailing comment bytes after %%EOF
  await page.getByTestId("source-input").setInputFiles({
    name: "big.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.concat([pdf, padding]),
  });
  await waitForReady(page, "big.pdf");
});

test("stopping a generation marks the answer as interrupted and re-enables the composer", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Stop");
  await page.getByTestId("source-input").setInputFiles({
    name: "notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(
      "Volcanoes form where magma reaches the surface. ".repeat(30) +
        "Eruptions can be explosive or effusive depending on gas content and magma viscosity. ".repeat(10),
    ),
  });
  await waitForReady(page, "notes.txt");
  const input = page.getByLabel("Ask a question about your sources");
  await input.fill("Explain in great detail how volcanoes form and erupt.");
  await input.press("Enter");
  await page.getByRole("button", { name: "Stop generating" }).click();
  await expect(page.getByRole("button", { name: "Send question" })).toBeVisible({ timeout: 15_000 });
  await expect(input).toBeEnabled();
  await expect(page.getByText(/interrupted/i).first()).toBeVisible();
});

test("follow-up questions continue the same conversation and survive reload", async ({ page }) => {
  await register(page);
  await createNotebook(page, "Follow up");
  await page.getByTestId("source-input").setInputFiles({
    name: "ocean.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(
      "Ocean tides are caused mainly by the gravitational pull of the moon. The sun also influences tides, but less than the moon.",
    ),
  });
  await waitForReady(page, "ocean.txt");
  const input = page.getByLabel("Ask a question about your sources");
  const questions = ["What causes ocean tides?", "Does the sun influence ocean tides too?"];
  for (const [i, q] of questions.entries()) {
    await input.fill(q);
    await input.press("Enter");
    // wait for this answer to be rendered, not merely for the send button to be visible
    await expect(page.getByTestId("assistant-message")).toHaveCount(i + 1, { timeout: 110_000 });
    await expect(page.getByRole("button", { name: "Send question" })).toBeVisible();
  }
  await expect(page.getByTestId("assistant-message")).toHaveCount(2);
  await page.reload();
  await expect(page.getByTestId("assistant-message")).toHaveCount(2);
  await expect(page.locator("#conversation-select option")).toHaveCount(2); // "New conversation" + 1
});
