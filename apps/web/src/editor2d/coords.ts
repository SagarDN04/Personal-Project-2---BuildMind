import type { Point2D, WallElement } from "@buildmind/schema";

/**
 * BuildMind 2D Coordinate Convention:
 * - World space: SI meters, local Cartesian (+X East/Right, +Y North/Up).
 * - Screen space: Konva canvas pixels (+X Right, +Y Down).
 */
export interface ViewportTransform {
  offsetX: number; // screen X (px) of world (0, 0)
  offsetY: number; // screen Y (px) of world (0, 0)
  pixelsPerMeter: number;
}

export const MIN_PPM = 12;
export const MAX_PPM = 400;

export function worldToScreen(
  worldX: number,
  worldY: number,
  vp: ViewportTransform
): Point2D {
  return {
    x: vp.offsetX + worldX * vp.pixelsPerMeter,
    y: vp.offsetY - worldY * vp.pixelsPerMeter,
  };
}

export function screenToWorld(
  screenX: number,
  screenY: number,
  vp: ViewportTransform
): Point2D {
  return {
    x: (screenX - vp.offsetX) / vp.pixelsPerMeter,
    y: (vp.offsetY - screenY) / vp.pixelsPerMeter,
  };
}

export function zoomAroundScreenPoint(
  vp: ViewportTransform,
  screenX: number,
  screenY: number,
  zoomFactor: number
): ViewportTransform {
  const nextPpm = Math.min(MAX_PPM, Math.max(MIN_PPM, vp.pixelsPerMeter * zoomFactor));
  const worldAnchor = screenToWorld(screenX, screenY, vp);
  return {
    pixelsPerMeter: nextPpm,
    offsetX: screenX - worldAnchor.x * nextPpm,
    offsetY: screenY + worldAnchor.y * nextPpm,
  };
}

export function computeZoomToFit(
  walls: WallElement[],
  plotWidthM: number,
  plotDepthM: number,
  canvasWidth: number,
  canvasHeight: number
): ViewportTransform {
  let minX = 0;
  let minY = 0;
  let maxX = plotWidthM;
  let maxY = plotDepthM;

  for (const w of walls) {
    minX = Math.min(minX, w.start.x, w.end.x);
    minY = Math.min(minY, w.start.y, w.end.y);
    maxX = Math.max(maxX, w.start.x, w.end.x);
    maxY = Math.max(maxY, w.start.y, w.end.y);
  }

  const worldW = Math.max(maxX - minX, 2);
  const worldH = Math.max(maxY - minY, 2);
  const padFactor = 0.8;
  const safeW = Math.max(canvasWidth, 300);
  const safeH = Math.max(canvasHeight, 300);
  const ppm = Math.min(
    MAX_PPM,
    Math.max(MIN_PPM, Math.min((safeW * padFactor) / worldW, (safeH * padFactor) / worldH))
  );

  const centerWX = (minX + maxX) / 2;
  const centerWY = (minY + maxY) / 2;

  return {
    pixelsPerMeter: ppm,
    offsetX: safeW / 2 - centerWX * ppm,
    offsetY: safeH / 2 + centerWY * ppm,
  };
}
