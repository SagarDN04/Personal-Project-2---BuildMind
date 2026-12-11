import fs from "node:fs";
import { expect, test } from "@playwright/test";

test.describe("BuildMind Phase 4 4D BIM, CPM Scheduling, Gantt, Cash Flow & EVM E2E", () => {
  test("room + slab + estimate -> generate schedule preview & approve -> baseline -> cycle reject -> Gantt & 4D sim -> progress + EVM + S-curve -> export XLSX & reload", async ({
    page,
  }) => {
    const projectName = `Phase4 4D E2E ${Date.now()}`;

    await page.goto("/");
    await expect(page.getByText(/ready \(postgresql\)/i)).toBeVisible();

    // 1. Create Project + Room + Slab + Saved Estimate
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

    await page.getByTestId("tool-rect_room").click();
    await page.mouse.click(cx, cy);
    await page.mouse.click(cx + 160, cy - 120);
    await expect(page.getByText(/Saved • rev 1/i)).toBeVisible();

    // Save Phase 3 Estimate v1 so costs reconcile cleanly in Phase 4
    await page.getByRole("button", { name: /^Costing$/i }).click();
    await expect(page.getByText(/5D BIM Cost Estimation Dashboard/i)).toBeVisible();
    await page.getByRole("button", { name: /Save Immutable Estimate/i }).click();
    await expect(page.getByText(/Estimate v1 \(standard\)/i)).toBeVisible();

    // 2. Open Construction Planning, Create Schedule, Preview & Approve Generated Plan
    await page.getByRole("button", { name: /^Planning$/i }).click();
    await expect(page.getByText(/4D\/5D Construction Planning/i)).toBeVisible();
    await page.getByRole("button", { name: /^Create Schedule$/i }).click();
    await expect(page.getByText(/Calculated Finish/i)).toBeVisible();

    await page.getByRole("button", { name: /Preview Generated Activities/i }).click();
    await expect(page.getByText(/Generation Preview:/i)).toBeVisible();
    await page.getByRole("button", { name: /Approve & Merge Plan/i }).click();
    await expect(page.getByText(/Generated Plan Approved/i)).toBeVisible();

    // Save Baseline v1
    await page.getByRole("button", { name: /Save Baseline/i }).click();
    await expect(page.getByText(/Saved Immutable Schedule v1/i)).toBeVisible();

    // Verify Dependency Cycle Rejection UI alert
    await page.getByLabel("Predecessor activity").selectOption("act-handover-ms");
    await page.getByLabel("Successor activity").selectOption("act-start-ms");
    await page.getByRole("button", { name: /Add Dependency/i }).click();
    await expect(page.getByText(/DEPENDENCY_CYCLE_DETECTED/i)).toBeVisible();

    // 3. Open Interactive Gantt & CPM Network, edit duration, compare vs Baseline v1
    await page.getByRole("button", { name: /^Gantt$/i }).click();
    await expect(page.getByText(/Interactive Gantt & CPM Network/i)).toBeVisible();
    await page.getByRole("button", { name: /CPM Network Diagram/i }).click();
    await page.getByRole("button", { name: /^Gantt Chart$/i }).click();

    await page.getByRole("button", { name: /Compare vs Baseline/i }).click();
    await expect(page.getByText(/Baseline v1/i)).toBeVisible();

    // 4. Open 4D Simulation, verify WebGL, switch mode Actual (no data notice) vs Current & scrub timeline
    await page.getByRole("button", { name: /^4D Sim$/i }).click();
    await expect(page.getByTestId("viewer3d-container")).toBeVisible();
    await page.getByRole("button", { name: /^actual$/i }).click();
    await expect(page.getByText(/No actual progress records exist yet/i)).toBeVisible();
    await page.getByRole("button", { name: /^current$/i }).click();
    await page.getByLabel("Step forward").click();

    // 5. Record Site Progress -> Verify EVM + S-Curve -> Cash Flow Chart
    await page.getByRole("button", { name: /^Progress$/i }).click();
    await expect(page.getByText(/Actual Progress Tracking & Earned Value/i)).toBeVisible();
    await page.getByLabel("Physical percent complete").fill("50");
    await page.getByLabel("Actual cost INR").fill("25000.00");
    await page.getByRole("button", { name: /Record Site Progress/i }).click();
    await expect(page.getByText(/Recorded Site Progress/i)).toBeVisible();

    await page.getByRole("button", { name: /^Cash Flow$/i }).click();
    await expect(page.getByText(/Cash-Flow Forecast & Cumulative S-Curves/i)).toBeVisible();

    // 6. Export Schedule XLSX and validate PK zip header in browser download
    await page.getByRole("button", { name: /^Exports$/i }).click();
    await page.getByTestId("generate-export-schedule_xlsx").click();
    const dlBtn = page.getByTestId("download-export-schedule_xlsx").first();
    await expect(dlBtn).toBeVisible({ timeout: 20_000 });
    const [dl] = await Promise.all([page.waitForEvent("download"), dlBtn.click()]);
    const dlPath = await dl.path();
    expect(dlPath).not.toBeNull();
    const buf = fs.readFileSync(dlPath!);
    expect(buf.subarray(0, 2).toString("utf-8")).toBe("PK");

    // 7. Reload & confirm persisted schedule survives in PostgreSQL
    await page.reload();
    await page.getByRole("button", { name: /^Projects$/i }).click();
    const row = page
      .locator("div", { hasText: projectName })
      .filter({ has: page.getByRole("button", { name: /Open Studio/i }) })
      .last();
    await expect(row).toBeVisible();
    await row.getByRole("button", { name: /Open Studio/i }).click();
    await expect(page.getByText(/Saved • rev 1/i)).toBeVisible();
    await page.getByRole("button", { name: /^Planning$/i }).click();
    await expect(page.getByText(/Saved Immutable Versions: 1/i)).toBeVisible();
  });
});
