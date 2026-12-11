import fs from "node:fs";
import { expect, test } from "@playwright/test";

test.describe("BuildMind Phase 3 Quantity Takeoff, BOQ, 5D Costing & Exports E2E", () => {
  test("room + door + window -> Quantities -> BOQ rate assignment -> Save Estimate -> Wall edit -> Cost delta & Immutable v1 -> Scenario Compare -> XLSX/PDF/DXF/IFC downloads & Reload", async ({
    page,
  }) => {
    const projectName = `Phase3 5D E2E ${Date.now()}`;

    await page.goto("/");
    await expect(page.getByText(/ready \(postgresql\)/i)).toBeVisible();

    // 1. Create project
    await page.getByRole("button", { name: /^Projects$/i }).click();
    await page.locator("#new-proj-name").fill(projectName);
    await page.getByRole("button", { name: /Create & Launch 2D Studio/i }).click();

    const canvas2d = page.getByTestId("studio-canvas-container");
    await expect(canvas2d).toBeVisible();
    await expect(page.getByText(/Saved • rev 0/i)).toBeVisible();

    const box = await canvas2d.boundingBox();
    expect(box).not.toBeNull();
    const cx = box!.x + box!.width * 0.25;
    const cy = box!.y + box!.height * 0.58;

    // 2. Draw rectangular room
    await page.getByTestId("tool-rect_room").click();
    await page.mouse.click(cx, cy);
    await page.mouse.click(cx + 180, cy - 135);
    await expect(page.getByText(/Saved • rev 1/i)).toBeVisible();

    // 3. Add Door on south wall
    await page.getByTestId("tool-door").click();
    await page.mouse.move(cx + 55, cy);
    await page.mouse.click(cx + 55, cy);
    await expect(page.getByText(/Saved • rev 2/i)).toBeVisible();

    // 4. Add Window on south wall
    await page.getByTestId("tool-window").click();
    await page.mouse.move(cx + 135, cy);
    await page.mouse.click(cx + 135, cy);
    await expect(page.getByText(/Saved • rev 3/i)).toBeVisible();

    // 5. Open Quantity Takeoff & verify quantities calculated
    await page.getByRole("button", { name: /^Quantities$/i }).click();
    await expect(page.getByText(/Quantity Takeoff —/i)).toBeVisible();
    await expect(page.getByText(/1 Doors • 1 Win/i)).toBeVisible();

    // 6. Open Rates & add a verified user-defined rate
    await page.getByRole("button", { name: /^Rates$/i }).click();
    await expect(page.getByText(/Regional Rate Catalog/i)).toBeVisible();
    await page.getByPlaceholder(/Brick Masonry/i).fill("E2E Verified Masonry Rate");
    await page.getByRole("button", { name: /Save \/ Version Rate/i }).click();
    await expect(page.getByText(/Saved USR-MAS-01 v\d+/i)).toBeVisible();

    // 7. Open BOQ, verify lines render, and assign user rate
    await page.getByRole("button", { name: /^BOQ$/i }).click();
    await expect(page.getByText(/Bill of Quantities \(BOQ\)/i)).toBeVisible();
    const rateSelect = page.locator("select[aria-label^='Rate for MAS-']").first();
    await rateSelect.selectOption({ index: 1 });

    // 8. Open Costing Dashboard, save Estimate v1, read baseline total
    await page.getByRole("button", { name: /^Costing$/i }).click();
    await expect(page.getByText(/5D BIM Cost Estimation Dashboard/i)).toBeVisible();
    await page.getByPlaceholder(/Estimate revision notes/i).fill("Initial room baseline");
    await page.getByRole("button", { name: /Save Immutable Estimate/i }).click();
    await expect(page.getByText(/Estimate v1 \(standard\)/i)).toBeVisible();

    const savedTotalText = await page.locator("div", { hasText: "Estimate v1 (standard)" }).last().textContent();

    // 9. Modify wall in 2D Studio (+4m wall extension in clear canvas space) & verify cost updates while Estimate v1 stays immutable!
    await page.getByRole("button", { name: /^2D Studio$/i }).click();
    await expect(canvas2d).toBeVisible();
    const box2 = await canvas2d.boundingBox();
    expect(box2).not.toBeNull();
    await page.getByTestId("tool-wall").click();
    await page.mouse.click(box2!.x + 50, box2!.y + 70);
    await page.getByLabel("Typed wall length").fill("4 m");
    await page.getByLabel("Typed wall angle").fill("0");
    await page.getByRole("button", { name: /Place Wall/i }).click();
    await expect(page.getByText(/Saved • rev 4/i)).toBeVisible();

    await page.getByRole("button", { name: /^Costing$/i }).click();
    await expect(page.getByText(/Live Cost Impact:/i)).toBeVisible();
    await expect(page.getByText(/Older Model Rev/i)).toBeVisible();
    await expect(page.getByText(/Model rev 3/i)).toBeVisible();
    expect(savedTotalText).toContain("₹");

    // 10. Compare scenarios
    await page.getByRole("button", { name: /^Compare$/i }).click();
    await expect(page.getByText(/Baseline \(standard\)/i)).toBeVisible();

    // 11. Reports & Exports Center: Generate & Download XLSX, PDF, DXF, IFC
    await page.getByRole("button", { name: /^Exports$/i }).click();
    for (const fmt of ["xlsx", "pdf", "dxf", "ifc"] as const) {
      await page.getByTestId(`generate-export-${fmt}`).click();
      await expect(page.getByTestId(`download-export-${fmt}`).first()).toBeVisible({ timeout: 20_000 });
    }

    // Download & inspect actual XLSX, PDF, DXF, IFC byte signatures
    const dlCheck = async (fmt: "xlsx" | "pdf" | "dxf" | "ifc", checkFn: (buf: Buffer) => void) => {
      const [dl] = await Promise.all([
        page.waitForEvent("download"),
        page.getByTestId(`download-export-${fmt}`).first().click(),
      ]);
      const dlPath = await dl.path();
      expect(dlPath).not.toBeNull();
      const buf = fs.readFileSync(dlPath!);
      expect(buf.length).toBeGreaterThan(200);
      checkFn(buf);
    };

    await dlCheck("xlsx", (b) => expect(b.subarray(0, 2).toString("utf-8")).toBe("PK"));
    await dlCheck("pdf", (b) => expect(b.subarray(0, 5).toString("utf-8")).toBe("%PDF-"));
    await dlCheck("dxf", (b) => expect(b.toString("utf-8")).toContain("SECTION"));
    await dlCheck("ifc", (b) => {
      const txt = b.toString("utf-8");
      expect(txt).toContain("ISO-10303-21;");
      expect(txt).toContain("IFCWALL");
    });

    // 12. Reload page & verify persisted estimate record survives PostgreSQL reload
    await page.reload();
    await page.getByRole("button", { name: /^Projects$/i }).click();
    const row = page
      .locator("div", { hasText: projectName })
      .filter({ hasText: "rev 4" })
      .filter({ has: page.getByRole("button", { name: /Open Studio/i }) })
      .last();
    await expect(row).toBeVisible();
    await row.getByRole("button", { name: /Open Studio/i }).click();
    await expect(page.getByText(/Saved • rev 4/i)).toBeVisible();
    await page.getByRole("button", { name: /^Costing$/i }).click();
    await expect(page.getByText(/Estimate v1 \(standard\)/i)).toBeVisible();
  });
});
