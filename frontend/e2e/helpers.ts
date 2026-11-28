import { expect, type Page } from "@playwright/test";

export const PASSWORD = "correct-horse-battery";

export function uniqueEmail(tag = "user"): string {
  return `${tag}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
}

export async function register(page: Page, email = uniqueEmail(), name = "Test User") {
  await page.goto("/register");
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Your notebooks" })).toBeVisible();
  return email;
}

export async function createNotebook(page: Page, title: string, description?: string) {
  await page.getByRole("button", { name: "New notebook" }).first().click();
  await page.getByLabel("Title").fill(title);
  if (description) await page.getByLabel("Description (optional)").fill(description);
  await page.getByRole("button", { name: "Create notebook" }).click();
  await expect(page.getByTestId("notebook-title")).toHaveText(title);
}

export async function uploadText(page: Page, name: string, text: string) {
  await page.getByTestId("source-input").setInputFiles({
    name,
    mimeType: "text/plain",
    buffer: Buffer.from(text),
  });
}

export async function waitForReady(page: Page, name: string) {
  const item = page.getByTestId("source-item").filter({ hasText: name });
  await expect(item.getByText("Ready")).toBeVisible({ timeout: 90_000 });
}

export const OCEAN_TEXT =
  "Ocean tides are caused mainly by the gravitational pull of the moon on the water of the Earth. " +
  "The sun also influences tides, but its effect is smaller than the moon's effect. " +
  "Spring tides occur when the sun, moon and Earth line up, producing the highest high tides.";

/** Minimal valid PDF whose pages contain the given lines of text (one string per page). */
export function makePdf(pages: string[]): Buffer {
  const objects: string[] = [];
  const add = (body: string) => objects.push(body) && objects.length;
  const font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>");
  const contents = pages.map((text) => {
    const stream = `BT /F1 12 Tf 72 720 Td (${text.replace(/[()\\]/g, " ")}) Tj ET`;
    return add(`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
  });
  const pagesId = objects.length + pages.length + 1;
  const pageIds = contents.map((c) =>
    add(
      `<< /Type /Page /Parent ${pagesId} 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 ${font} 0 R >> >> /Contents ${c} 0 R >>`,
    ),
  );
  add(`<< /Type /Pages /Kids [${pageIds.map((p) => `${p} 0 R`).join(" ")}] /Count ${pageIds.length} >>`);
  const catalog = add(`<< /Type /Catalog /Pages ${pagesId} 0 R >>`);
  let out = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((body, i) => {
    offsets.push(out.length);
    out += `${i + 1} 0 obj\n${body}\nendobj\n`;
  });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const o of offsets) out += `${String(o).padStart(10, "0")} 00000 n \n`;
  out += `trailer\n<< /Size ${objects.length + 1} /Root ${catalog} 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, "latin1");
}

export const EARTH_PAGES = [
  "Page one covers deserts. Deserts receive very little rainfall and have extreme temperature swings between day and night.",
  "Page two covers glaciers. Glaciers are slow moving rivers of ice that carve valleys and store most of the fresh water on Earth.",
];
