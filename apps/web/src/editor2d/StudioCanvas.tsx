import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Circle, Group, Layer, Line, Rect, Stage, Text } from "react-konva";
import type Konva from "konva";
import type {
  BeamElement,
  ColumnElement,
  DerivedRoom,
  OpeningElement,
  Point2D,
  ProjectModel,
  SlabElement,
  StairElement,
  WallElement,
} from "@buildmind/schema";
import { useBuildMindStore } from "../store/useBuildMindStore";
import { formatArea, formatLength, parseLengthToMeters } from "../utils/units";
import {
  computeZoomToFit,
  screenToWorld,
  worldToScreen,
  zoomAroundScreenPoint,
} from "./coords";
import {
  computeDoorLeavesAndArcsWorld,
  findNearestHostWallProjection,
  rotatedRectangleCornersWorld,
  wallUnitVector,
} from "./openingHelpers";
import {
  applyOrthoConstraint,
  findSnapPoint,
  wallFootprintWorldPolygon,
  type SnapResult,
} from "./snapping";

interface StudioCanvasProps {
  project: ProjectModel;
  spacePanActive: boolean;
}

function pointInPolygon(pt: Point2D, poly: Point2D[]): boolean {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const pi = poly[i];
    const pj = poly[j];
    if (!pi || !pj) continue;
    const intersect =
      pi.y > pt.y !== pj.y > pt.y &&
      pt.x < ((pj.x - pi.x) * (pt.y - pi.y)) / (pj.y - pi.y + 1e-12) + pi.x;
    if (intersect) inside = !inside;
  }
  return inside;
}

function polygonCentroid(poly: Point2D[]): Point2D {
  if (poly.length === 0) return { x: 0, y: 0 };
  let sx = 0;
  let sy = 0;
  for (const p of poly) {
    sx += p.x;
    sy += p.y;
  }
  return { x: sx / poly.length, y: sy / poly.length };
}

export const StudioCanvas: React.FC<StudioCanvasProps> = ({ project, spacePanActive }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const stageRef = useRef<Konva.Stage | null>(null);
  const [size, setSize] = useState({ width: 900, height: 600 });

  const {
    activeLevelId,
    activeTool,
    selectedElement,
    viewport,
    preferences,
    derivedGeometry,
    geometry3d,
    setViewport,
    setCursorWorld,
    setSelectedElement,
    dispatchStudioCommand,
  } = useBuildMindStore();

  // Transient interactive state (never sent to backend until finalized)
  const [wallStart, setWallStart] = useState<Point2D | null>(null);
  const [rectStart, setRectStart] = useState<Point2D | null>(null);
  const [beamStart, setBeamStart] = useState<Point2D | null>(null);
  const [stairStart, setStairStart] = useState<Point2D | null>(null);
  const [slabPoints, setSlabPoints] = useState<Point2D[]>([]);
  const [measureStart, setMeasureStart] = useState<Point2D | null>(null);
  const [measureEnd, setMeasureEnd] = useState<Point2D | null>(null);
  const [liveWorld, setLiveWorld] = useState<Point2D | null>(null);
  const [liveSnap, setLiveSnap] = useState<SnapResult | null>(null);
  const [shiftHeld, setShiftHeld] = useState(false);

  // Precision typed length bar
  const [typedLength, setTypedLength] = useState("");
  const [typedAngle, setTypedAngle] = useState("");
  const [precisionError, setPrecisionError] = useState<string | null>(null);

  // Panning drag state
  const panStateRef = useRef<{ active: boolean; lastX: number; lastY: number }>({
    active: false,
    lastX: 0,
    lastY: 0,
  });

  // Endpoint / wall drag transient override
  const [dragWallPreview, setDragWallPreview] = useState<{
    wallId: string;
    start: Point2D;
    end: Point2D;
  } | null>(null);
  const bodyDragOriginRef = useRef<{ wallId: string; startX: number; startY: number } | null>(
    null
  );

  const activeWalls = useMemo(
    () => project.elements.walls.filter((w) => w.levelId === activeLevelId),
    [project.elements.walls, activeLevelId]
  );

  const inactiveWalls = useMemo(
    () =>
      preferences.showInactiveLevels
        ? project.elements.walls.filter((w) => w.levelId !== activeLevelId)
        : [],
    [project.elements.walls, activeLevelId, preferences.showInactiveLevels]
  );

  const activeOpenings: OpeningElement[] = useMemo(
    () => project.elements.openings.filter((o) => o.levelId === activeLevelId),
    [project.elements.openings, activeLevelId]
  );

  const activeSlabs: SlabElement[] = useMemo(
    () => project.elements.slabs.filter((s) => s.levelId === activeLevelId),
    [project.elements.slabs, activeLevelId]
  );

  const activeColumns: ColumnElement[] = useMemo(
    () => project.elements.columns.filter((c) => c.levelId === activeLevelId),
    [project.elements.columns, activeLevelId]
  );

  const activeBeams: BeamElement[] = useMemo(
    () => project.elements.beams.filter((b) => b.levelId === activeLevelId),
    [project.elements.beams, activeLevelId]
  );

  const activeStairs: StairElement[] = useMemo(
    () => project.elements.stairs.filter((s) => s.levelId === activeLevelId),
    [project.elements.stairs, activeLevelId]
  );

  const activeDerivedRooms: DerivedRoom[] = useMemo(() => {
    const lvl = derivedGeometry?.levels.find((l) => l.levelId === activeLevelId);
    return lvl?.roomDetection.rooms ?? [];
  }, [derivedGeometry, activeLevelId]);

  // Precompute joined 2D wall footprint polygons derived from the backend topology engine
  const joinedWallFootprintsByWallId = useMemo(() => {
    const map = new Map<string, Point2D[][]>();
    if (!geometry3d || geometry3d.revision !== project.revision) return map;
    for (const seg of geometry3d.wallSegments) {
      if (seg.levelId !== activeLevelId || seg.kind === "header") continue;
      const list = map.get(seg.elementId) ?? [];
      list.push(seg.footprint);
      map.set(seg.elementId, list);
    }
    return map;
  }, [geometry3d, project.revision, activeLevelId]);

  // Resize observer
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const updateSize = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 50 && rect.height > 50) {
        setSize({ width: Math.floor(rect.width), height: Math.floor(rect.height) });
      }
    };
    updateSize();
    const ro = new ResizeObserver(updateSize);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Auto zoom-to-fit on project switch
  const lastFittedProjectId = useRef<string | null>(null);
  useEffect(() => {
    if (lastFittedProjectId.current !== project.projectId) {
      lastFittedProjectId.current = project.projectId;
      setViewport(
        computeZoomToFit(
          project.elements.walls,
          project.site.plotWidthM,
          project.site.plotDepthM,
          size.width,
          size.height
        )
      );
      setWallStart(null);
      setRectStart(null);
      setMeasureStart(null);
      setMeasureEnd(null);
    }
  }, [project.projectId, project.elements.walls, project.site, size.width, size.height, setViewport]);

  // Cancel active transient drawing when tool changes or Escape pressed
  useEffect(() => {
    setWallStart(null);
    setRectStart(null);
    setBeamStart(null);
    setStairStart(null);
    setSlabPoints([]);
    setPrecisionError(null);
    if (activeTool !== "measure") {
      setMeasureStart(null);
      setMeasureEnd(null);
    }
  }, [activeTool]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Shift") setShiftHeld(true);
      if (e.key === "Escape") {
        setWallStart(null);
        setRectStart(null);
        setBeamStart(null);
        setStairStart(null);
        setSlabPoints([]);
        setMeasureStart(null);
        setMeasureEnd(null);
        setPrecisionError(null);
      }
    };
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.key === "Shift") setShiftHeld(false);
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
    };
  }, []);

  const computeSnappedWorld = useCallback(
    (screenX: number, screenY: number, anchor?: Point2D | null) => {
      const rawWorld = screenToWorld(screenX, screenY, viewport);
      const snap = findSnapPoint(rawWorld, activeWalls, viewport, {
        enabled: preferences.snapEnabled,
        gridSpacingM: preferences.gridSpacingM,
        tolerancePx: preferences.snapTolerancePx,
        enableGrid: preferences.enableGridSnap,
        enableEndpoints: preferences.enableEndpointSnap,
        enableMidpoints: preferences.enableMidpointSnap,
        enableIntersections: preferences.enableIntersectionSnap,
      });
      let pt = snap.point;
      if (anchor && (preferences.orthoEnabled || shiftHeld) && snap.kind !== "endpoint") {
        pt = applyOrthoConstraint(anchor, pt);
      }
      return { pt, snap };
    },
    [viewport, activeWalls, preferences, shiftHeld]
  );

  const commitWall = useCallback(
    async (start: Point2D, end: Point2D) => {
      const len = Math.hypot(end.x - start.x, end.y - start.y);
      if (len < 0.05) {
        setPrecisionError("Wall length must be at least 0.05 m.");
        return false;
      }
      setPrecisionError(null);
      const ok = await dispatchStudioCommand("AddWall", {
        levelId: activeLevelId,
        start: { x: Number(start.x.toFixed(4)), y: Number(start.y.toFixed(4)) },
        end: { x: Number(end.x.toFixed(4)), y: Number(end.y.toFixed(4)) },
        thicknessM: preferences.defaultWallThicknessM,
        heightM: preferences.defaultWallHeightM,
        materialId: "mat-brick-masonry",
        isExternal: preferences.defaultWallIsExternal,
      });
      return ok;
    },
    [activeLevelId, preferences, dispatchStudioCommand]
  );

  const commitRectangleRoom = useCallback(
    async (p1: Point2D, p2: Point2D) => {
      const minX = Math.min(p1.x, p2.x);
      const maxX = Math.max(p1.x, p2.x);
      const minY = Math.min(p1.y, p2.y);
      const maxY = Math.max(p1.y, p2.y);
      if (maxX - minX < 0.2 || maxY - minY < 0.2) {
        setPrecisionError("Rectangle width and depth must be at least 0.20 m.");
        return false;
      }
      setPrecisionError(null);
      const base = {
        levelId: activeLevelId,
        thicknessM: preferences.defaultWallThicknessM,
        heightM: preferences.defaultWallHeightM,
        materialId: "mat-brick-masonry",
        isExternal: preferences.defaultWallIsExternal,
      };
      return dispatchStudioCommand("BatchCommand", {
        commands: [
          {
            commandType: "AddWall",
            payload: {
              ...base,
              start: { x: Number(minX.toFixed(4)), y: Number(minY.toFixed(4)) },
              end: { x: Number(maxX.toFixed(4)), y: Number(minY.toFixed(4)) },
            },
          },
          {
            commandType: "AddWall",
            payload: {
              ...base,
              start: { x: Number(maxX.toFixed(4)), y: Number(minY.toFixed(4)) },
              end: { x: Number(maxX.toFixed(4)), y: Number(maxY.toFixed(4)) },
            },
          },
          {
            commandType: "AddWall",
            payload: {
              ...base,
              start: { x: Number(maxX.toFixed(4)), y: Number(maxY.toFixed(4)) },
              end: { x: Number(minX.toFixed(4)), y: Number(maxY.toFixed(4)) },
            },
          },
          {
            commandType: "AddWall",
            payload: {
              ...base,
              start: { x: Number(minX.toFixed(4)), y: Number(maxY.toFixed(4)) },
              end: { x: Number(minX.toFixed(4)), y: Number(minY.toFixed(4)) },
            },
          },
        ],
      });
    },
    [activeLevelId, preferences, dispatchStudioCommand]
  );

  const commitSlabPolygon = useCallback(
    async (pts: Point2D[]) => {
      if (pts.length < 3) {
        setPrecisionError("Slab requires at least 3 vertices.");
        return false;
      }
      setPrecisionError(null);
      const ok = await dispatchStudioCommand("AddSlab", {
        levelId: activeLevelId,
        polygon: pts.map((p) => ({
          x: Number(p.x.toFixed(4)),
          y: Number(p.y.toFixed(4)),
        })),
        thicknessM: preferences.defaultSlabThicknessM,
        elevationOffsetM: 0,
        materialId: "mat-rcc-m25",
        source: "manual",
      });
      if (ok) setSlabPoints([]);
      return ok;
    },
    [activeLevelId, preferences.defaultSlabThicknessM, dispatchStudioCommand]
  );

  // Live opening placement preview when Door or Window tool is active
  const openingPreview = useMemo(() => {
    if ((activeTool !== "door" && activeTool !== "window") || !liveWorld) return null;
    const isDoor = activeTool === "door";
    const widthM = isDoor ? preferences.defaultDoorWidthM : preferences.defaultWindowWidthM;
    const heightM = isDoor ? preferences.defaultDoorHeightM : preferences.defaultWindowHeightM;
    const sillHeightM = isDoor ? 0 : preferences.defaultWindowSillM;
    const maxDistM = Math.max(0.65, 22 / Math.max(5, viewport.pixelsPerMeter));
    return findNearestHostWallProjection(
      liveWorld,
      activeWalls,
      activeOpenings,
      widthM,
      heightM,
      sillHeightM,
      maxDistM
    );
  }, [activeTool, liveWorld, activeWalls, activeOpenings, preferences, viewport.pixelsPerMeter]);

  const handleStageMouseDown = (e: Konva.KonvaEventObject<MouseEvent>) => {
    const stage = stageRef.current;
    if (!stage) return;
    const pos = stage.getPointerPosition();
    if (!pos) return;

    // Right click finishes continuous wall or slab polygon drawing
    if (e.evt.button === 2) {
      setWallStart(null);
      setRectStart(null);
      setBeamStart(null);
      setStairStart(null);
      if (activeTool === "slab" && slabPoints.length >= 3) {
        void commitSlabPolygon(slabPoints);
      } else {
        setSlabPoints([]);
      }
      return;
    }

    // Middle mouse or Pan tool or Spacebar initiates panning
    if (e.evt.button === 1 || activeTool === "pan" || spacePanActive) {
      panStateRef.current = { active: true, lastX: pos.x, lastY: pos.y };
      return;
    }

    const anchor =
      activeTool === "wall"
        ? wallStart
        : activeTool === "beam"
          ? beamStart
          : activeTool === "stair"
            ? stairStart
            : activeTool === "measure"
              ? measureStart
              : null;
    const { pt } = computeSnappedWorld(pos.x, pos.y, anchor);

    if (activeTool === "wall") {
      if (!wallStart) {
        setWallStart(pt);
        setLiveWorld(pt);
      } else {
        void commitWall(wallStart, pt).then((ok) => {
          if (ok) {
            // Continuous chain drawing from finalized endpoint
            setWallStart(pt);
          }
        });
      }
      return;
    }

    if (activeTool === "rect_room") {
      if (!rectStart) {
        setRectStart(pt);
        setLiveWorld(pt);
      } else {
        void commitRectangleRoom(rectStart, pt).then((ok) => {
          if (ok) setRectStart(null);
        });
      }
      return;
    }

    if (activeTool === "door" || activeTool === "window") {
      const isDoor = activeTool === "door";
      const widthM = isDoor ? preferences.defaultDoorWidthM : preferences.defaultWindowWidthM;
      const heightM = isDoor ? preferences.defaultDoorHeightM : preferences.defaultWindowHeightM;
      const sillHeightM = isDoor ? 0 : preferences.defaultWindowSillM;
      const maxDistM = Math.max(0.65, 22 / Math.max(5, viewport.pixelsPerMeter));
      const proj = findNearestHostWallProjection(
        pt,
        activeWalls,
        activeOpenings,
        widthM,
        heightM,
        sillHeightM,
        maxDistM
      );
      if (!proj) {
        setPrecisionError("Hover over a wall to place a hosted door or window.");
        return;
      }
      if (!proj.valid) {
        setPrecisionError(proj.reason ?? "Invalid opening placement.");
        return;
      }
      setPrecisionError(null);
      void dispatchStudioCommand("AddOpening", {
        openingType: isDoor ? "door" : "window",
        levelId: activeLevelId,
        hostWallId: proj.wall.id,
        offsetAlongWallM: proj.offsetAlongWallM,
        widthM,
        heightM,
        sillHeightM,
        swingDirection: preferences.defaultDoorSwing,
        leafCount: isDoor ? preferences.defaultDoorLeafCount : 1,
        materialId: isDoor ? "mat-timber-door" : "mat-upvc-window",
      });
      return;
    }

    if (activeTool === "slab") {
      const first = slabPoints[0];
      if (slabPoints.length >= 3 && first) {
        if (Math.hypot(pt.x - first.x, pt.y - first.y) <= Math.max(0.25, 14 / viewport.pixelsPerMeter)) {
          void commitSlabPolygon(slabPoints);
          return;
        }
      }
      setSlabPoints((prev) => [...prev, pt]);
      return;
    }

    if (activeTool === "column") {
      const lvl = project.levels.find((l) => l.id === activeLevelId);
      const colH = lvl?.floorToFloorHeightM ?? preferences.defaultWallHeightM;
      void dispatchStudioCommand("AddColumn", {
        levelId: activeLevelId,
        position: { x: Number(pt.x.toFixed(4)), y: Number(pt.y.toFixed(4)) },
        shape: preferences.defaultColumnShape,
        widthM: preferences.defaultColumnWidthM,
        depthM: preferences.defaultColumnDepthM,
        diameterM:
          preferences.defaultColumnShape === "circular"
            ? preferences.defaultColumnWidthM
            : null,
        heightM: colH,
        rotationDeg: 0,
        materialId: "mat-rcc-m25",
      });
      return;
    }

    if (activeTool === "beam") {
      if (!beamStart) {
        setBeamStart(pt);
        setLiveWorld(pt);
      } else {
        const len = Math.hypot(pt.x - beamStart.x, pt.y - beamStart.y);
        if (len < 0.05) {
          setPrecisionError("Beam span must be at least 0.05 m.");
          return;
        }
        setPrecisionError(null);
        const lvl = project.levels.find((l) => l.id === activeLevelId);
        const beamElev = lvl?.floorToFloorHeightM ?? preferences.defaultWallHeightM;
        void dispatchStudioCommand("AddBeam", {
          levelId: activeLevelId,
          start: { x: Number(beamStart.x.toFixed(4)), y: Number(beamStart.y.toFixed(4)) },
          end: { x: Number(pt.x.toFixed(4)), y: Number(pt.y.toFixed(4)) },
          widthM: preferences.defaultBeamWidthM,
          depthM: preferences.defaultBeamDepthM,
          elevationM: beamElev,
          materialId: "mat-rcc-m25",
        }).then((ok) => {
          if (ok) setBeamStart(null);
        });
      }
      return;
    }

    if (activeTool === "stair") {
      if (!stairStart) {
        setStairStart(pt);
        setLiveWorld(pt);
      } else {
        const dx = pt.x - stairStart.x;
        const dy = pt.y - stairStart.y;
        const dirDeg = Math.hypot(dx, dy) > 0.05 ? (Math.atan2(dy, dx) * 180) / Math.PI : 0;
        const lvl = project.levels.find((l) => l.id === activeLevelId);
        const riseM = lvl?.floorToFloorHeightM ?? preferences.defaultWallHeightM;
        void dispatchStudioCommand("AddStair", {
          levelId: activeLevelId,
          start: { x: Number(stairStart.x.toFixed(4)), y: Number(stairStart.y.toFixed(4)) },
          directionDeg: Number(dirDeg.toFixed(2)),
          widthM: preferences.defaultStairWidthM,
          totalRiseM: riseM,
          riserCount: preferences.defaultStairRisers,
          treadDepthM: preferences.defaultStairTreadM,
          landingLengthM: 0,
          materialId: "mat-rcc-m25",
        }).then((ok) => {
          if (ok) setStairStart(null);
        });
      }
      return;
    }

    if (activeTool === "measure") {
      if (!measureStart || (measureStart && measureEnd)) {
        setMeasureStart(pt);
        setMeasureEnd(null);
      } else {
        setMeasureEnd(pt);
      }
      return;
    }

    if (activeTool === "room" || activeTool === "select") {
      // If clicked directly on empty stage (not a wall/element shape)
      if (e.target === stage) {
        const hitRoom = activeDerivedRooms.find((r) => pointInPolygon(pt, r.polygon));
        if (hitRoom) {
          setSelectedElement({ kind: "room", id: hitRoom.id });
        } else {
          setSelectedElement(null);
        }
      }
    }
  };

  const handleStageMouseMove = () => {
    const stage = stageRef.current;
    if (!stage) return;
    const pos = stage.getPointerPosition();
    if (!pos) return;

    if (panStateRef.current.active) {
      const dx = pos.x - panStateRef.current.lastX;
      const dy = pos.y - panStateRef.current.lastY;
      panStateRef.current.lastX = pos.x;
      panStateRef.current.lastY = pos.y;
      setViewport({
        ...viewport,
        offsetX: viewport.offsetX + dx,
        offsetY: viewport.offsetY + dy,
      });
      return;
    }

    const anchor =
      activeTool === "wall"
        ? wallStart
        : activeTool === "beam"
          ? beamStart
          : activeTool === "stair"
            ? stairStart
            : activeTool === "measure"
              ? measureStart
              : null;
    const { pt, snap } = computeSnappedWorld(pos.x, pos.y, anchor);
    setLiveWorld(pt);
    setLiveSnap(snap);
    setCursorWorld(pt, snap);
  };

  const handleStageMouseUp = () => {
    panStateRef.current.active = false;
  };

  const handleWheel = (e: Konva.KonvaEventObject<WheelEvent>) => {
    e.evt.preventDefault();
    const stage = stageRef.current;
    if (!stage) return;
    const pos = stage.getPointerPosition();
    if (!pos) return;
    const zoomFactor = e.evt.deltaY < 0 ? 1.12 : 1 / 1.12;
    setViewport(zoomAroundScreenPoint(viewport, pos.x, pos.y, zoomFactor));
  };

  const handleApplyTypedPrecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wallStart) {
      setPrecisionError("Click a start point on the canvas first.");
      return;
    }
    try {
      const distM = parseLengthToMeters(typedLength, project.units.lengthDisplayUnit);
      if (distM < 0.05) {
        setPrecisionError("Wall length must be at least 0.05 m.");
        return;
      }
      let angleRad = 0;
      if (typedAngle.trim()) {
        const deg = Number(typedAngle);
        if (!Number.isFinite(deg)) {
          setPrecisionError("Angle must be a valid number in degrees.");
          return;
        }
        angleRad = (deg * Math.PI) / 180;
      } else if (liveWorld) {
        angleRad = Math.atan2(liveWorld.y - wallStart.y, liveWorld.x - wallStart.x);
      }
      const endPt: Point2D = {
        x: wallStart.x + Math.cos(angleRad) * distM,
        y: wallStart.y + Math.sin(angleRad) * distM,
      };
      const ok = await commitWall(wallStart, endPt);
      if (ok) {
        setWallStart(endPt);
        setTypedLength("");
      }
    } catch (err) {
      setPrecisionError(err instanceof Error ? err.message : "Invalid measurement");
    }
  };

  // Adaptive grid lines in world coordinates
  const gridLines = useMemo(() => {
    if (!preferences.gridVisible) return { minor: [] as number[][], major: [] as number[][] };
    const topLeft = screenToWorld(0, 0, viewport);
    const bottomRight = screenToWorld(size.width, size.height, viewport);
    const minX = Math.floor(Math.min(topLeft.x, bottomRight.x));
    const maxX = Math.ceil(Math.max(topLeft.x, bottomRight.x));
    const minY = Math.floor(Math.min(topLeft.y, bottomRight.y));
    const maxY = Math.ceil(Math.max(topLeft.y, bottomRight.y));

    let step = preferences.gridSpacingM;
    while (step * viewport.pixelsPerMeter < 14) {
      step *= 2;
    }

    const minor: number[][] = [];
    const major: number[][] = [];
    const startX = Math.floor(minX / step) * step;
    for (let wx = startX; wx <= maxX; wx += step) {
      const sx = worldToScreen(wx, 0, viewport).x;
      const isMajor = Math.abs(Math.round(wx) - wx) < 1e-4;
      (isMajor ? major : minor).push([sx, 0, sx, size.height]);
    }
    const startY = Math.floor(minY / step) * step;
    for (let wy = startY; wy <= maxY; wy += step) {
      const sy = worldToScreen(0, wy, viewport).y;
      const isMajor = Math.abs(Math.round(wy) - wy) < 1e-4;
      (isMajor ? major : minor).push([0, sy, size.width, sy]);
    }
    return { minor, major };
  }, [preferences.gridVisible, preferences.gridSpacingM, viewport, size]);

  const plotScreenOrigin = worldToScreen(0, project.site.plotDepthM, viewport);
  const plotScreenW = project.site.plotWidthM * viewport.pixelsPerMeter;
  const plotScreenH = project.site.plotDepthM * viewport.pixelsPerMeter;
  const worldOriginScreen = worldToScreen(0, 0, viewport);

  const selectedWall: WallElement | undefined =
    selectedElement?.kind === "wall"
      ? activeWalls.find((w) => w.id === selectedElement.id)
      : undefined;

  const cursorClass =
    activeTool === "pan" || spacePanActive
      ? "cursor-grab"
      : activeTool === "select"
      ? "cursor-default"
      : "cursor-crosshair";

  return (
    <div
      ref={containerRef}
      data-testid="studio-canvas-container"
      className={`relative h-full w-full overflow-hidden bg-slate-950 select-none ${cursorClass}`}
      onContextMenu={(e) => e.preventDefault()}
    >
      <Stage
        ref={stageRef}
        width={size.width}
        height={size.height}
        onMouseDown={handleStageMouseDown}
        onMouseMove={handleStageMouseMove}
        onMouseUp={handleStageMouseUp}
        onWheel={handleWheel}
      >
        {/* Grid & Plot Layer */}
        <Layer listening={false}>
          {gridLines.minor.map((pts, idx) => (
            <Line key={`gm-${idx}`} points={pts} stroke="rgba(148,163,184,0.08)" strokeWidth={1} />
          ))}
          {gridLines.major.map((pts, idx) => (
            <Line key={`gM-${idx}`} points={pts} stroke="rgba(148,163,184,0.18)" strokeWidth={1} />
          ))}

          {/* Origin axes */}
          <Line
            points={[worldOriginScreen.x - 16, worldOriginScreen.y, worldOriginScreen.x + 16, worldOriginScreen.y]}
            stroke="#ef4444"
            strokeWidth={1.5}
          />
          <Line
            points={[worldOriginScreen.x, worldOriginScreen.y - 16, worldOriginScreen.x, worldOriginScreen.y + 16]}
            stroke="#22c55e"
            strokeWidth={1.5}
          />

          {/* Plot Boundary */}
          <Rect
            x={plotScreenOrigin.x}
            y={plotScreenOrigin.y}
            width={plotScreenW}
            height={plotScreenH}
            fill="rgba(16, 185, 129, 0.03)"
            stroke="#10b981"
            strokeWidth={1.5}
            dash={[6, 4]}
          />
          <Text
            x={plotScreenOrigin.x + 6}
            y={plotScreenOrigin.y - 16}
            text={`Plot: ${formatLength(project.site.plotWidthM, project.units.lengthDisplayUnit)} × ${formatLength(project.site.plotDepthM, project.units.lengthDisplayUnit)} (N ↑)`}
            fill="#34d399"
            fontSize={11}
          />
        </Layer>

        {/* Inactive Levels Ghost + Rooms + Walls Layer */}
        <Layer>
          {inactiveWalls.map((w) => {
            const p1 = worldToScreen(w.start.x, w.start.y, viewport);
            const p2 = worldToScreen(w.end.x, w.end.y, viewport);
            return (
              <Line
                key={`ghost-${w.id}`}
                points={[p1.x, p1.y, p2.x, p2.y]}
                stroke="rgba(148, 163, 184, 0.2)"
                strokeWidth={Math.max(2, w.thicknessM * viewport.pixelsPerMeter)}
                dash={[5, 5]}
                listening={false}
              />
            );
          })}

          {/* Slabs on Active Level */}
          {activeSlabs.map((slab) => {
            const flat = slab.polygon.flatMap((p) => {
              const sp = worldToScreen(p.x, p.y, viewport);
              return [sp.x, sp.y];
            });
            const isSel = selectedElement?.kind === "slab" && selectedElement.id === slab.id;
            return (
              <Line
                key={slab.id}
                points={flat}
                closed
                fill={isSel ? "rgba(56, 189, 248, 0.28)" : "rgba(100, 116, 139, 0.16)"}
                stroke={isSel ? "#38bdf8" : "rgba(148, 163, 184, 0.45)"}
                strokeWidth={isSel ? 2.2 : 1.2}
                dash={[8, 4]}
                onClick={(e) => {
                  e.cancelBubble = true;
                  setSelectedElement({ kind: "slab", id: slab.id });
                }}
              />
            );
          })}

          {/* Detected Rooms */}
          {activeDerivedRooms.map((room) => {
            const poly = room.clearPolygon.length >= 3 ? room.clearPolygon : room.polygon;
            const flat = poly.flatMap((p) => {
              const sp = worldToScreen(p.x, p.y, viewport);
              return [sp.x, sp.y];
            });
            const centroid = polygonCentroid(room.polygon);
            const cScreen = worldToScreen(centroid.x, centroid.y, viewport);
            const isSel = selectedElement?.kind === "room" && selectedElement.id === room.id;

            return (
              <Group
                key={room.id}
                onClick={(e) => {
                  e.cancelBubble = true;
                  setSelectedElement({ kind: "room", id: room.id });
                }}
              >
                <Line
                  points={flat}
                  closed
                  fill={isSel ? "rgba(56, 189, 248, 0.18)" : "rgba(56, 189, 248, 0.08)"}
                  stroke={isSel ? "#38bdf8" : "rgba(56, 189, 248, 0.35)"}
                  strokeWidth={isSel ? 2 : 1}
                />
                <Text
                  x={cScreen.x - 75}
                  y={cScreen.y - 18}
                  width={150}
                  align="center"
                  text={room.name}
                  fill="#e2e8f0"
                  fontSize={12}
                  fontStyle="bold"
                />
                <Text
                  x={cScreen.x - 85}
                  y={cScreen.y - 2}
                  width={170}
                  align="center"
                  text={`Clear: ${formatArea(room.clearAreaSqm, project.units.areaDisplayUnit)}`}
                  fill="#7dd3fc"
                  fontSize={11}
                />
                <Text
                  x={cScreen.x - 85}
                  y={cScreen.y + 12}
                  width={170}
                  align="center"
                  text={`CL: ${formatArea(room.centerlineAreaSqm, project.units.areaDisplayUnit)}`}
                  fill="#94a3b8"
                  fontSize={10}
                />
              </Group>
            );
          })}

          {/* Walls */}
          {activeWalls.map((wall) => {
            const effectiveWall =
              dragWallPreview && dragWallPreview.wallId === wall.id
                ? { ...wall, start: dragWallPreview.start, end: dragWallPreview.end }
                : wall;
            const joinedPolys =
              dragWallPreview?.wallId === wall.id
                ? undefined
                : joinedWallFootprintsByWallId.get(wall.id);
            const poly =
              joinedPolys && joinedPolys.length === 1 && joinedPolys[0]
                ? joinedPolys[0]
                : wallFootprintWorldPolygon(effectiveWall);
            const flat = poly.flatMap((p) => {
              const sp = worldToScreen(p.x, p.y, viewport);
              return [sp.x, sp.y];
            });
            const p1 = worldToScreen(effectiveWall.start.x, effectiveWall.start.y, viewport);
            const p2 = worldToScreen(effectiveWall.end.x, effectiveWall.end.y, viewport);
            const lenM = Math.hypot(
              effectiveWall.end.x - effectiveWall.start.x,
              effectiveWall.end.y - effectiveWall.start.y
            );
            const isSel = selectedElement?.kind === "wall" && selectedElement.id === wall.id;

            return (
              <Group key={wall.id}>
                <Line
                  points={flat}
                  closed
                  fill={isSel ? "rgba(56, 189, 248, 0.45)" : "rgba(148, 163, 184, 0.32)"}
                  stroke={isSel ? "#38bdf8" : "#cbd5e1"}
                  strokeWidth={isSel ? 2.2 : 1.2}
                  draggable={activeTool === "select" && !wall.locked}
                  onClick={(e) => {
                    e.cancelBubble = true;
                    setSelectedElement({ kind: "wall", id: wall.id });
                  }}
                  onDragStart={(e) => {
                    setSelectedElement({ kind: "wall", id: wall.id });
                    bodyDragOriginRef.current = {
                      wallId: wall.id,
                      startX: e.target.x(),
                      startY: e.target.y(),
                    };
                  }}
                  onDragMove={(e) => {
                    const origin = bodyDragOriginRef.current;
                    if (!origin) return;
                    const dxWorld = (e.target.x() - origin.startX) / viewport.pixelsPerMeter;
                    const dyWorld = -(e.target.y() - origin.startY) / viewport.pixelsPerMeter;
                    e.target.position({ x: origin.startX, y: origin.startY });
                    setDragWallPreview({
                      wallId: wall.id,
                      start: { x: wall.start.x + dxWorld, y: wall.start.y + dyWorld },
                      end: { x: wall.end.x + dxWorld, y: wall.end.y + dyWorld },
                    });
                  }}
                  onDragEnd={() => {
                    const preview = dragWallPreview;
                    bodyDragOriginRef.current = null;
                    setDragWallPreview(null);
                    if (!preview || preview.wallId !== wall.id) return;
                    const moved =
                      Math.hypot(preview.start.x - wall.start.x, preview.start.y - wall.start.y) >
                      1e-3;
                    if (moved) {
                      void dispatchStudioCommand("MoveWall", {
                        wallId: wall.id,
                        start: {
                          x: Number(preview.start.x.toFixed(4)),
                          y: Number(preview.start.y.toFixed(4)),
                        },
                        end: {
                          x: Number(preview.end.x.toFixed(4)),
                          y: Number(preview.end.y.toFixed(4)),
                        },
                      });
                    }
                  }}
                />
                {/* Centerline */}
                <Line
                  points={[p1.x, p1.y, p2.x, p2.y]}
                  stroke={isSel ? "#7dd3fc" : "rgba(226, 232, 240, 0.35)"}
                  strokeWidth={1}
                  dash={[4, 4]}
                  listening={false}
                />
                {/* Dimension label */}
                <Text
                  x={(p1.x + p2.x) / 2 - 36}
                  y={(p1.y + p2.y) / 2 - 18}
                  width={72}
                  align="center"
                  text={formatLength(lenM, project.units.lengthDisplayUnit)}
                  fill={isSel ? "#bae6fd" : "#94a3b8"}
                  fontSize={10}
                  listening={false}
                />
              </Group>
            );
          })}

          {/* Hosted Openings (Interactive Doors & Windows) */}
          {activeOpenings.map((op) => {
            const host = activeWalls.find((w) => w.id === op.hostWallId);
            if (!host) return null;
            const { lengthM, ux, uy } = wallUnitVector(host);
            if (lengthM <= 0) return null;
            const w1 = { x: host.start.x + ux * op.offsetAlongWallM, y: host.start.y + uy * op.offsetAlongWallM };
            const w2 = { x: w1.x + ux * op.widthM, y: w1.y + uy * op.widthM };
            const s1 = worldToScreen(w1.x, w1.y, viewport);
            const s2 = worldToScreen(w2.x, w2.y, viewport);
            const isSel = selectedElement?.kind === "opening" && selectedElement.id === op.id;
            const wallPx = Math.max(4, host.thicknessM * viewport.pixelsPerMeter);
            const isDoor = op.type === "door";
            const leaves = isDoor ? computeDoorLeavesAndArcsWorld(host, op) : [];
            const nx = -uy;
            const ny = ux;
            const halfW = host.thicknessM * 0.5;
            const glassOffset = halfW * 0.25;
            const g1a = worldToScreen(w1.x + nx * glassOffset, w1.y + ny * glassOffset, viewport);
            const g2a = worldToScreen(w2.x + nx * glassOffset, w2.y + ny * glassOffset, viewport);
            const g1b = worldToScreen(w1.x - nx * glassOffset, w1.y - ny * glassOffset, viewport);
            const g2b = worldToScreen(w2.x - nx * glassOffset, w2.y - ny * glassOffset, viewport);

            return (
              <Group
                key={op.id}
                onClick={(e) => {
                  e.cancelBubble = true;
                  setSelectedElement({ kind: "opening", id: op.id });
                }}
              >
                {/* Wall clear gap mask */}
                <Line
                  points={[s1.x, s1.y, s2.x, s2.y]}
                  stroke="#020617"
                  strokeWidth={wallPx + 3}
                />
                {isDoor ? (
                  <>
                    {/* Door threshold outline */}
                    <Line
                      points={[s1.x, s1.y, s2.x, s2.y]}
                      stroke={isSel ? "#34d399" : "#f59e0b"}
                      strokeWidth={Math.max(2, wallPx * 0.35)}
                    />
                    {leaves.map((leaf, idx) => {
                      const sh = worldToScreen(leaf.hinge.x, leaf.hinge.y, viewport);
                      const st = worldToScreen(leaf.tip.x, leaf.tip.y, viewport);
                      const arcFlat = leaf.arcPoints.flatMap((ap) => {
                        const sp = worldToScreen(ap.x, ap.y, viewport);
                        return [sp.x, sp.y];
                      });
                      return (
                        <React.Fragment key={idx}>
                          <Line
                            points={[sh.x, sh.y, st.x, st.y]}
                            stroke={isSel ? "#6ee7b7" : "#fbbf24"}
                            strokeWidth={2.2}
                          />
                          <Line
                            points={arcFlat}
                            stroke={isSel ? "#6ee7b7" : "rgba(251, 191, 36, 0.72)"}
                            strokeWidth={1.2}
                            dash={[4, 3]}
                          />
                        </React.Fragment>
                      );
                    })}
                  </>
                ) : (
                  <>
                    {/* Window glazing lines */}
                    <Line
                      points={[s1.x, s1.y, s2.x, s2.y]}
                      stroke={isSel ? "#38bdf8" : "#a855f7"}
                      strokeWidth={wallPx * 0.85}
                      opacity={0.28}
                    />
                    <Line
                      points={[g1a.x, g1a.y, g2a.x, g2a.y]}
                      stroke={isSel ? "#7dd3fc" : "#c084fc"}
                      strokeWidth={1.6}
                    />
                    <Line
                      points={[g1b.x, g1b.y, g2b.x, g2b.y]}
                      stroke={isSel ? "#7dd3fc" : "#c084fc"}
                      strokeWidth={1.6}
                    />
                  </>
                )}
              </Group>
            );
          })}

          {/* Columns on Active Level */}
          {activeColumns.map((col) => {
            const isSel = selectedElement?.kind === "column" && selectedElement.id === col.id;
            if (col.shape === "circular") {
              const center = worldToScreen(col.position.x, col.position.y, viewport);
              const rPx = Math.max(4, ((col.diameterM ?? col.widthM) * 0.5) * viewport.pixelsPerMeter);
              return (
                <Circle
                  key={col.id}
                  x={center.x}
                  y={center.y}
                  radius={rPx}
                  fill={isSel ? "rgba(245, 158, 11, 0.6)" : "rgba(100, 116, 139, 0.75)"}
                  stroke={isSel ? "#fbbf24" : "#e2e8f0"}
                  strokeWidth={isSel ? 2.4 : 1.4}
                  onClick={(e) => {
                    e.cancelBubble = true;
                    setSelectedElement({ kind: "column", id: col.id });
                  }}
                />
              );
            }
            const corners = rotatedRectangleCornersWorld(
              col.position,
              col.widthM,
              col.depthM,
              col.rotationDeg
            );
            const flat = corners.flatMap((c) => {
              const sp = worldToScreen(c.x, c.y, viewport);
              return [sp.x, sp.y];
            });
            return (
              <Line
                key={col.id}
                points={flat}
                closed
                fill={isSel ? "rgba(245, 158, 11, 0.6)" : "rgba(100, 116, 139, 0.75)"}
                stroke={isSel ? "#fbbf24" : "#e2e8f0"}
                strokeWidth={isSel ? 2.4 : 1.4}
                onClick={(e) => {
                  e.cancelBubble = true;
                  setSelectedElement({ kind: "column", id: col.id });
                }}
              />
            );
          })}

          {/* Beams on Active Level (Overhead Projection) */}
          {activeBeams.map((beam) => {
            const isSel = selectedElement?.kind === "beam" && selectedElement.id === beam.id;
            const p1 = worldToScreen(beam.start.x, beam.start.y, viewport);
            const p2 = worldToScreen(beam.end.x, beam.end.y, viewport);
            const wPx = Math.max(4, beam.widthM * viewport.pixelsPerMeter);
            return (
              <Group
                key={beam.id}
                onClick={(e) => {
                  e.cancelBubble = true;
                  setSelectedElement({ kind: "beam", id: beam.id });
                }}
              >
                <Line
                  points={[p1.x, p1.y, p2.x, p2.y]}
                  stroke={isSel ? "#c084fc" : "rgba(192, 132, 252, 0.65)"}
                  strokeWidth={wPx}
                  opacity={0.35}
                />
                <Line
                  points={[p1.x, p1.y, p2.x, p2.y]}
                  stroke={isSel ? "#e9d5ff" : "#a855f7"}
                  strokeWidth={1.6}
                  dash={[8, 4]}
                />
              </Group>
            );
          })}

          {/* Stairs on Active Level */}
          {activeStairs.map((stair) => {
            const isSel = selectedElement?.kind === "stair" && selectedElement.id === stair.id;
            const rad = (stair.directionDeg * Math.PI) / 180;
            const ux = Math.cos(rad);
            const uy = Math.sin(rad);
            const nx = -uy;
            const ny = ux;
            const hw = stair.widthM * 0.5;
            const flightRun = Math.max(0.25, (stair.riserCount - 1) * stair.treadDepthM);
            const totalRun = flightRun + stair.landingLengthM;
            const corners: Point2D[] = [
              { x: stair.start.x - nx * hw, y: stair.start.y - ny * hw },
              { x: stair.start.x + ux * totalRun - nx * hw, y: stair.start.y + uy * totalRun - ny * hw },
              { x: stair.start.x + ux * totalRun + nx * hw, y: stair.start.y + uy * totalRun + ny * hw },
              { x: stair.start.x + nx * hw, y: stair.start.y + ny * hw },
            ];
            const boxFlat = corners.flatMap((c) => {
              const sp = worldToScreen(c.x, c.y, viewport);
              return [sp.x, sp.y];
            });
            const a0 = worldToScreen(stair.start.x, stair.start.y, viewport);
            const a1 = worldToScreen(
              stair.start.x + ux * totalRun,
              stair.start.y + uy * totalRun,
              viewport
            );
            const treadLines: number[][] = [];
            for (let i = 1; i < stair.riserCount; i++) {
              const dist = i * stair.treadDepthM;
              const pA = worldToScreen(
                stair.start.x + ux * dist - nx * hw,
                stair.start.y + uy * dist - ny * hw,
                viewport
              );
              const pB = worldToScreen(
                stair.start.x + ux * dist + nx * hw,
                stair.start.y + uy * dist + ny * hw,
                viewport
              );
              treadLines.push([pA.x, pA.y, pB.x, pB.y]);
            }

            return (
              <Group
                key={stair.id}
                onClick={(e) => {
                  e.cancelBubble = true;
                  setSelectedElement({ kind: "stair", id: stair.id });
                }}
              >
                <Line
                  points={boxFlat}
                  closed
                  fill={isSel ? "rgba(45, 212, 191, 0.25)" : "rgba(20, 184, 166, 0.14)"}
                  stroke={isSel ? "#2dd4bf" : "#14b8a6"}
                  strokeWidth={isSel ? 2.2 : 1.4}
                />
                {treadLines.map((pts, i) => (
                  <Line key={i} points={pts} stroke="#2dd4bf" strokeWidth={1} opacity={0.65} />
                ))}
                <Line points={[a0.x, a0.y, a1.x, a1.y]} stroke="#facc15" strokeWidth={1.6} />
                <Text
                  x={(a0.x + a1.x) / 2 - 22}
                  y={(a0.y + a1.y) / 2 - 14}
                  text="UP ↑"
                  fill="#fde047"
                  fontSize={10}
                  fontStyle="bold"
                />
              </Group>
            );
          })}

          {/* Endpoint Drag Handles for Selected Wall */}
          {selectedWall && activeTool === "select" && !selectedWall.locked && (
            <>
              {(["start", "end"] as const).map((endKey) => {
                const activePt =
                  dragWallPreview && dragWallPreview.wallId === selectedWall.id
                    ? dragWallPreview[endKey]
                    : selectedWall[endKey];
                const sp = worldToScreen(activePt.x, activePt.y, viewport);
                return (
                  <Circle
                    key={`handle-${endKey}`}
                    x={sp.x}
                    y={sp.y}
                    radius={6}
                    fill="#38bdf8"
                    stroke="#0f172a"
                    strokeWidth={2}
                    draggable
                    onDragMove={(e) => {
                      const nx = e.target.x();
                      const ny = e.target.y();
                      const otherEnd = endKey === "start" ? selectedWall.end : selectedWall.start;
                      const { pt } = computeSnappedWorld(nx, ny, otherEnd);
                      setDragWallPreview({
                        wallId: selectedWall.id,
                        start: endKey === "start" ? pt : selectedWall.start,
                        end: endKey === "end" ? pt : selectedWall.end,
                      });
                    }}
                    onDragEnd={() => {
                      const preview = dragWallPreview;
                      setDragWallPreview(null);
                      if (!preview) return;
                      const len = Math.hypot(
                        preview.end.x - preview.start.x,
                        preview.end.y - preview.start.y
                      );
                      if (len < 0.05) return;
                      void dispatchStudioCommand("MoveWall", {
                        wallId: selectedWall.id,
                        start: {
                          x: Number(preview.start.x.toFixed(4)),
                          y: Number(preview.start.y.toFixed(4)),
                        },
                        end: {
                          x: Number(preview.end.x.toFixed(4)),
                          y: Number(preview.end.y.toFixed(4)),
                        },
                      });
                    }}
                  />
                );
              })}
            </>
          )}
        </Layer>

        {/* Transient Preview & Snapping Layer */}
        <Layer listening={false}>
          {/* Live Wall Preview */}
          {activeTool === "wall" && wallStart && liveWorld && (
            <>
              {(() => {
                const s1 = worldToScreen(wallStart.x, wallStart.y, viewport);
                const s2 = worldToScreen(liveWorld.x, liveWorld.y, viewport);
                const dist = Math.hypot(liveWorld.x - wallStart.x, liveWorld.y - wallStart.y);
                const deg =
                  (Math.atan2(liveWorld.y - wallStart.y, liveWorld.x - wallStart.x) * 180) / Math.PI;
                return (
                  <>
                    <Line
                      points={[s1.x, s1.y, s2.x, s2.y]}
                      stroke="#38bdf8"
                      strokeWidth={Math.max(3, preferences.defaultWallThicknessM * viewport.pixelsPerMeter)}
                      opacity={0.55}
                    />
                    <Text
                      x={(s1.x + s2.x) / 2 + 8}
                      y={(s1.y + s2.y) / 2 - 20}
                      text={`${formatLength(dist, project.units.lengthDisplayUnit)} | ${deg.toFixed(1)}°`}
                      fill="#facc15"
                      fontSize={12}
                      fontStyle="bold"
                    />
                  </>
                );
              })()}
            </>
          )}

          {/* Live Rectangle Room Preview */}
          {activeTool === "rect_room" && rectStart && liveWorld && (
            <>
              {(() => {
                const minX = Math.min(rectStart.x, liveWorld.x);
                const maxX = Math.max(rectStart.x, liveWorld.x);
                const minY = Math.min(rectStart.y, liveWorld.y);
                const maxY = Math.max(rectStart.y, liveWorld.y);
                const topLeft = worldToScreen(minX, maxY, viewport);
                const wPx = (maxX - minX) * viewport.pixelsPerMeter;
                const hPx = (maxY - minY) * viewport.pixelsPerMeter;
                return (
                  <>
                    <Rect
                      x={topLeft.x}
                      y={topLeft.y}
                      width={wPx}
                      height={hPx}
                      fill="rgba(56, 189, 248, 0.12)"
                      stroke="#38bdf8"
                      strokeWidth={2}
                      dash={[6, 4]}
                    />
                    <Text
                      x={topLeft.x + 8}
                      y={topLeft.y + 8}
                      text={`${formatLength(maxX - minX, project.units.lengthDisplayUnit)} × ${formatLength(maxY - minY, project.units.lengthDisplayUnit)}`}
                      fill="#facc15"
                      fontSize={12}
                      fontStyle="bold"
                    />
                  </>
                );
              })()}
            </>
          )}

          {/* Live Door / Window Placement Preview */}
          {(activeTool === "door" || activeTool === "window") && openingPreview && (
            <>
              {(() => {
                const s1 = worldToScreen(openingPreview.startPt.x, openingPreview.startPt.y, viewport);
                const s2 = worldToScreen(openingPreview.endPt.x, openingPreview.endPt.y, viewport);
                const previewW =
                  activeTool === "door"
                    ? preferences.defaultDoorWidthM
                    : preferences.defaultWindowWidthM;
                const strokeColor = openingPreview.valid ? "#22c55e" : "#ef4444";
                return (
                  <>
                    <Line
                      points={[s1.x, s1.y, s2.x, s2.y]}
                      stroke={strokeColor}
                      strokeWidth={Math.max(6, openingPreview.wall.thicknessM * viewport.pixelsPerMeter)}
                      opacity={0.78}
                    />
                    <Text
                      x={(s1.x + s2.x) / 2 + 8}
                      y={(s1.y + s2.y) / 2 - 22}
                      text={
                        openingPreview.valid
                          ? `${activeTool === "door" ? "Door" : "Window"} ${previewW.toFixed(2)}m @ ${openingPreview.offsetAlongWallM.toFixed(2)}m`
                          : openingPreview.reason ?? "Invalid placement"
                      }
                      fill={strokeColor}
                      fontSize={11}
                      fontStyle="bold"
                    />
                  </>
                );
              })()}
            </>
          )}

          {/* Live Slab Polygon Preview */}
          {activeTool === "slab" && slabPoints.length > 0 && (
            <>
              {(() => {
                const previewPts = liveWorld ? [...slabPoints, liveWorld] : slabPoints;
                const flat = previewPts.flatMap((p) => {
                  const sp = worldToScreen(p.x, p.y, viewport);
                  return [sp.x, sp.y];
                });
                return (
                  <>
                    <Line
                      points={flat}
                      closed={slabPoints.length >= 3}
                      fill="rgba(56, 189, 248, 0.16)"
                      stroke="#38bdf8"
                      strokeWidth={2}
                      dash={[6, 4]}
                    />
                    {slabPoints.map((pt, i) => {
                      const sp = worldToScreen(pt.x, pt.y, viewport);
                      return (
                        <Circle
                          key={i}
                          x={sp.x}
                          y={sp.y}
                          radius={i === 0 ? 6 : 4}
                          fill={i === 0 ? "#22c55e" : "#38bdf8"}
                        />
                      );
                    })}
                  </>
                );
              })()}
            </>
          )}

          {/* Live Column Ghost Preview */}
          {activeTool === "column" && liveWorld && (
            <>
              {preferences.defaultColumnShape === "circular" ? (
                <Circle
                  x={worldToScreen(liveWorld.x, liveWorld.y, viewport).x}
                  y={worldToScreen(liveWorld.x, liveWorld.y, viewport).y}
                  radius={Math.max(4, preferences.defaultColumnWidthM * 0.5 * viewport.pixelsPerMeter)}
                  fill="rgba(245, 158, 11, 0.35)"
                  stroke="#fbbf24"
                  strokeWidth={2}
                />
              ) : (
                <Line
                  points={rotatedRectangleCornersWorld(
                    liveWorld,
                    preferences.defaultColumnWidthM,
                    preferences.defaultColumnDepthM,
                    0
                  ).flatMap((p) => {
                    const sp = worldToScreen(p.x, p.y, viewport);
                    return [sp.x, sp.y];
                  })}
                  closed
                  fill="rgba(245, 158, 11, 0.35)"
                  stroke="#fbbf24"
                  strokeWidth={2}
                />
              )}
            </>
          )}

          {/* Live Beam Preview */}
          {activeTool === "beam" && beamStart && liveWorld && (
            <>
              {(() => {
                const s1 = worldToScreen(beamStart.x, beamStart.y, viewport);
                const s2 = worldToScreen(liveWorld.x, liveWorld.y, viewport);
                const dist = Math.hypot(liveWorld.x - beamStart.x, liveWorld.y - beamStart.y);
                return (
                  <>
                    <Line
                      points={[s1.x, s1.y, s2.x, s2.y]}
                      stroke="#c084fc"
                      strokeWidth={Math.max(4, preferences.defaultBeamWidthM * viewport.pixelsPerMeter)}
                      dash={[6, 4]}
                      opacity={0.75}
                    />
                    <Text
                      x={(s1.x + s2.x) / 2 + 8}
                      y={(s1.y + s2.y) / 2 - 18}
                      text={`Beam ${formatLength(dist, project.units.lengthDisplayUnit)}`}
                      fill="#e9d5ff"
                      fontSize={12}
                      fontStyle="bold"
                    />
                  </>
                );
              })()}
            </>
          )}

          {/* Live Stair Direction Preview */}
          {activeTool === "stair" && stairStart && liveWorld && (
            <>
              {(() => {
                const s1 = worldToScreen(stairStart.x, stairStart.y, viewport);
                const s2 = worldToScreen(liveWorld.x, liveWorld.y, viewport);
                const deg =
                  (Math.atan2(liveWorld.y - stairStart.y, liveWorld.x - stairStart.x) * 180) /
                  Math.PI;
                return (
                  <>
                    <Line
                      points={[s1.x, s1.y, s2.x, s2.y]}
                      stroke="#2dd4bf"
                      strokeWidth={2}
                      dash={[5, 4]}
                    />
                    <Text
                      x={s2.x + 8}
                      y={s2.y - 16}
                      text={`Stair dir ${deg.toFixed(0)}° (${preferences.defaultStairRisers} risers)`}
                      fill="#5eead4"
                      fontSize={11}
                      fontStyle="bold"
                    />
                  </>
                );
              })()}
            </>
          )}

          {/* Measure Tool */}
          {activeTool === "measure" && measureStart && (measureEnd ?? liveWorld) && (
            <>
              {(() => {
                const target = measureEnd ?? liveWorld!;
                const s1 = worldToScreen(measureStart.x, measureStart.y, viewport);
                const s2 = worldToScreen(target.x, target.y, viewport);
                const dx = target.x - measureStart.x;
                const dy = target.y - measureStart.y;
                const dist = Math.hypot(dx, dy);
                return (
                  <>
                    <Line
                      points={[s1.x, s1.y, s2.x, s2.y]}
                      stroke="#f59e0b"
                      strokeWidth={2}
                      dash={[5, 4]}
                    />
                    <Circle x={s1.x} y={s1.y} radius={4} fill="#f59e0b" />
                    <Circle x={s2.x} y={s2.y} radius={4} fill="#f59e0b" />
                    <Text
                      x={(s1.x + s2.x) / 2 + 8}
                      y={(s1.y + s2.y) / 2 - 22}
                      text={`${formatLength(dist, project.units.lengthDisplayUnit)} (ΔX ${dx.toFixed(2)}m, ΔY ${dy.toFixed(2)}m)`}
                      fill="#fbbf24"
                      fontSize={12}
                      fontStyle="bold"
                    />
                  </>
                );
              })()}
            </>
          )}

          {/* Snap Indicator Marker */}
          {liveSnap && liveSnap.kind !== "none" && (
            <>
              {(() => {
                const sp = worldToScreen(liveSnap.point.x, liveSnap.point.y, viewport);
                const color =
                  liveSnap.kind === "endpoint"
                    ? "#22c55e"
                    : liveSnap.kind === "intersection"
                    ? "#f59e0b"
                    : liveSnap.kind === "midpoint"
                    ? "#38bdf8"
                    : "#a855f7";
                return (
                  <Group x={sp.x} y={sp.y}>
                    <Rect x={-5} y={-5} width={10} height={10} stroke={color} strokeWidth={2} />
                    <Text x={8} y={-14} text={liveSnap.kind} fill={color} fontSize={10} />
                  </Group>
                );
              })()}
            </>
          )}
        </Layer>
      </Stage>

      {/* Precision Input Overlay for Wall Tool */}
      {activeTool === "wall" && (
        <form
          onSubmit={(e) => void handleApplyTypedPrecision(e)}
          className="absolute bottom-3 left-3 flex flex-wrap items-center gap-2 rounded-lg border border-slate-700 bg-slate-900/95 px-3 py-2 text-xs shadow-lg"
        >
          <span className="font-medium text-sky-300">
            {wallStart ? `From (${wallStart.x.toFixed(2)}, ${wallStart.y.toFixed(2)})m` : "Click start point"}
          </span>
          <input
            aria-label="Typed wall length"
            value={typedLength}
            onChange={(e) => {
              setTypedLength(e.target.value);
              setPrecisionError(null);
            }}
            placeholder="e.g. 5 m, 5000 mm, 12 ft 6 in"
            className="w-44 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-100"
          />
          <input
            aria-label="Typed wall angle"
            value={typedAngle}
            onChange={(e) => setTypedAngle(e.target.value)}
            placeholder="Angle° (opt)"
            className="w-24 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-100"
          />
          <button
            type="submit"
            disabled={!wallStart || !typedLength.trim()}
            className="rounded bg-sky-600 px-2.5 py-1 font-medium text-white hover:bg-sky-500 disabled:opacity-40"
          >
            Place Wall (Enter)
          </button>
          {wallStart && (
            <button
              type="button"
              onClick={() => setWallStart(null)}
              className="rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700"
            >
              Finish Chain (Esc)
            </button>
          )}
          {precisionError && <span className="text-rose-400">{precisionError}</span>}
        </form>
      )}

      {/* Slab & Placement Prompt Overlay */}
      {activeTool === "slab" && (
        <div className="absolute bottom-3 left-3 flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900/95 px-3 py-2 text-xs shadow-lg">
          <span className="text-sky-300">
            Slab Polygon: {slabPoints.length} vertices (click points, click green start or Finish)
          </span>
          <button
            type="button"
            disabled={slabPoints.length < 3}
            onClick={() => void commitSlabPolygon(slabPoints)}
            className="rounded bg-sky-600 px-2.5 py-1 font-medium text-white hover:bg-sky-500 disabled:opacity-40"
          >
            Finish Slab
          </button>
          {slabPoints.length > 0 && (
            <button
              type="button"
              onClick={() => setSlabPoints([])}
              className="rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700"
            >
              Clear (Esc)
            </button>
          )}
          {precisionError && <span className="text-rose-400">{precisionError}</span>}
        </div>
      )}

      {activeTool !== "wall" && activeTool !== "slab" && precisionError && (
        <div className="absolute bottom-3 left-3 rounded-lg border border-rose-700 bg-rose-950/95 px-3 py-1.5 text-xs text-rose-200 shadow-lg">
          {precisionError}
        </div>
      )}
    </div>
  );
};
