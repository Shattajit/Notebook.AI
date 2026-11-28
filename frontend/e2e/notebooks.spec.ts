import { expect, test } from "@playwright/test";
import { createNotebook, register } from "./helpers";

test("empty state, create, search, rename and delete a notebook", async ({ page }) => {
  await register(page);
  await expect(page.getByText("Create your first notebook")).toBeVisible();

  await page.getByRole("button", { name: "New notebook" }).first().click();
  await page.getByRole("button", { name: "Create notebook" }).click();
  await expect(page.getByText("Give your notebook a title")).toBeVisible();
  await page.keyboard.press("Escape");

  await createNotebook(page, "Astronomy", "Stars and planets");
  await page.goto("/");
  await createNotebookFromDashboard(page, "Cooking");

  await expect(page.getByRole("link", { name: /Open notebook Astronomy/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Open notebook Cooking/ })).toBeVisible();

  await page.getByLabel("Search notebooks").fill("astro");
  await expect(page.getByRole("link", { name: /Open notebook Cooking/ })).toBeHidden();
  await expect(page.getByRole("link", { name: /Open notebook Astronomy/ })).toBeVisible();
  await page.getByLabel("Search notebooks").fill("zzzz");
  await expect(page.getByText("No notebooks match your search")).toBeVisible();
  await page.getByLabel("Search notebooks").fill("");

  await page.getByRole("button", { name: "Rename Astronomy" }).click();
  await page.getByLabel("Title").fill("Astrophysics");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("link", { name: /Open notebook Astrophysics/ })).toBeVisible();

  await page.getByRole("button", { name: "Delete Astrophysics" }).click();
  await expect(page.getByText(/permanently deleted/)).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("link", { name: /Open notebook Astrophysics/ })).toBeVisible();
  await page.getByRole("button", { name: "Delete Astrophysics" }).click();
  await page.getByRole("button", { name: "Delete notebook" }).click();
  await expect(page.getByRole("link", { name: /Open notebook Astrophysics/ })).toBeHidden();
});

async function createNotebookFromDashboard(page: import("@playwright/test").Page, title: string) {
  await page.getByRole("button", { name: "New notebook" }).first().click();
  await page.getByLabel("Title").fill(title);
  await page.getByRole("button", { name: "Create notebook" }).click();
  await expect(page.getByTestId("notebook-title")).toHaveText(title);
  await page.goto("/");
}

test("another user's notebook URL shows a not-found state, not its data", async ({ browser }) => {
  const ownerCtx = await browser.newContext();
  const owner = await ownerCtx.newPage();
  await register(owner);
  await createNotebook(owner, "Private research");
  const url = owner.url();

  const intruderCtx = await browser.newContext();
  const intruder = await intruderCtx.newPage();
  await register(intruder);
  await intruder.goto(url);
  await expect(intruder.getByText(/doesn’t exist or you don’t have access/)).toBeVisible();
  await expect(intruder.getByText("Private research")).toBeHidden();
  await ownerCtx.close();
  await intruderCtx.close();
});
