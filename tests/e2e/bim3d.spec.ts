import { expect, test } from "@playwright/test";

test.describe("BuildMind Phase 2 Synchronized 2D/3D BIM Studio E2E", () => {
  test("2D wall/door/column authoring -> automatic 3D segmentation, split view, presets, PNG export, and reload", async ({
    page,
  }) => {
    const projectName = `Phase2 BIM E2E ${Date.now()}`;

    await page.goto("/");
    await expect(page.getByText(/ready \(postgresql\)/i)).toBeVisible();

    await page.getByRole("button", { name: /^Projects$/i }).click();
    await page.locator("#new-proj-name").fill(projectName);
    await page.getByRole("button", { name: /Create & Launch 2D Studio/i }).click();

    // Default split workspace shows both 2D Konva and 3D WebGL viewer
    const canvas2d = page.getByTestId("studio-canvas-container");
    const viewer3d = page.getByTestId("viewer3d-container");
    await expect(canvas2d).toBeVisible();
    await expect(viewer3d).toBeVisible();
    await expect(viewer3d.locator("canvas")).toBeVisible();
    await expect(page.getByText(/Saved • rev 0/i)).toBeVisible();

    const box = await canvas2d.boundingBox();
    expect(box).not.toBeNull();
    const cx = box!.x + box!.width * 0.28;
    const cy = box!.y + box!.height * 0.52;

    // 1. Draw 6 m wall on 2D canvas using Wall tool + exact typed dimension
    await page.getByTestId("tool-wall").click();
    await page.mouse.click(cx, cy);
    await page.getByLabel("Typed wall length").fill("6 m");
    await page.getByLabel("Typed wall angle").fill("0");
    await page.getByRole("button", { name: /Place Wall/i }).click();
    await expect(page.getByText(/Saved • rev 1/i)).toBeVisible();
    await expect(viewer3d.getByText(/3D BIM • Rev 1/i)).toBeVisible();
    await expect(viewer3d.getByText(/1 wall segs • 0 openings/i)).toBeVisible();
    await page.keyboard.press("Escape");

    // 2. Place Door onto wall (hover/click wall in 2D canvas -> splits into 3 wall segments + 1 opening)
    await page.getByTestId("tool-door").click();
    await page.mouse.move(cx + 90, cy);
    await page.mouse.click(cx + 90, cy);
    await expect(page.getByText(/Saved • rev 2/i)).toBeVisible();
    await expect(viewer3d.getByText(/3D BIM • Rev 2/i)).toBeVisible();
    await expect(viewer3d.getByText(/3 wall segs • 1 openings/i)).toBeVisible();

    // 3. Place Conceptual Column in 2D
    await page.getByTestId("tool-column").click();
    await page.mouse.click(cx + 40, cy - 60);
    await expect(page.getByText(/Saved • rev 3/i)).toBeVisible();

    // 4. Switch view modes & camera presets in 3D
    await page.getByTestId("view-mode-3d").click();
    await expect(canvas2d).not.toBeVisible();
    await expect(viewer3d).toBeVisible();
    await page.getByRole("button", { name: /^Perspective$/i }).click();
    await expect(page.getByRole("button", { name: /^Orthographic$/i })).toBeVisible();
    await page.getByRole("button", { name: /^top$/i }).click();
    await page.getByRole("button", { name: /^isometric$/i }).click();

    // 5. Export PNG screenshot from WebGL canvas
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.getByTestId("export-3d-png").click(),
    ]);
    expect(download.suggestedFilename()).toContain("-rev3-3d.png");
    const lastShot = await page.evaluate(
      () => (window as unknown as Record<string, string>).__buildmindLastScreenshotDataUrl
    );
    expect(lastShot).toMatch(/^data:image\/png;base64,/);
    expect(lastShot.length).toBeGreaterThan(200);

    // 6. Reload & verify persistence from PostgreSQL
    await page.getByTestId("view-mode-split").click();
    await page.reload();
    await page.getByRole("button", { name: /^Projects$/i }).click();
    const row = page
      .locator("div", { hasText: projectName })
      .filter({ hasText: "rev 3" })
      .filter({ has: page.getByRole("button", { name: /Open Studio/i }) })
      .last();
    await expect(row).toBeVisible();
    await row.getByRole("button", { name: /Open Studio/i }).click();
    await expect(page.getByTestId("viewer3d-container").getByText(/3 wall segs • 1 openings/i)).toBeVisible();
  });
});
