import type { Point2D } from "@buildmind/schema";

/**
 * Canonical BuildMind coordinates are right-handed meters:
 *   +X = East, +Y = North, +Z = Elevation (Up).
 *
 * Three.js scene coordinates are right-handed meters:
 *   +X = East, +Y = Elevation (Up), -Z = North (+Z = South).
 */
export const THREE_COORDINATE_CONVENTION =
  "canonical(+X East, +Y North, +Z Elevation) -> threejs(+X East, +Y Elevation, -Z North)";

export type Vec3Tuple = [number, number, number];

export function canonicalToThree(x: number, y: number, z = 0): Vec3Tuple {
  return [x, z, -y];
}

export function threeToCanonical(tx: number, ty: number, tz: number): { x: number; y: number; z: number } {
  return { x: tx, y: -tz, z: ty };
}

export function degToRad(deg: number): number {
  return (deg * Math.PI) / 180;
}

/** Signed polygon area in canonical 2D XY (positive = CCW, negative = CW). */
export function signedPolygonArea2D(points: readonly Point2D[]): number {
  if (points.length < 3) return 0;
  let sum = 0;
  for (let i = 0; i < points.length; i++) {
    const a = points[i];
    const b = points[(i + 1) % points.length];
    if (!a || !b) continue;
    sum += a.x * b.y - b.x * a.y;
  }
  return sum * 0.5;
}

/** Ensure polygon ring is counter-clockwise in canonical XY for clean 3D outward normals. */
export function ensureCCWPolygon(points: readonly Point2D[]): Point2D[] {
  if (points.length < 3) return [...points];
  return signedPolygonArea2D(points) < 0 ? [...points].reverse() : [...points];
}
