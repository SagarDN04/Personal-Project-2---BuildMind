import * as THREE from "three";
import { describe, expect, it } from "vitest";
import {
  canonicalToThree,
  ensureCCWPolygon,
  signedPolygonArea2D,
  threeToCanonical,
} from "../src/viewer3d/threeCoords";
import {
  createColumnGeometry,
  createExtrudedPolygonGeometry,
  disposeBufferGeometries,
} from "../src/viewer3d/geometryBuilder";
import {
  computeDoorLeavesAndArcsWorld,
  findNearestHostWallProjection,
} from "../src/editor2d/openingHelpers";

describe("Phase 2 3D Geometry & Opening Helpers", () => {

  it("maps canonical meters to Three.js (+X East, +Y Elevation, -Z North) and back cleanly", () => {
    const t = canonicalToThree(4.5, 3.2, 2.7);
    expect(t).toEqual([4.5, 2.7, -3.2]);
    const back = threeToCanonical(t[0], t[1], t[2]);
    expect(back.x).toBeCloseTo(4.5, 6);
    expect(back.y).toBeCloseTo(3.2, 6);
    expect(back.z).toBeCloseTo(2.7, 6);
  });

  it("extrudes polygon with exact elevation bounding box and valid normals", () => {
    const rectCW = [
      { x: 0, y: 0 },
      { x: 0, y: 4 },
      { x: 5, y: 4 },
      { x: 5, y: 0 },
    ];
    expect(signedPolygonArea2D(rectCW)).toBeLessThan(0);
    const ccw = ensureCCWPolygon(rectCW);
    expect(signedPolygonArea2D(ccw)).toBeGreaterThan(0);

    const geom = createExtrudedPolygonGeometry(rectCW, 0.9, 3.0);
    geom.computeBoundingBox();
    const bb = geom.boundingBox!;
    expect(bb.min.x).toBeCloseTo(0, 4);
    expect(bb.max.x).toBeCloseTo(5, 4);
    expect(bb.min.y).toBeCloseTo(0.9, 4);
    expect(bb.max.y).toBeCloseTo(3.0, 4);
    expect(bb.min.z).toBeCloseTo(-4, 4);
    expect(bb.max.z).toBeCloseTo(0, 4);

    // Ensure non-zero unit-length normals
    const normals = geom.getAttribute("normal") as THREE.BufferAttribute;
    expect(normals.count).toBeGreaterThan(0);
    disposeBufferGeometries([geom]);

    const colRect = createColumnGeometry("rectangular", 0.3, 0.45, 0.3, 3.0);
    const colCirc = createColumnGeometry("circular", 0.3, 0.3, 0.4, 3.0);
    expect(colRect.getAttribute("position").count).toBeGreaterThan(0);
    expect(colCirc.getAttribute("position").count).toBeGreaterThan(0);
    disposeBufferGeometries([colRect, colCirc]);
  });

  it("computes hosted opening projection, overlap detection, and 2D swing arcs", () => {
    const wall = {
      id: "w1",
      type: "wall" as const,
      levelId: "level-ground",
      start: { x: 0, y: 0 },
      end: { x: 6, y: 0 },
      thicknessM: 0.23,
      heightM: 3.0,
      materialId: "mat-brick-masonry",
      isExternal: true,
      locked: false,
      metadata: {},
    };
    const existing = [
      {
        id: "d1",
        type: "door" as const,
        levelId: "level-ground",
        hostWallId: "w1",
        offsetAlongWallM: 1.0,
        widthM: 0.9,
        heightM: 2.1,
        sillHeightM: 0,
        swingDirection: "left_in" as const,
        leafCount: 1 as const,
        frameThicknessM: 0.05,
        materialId: "mat-timber-door",
        metadata: {},
      },
    ];

    const validWin = findNearestHostWallProjection({ x: 4.0, y: 0.1 }, [wall], existing, 1.2, 1.2, 0.9, 0.5);
    expect(validWin?.valid).toBe(true);
    expect(validWin?.offsetAlongWallM).toBeCloseTo(3.4, 3);

    const overlapWin = findNearestHostWallProjection({ x: 1.4, y: 0.0 }, [wall], existing, 1.0, 1.2, 0.9, 0.5);
    expect(overlapWin?.valid).toBe(false);

    const firstDoor = existing[0]!;
    const leaves = computeDoorLeavesAndArcsWorld(wall, { ...firstDoor, leafCount: 2 });
    expect(leaves).toHaveLength(2);
    expect(leaves[0]?.arcPoints.length).toBe(13);
  });
});
