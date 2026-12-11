import React, { Component, useEffect, useMemo, useRef } from "react";
import { Canvas, ThreeEvent, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls, OrthographicCamera, PerspectiveCamera } from "@react-three/drei";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import type {
  Beam3DDescriptor,
  Column3DDescriptor,
  DerivedGeometryResponse,
  Geometry3DResponse,
  Opening3DDescriptor,
  ProjectModel,
  SimulationElementStatus,
  Slab3DDescriptor,
  Stair3DDescriptor,
  WallSegment3DDescriptor,
} from "@buildmind/schema";
import {
  CameraPreset,
  SelectedElement,
  useBuildMindStore,
  Viewer3DPreferences,
} from "../store/useBuildMindStore";
import {
  createColumnGeometry,
  createExtrudedPolygonGeometry,
  disposeBufferGeometries,
  getVisualMaterial,
  resolveMaterialLookup,
  VisualMaterialProps,
} from "./geometryBuilder";
import { canonicalToThree, degToRad } from "./threeCoords";

interface ErrorBoundaryProps {
  children: React.ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

class WebGLErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(err: unknown): ErrorBoundaryState {
    return {
      hasError: true,
      message: err instanceof Error ? err.message : "Failed to initialize 3D WebGL viewport.",
    };
  }

  render(): React.ReactNode {
    if (this.state.hasError) {
      return (
        <div
          data-testid="viewer3d-fallback"
          className="flex h-full w-full flex-col items-center justify-center bg-slate-950 p-6 text-center text-slate-200"
        >
          <p className="text-sm font-semibold text-amber-300">3D WebGL Viewport Unavailable</p>
          <p className="mt-2 max-w-md text-xs text-slate-400">{this.state.message}</p>
        </div>
      );
    }
    return this.props.children;
  }
}

interface BBoxThree {
  center: THREE.Vector3;
  radius: number;
}

function computeThreeBoundingSphere(geom3d: Geometry3DResponse | null): BBoxThree {
  if (!geom3d) {
    return { center: new THREE.Vector3(3, 1.5, -2.5), radius: 8 };
  }
  const b = geom3d.boundingBox;
  const minP = canonicalToThree(b.minX, b.maxY, b.minZ);
  const maxP = canonicalToThree(b.maxX, b.minY, b.maxZ);
  const cx = (minP[0] + maxP[0]) * 0.5;
  const cy = (minP[1] + maxP[1]) * 0.5;
  const cz = (minP[2] + maxP[2]) * 0.5;
  const dx = Math.max(2, Math.abs(b.maxX - b.minX));
  const dy = Math.max(2, Math.abs(b.maxZ - b.minZ));
  const dz = Math.max(2, Math.abs(b.maxY - b.minY));
  const radius = Math.max(4, Math.hypot(dx, dy, dz) * 0.65);
  return { center: new THREE.Vector3(cx, cy, cz), radius };
}

function getCameraPoseForPreset(preset: CameraPreset, bbox: BBoxThree): {
  pos: THREE.Vector3;
  target: THREE.Vector3;
} {
  const t = bbox.center.clone();
  const d = Math.max(6, bbox.radius * 1.9);
  switch (preset) {
    case "top":
      return { pos: new THREE.Vector3(t.x, t.y + d * 1.35, t.z + 0.01), target: t };
    case "front":
      return { pos: new THREE.Vector3(t.x, t.y + d * 0.15, t.z + d * 1.25), target: t };
    case "side":
      return { pos: new THREE.Vector3(t.x + d * 1.25, t.y + d * 0.15, t.z), target: t };
    case "fit":
    case "reset":
    case "isometric":
    default:
      return {
        pos: new THREE.Vector3(t.x + d * 0.78, t.y + d * 0.68, t.z + d * 0.85),
        target: t,
      };
  }
}

function RoomSpriteLabel({
  text,
  position,
}: {
  text: string;
  position: [number, number, number];
}) {
  const texture = useMemo(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 512;
    canvas.height = 128;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.fillStyle = "rgba(15, 23, 42, 0.82)";
      ctx.beginPath();
      ctx.roundRect(16, 20, 480, 88, 16);
      ctx.fill();
      ctx.strokeStyle = "rgba(56, 189, 248, 0.75)";
      ctx.lineWidth = 3;
      ctx.stroke();
      ctx.fillStyle = "#f8fafc";
      ctx.font = "bold 28px Inter, Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(text.slice(0, 32), 256, 64);
    }
    const tex = new THREE.CanvasTexture(canvas);
    tex.needsUpdate = true;
    return tex;
  }, [text]);

  useEffect(() => {
    return () => {
      texture.dispose();
    };
  }, [texture]);

  return (
    <sprite position={position} scale={[2.6, 0.65, 1]}>
      <spriteMaterial map={texture} transparent depthTest={false} />
    </sprite>
  );
}

function WallSegmentMesh({
  seg,
  material,
  selected,
  ghosted,
  xRay,
  wireframe,
  clippingPlanes,
  shadows,
  onSelect,
}: {
  seg: WallSegment3DDescriptor;
  material: VisualMaterialProps;
  selected: boolean;
  ghosted: boolean;
  xRay: boolean;
  wireframe: boolean;
  clippingPlanes: THREE.Plane[];
  shadows: boolean;
  onSelect: () => void;
}) {
  const geom = useMemo(
    () => createExtrudedPolygonGeometry(seg.footprint, seg.baseElevationM, seg.topElevationM),
    [seg.footprint, seg.baseElevationM, seg.topElevationM]
  );

  useEffect(() => {
    return () => {
      disposeBufferGeometries([geom]);
    };
  }, [geom]);

  const opacity = ghosted ? 0.2 : xRay ? 0.35 : material.opacity;
  const transparent = ghosted || xRay || material.transparent;

  return (
    <mesh
      geometry={geom}
      castShadow={shadows && !transparent}
      receiveShadow={shadows}
      onClick={(e: ThreeEvent<MouseEvent>) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      <meshStandardMaterial
        color={selected ? "#34d399" : material.color}
        emissive={selected ? "#065f46" : "#000000"}
        emissiveIntensity={selected ? 0.35 : 0}
        roughness={material.roughness}
        metalness={material.metalness}
        opacity={opacity}
        transparent={transparent}
        wireframe={wireframe}
        clippingPlanes={clippingPlanes}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

function OpeningMeshGroup({
  opening,
  material,
  selected,
  ghosted,
  wireframe,
  clippingPlanes,
  onSelect,
}: {
  opening: Opening3DDescriptor;
  material: VisualMaterialProps;
  selected: boolean;
  ghosted: boolean;
  wireframe: boolean;
  clippingPlanes: THREE.Plane[];
  onSelect: () => void;
}) {
  const [tx, ty, tz] = canonicalToThree(
    opening.center.x,
    opening.center.y,
    opening.sillElevationM
  );
  const f = Math.min(opening.frameThicknessM, opening.widthM * 0.2, opening.heightM * 0.2);
  const frameDepth = Math.max(0.06, opening.wallThicknessM * 0.72);
  const innerW = Math.max(0.1, opening.widthM - 2 * f);
  const innerH = Math.max(0.1, opening.heightM - (opening.openingType === "door" ? f : 2 * f));
  const frameColor = selected ? "#fbbf24" : material.color;
  const opacity = ghosted ? 0.22 : 1;

  const isDoor = opening.openingType === "door";
  const isWindow = opening.openingType === "window";
  const swingOut = opening.swingDirection.endsWith("out");
  const swingRight = opening.swingDirection.startsWith("right");
  const doorOpenAngle = (swingOut ? 1 : -1) * (swingRight ? -0.45 : 0.45);
  const leafThick = 0.04;

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    onSelect();
  };

  return (
    <group position={[tx, ty, tz]} rotation={[0, opening.angleRad, 0]} onClick={handleClick}>
      {/* Left jamb */}
      <mesh position={[-opening.widthM / 2 + f / 2, opening.heightM / 2, 0]}>
        <boxGeometry args={[f, opening.heightM, frameDepth]} />
        <meshStandardMaterial
          color={frameColor}
          roughness={material.roughness}
          transparent={ghosted}
          opacity={opacity}
          wireframe={wireframe}
          clippingPlanes={clippingPlanes}
        />
      </mesh>
      {/* Right jamb */}
      <mesh position={[opening.widthM / 2 - f / 2, opening.heightM / 2, 0]}>
        <boxGeometry args={[f, opening.heightM, frameDepth]} />
        <meshStandardMaterial
          color={frameColor}
          roughness={material.roughness}
          transparent={ghosted}
          opacity={opacity}
          wireframe={wireframe}
          clippingPlanes={clippingPlanes}
        />
      </mesh>
      {/* Top head frame */}
      <mesh position={[0, opening.heightM - f / 2, 0]}>
        <boxGeometry args={[innerW, f, frameDepth]} />
        <meshStandardMaterial
          color={frameColor}
          roughness={material.roughness}
          transparent={ghosted}
          opacity={opacity}
          wireframe={wireframe}
          clippingPlanes={clippingPlanes}
        />
      </mesh>

      {isWindow && (
        <>
          {/* Bottom sill frame */}
          <mesh position={[0, f / 2, 0]}>
            <boxGeometry args={[innerW, f, frameDepth * 1.15]} />
            <meshStandardMaterial
              color={frameColor}
              roughness={material.roughness}
              transparent={ghosted}
              opacity={opacity}
              wireframe={wireframe}
              clippingPlanes={clippingPlanes}
            />
          </mesh>
          {/* Center mullion for wider windows */}
          {innerW >= 0.9 && (
            <mesh position={[0, opening.heightM / 2, 0]}>
              <boxGeometry args={[f * 0.75, innerH, frameDepth * 0.65]} />
              <meshStandardMaterial
                color={frameColor}
                roughness={material.roughness}
                transparent={ghosted}
                opacity={opacity}
                wireframe={wireframe}
                clippingPlanes={clippingPlanes}
              />
            </mesh>
          )}
          {/* Glazing pane */}
          <mesh position={[0, opening.heightM / 2, 0]}>
            <boxGeometry args={[innerW, innerH, 0.018]} />
            <meshStandardMaterial
              color={selected ? "#7dd3fc" : "#93c5fd"}
              roughness={0.08}
              metalness={0.1}
              transparent
              opacity={ghosted ? 0.12 : 0.38}
              wireframe={wireframe}
              clippingPlanes={clippingPlanes}
            />
          </mesh>
        </>
      )}

      {isDoor && opening.leafCount === 1 && (
        <group
          position={[swingRight ? innerW / 2 : -innerW / 2, innerH / 2, 0]}
          rotation={[0, doorOpenAngle, 0]}
        >
          <mesh position={[swingRight ? -innerW / 2 : innerW / 2, 0, 0]}>
            <boxGeometry args={[innerW, innerH, leafThick]} />
            <meshStandardMaterial
              color={selected ? "#fcd34d" : material.color}
              roughness={0.6}
              transparent={ghosted}
              opacity={opacity}
              wireframe={wireframe}
              clippingPlanes={clippingPlanes}
            />
          </mesh>
        </group>
      )}

      {isDoor && opening.leafCount === 2 && (
        <>
          <group
            position={[-innerW / 2, innerH / 2, 0]}
            rotation={[0, swingOut ? 0.38 : -0.38, 0]}
          >
            <mesh position={[innerW / 4, 0, 0]}>
              <boxGeometry args={[innerW / 2 - 0.005, innerH, leafThick]} />
              <meshStandardMaterial
                color={selected ? "#fcd34d" : material.color}
                roughness={0.6}
                transparent={ghosted}
                opacity={opacity}
                wireframe={wireframe}
                clippingPlanes={clippingPlanes}
              />
            </mesh>
          </group>
          <group
            position={[innerW / 2, innerH / 2, 0]}
            rotation={[0, swingOut ? -0.38 : 0.38, 0]}
          >
            <mesh position={[-innerW / 4, 0, 0]}>
              <boxGeometry args={[innerW / 2 - 0.005, innerH, leafThick]} />
              <meshStandardMaterial
                color={selected ? "#fcd34d" : material.color}
                roughness={0.6}
                transparent={ghosted}
                opacity={opacity}
                wireframe={wireframe}
                clippingPlanes={clippingPlanes}
              />
            </mesh>
          </group>
        </>
      )}
    </group>
  );
}

function SlabMesh({
  slab,
  material,
  selected,
  ghosted,
  wireframe,
  clippingPlanes,
  shadows,
  onSelect,
}: {
  slab: Slab3DDescriptor;
  material: VisualMaterialProps;
  selected: boolean;
  ghosted: boolean;
  wireframe: boolean;
  clippingPlanes: THREE.Plane[];
  shadows: boolean;
  onSelect: () => void;
}) {
  const geom = useMemo(
    () => createExtrudedPolygonGeometry(slab.polygon, slab.bottomElevationM, slab.topElevationM),
    [slab.polygon, slab.bottomElevationM, slab.topElevationM]
  );

  useEffect(() => {
    return () => {
      disposeBufferGeometries([geom]);
    };
  }, [geom]);

  const opacity = ghosted ? 0.2 : material.opacity;
  const transparent = ghosted || material.transparent;

  return (
    <mesh
      geometry={geom}
      receiveShadow={shadows}
      castShadow={shadows && !transparent}
      onClick={(e: ThreeEvent<MouseEvent>) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      <meshStandardMaterial
        color={selected ? "#38bdf8" : material.color}
        emissive={selected ? "#0369a1" : "#000000"}
        emissiveIntensity={selected ? 0.3 : 0}
        roughness={material.roughness}
        metalness={material.metalness}
        transparent={transparent}
        opacity={opacity}
        wireframe={wireframe}
        clippingPlanes={clippingPlanes}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

function ColumnMesh({
  col,
  material,
  selected,
  ghosted,
  wireframe,
  clippingPlanes,
  shadows,
  onSelect,
}: {
  col: Column3DDescriptor;
  material: VisualMaterialProps;
  selected: boolean;
  ghosted: boolean;
  wireframe: boolean;
  clippingPlanes: THREE.Plane[];
  shadows: boolean;
  onSelect: () => void;
}) {
  const h = col.topElevationM - col.baseElevationM;
  const geom = useMemo(
    () => createColumnGeometry(col.shape, col.widthM, col.depthM, col.diameterM, h),
    [col.shape, col.widthM, col.depthM, col.diameterM, h]
  );

  useEffect(() => {
    return () => {
      disposeBufferGeometries([geom]);
    };
  }, [geom]);

  const [tx, ty, tz] = canonicalToThree(
    col.position.x,
    col.position.y,
    col.baseElevationM + h * 0.5
  );
  const opacity = ghosted ? 0.22 : material.opacity;

  return (
    <mesh
      geometry={geom}
      position={[tx, ty, tz]}
      rotation={[0, degToRad(col.rotationDeg), 0]}
      castShadow={shadows && !ghosted}
      receiveShadow={shadows}
      onClick={(e: ThreeEvent<MouseEvent>) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      <meshStandardMaterial
        color={selected ? "#f59e0b" : material.color}
        emissive={selected ? "#78350f" : "#000000"}
        emissiveIntensity={selected ? 0.3 : 0}
        roughness={material.roughness}
        metalness={material.metalness}
        transparent={ghosted || material.transparent}
        opacity={opacity}
        wireframe={wireframe}
        clippingPlanes={clippingPlanes}
      />
    </mesh>
  );
}

function BeamMesh({
  beam,
  material,
  selected,
  ghosted,
  wireframe,
  clippingPlanes,
  shadows,
  onSelect,
}: {
  beam: Beam3DDescriptor;
  material: VisualMaterialProps;
  selected: boolean;
  ghosted: boolean;
  wireframe: boolean;
  clippingPlanes: THREE.Plane[];
  shadows: boolean;
  onSelect: () => void;
}) {
  const dx = beam.end.x - beam.start.x;
  const dy = beam.end.y - beam.start.y;
  const len = Math.max(0.05, Math.hypot(dx, dy));
  const theta = Math.atan2(dy, dx);
  const midX = (beam.start.x + beam.end.x) * 0.5;
  const midY = (beam.start.y + beam.end.y) * 0.5;
  const midZ = (beam.bottomElevationM + beam.topElevationM) * 0.5;
  const [tx, ty, tz] = canonicalToThree(midX, midY, midZ);
  const opacity = ghosted ? 0.22 : material.opacity;

  return (
    <mesh
      position={[tx, ty, tz]}
      rotation={[0, theta, 0]}
      castShadow={shadows && !ghosted}
      receiveShadow={shadows}
      onClick={(e: ThreeEvent<MouseEvent>) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      <boxGeometry args={[len, beam.depthM, beam.widthM]} />
      <meshStandardMaterial
        color={selected ? "#c084fc" : material.color}
        emissive={selected ? "#581c87" : "#000000"}
        emissiveIntensity={selected ? 0.3 : 0}
        roughness={material.roughness}
        metalness={material.metalness}
        transparent={ghosted || material.transparent}
        opacity={opacity}
        wireframe={wireframe}
        clippingPlanes={clippingPlanes}
      />
    </mesh>
  );
}

function StairMeshGroup({
  stair,
  material,
  selected,
  ghosted,
  wireframe,
  clippingPlanes,
  shadows,
  onSelect,
}: {
  stair: Stair3DDescriptor;
  material: VisualMaterialProps;
  selected: boolean;
  ghosted: boolean;
  wireframe: boolean;
  clippingPlanes: THREE.Plane[];
  shadows: boolean;
  onSelect: () => void;
}) {
  const stepGeoms = useMemo(() => {
    const gs = stair.steps.map((step) =>
      createExtrudedPolygonGeometry(step.polygon, step.bottomElevationM, step.topElevationM)
    );
    if (
      stair.landingPolygon &&
      stair.landingPolygon.length >= 3 &&
      stair.landingBottomM != null &&
      stair.landingTopM != null
    ) {
      gs.push(
        createExtrudedPolygonGeometry(
          stair.landingPolygon,
          stair.landingBottomM,
          stair.landingTopM
        )
      );
    }
    return gs;
  }, [stair]);

  useEffect(() => {
    return () => {
      disposeBufferGeometries(stepGeoms);
    };
  }, [stepGeoms]);

  const opacity = ghosted ? 0.25 : material.opacity;

  return (
    <group
      onClick={(e: ThreeEvent<MouseEvent>) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      {stepGeoms.map((geom, i) => (
        <mesh key={i} geometry={geom} castShadow={shadows && !ghosted} receiveShadow={shadows}>
          <meshStandardMaterial
            color={selected ? "#2dd4bf" : material.color}
            emissive={selected ? "#115e59" : "#000000"}
            emissiveIntensity={selected ? 0.3 : 0}
            roughness={material.roughness}
            metalness={material.metalness}
            transparent={ghosted || material.transparent}
            opacity={opacity}
            wireframe={wireframe}
            clippingPlanes={clippingPlanes}
            side={THREE.DoubleSide}
          />
        </mesh>
      ))}
    </group>
  );
}

function SceneController({
  geom3d,
  viewer3d,
  cameraCommand,
  screenshotSeq,
  projectName,
  onScreenshotSaved,
  onExitWalkthrough,
}: {
  geom3d: Geometry3DResponse | null;
  viewer3d: Viewer3DPreferences;
  cameraCommand: { preset: CameraPreset; seq: number } | null;
  screenshotSeq: number;
  projectName: string;
  onScreenshotSaved?: (dataUrl: string) => void;
  onExitWalkthrough: () => void;
}) {
  const { camera, gl, scene } = useThree();
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const pressedKeys = useRef<Set<string>>(new Set());
  const bbox = useMemo(() => computeThreeBoundingSphere(geom3d), [geom3d]);

  // Apply camera presets or initial auto-fit when project loads
  useEffect(() => {
    const preset: CameraPreset = cameraCommand?.preset ?? "isometric";
    const pose = getCameraPoseForPreset(preset, bbox);
    camera.position.copy(pose.pos);
    camera.lookAt(pose.target);
    if (controlsRef.current) {
      controlsRef.current.target.copy(pose.target);
      controlsRef.current.update();
    }
  }, [cameraCommand?.seq, bbox.center.x, bbox.center.y, bbox.center.z, viewer3d.projection]);

  // Walkthrough keyboard navigation (WASD + Arrows, Escape exits)
  useEffect(() => {
    if (!viewer3d.walkthroughMode) {
      pressedKeys.current.clear();
      return;
    }
    const down = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onExitWalkthrough();
        return;
      }
      pressedKeys.current.add(e.key.toLowerCase());
    };
    const up = (e: KeyboardEvent) => {
      pressedKeys.current.delete(e.key.toLowerCase());
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
    };
  }, [viewer3d.walkthroughMode, onExitWalkthrough]);

  useFrame((_state, delta) => {
    if (!viewer3d.walkthroughMode) return;
    const keys = pressedKeys.current;
    if (keys.size === 0) return;

    const speed = 3.5 * Math.min(delta, 0.1);
    const forward = new THREE.Vector3();
    camera.getWorldDirection(forward);
    forward.y = 0;
    if (forward.lengthSq() > 1e-6) forward.normalize();
    const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, 1, 0)).normalize();

    const move = new THREE.Vector3();
    if (keys.has("w") || keys.has("arrowup")) move.add(forward);
    if (keys.has("s") || keys.has("arrowdown")) move.sub(forward);
    if (keys.has("d") || keys.has("arrowright")) move.add(right);
    if (keys.has("a") || keys.has("arrowleft")) move.sub(right);

    if (move.lengthSq() > 0) {
      move.normalize().multiplyScalar(speed);
      camera.position.add(move);
      camera.position.y = Math.max(1.6, camera.position.y);
      if (controlsRef.current) {
        controlsRef.current.target.add(move);
        controlsRef.current.update();
      }
    }
  });

  // Handle PNG screenshot export cleanly via gl.domElement
  const prevShotSeq = useRef<number>(screenshotSeq);
  useEffect(() => {
    if (screenshotSeq === prevShotSeq.current || screenshotSeq <= 0) return;
    prevShotSeq.current = screenshotSeq;
    gl.render(scene, camera);
    const dataUrl = gl.domElement.toDataURL("image/png");
    (window as unknown as Record<string, unknown>).__buildmindLastScreenshotDataUrl = dataUrl;
    onScreenshotSaved?.(dataUrl);

    const safeName = (projectName || "buildmind").toLowerCase().replace(/[^a-z0-9-_]+/g, "-");
    const rev = geom3d?.revision ?? 0;
    const link = document.createElement("a");
    link.href = dataUrl;
    link.download = `${safeName}-rev${rev}-3d.png`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }, [screenshotSeq, gl, scene, camera, projectName, geom3d?.revision, onScreenshotSaved]);

  return (
    <>
      {viewer3d.projection === "orthographic" ? (
        <OrthographicCamera makeDefault zoom={38} near={-100} far={500} position={[12, 10, 12]} />
      ) : (
        <PerspectiveCamera makeDefault fov={45} near={0.1} far={500} position={[12, 10, 12]} />
      )}
      <OrbitControls
        ref={controlsRef}
        makeDefault
        enableDamping
        dampingFactor={0.08}
        maxPolarAngle={Math.PI * 0.495}
      />
    </>
  );
}

function resolveSimMaterial(
  base: VisualMaterialProps,
  sim: SimulationElementStatus | undefined,
  baseGhosted: boolean,
  hideFuture: boolean
): { visible: boolean; ghosted: boolean; material: VisualMaterialProps } {
  if (!sim) return { visible: true, ghosted: baseGhosted, material: base };
  if (sim.state === "future") {
    if (hideFuture) return { visible: false, ghosted: true, material: base };
    return {
      visible: true,
      ghosted: true,
      material: { ...base, color: "#64748b", opacity: 0.22 },
    };
  }
  if (sim.state === "no_actual_data") {
    return {
      visible: true,
      ghosted: true,
      material: { ...base, color: "#475569", opacity: 0.3 },
    };
  }
  if (sim.state === "in_progress") {
    return {
      visible: true,
      ghosted: false,
      material: { ...base, color: "#f59e0b", opacity: 0.92 },
    };
  }
  if (sim.state === "delayed") {
    return {
      visible: true,
      ghosted: false,
      material: { ...base, color: "#ef4444", opacity: 0.95 },
    };
  }
  // completed -> keep canonical visual appearance
  return { visible: true, ghosted: baseGhosted, material: base };
}

interface BuildingSceneContentProps {
  project: ProjectModel;
  geom3d: Geometry3DResponse;
  derivedGeometry: DerivedGeometryResponse | null;
  activeLevelId: string;
  selectedElement: SelectedElement | null;
  viewer3d: Viewer3DPreferences;
  cameraCommand: { preset: CameraPreset; seq: number } | null;
  screenshotSeq: number;
  simulationStatuses?: Record<string, SimulationElementStatus>;
  hideFutureIn4D?: boolean;
  onSelectElement: (sel: SelectedElement | null) => void;
  onExitWalkthrough: () => void;
  onScreenshotSaved?: (dataUrl: string) => void;
}

function BuildingSceneContent({
  project,
  geom3d,
  derivedGeometry,
  activeLevelId,
  selectedElement,
  viewer3d,
  cameraCommand,
  screenshotSeq,
  simulationStatuses,
  hideFutureIn4D = false,
  onSelectElement,
  onExitWalkthrough,
  onScreenshotSaved,
}: BuildingSceneContentProps) {
  const matLookup = useMemo(() => resolveMaterialLookup(project.materials), [project.materials]);
  const hiddenSet = useMemo(
    () => new Set(viewer3d.hiddenLevelIds),
    [viewer3d.hiddenLevelIds]
  );

  const clippingPlanes = useMemo(() => {
    if (!viewer3d.sectionEnabled) return [];
    const offset = viewer3d.sectionOffsetM;
    if (viewer3d.sectionAxis === "y") {
      return [new THREE.Plane(new THREE.Vector3(0, -1, 0), offset)];
    }
    if (viewer3d.sectionAxis === "x") {
      return [new THREE.Plane(new THREE.Vector3(-1, 0, 0), offset)];
    }
    return [new THREE.Plane(new THREE.Vector3(0, 0, -1), offset)];
  }, [viewer3d.sectionEnabled, viewer3d.sectionAxis, viewer3d.sectionOffsetM]);

  const isLevelVisible = (levelId: string): { visible: boolean; ghosted: boolean } => {
    if (hiddenSet.has(levelId)) return { visible: false, ghosted: false };
    if (viewer3d.floorVisibility === "active_only") {
      return { visible: levelId === activeLevelId, ghosted: false };
    }
    if (viewer3d.floorVisibility === "active_highlight") {
      return { visible: true, ghosted: levelId !== activeLevelId };
    }
    return { visible: true, ghosted: false };
  };

  const levelElevationMap = useMemo(() => {
    const map = new Map<string, number>();
    for (const lvl of project.levels) map.set(lvl.id, lvl.elevationM);
    return map;
  }, [project.levels]);

  return (
    <>
      <color attach="background" args={["#0f172a"]} />
      <ambientLight intensity={0.55} />
      <hemisphereLight args={["#e0f2fe", "#334155", 0.55]} />
      <directionalLight
        position={[18, 28, 16]}
        intensity={1.15}
        castShadow={viewer3d.shadowsEnabled}
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
        shadow-camera-near={1}
        shadow-camera-far={90}
        shadow-camera-left={-25}
        shadow-camera-right={25}
        shadow-camera-top={25}
        shadow-camera-bottom={-25}
      />

      <SceneController
        geom3d={geom3d}
        viewer3d={viewer3d}
        cameraCommand={cameraCommand}
        screenshotSeq={screenshotSeq}
        projectName={project.metadata.name}
        onExitWalkthrough={onExitWalkthrough}
        onScreenshotSaved={onScreenshotSaved}
      />

      {/* Ground reference plane (clicks deselect) */}
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, -0.02, 0]}
        receiveShadow={viewer3d.shadowsEnabled}
        onClick={() => onSelectElement(null)}
      >
        <planeGeometry args={[120, 120]} />
        <meshStandardMaterial color="#1e293b" roughness={0.95} metalness={0} />
      </mesh>

      {viewer3d.showGrid && (
        <gridHelper args={[60, 60, "#475569", "#334155"]} position={[0, -0.01, 0]} />
      )}

      {/* Section plane guide */}
      {viewer3d.sectionEnabled && (
        <mesh
          position={
            viewer3d.sectionAxis === "y"
              ? [3, viewer3d.sectionOffsetM, -3]
              : viewer3d.sectionAxis === "x"
                ? [viewer3d.sectionOffsetM, 2, -3]
                : [3, 2, viewer3d.sectionOffsetM]
          }
          rotation={
            viewer3d.sectionAxis === "y"
              ? [-Math.PI / 2, 0, 0]
              : viewer3d.sectionAxis === "x"
                ? [0, Math.PI / 2, 0]
                : [0, 0, 0]
          }
        >
          <planeGeometry args={[28, 28]} />
          <meshBasicMaterial
            color="#38bdf8"
            transparent
            opacity={0.08}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
      )}

      {/* Slabs */}
      {geom3d.slabs.map((slab) => {
        const vis = isLevelVisible(slab.levelId);
        if (!vis.visible) return null;
        const sim = resolveSimMaterial(
          getVisualMaterial(matLookup, slab.materialId),
          simulationStatuses?.[slab.elementId],
          vis.ghosted,
          hideFutureIn4D
        );
        if (!sim.visible) return null;
        return (
          <SlabMesh
            key={slab.elementId}
            slab={slab}
            material={sim.material}
            selected={selectedElement?.kind === "slab" && selectedElement.id === slab.elementId}
            ghosted={sim.ghosted}
            wireframe={viewer3d.wireframe}
            clippingPlanes={clippingPlanes}
            shadows={viewer3d.shadowsEnabled}
            onSelect={() => onSelectElement({ kind: "slab", id: slab.elementId })}
          />
        );
      })}

      {/* Segmented wall meshes */}
      {geom3d.wallSegments.map((seg, idx) => {
        const vis = isLevelVisible(seg.levelId);
        if (!vis.visible) return null;
        const sim = resolveSimMaterial(
          getVisualMaterial(matLookup, seg.materialId),
          simulationStatuses?.[seg.elementId],
          vis.ghosted,
          hideFutureIn4D
        );
        if (!sim.visible) return null;
        return (
          <WallSegmentMesh
            key={`${seg.elementId}-${seg.subId}-${idx}`}
            seg={seg}
            material={sim.material}
            selected={selectedElement?.kind === "wall" && selectedElement.id === seg.elementId}
            ghosted={sim.ghosted}
            xRay={viewer3d.xRayWalls}
            wireframe={viewer3d.wireframe}
            clippingPlanes={clippingPlanes}
            shadows={viewer3d.shadowsEnabled}
            onSelect={() => onSelectElement({ kind: "wall", id: seg.elementId })}
          />
        );
      })}

      {/* Hosted openings (doors, windows) */}
      {geom3d.openings.map((op) => {
        const vis = isLevelVisible(op.levelId);
        if (!vis.visible) return null;
        const sim = resolveSimMaterial(
          getVisualMaterial(matLookup, op.materialId),
          simulationStatuses?.[op.elementId],
          vis.ghosted,
          hideFutureIn4D
        );
        if (!sim.visible) return null;
        return (
          <OpeningMeshGroup
            key={op.elementId}
            opening={op}
            material={sim.material}
            selected={selectedElement?.kind === "opening" && selectedElement.id === op.elementId}
            ghosted={sim.ghosted}
            wireframe={viewer3d.wireframe}
            clippingPlanes={clippingPlanes}
            onSelect={() => onSelectElement({ kind: "opening", id: op.elementId })}
          />
        );
      })}

      {/* Columns */}
      {geom3d.columns.map((col) => {
        const vis = isLevelVisible(col.levelId);
        if (!vis.visible) return null;
        const sim = resolveSimMaterial(
          getVisualMaterial(matLookup, col.materialId),
          simulationStatuses?.[col.elementId],
          vis.ghosted,
          hideFutureIn4D
        );
        if (!sim.visible) return null;
        return (
          <ColumnMesh
            key={col.elementId}
            col={col}
            material={sim.material}
            selected={selectedElement?.kind === "column" && selectedElement.id === col.elementId}
            ghosted={sim.ghosted}
            wireframe={viewer3d.wireframe}
            clippingPlanes={clippingPlanes}
            shadows={viewer3d.shadowsEnabled}
            onSelect={() => onSelectElement({ kind: "column", id: col.elementId })}
          />
        );
      })}

      {/* Beams */}
      {geom3d.beams.map((beam) => {
        const vis = isLevelVisible(beam.levelId);
        if (!vis.visible) return null;
        const sim = resolveSimMaterial(
          getVisualMaterial(matLookup, beam.materialId),
          simulationStatuses?.[beam.elementId],
          vis.ghosted,
          hideFutureIn4D
        );
        if (!sim.visible) return null;
        return (
          <BeamMesh
            key={beam.elementId}
            beam={beam}
            material={sim.material}
            selected={selectedElement?.kind === "beam" && selectedElement.id === beam.elementId}
            ghosted={sim.ghosted}
            wireframe={viewer3d.wireframe}
            clippingPlanes={clippingPlanes}
            shadows={viewer3d.shadowsEnabled}
            onSelect={() => onSelectElement({ kind: "beam", id: beam.elementId })}
          />
        );
      })}

      {/* Stairs */}
      {geom3d.stairs.map((stair) => {
        const vis = isLevelVisible(stair.levelId);
        if (!vis.visible) return null;
        const sim = resolveSimMaterial(
          getVisualMaterial(matLookup, stair.materialId),
          simulationStatuses?.[stair.elementId],
          vis.ghosted,
          hideFutureIn4D
        );
        if (!sim.visible) return null;
        return (
          <StairMeshGroup
            key={stair.elementId}
            stair={stair}
            material={sim.material}
            selected={selectedElement?.kind === "stair" && selectedElement.id === stair.elementId}
            ghosted={sim.ghosted}
            wireframe={viewer3d.wireframe}
            clippingPlanes={clippingPlanes}
            shadows={viewer3d.shadowsEnabled}
            onSelect={() => onSelectElement({ kind: "stair", id: stair.elementId })}
          />
        );
      })}

      {/* Room floating labels */}
      {viewer3d.showRoomLabels &&
        derivedGeometry?.levels.map((lvl) => {
          const vis = isLevelVisible(lvl.levelId);
          if (!vis.visible) return null;
          const elev = levelElevationMap.get(lvl.levelId) ?? 0;
          return lvl.roomDetection.rooms.map((rm) => {
            const poly = rm.polygon;
            const cx =
              poly.length > 0 ? poly.reduce((s, p) => s + p.x, 0) / poly.length : 0;
            const cy =
              poly.length > 0 ? poly.reduce((s, p) => s + p.y, 0) / poly.length : 0;
            const [tx, ty, tz] = canonicalToThree(cx, cy, elev + 1.4);
            return (
              <RoomSpriteLabel
                key={rm.id}
                text={`${rm.name} (${rm.clearAreaSqm.toFixed(1)} m²)`}
                position={[tx, ty, tz]}
              />
            );
          });
        })}
    </>
  );
}

export function Viewer3DCanvas({
  onScreenshotSaved,
  simulationStatuses,
  hideFutureIn4D = false,
}: {
  onScreenshotSaved?: (dataUrl: string) => void;
  simulationStatuses?: Record<string, SimulationElementStatus>;
  hideFutureIn4D?: boolean;
}) {
  const {
    activeProject,
    geometry3d,
    derivedGeometry,
    activeLevelId,
    selectedElement,
    viewer3d,
    cameraCommand,
    screenshotSeq,
    setSelectedElement,
    updateViewer3D,
  } = useBuildMindStore();

  if (!activeProject || !geometry3d) {
    return (
      <div className="flex h-full w-full items-center justify-center bg-slate-950 text-xs text-slate-400">
        Open or create a project to generate 3D BIM geometry.
      </div>
    );
  }

  return (
    <div
      data-testid="viewer3d-container"
      className="relative h-full w-full select-none overflow-hidden bg-slate-950"
    >
      <WebGLErrorBoundary>
        <Canvas
          gl={{ preserveDrawingBuffer: true, localClippingEnabled: true, antialias: true }}
          shadows={viewer3d.shadowsEnabled}
          dpr={[1, 2]}
          onPointerMissed={() => setSelectedElement(null)}
        >
          <BuildingSceneContent
            project={activeProject}
            geom3d={geometry3d}
            derivedGeometry={derivedGeometry}
            activeLevelId={activeLevelId}
            selectedElement={selectedElement}
            viewer3d={viewer3d}
            cameraCommand={cameraCommand}
            screenshotSeq={screenshotSeq}
            simulationStatuses={simulationStatuses}
            hideFutureIn4D={hideFutureIn4D}
            onSelectElement={setSelectedElement}
            onExitWalkthrough={() => updateViewer3D({ walkthroughMode: false })}
            onScreenshotSaved={onScreenshotSaved}
          />
        </Canvas>
      </WebGLErrorBoundary>

      {/* HUD badges */}
      <div className="pointer-events-none absolute left-3 top-3 flex flex-wrap items-center gap-2 text-[11px]">
        <span className="rounded bg-slate-900/85 px-2 py-0.5 font-medium text-sky-300 ring-1 ring-slate-700">
          3D BIM • Rev {geometry3d.revision} •{" "}
          {viewer3d.projection === "orthographic" ? "Ortho" : "Persp"}
        </span>
        <span className="rounded bg-slate-900/85 px-2 py-0.5 text-slate-300 ring-1 ring-slate-700">
          {geometry3d.wallSegments.length} wall segs • {geometry3d.openings.length} openings •{" "}
          {geometry3d.slabs.length} slabs
        </span>
        {viewer3d.walkthroughMode && (
          <span className="rounded bg-amber-950/90 px-2 py-0.5 text-amber-200 ring-1 ring-amber-500">
            Walkthrough: WASD/Arrows to move • Esc to exit
          </span>
        )}
      </div>

      {/* Compass / North indicator */}
      <div className="pointer-events-none absolute bottom-3 right-3 rounded bg-slate-900/85 px-2.5 py-1 text-[10px] text-slate-300 ring-1 ring-slate-700">
        Axes: +X East • -Z North • +Y Up
      </div>
    </div>
  );
}
