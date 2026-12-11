import * as THREE from "three";
import type { MaterialDefinition, Point2D } from "@buildmind/schema";
import { ensureCCWPolygon } from "./threeCoords";

export interface VisualMaterialProps {
  id: string;
  name: string;
  color: string;
  roughness: number;
  metalness: number;
  opacity: number;
  transparent: boolean;
}

const FALLBACK_MATERIAL: VisualMaterialProps = {
  id: "fallback",
  name: "Default Architectural Material",
  color: "#cbd5e1",
  roughness: 0.75,
  metalness: 0.05,
  opacity: 1,
  transparent: false,
};

export function resolveMaterialLookup(
  materials: readonly MaterialDefinition[]
): Map<string, VisualMaterialProps> {
  const map = new Map<string, VisualMaterialProps>();
  for (const mat of materials) {
    const opacity = Math.min(1, Math.max(0.05, mat.opacity ?? 1));
    map.set(mat.id, {
      id: mat.id,
      name: mat.name,
      color: mat.colorHex || FALLBACK_MATERIAL.color,
      roughness: mat.roughness ?? 0.75,
      metalness: mat.metalness ?? 0.05,
      opacity,
      transparent: opacity < 0.999,
    });
  }
  return map;
}

export function getVisualMaterial(
  lookup: ReadonlyMap<string, VisualMaterialProps>,
  materialId: string
): VisualMaterialProps {
  return lookup.get(materialId) ?? FALLBACK_MATERIAL;
}

/**
 * Extrude a canonical 2D polygon `(x_can, y_can)` vertically from `bottomElevationM`
 * to `topElevationM` in Three.js coordinates `(x_can, z_can, -y_can)` with valid outward normals.
 */
export function createExtrudedPolygonGeometry(
  polygon: readonly Point2D[],
  bottomElevationM: number,
  topElevationM: number
): THREE.BufferGeometry {
  const height = topElevationM - bottomElevationM;
  if (polygon.length < 3 || height <= 1e-5) {
    return new THREE.BoxGeometry(0.001, 0.001, 0.001);
  }

  const ccw = ensureCCWPolygon(polygon);
  const first = ccw[0];
  if (!first) {
    return new THREE.BoxGeometry(0.001, 0.001, 0.001);
  }
  const shape = new THREE.Shape();
  shape.moveTo(first.x, first.y);
  for (let i = 1; i < ccw.length; i++) {
    const pt = ccw[i];
    if (pt) shape.lineTo(pt.x, pt.y);
  }
  shape.closePath();

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: height,
    bevelEnabled: false,
    curveSegments: 1,
    steps: 1,
  });

  // Proper rotation (det = +1): (sx, sy, sz) -> (sx, sz, -sy), mapping canonical +Y to Three -Z
  // and extrusion depth +Z_shape to Three +Y while preserving outward face winding.
  geom.rotateX(-Math.PI / 2);
  geom.translate(0, bottomElevationM, 0);
  geom.computeVertexNormals();
  geom.computeBoundingBox();
  geom.computeBoundingSphere();
  return geom;
}

/**
 * Create a Three.js BufferGeometry representing an extruded column (rectangular or circular).
 */
export function createColumnGeometry(
  shape: "rectangular" | "circular",
  widthM: number,
  depthM: number,
  diameterM: number,
  heightM: number
): THREE.BufferGeometry {
  const h = Math.max(0.05, heightM);
  if (shape === "circular") {
    const r = Math.max(0.05, diameterM * 0.5);
    const geom = new THREE.CylinderGeometry(r, r, h, 24);
    geom.computeVertexNormals();
    return geom;
  }
  const geom = new THREE.BoxGeometry(Math.max(0.05, widthM), h, Math.max(0.05, depthM));
  geom.computeVertexNormals();
  return geom;
}

/** Helper to safely dispose Three.js geometries when memoized descriptors rebuild. */
export function disposeBufferGeometries(geometries: readonly THREE.BufferGeometry[]): void {
  for (const g of geometries) {
    g.dispose();
  }
}
