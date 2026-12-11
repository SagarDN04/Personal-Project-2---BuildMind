import type { Point2D, WallElement } from "@buildmind/schema";
import type { ViewportTransform } from "./coords";

export type SnapKind = "endpoint" | "intersection" | "midpoint" | "grid";

export interface SnapConfig {
  enabled: boolean;
  gridSpacingM: number;
  tolerancePx: number;
  enableGrid: boolean;
  enableEndpoints: boolean;
  enableMidpoints: boolean;
  enableIntersections: boolean;
}

export interface SnapResult {
  point: Point2D;
  kind: SnapKind | "none";
  distanceM: number;
}

function segmentIntersection(
  a1: Point2D,
  a2: Point2D,
  b1: Point2D,
  b2: Point2D
): Point2D | null {
  const dx1 = a2.x - a1.x;
  const dy1 = a2.y - a1.y;
  const dx2 = b2.x - b1.x;
  const dy2 = b2.y - b1.y;
  const denom = dx1 * dy2 - dy1 * dx2;
  if (Math.abs(denom) < 1e-9) return null;

  const t = ((b1.x - a1.x) * dy2 - (b1.y - a1.y) * dx2) / denom;
  const u = ((b1.x - a1.x) * dy1 - (b1.y - a1.y) * dx1) / denom;
  if (t >= -1e-6 && t <= 1 + 1e-6 && u >= -1e-6 && u <= 1 + 1e-6) {
    return { x: a1.x + t * dx1, y: a1.y + t * dy1 };
  }
  return null;
}

/**
 * Deterministic snapping with priority: endpoint > intersection > midpoint > grid.
 * Converts screen-space tolerancePx into world-space meters based on current zoom.
 */
export function findSnapPoint(
  worldCursor: Point2D,
  walls: WallElement[],
  vp: ViewportTransform,
  config: SnapConfig
): SnapResult {
  if (!config.enabled) {
    return { point: worldCursor, kind: "none", distanceM: 0 };
  }

  const worldTolM = config.tolerancePx / Math.max(vp.pixelsPerMeter, 1);

  const pickClosest = (candidates: Point2D[]): { pt: Point2D; dist: number } | null => {
    let best: Point2D | null = null;
    let bestDist = worldTolM;
    for (const c of candidates) {
      const d = Math.hypot(c.x - worldCursor.x, c.y - worldCursor.y);
      if (d <= bestDist) {
        bestDist = d;
        best = c;
      }
    }
    return best ? { pt: best, dist: bestDist } : null;
  };

  // 1. Endpoints
  if (config.enableEndpoints) {
    const endpoints: Point2D[] = [];
    for (const w of walls) {
      endpoints.push(w.start, w.end);
    }
    const ep = pickClosest(endpoints);
    if (ep) return { point: ep.pt, kind: "endpoint", distanceM: ep.dist };
  }

  // 2. Intersections
  if (config.enableIntersections && walls.length >= 2) {
    const intersections: Point2D[] = [];
    for (let i = 0; i < walls.length; i++) {
      for (let j = i + 1; j < walls.length; j++) {
        const w1 = walls[i];
        const w2 = walls[j];
        if (!w1 || !w2) continue;
        const inter = segmentIntersection(w1.start, w1.end, w2.start, w2.end);
        if (inter) intersections.push(inter);
      }
    }
    const ip = pickClosest(intersections);
    if (ip) return { point: ip.pt, kind: "intersection", distanceM: ip.dist };
  }

  // 3. Midpoints
  if (config.enableMidpoints) {
    const midpoints: Point2D[] = walls.map((w) => ({
      x: (w.start.x + w.end.x) / 2,
      y: (w.start.y + w.end.y) / 2,
    }));
    const mp = pickClosest(midpoints);
    if (mp) return { point: mp.pt, kind: "midpoint", distanceM: mp.dist };
  }

  // 4. Grid
  if (config.enableGrid && config.gridSpacingM > 0) {
    const gx = Math.round(worldCursor.x / config.gridSpacingM) * config.gridSpacingM;
    const gy = Math.round(worldCursor.y / config.gridSpacingM) * config.gridSpacingM;
    const dist = Math.hypot(gx - worldCursor.x, gy - worldCursor.y);
    if (dist <= worldTolM) {
      return {
        point: { x: Number(gx.toFixed(6)), y: Number(gy.toFixed(6)) },
        kind: "grid",
        distanceM: dist,
      };
    }
  }

  return { point: worldCursor, kind: "none", distanceM: 0 };
}

export function applyOrthoConstraint(start: Point2D, target: Point2D): Point2D {
  const dx = target.x - start.x;
  const dy = target.y - start.y;
  if (Math.abs(dx) >= Math.abs(dy)) {
    return { x: target.x, y: start.y };
  }
  return { x: start.x, y: target.y };
}

export function wallFootprintWorldPolygon(wall: WallElement): Point2D[] {
  const dx = wall.end.x - wall.start.x;
  const dy = wall.end.y - wall.start.y;
  const len = Math.hypot(dx, dy);
  if (len <= 1e-6) return [];
  const nx = -dy / len;
  const ny = dx / len;
  const hw = wall.thicknessM / 2;
  return [
    { x: wall.start.x + nx * hw, y: wall.start.y + ny * hw },
    { x: wall.end.x + nx * hw, y: wall.end.y + ny * hw },
    { x: wall.end.x - nx * hw, y: wall.end.y - ny * hw },
    { x: wall.start.x - nx * hw, y: wall.start.y - ny * hw },
  ];
}
