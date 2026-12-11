import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";
import { describe, expect, it } from "vitest";
import { AddWallPayloadSchema, ProjectModelSchema } from "./index.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "../..");

const jsonSchema = JSON.parse(
  fs.readFileSync(path.join(__dirname, "project.schema.json"), "utf-8")
);
const ajv = new Ajv2020({ strict: false, allErrors: true });
addFormats(ajv);
const validateJsonSchema = ajv.compile(jsonSchema);

describe("Canonical ProjectModel contract (Zod + JSON Schema)", () => {
  it("validates shared golden.json in both Zod and JSON Schema", () => {
    const golden = JSON.parse(
      fs.readFileSync(path.join(rootDir, "data", "samples", "golden.json"), "utf-8")
    );
    expect(validateJsonSchema(golden), JSON.stringify(validateJsonSchema.errors)).toBe(true);
    expect(ProjectModelSchema.safeParse(golden).success).toBe(true);
  });

  it("rejects shared invalid.json in both Zod and JSON Schema", () => {
    const invalid = JSON.parse(
      fs.readFileSync(path.join(rootDir, "data", "samples", "invalid.json"), "utf-8")
    );
    expect(validateJsonSchema(invalid)).toBe(false);
    expect(ProjectModelSchema.safeParse(invalid).success).toBe(false);
  });

  it("rejects non-finite coordinates and invalid command payloads", () => {
    expect(
      AddWallPayloadSchema.safeParse({
        start: { x: Number.NaN, y: 0 },
        end: { x: 4, y: 0 },
      }).success
    ).toBe(false);

    expect(
      AddWallPayloadSchema.safeParse({
        start: { x: 0, y: 0 },
        end: { x: 4, y: 0 },
        thicknessM: 0.001,
      }).success
    ).toBe(false);
  });

  it("validates all 11 Phase 2 golden BIM fixtures in both Zod and JSON Schema", () => {
    const goldenP2Files = [
      "golden_p2_01_room_with_door.json",
      "golden_p2_02_room_with_window.json",
      "golden_p2_03_multi_opening_wall.json",
      "golden_p2_04_mixed_thickness_corners.json",
      "golden_p2_05_room_with_slab.json",
      "golden_p2_06_columns_rect_circ.json",
      "golden_p2_07_beams_framing.json",
      "golden_p2_08_straight_stair.json",
      "golden_p2_09_custom_materials.json",
      "golden_p2_10_two_storey_bim.json",
      "golden_p2_11_2bhk_kolhapur_bim.json",
    ];
    for (const file of goldenP2Files) {
      const payload = JSON.parse(
        fs.readFileSync(path.join(rootDir, "data", "samples", file), "utf-8")
      );
      expect(validateJsonSchema(payload), `${file}: ${JSON.stringify(validateJsonSchema.errors)}`).toBe(
        true
      );
      expect(ProjectModelSchema.safeParse(payload).success, `${file} Zod failed`).toBe(true);
    }
  });
});
