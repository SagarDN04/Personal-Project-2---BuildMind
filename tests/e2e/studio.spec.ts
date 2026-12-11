import { expect, test } from "@playwright/test";

test.describe("BuildMind Phase 1 2D Architectural Studio E2E", () => {
  test("create project, draw wall with typed length, draw rect room, undo/redo, and reload from PostgreSQL", async ({
    page,
  }) => {
    const projectName = `Playwright E2E ${Date.now()}`;

    await page.goto("/");
    await expect(page.getByText(/ready \(postgresql\)/i)).toBeVisible();

    // Navigate to Projects and create a new project
    await page.getByRole("button", { name: /^Projects$/i }).click();
    await page.locator("#new-proj-name").fill(projectName);
    await page.getByRole("button", { name: /Create & Launch 2D Studio/i }).click();

    // Verify 2D Studio canvas initializes
    const canvasContainer = page.getByTestId("studio-canvas-container");
    await expect(canvasContainer).toBeVisible();
    await expect(page.getByText(/Saved • rev 0/i)).toBeVisible();

    const box = await canvasContainer.boundingBox();
    expect(box).not.toBeNull();
    const cx = box!.x + box!.width * 0.35;
    const cy = box!.y + box!.height * 0.55;

    // 1. Select Wall tool (W), click start on real Konva canvas, type exact length "5 m", press Enter
    await page.getByRole("button", { name: /^Wall$/i }).click();
    await page.mouse.click(cx, cy);
    await page.getByLabel("Typed wall length").fill("5 m");
    await page.getByLabel("Typed wall angle").fill("0");
    await page.getByRole("button", { name: /Place Wall/i }).click();

    await expect(page.getByText(/Saved • rev 1/i)).toBeVisible();

    // Finish continuous chain via Escape
    await page.keyboard.press("Escape");

    // 2. Select Rect Room tool (R) and draw a closed 4-wall room via real Konva canvas clicks
    await page.getByRole("button", { name: /Rect Room/i }).click();
    await page.mouse.move(cx + 40, cy - 40);
    await page.mouse.click(cx + 40, cy - 40);
    await page.mouse.move(cx + 220, cy - 180);
    await page.mouse.click(cx + 220, cy - 180);

    await expect(page.getByText(/Saved • rev 2/i)).toBeVisible();

    // Verify room detected and Undo/Redo work
    await page.getByRole("button", { name: /^Undo$/i }).click();
    await expect(page.getByText(/Saved • rev 3/i)).toBeVisible();

    await page.getByRole("button", { name: /^Redo$/i }).click();
    await expect(page.getByText(/Saved • rev 4/i)).toBeVisible();

    // Verify unit switching persists
    await page.getByLabel("Length display unit").selectOption("ft");
    await expect(page.getByText(/Saved • rev 5/i)).toBeVisible();

    // Reload browser page and reopen saved project from PostgreSQL
    await page.reload();
    await expect(page.getByText(/ready \(postgresql\)/i)).toBeVisible();
    await page.getByRole("button", { name: /^Projects$/i }).click();
    const row = page
      .locator("div", { hasText: projectName })
      .filter({ hasText: "rev 5" })
      .filter({ has: page.getByRole("button", { name: /Open Studio/i }) })
      .last();
    await expect(row).toBeVisible();
    await row.getByRole("button", { name: /Open Studio/i }).click();

    await expect(page.getByTestId("studio-canvas-container")).toBeVisible();
    await expect(page.getByText(/Saved • rev 5/i)).toBeVisible();
  });
});
