import { describe, expect, it } from "vitest";
import type { WallElement } from "@buildmind/schema";
import { screenToWorld, worldToScreen, zoomAroundScreenPoint } from "../src/editor2d/coords";
import { applyOrthoConstraint, findSnapPoint } from "../src/editor2d/snapping";
import { formatArea, formatLength, parseLengthToMeters } from "../src/utils/units";

const sampleWalls: WallElement[] = [
  {
    id: "w1",
    type: "wall",
    levelId: "level-ground",
    start: { x: 0, y: 0 },
    end: { x: 4, y: 0 },
    thicknessM: 0.23,
    heightM: 3.0,
    materialId: "mat-brick-masonry",
    isExternal: true,
    locked: false,
    metadata: {},
  },
  {
    id: "w2",
    type: "wall",
    levelId: "level-ground",
    start: { x: 2, y: -2 },
    end: { x: 2, y: 2 },
    thicknessM: 0.23,
    heightM: 3.0,
    materialId: "mat-brick-masonry",
    isExternal: true,
    locked: false,
    metadata: {},
  },
];

describe("Unit precision parsing and formatting", () => {
  it("parses meters, mm, ft, and architectural feet-inch notation", () => {
    expect(parseLengthToMeters("5 m")).toBeCloseTo(5.0, 6);
    expect(parseLengthToMeters("5000 mm")).toBeCloseTo(5.0, 6);
    expect(parseLengthToMeters("12 ft")).toBeCloseTo(12 * 0.3048, 6);
    expect(parseLengthToMeters("12 ft 6 in")).toBeCloseTo(12.5 * 0.3048, 6);
    expect(parseLengthToMeters("12' 6\"")).toBeCloseTo(12.5 * 0.3048, 6);
  });

  it("rejects malformed and negative length inputs", () => {
    expect(() => parseLengthToMeters("")).toThrow();
    expect(() => parseLengthToMeters("-3 m")).toThrow();
    expect(() => parseLengthToMeters("invalid")).toThrow();
  });

  it("formats length and area cleanly", () => {
    expect(formatLength(5.0, "m")).toBe("5.00 m");
    expect(formatLength(5.0, "mm")).toBe("5000 mm");
    expect(formatLength(12.5 * 0.3048, "ft")).toBe(`12' 6"`);
    expect(formatArea(10, "sqm")).toBe("10.00 m²");
    expect(formatArea(10, "sqft")).toBe("107.64 sq.ft");
  });
});

describe("Coordinate transforms and deterministic snapping", () => {
  it("round-trips worldToScreen and screenToWorld and preserves cursor anchor on zoom", () => {
    const vp = { offsetX: 150, offsetY: 500, pixelsPerMeter: 50 };
    const screen = worldToScreen(3.5, 2.25, vp);
    const back = screenToWorld(screen.x, screen.y, vp);
    expect(back.x).toBeCloseTo(3.5, 6);
    expect(back.y).toBeCloseTo(2.25, 6);

    const zoomed = zoomAroundScreenPoint(vp, screen.x, screen.y, 1.5);
    const afterZoom = screenToWorld(screen.x, screen.y, zoomed);
    expect(afterZoom.x).toBeCloseTo(3.5, 5);
    expect(afterZoom.y).toBeCloseTo(2.25, 5);
  });

  it("prioritizes endpoint > intersection > midpoint > grid and respects zoom tolerance", () => {
    const vpClose = { offsetX: 100, offsetY: 500, pixelsPerMeter: 50 };
    const cfg = {
      enabled: true,
      gridSpacingM: 0.5,
      tolerancePx: 15,
      enableGrid: true,
      enableEndpoints: true,
      enableMidpoints: true,
      enableIntersections: true,
    };

    const ep = findSnapPoint({ x: 4.05, y: 0.05 }, sampleWalls, vpClose, cfg);
    expect(ep.kind).toBe("endpoint");
    expect(ep.point).toEqual({ x: 4, y: 0 });

    const inter = findSnapPoint({ x: 2.04, y: 0.04 }, sampleWalls, vpClose, cfg);
    expect(inter.kind).toBe("intersection");
    expect(inter.point.x).toBeCloseTo(2, 5);
    expect(inter.point.y).toBeCloseTo(0, 5);

    const grid = findSnapPoint({ x: 5.95, y: 5.05 }, sampleWalls, vpClose, cfg);
    expect(grid.kind).toBe("grid");
    expect(grid.point).toEqual({ x: 6, y: 5 });

    // Zoomed way in -> 0.1m away is > 15px (at 400 ppm, 15px = 0.0375m) so snap does not trigger
    const vpZoomedIn = { offsetX: 100, offsetY: 500, pixelsPerMeter: 400 };
    const miss = findSnapPoint({ x: 4.1, y: 0.1 }, sampleWalls, vpZoomedIn, cfg);
    expect(miss.kind).toBe("none");
  });

  it("constrains orthogonal movement accurately", () => {
    expect(applyOrthoConstraint({ x: 1, y: 1 }, { x: 6, y: 1.4 })).toEqual({ x: 6, y: 1 });
    expect(applyOrthoConstraint({ x: 1, y: 1 }, { x: 1.2, y: 5 })).toEqual({ x: 1, y: 5 });
  });
});
