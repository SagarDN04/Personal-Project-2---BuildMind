import type { OpeningElement, Point2D, WallElement } from "@buildmind/schema";

export interface HostWallProjection {
  wall: WallElement;
  wallLengthM: number;
  offsetAlongWallM: number;
  centerPt: Point2D;
  startPt: Point2D;
  endPt: Point2D;
  angleRad: number;
  valid: boolean;
  reason: string | null;
}

export function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

export function wallUnitVector(wall: Pick<WallElement, "start" | "end">): {
  dx: number;
  dy: number;
  lengthM: number;
  ux: number;
  uy: number;
} {
  const dx = wall.end.x - wall.start.x;
  const dy = wall.end.y - wall.start.y;
  const lengthM = Math.hypot(dx, dy);
  if (lengthM < 1e-6) {
    return { dx: 0, dy: 0, lengthM: 0, ux: 1, uy: 0 };
  }
  return { dx, dy, lengthM, ux: dx / lengthM, uy: dy / lengthM };
}

export function findNearestHostWallProjection(
  cursor: Point2D,
  walls: readonly WallElement[],
  existingOpenings: readonly OpeningElement[],
  openingWidthM: number,
  openingHeightM: number,
  sillHeightM: number,
  maxDistM: number
): HostWallProjection | null {
  let best: {
    wall: WallElement;
    dist: number;
    tAlong: number;
    lengthM: number;
    ux: number;
    uy: number;
  } | null = null;

  for (const wall of walls) {
    const { lengthM, ux, uy } = wallUnitVector(wall);
    if (lengthM < 0.05) continue;
    const vx = cursor.x - wall.start.x;
    const vy = cursor.y - wall.start.y;
    const tRaw = vx * ux + vy * uy;
    const tClamped = clamp(tRaw, 0, lengthM);
    const projX = wall.start.x + ux * tClamped;
    const projY = wall.start.y + uy * tClamped;
    const dist = Math.hypot(cursor.x - projX, cursor.y - projY);
    if (dist <= maxDistM && (!best || dist < best.dist)) {
      best = { wall, dist, tAlong: tClamped, lengthM, ux, uy };
    }
  }

  if (!best) return null;

  const { wall, lengthM, ux, uy, tAlong } = best;
  let valid = true;
  let reason: string | null = null;

  if (lengthM < openingWidthM + 0.02) {
    valid = false;
    reason = `Wall (${lengthM.toFixed(2)}m) is shorter than opening (${openingWidthM.toFixed(2)}m).`;
  }
  if (sillHeightM + openingHeightM > wall.heightM + 1e-4) {
    valid = false;
    reason = `Opening top exceeds wall height (${wall.heightM.toFixed(2)}m).`;
  }

  const maxOffset = Math.max(0, lengthM - openingWidthM);
  const offsetAlongWallM = clamp(tAlong - openingWidthM * 0.5, 0, maxOffset);

  if (valid) {
    const newZ0 = sillHeightM;
    const newZ1 = sillHeightM + openingHeightM;
    const newX0 = offsetAlongWallM;
    const newX1 = offsetAlongWallM + openingWidthM;

    for (const ex of existingOpenings) {
      if (ex.hostWallId !== wall.id) continue;
      const exX0 = ex.offsetAlongWallM;
      const exX1 = ex.offsetAlongWallM + ex.widthM;
      const exZ0 = ex.sillHeightM;
      const exZ1 = ex.sillHeightM + ex.heightM;
      const horizOverlap = Math.min(newX1, exX1) - Math.max(newX0, exX0) > 1e-4;
      const vertOverlap = Math.min(newZ1, exZ1) - Math.max(newZ0, exZ0) > 1e-4;
      if (horizOverlap && vertOverlap) {
        valid = false;
        reason = `Overlaps opening '${ex.id}'.`;
        break;
      }
    }
  }

  const startPt: Point2D = {
    x: wall.start.x + ux * offsetAlongWallM,
    y: wall.start.y + uy * offsetAlongWallM,
  };
  const endPt: Point2D = {
    x: startPt.x + ux * openingWidthM,
    y: startPt.y + uy * openingWidthM,
  };
  const centerPt: Point2D = {
    x: (startPt.x + endPt.x) * 0.5,
    y: (startPt.y + endPt.y) * 0.5,
  };

  return {
    wall,
    wallLengthM: lengthM,
    offsetAlongWallM: Number(offsetAlongWallM.toFixed(4)),
    centerPt,
    startPt,
    endPt,
    angleRad: Math.atan2(uy, ux),
    valid,
    reason,
  };
}

export interface DoorLeafArcWorld {
  hinge: Point2D;
  tip: Point2D;
  arcPoints: Point2D[];
}

export function computeDoorLeavesAndArcsWorld(
  host: Pick<WallElement, "start" | "end">,
  opening: Pick<OpeningElement, "offsetAlongWallM" | "widthM" | "swingDirection" | "leafCount">
): DoorLeafArcWorld[] {
  const { ux, uy } = wallUnitVector(host);
  // Inward = left-hand normal (-uy, ux); Outward = right-hand normal (uy, -ux)
  const nIn: Point2D = { x: -uy, y: ux };
  const nOut: Point2D = { x: uy, y: -ux };
  const oDir = opening.swingDirection.endsWith("out") ? nOut : nIn;

  const pStart: Point2D = {
    x: host.start.x + ux * opening.offsetAlongWallM,
    y: host.start.y + uy * opening.offsetAlongWallM,
  };
  const pEnd: Point2D = {
    x: pStart.x + ux * opening.widthM,
    y: pStart.y + uy * opening.widthM,
  };

  const makeLeaf = (hinge: Point2D, closedDir: Point2D, radius: number): DoorLeafArcWorld => {
    const arcPoints: Point2D[] = [];
    const segments = 12;
    for (let i = 0; i <= segments; i++) {
      const a = (i / segments) * (Math.PI * 0.5);
      arcPoints.push({
        x: hinge.x + (closedDir.x * Math.cos(a) + oDir.x * Math.sin(a)) * radius,
        y: hinge.y + (closedDir.y * Math.cos(a) + oDir.y * Math.sin(a)) * radius,
      });
    }
    return {
      hinge,
      tip: { x: hinge.x + oDir.x * radius, y: hinge.y + oDir.y * radius },
      arcPoints,
    };
  };

  if (opening.leafCount === 2) {
    const half = opening.widthM * 0.5;
    return [
      makeLeaf(pStart, { x: ux, y: uy }, half),
      makeLeaf(pEnd, { x: -ux, y: -uy }, half),
    ];
  }

  const isRight = opening.swingDirection.startsWith("right");
  const hinge = isRight ? pEnd : pStart;
  const closedDir: Point2D = isRight ? { x: -ux, y: -uy } : { x: ux, y: uy };
  return [makeLeaf(hinge, closedDir, opening.widthM)];
}

export function rotatedRectangleCornersWorld(
  center: Point2D,
  widthM: number,
  depthM: number,
  rotationDeg: number
): Point2D[] {
  const rad = (rotationDeg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const hw = widthM * 0.5;
  const hd = depthM * 0.5;
  const locals: [number, number][] = [
    [-hw, -hd],
    [hw, -hd],
    [hw, hd],
    [-hw, hd],
  ];
  return locals.map(([lx, ly]) => ({
    x: center.x + lx * cos - ly * sin,
    y: center.y + lx * sin + ly * cos,
  }));
}
