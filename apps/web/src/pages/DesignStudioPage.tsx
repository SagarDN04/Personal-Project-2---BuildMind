import React, { Suspense, useEffect, useState } from "react";
import type { LengthDisplayUnit } from "@buildmind/schema";
import {
  AppWindow,
  Box,
  Camera,
  Columns2,
  Compass,
  DoorOpen,
  Eye,
  Footprints,
  Grid,
  Hand,
  HelpCircle,
  Layers,
  Magnet,
  Maximize2,
  Minus,
  MousePointer2,
  Palette,
  PencilLine,
  Redo2,
  RefreshCw,
  Ruler,
  Scissors,
  Settings,
  Square,
  Sun,
  Trash2,
  TrendingUp,
  Undo2,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { LevelManagerModal } from "../components/LevelManagerModal";
import { MaterialManagerModal } from "../components/MaterialManagerModal";
import { PropertiesAndIssuesPanel } from "../components/PropertiesAndIssuesPanel";
import { ShortcutsDialog } from "../components/ShortcutsDialog";
import { computeZoomToFit } from "../editor2d/coords";
import { StudioCanvas } from "../editor2d/StudioCanvas";
const Viewer3DCanvas = React.lazy(() =>
  import("../viewer3d/Viewer3DCanvas").then((m) => ({ default: m.Viewer3DCanvas }))
);
import { type StudioTool, useBuildMindStore } from "../store/useBuildMindStore";
import { formatLength } from "../utils/units";

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName.toLowerCase();
  return tag === "input" || tag === "textarea" || tag === "select" || target.isContentEditable;
}

export const DesignStudioPage: React.FC = () => {
  const {
    activeProject,
    viewMode,
    activeLevelId,
    activeTool,
    selectedElement,
    canUndo,
    canRedo,
    saveStatus,
    loading,
    viewport,
    cursorWorld,
    activeSnap,
    lastValidation,
    preferences,
    viewer3d,
    setRoute,
    setViewMode,
    setActiveTool,
    setActiveLevelId,
    setSelectedElement,
    setViewport,
    updatePreferences,
    updateViewer3D,
    toggleLevelVisibility,
    triggerCameraPreset,
    requestScreenshot,
    dispatchStudioCommand,
    reloadActiveProject,
  } = useBuildMindStore();

  const [spacePanActive, setSpacePanActive] = useState(false);
  const [showLevelsModal, setShowLevelsModal] = useState(false);
  const [showMaterialsModal, setShowMaterialsModal] = useState(false);
  const [showShortcutsModal, setShowShortcutsModal] = useState(false);

  // Guarded keyboard shortcuts (never fire while typing in inputs)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (isEditableTarget(e.target)) return;

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) {
          if (canRedo) void dispatchStudioCommand("Redo", { steps: 1 });
        } else if (canUndo) {
          void dispatchStudioCommand("Undo", { steps: 1 });
        }
        return;
      }

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") {
        e.preventDefault();
        if (canRedo) void dispatchStudioCommand("Redo", { steps: 1 });
        return;
      }

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        void reloadActiveProject();
        return;
      }

      if (e.code === "Space") {
        e.preventDefault();
        setSpacePanActive(true);
        return;
      }

      if (e.key === "Escape") {
        setSelectedElement(null);
        setActiveTool("select");
        return;
      }

      if (e.key === "Delete" || e.key === "Backspace") {
        if (selectedElement && selectedElement.kind !== "room") {
          e.preventDefault();
          void dispatchStudioCommand("DeleteElement", {
            elementId: selectedElement.id,
            cascadeHostedOpenings: true,
          }).then((ok) => {
            if (ok) setSelectedElement(null);
          });
        }
        return;
      }

      switch (e.key.toLowerCase()) {
        case "v":
          setActiveTool("select");
          break;
        case "w":
          setActiveTool("wall");
          break;
        case "r":
          setActiveTool("rect_room");
          break;
        case "d":
          setActiveTool("door");
          break;
        case "n":
          setActiveTool("window");
          break;
        case "l":
          setActiveTool("slab");
          break;
        case "c":
          setActiveTool("column");
          break;
        case "b":
          setActiveTool("beam");
          break;
        case "t":
          setActiveTool("stair");
          break;
        case "m":
          setActiveTool("measure");
          break;
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === "Space") setSpacePanActive(false);
    };

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
    };
  }, [
    canUndo,
    canRedo,
    selectedElement,
    dispatchStudioCommand,
    reloadActiveProject,
    setActiveTool,
    setSelectedElement,
  ]);

  if (!activeProject) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-8 text-center">
        <h2 className="text-lg font-semibold text-slate-200">No Active Project Selected</h2>
        <p className="mt-1 text-xs text-slate-400">
          Create a new project or open an existing project from Projects to launch the 2D CAD Studio.
        </p>
        <button
          type="button"
          onClick={() => setRoute("projects")}
          className="mt-4 rounded bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-500"
        >
          Go to Projects
        </button>
      </div>
    );
  }

  const tools: { id: StudioTool; label: string; shortcut: string; icon: React.ReactNode }[] = [
    { id: "select", label: "Select", shortcut: "V", icon: <MousePointer2 className="h-4 w-4" /> },
    { id: "wall", label: "Wall", shortcut: "W", icon: <PencilLine className="h-4 w-4" /> },
    { id: "rect_room", label: "Rect Room", shortcut: "R", icon: <Square className="h-4 w-4" /> },
    { id: "door", label: "Door", shortcut: "D", icon: <DoorOpen className="h-4 w-4" /> },
    { id: "window", label: "Window", shortcut: "N", icon: <AppWindow className="h-4 w-4" /> },
    { id: "slab", label: "Slab", shortcut: "L", icon: <Layers className="h-4 w-4" /> },
    { id: "column", label: "Column", shortcut: "C", icon: <Box className="h-4 w-4" /> },
    { id: "beam", label: "Beam", shortcut: "B", icon: <Minus className="h-4 w-4" /> },
    { id: "stair", label: "Stair", shortcut: "T", icon: <TrendingUp className="h-4 w-4" /> },
    { id: "room", label: "Room", shortcut: "", icon: <Columns2 className="h-4 w-4" /> },
    { id: "measure", label: "Measure", shortcut: "M", icon: <Ruler className="h-4 w-4" /> },
    { id: "pan", label: "Pan", shortcut: "Space", icon: <Hand className="h-4 w-4" /> },
  ];

  const zoomPercent = Math.round((viewport.pixelsPerMeter / 45) * 100);
  const errorCount = lastValidation?.errorCount ?? 0;

  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      {/* Top Studio Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900 px-3 py-1.5 text-xs">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-slate-100">{activeProject.metadata.name}</span>
          <span
            className={`rounded px-2 py-0.5 text-[11px] font-medium ${
              saveStatus === "saving"
                ? "bg-amber-950 text-amber-300"
                : saveStatus === "conflict" || saveStatus === "error"
                ? "bg-rose-950 text-rose-300"
                : "bg-emerald-950 text-emerald-300"
            }`}
          >
            {saveStatus === "saving"
              ? "Saving..."
              : saveStatus === "conflict"
              ? "Revision Conflict"
              : saveStatus === "error"
              ? "Save Error"
              : `Saved • rev ${activeProject.revision}`}
          </span>
          {saveStatus === "conflict" && (
            <button
              type="button"
              onClick={() => void reloadActiveProject()}
              className="inline-flex items-center gap-1 rounded bg-rose-700 px-2 py-0.5 text-[11px] text-white hover:bg-rose-600"
            >
              <RefreshCw className="h-3 w-3" /> Reload
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {/* View Mode Switcher: 2D | Split | 3D */}
          <div className="inline-flex rounded border border-slate-700 bg-slate-950 p-0.5">
            {(
              [
                ["2d", "2D"],
                ["split", "Split"],
                ["3d", "3D"],
              ] as const
            ).map(([mode, label]) => (
              <button
                key={mode}
                type="button"
                data-testid={`view-mode-${mode}`}
                onClick={() => setViewMode(mode)}
                className={`rounded px-2 py-0.5 text-[11px] font-medium transition ${
                  viewMode === mode
                    ? "bg-sky-600 text-white"
                    : "text-slate-300 hover:bg-slate-800"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="h-4 w-px bg-slate-700 mx-1" />

          {/* Undo / Redo */}
          <button
            type="button"
            disabled={!canUndo || loading}
            onClick={() => void dispatchStudioCommand("Undo", { steps: 1 })}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700 disabled:opacity-40"
            title="Undo (Ctrl+Z)"
          >
            <Undo2 className="h-3.5 w-3.5" /> Undo
          </button>
          <button
            type="button"
            disabled={!canRedo || loading}
            onClick={() => void dispatchStudioCommand("Redo", { steps: 1 })}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700 disabled:opacity-40"
            title="Redo (Ctrl+Shift+Z)"
          >
            <Redo2 className="h-3.5 w-3.5" /> Redo
          </button>

          <div className="h-4 w-px bg-slate-700 mx-1" />

          {/* Floor Selector */}
          <select
            aria-label="Active level"
            value={activeLevelId}
            onChange={(e) => setActiveLevelId(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
          >
            {activeProject.levels.map((lvl) => (
              <option key={lvl.id} value={lvl.id}>
                {lvl.name} ({lvl.elevationM.toFixed(1)}m)
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setShowLevelsModal(true)}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700"
            title="Manage levels"
          >
            <Layers className="h-3.5 w-3.5" /> Levels
          </button>

          {/* Units */}
          <select
            aria-label="Length display unit"
            value={activeProject.units.lengthDisplayUnit}
            onChange={(e) =>
              void dispatchStudioCommand("UpdateProjectSettings", {
                lengthDisplayUnit: e.target.value as LengthDisplayUnit,
                areaDisplayUnit: e.target.value === "ft" || e.target.value === "in" ? "sqft" : "sqm",
              })
            }
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <option value="m">Meters (m / m²)</option>
            <option value="mm">Millimeters (mm / m²)</option>
            <option value="ft">Feet &amp; Inches (ft-in / sq.ft)</option>
          </select>

          <div className="h-4 w-px bg-slate-700 mx-1" />

          {/* Zoom Controls */}
          <button
            type="button"
            onClick={() =>
              setViewport({
                ...viewport,
                pixelsPerMeter: Math.max(12, viewport.pixelsPerMeter / 1.2),
              })
            }
            className="rounded border border-slate-700 bg-slate-800 p-1 hover:bg-slate-700"
            title="Zoom out"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <span className="w-11 text-center font-mono text-[11px]">{zoomPercent}%</span>
          <button
            type="button"
            onClick={() =>
              setViewport({
                ...viewport,
                pixelsPerMeter: Math.min(400, viewport.pixelsPerMeter * 1.2),
              })
            }
            className="rounded border border-slate-700 bg-slate-800 p-1 hover:bg-slate-700"
            title="Zoom in"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() =>
              setViewport(
                computeZoomToFit(
                  activeProject.elements.walls,
                  activeProject.site.plotWidthM,
                  activeProject.site.plotDepthM,
                  900,
                  600
                )
              )
            }
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700"
            title="Zoom to fit"
          >
            <Maximize2 className="h-3.5 w-3.5" /> Fit
          </button>

          <div className="h-4 w-px bg-slate-700 mx-1" />

          {/* Grid / Snap / Ortho toggles */}
          <button
            type="button"
            onClick={() => updatePreferences({ gridVisible: !preferences.gridVisible })}
            className={`inline-flex items-center gap-1 rounded border px-2 py-1 ${
              preferences.gridVisible
                ? "border-sky-600 bg-sky-950/60 text-sky-300"
                : "border-slate-700 bg-slate-800 text-slate-400"
            }`}
          >
            <Grid className="h-3.5 w-3.5" /> Grid
          </button>
          <button
            type="button"
            onClick={() => updatePreferences({ snapEnabled: !preferences.snapEnabled })}
            className={`inline-flex items-center gap-1 rounded border px-2 py-1 ${
              preferences.snapEnabled
                ? "border-emerald-600 bg-emerald-950/60 text-emerald-300"
                : "border-slate-700 bg-slate-800 text-slate-400"
            }`}
          >
            <Magnet className="h-3.5 w-3.5" /> Snap
          </button>
          <button
            type="button"
            onClick={() => updatePreferences({ orthoEnabled: !preferences.orthoEnabled })}
            className={`inline-flex items-center gap-1 rounded border px-2 py-1 ${
              preferences.orthoEnabled
                ? "border-amber-600 bg-amber-950/60 text-amber-300"
                : "border-slate-700 bg-slate-800 text-slate-400"
            }`}
          >
            <Compass className="h-3.5 w-3.5" /> Ortho
          </button>

          <button
            type="button"
            onClick={() => setShowMaterialsModal(true)}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700"
            title="Open visual material library"
          >
            <Palette className="h-3.5 w-3.5 text-amber-300" /> Materials
          </button>

          <button
            type="button"
            onClick={() => setRoute("settings")}
            className="rounded border border-slate-700 bg-slate-800 p-1 hover:bg-slate-700"
            title="Studio & Project Settings"
          >
            <Settings className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setShowShortcutsModal(true)}
            className="rounded border border-slate-700 bg-slate-800 p-1 hover:bg-slate-700"
            title="Keyboard shortcuts"
          >
            <HelpCircle className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Main Studio Body */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left Tools Rail (shown when 2D is visible) */}
        {viewMode !== "3d" && (
          <aside className="flex w-20 shrink-0 flex-col items-center gap-1 border-r border-slate-800 bg-slate-900 p-1.5 text-[11px] overflow-y-auto">
            {tools.map((t) => (
              <button
                key={t.id}
                type="button"
                data-testid={`tool-${t.id}`}
                onClick={() => setActiveTool(t.id)}
                title={`${t.label}${t.shortcut ? ` (${t.shortcut})` : ""}`}
                className={`flex w-full flex-col items-center gap-0.5 rounded border px-1 py-1.5 transition ${
                  activeTool === t.id
                    ? "border-sky-500 bg-sky-950/70 text-sky-300"
                    : "border-slate-800 bg-slate-950 text-slate-300 hover:border-slate-700"
                }`}
              >
                {t.icon}
                <span className="truncate text-[10px]">{t.label}</span>
              </button>
            ))}

            <div className="my-1 h-px w-full bg-slate-800" />

            <button
              type="button"
              disabled={!selectedElement || selectedElement.kind === "room" || loading}
              onClick={() => {
                if (selectedElement && selectedElement.kind !== "room") {
                  void dispatchStudioCommand("DeleteElement", {
                    elementId: selectedElement.id,
                    cascadeHostedOpenings: true,
                  }).then((ok) => {
                    if (ok) setSelectedElement(null);
                  });
                }
              }}
              className="flex w-full flex-col items-center gap-0.5 rounded border border-rose-900/60 bg-rose-950/30 px-1 py-1.5 text-rose-300 hover:bg-rose-950/60 disabled:opacity-35"
              title="Delete selected element (Del)"
            >
              <Trash2 className="h-4 w-4" />
              <span className="text-[10px]">Delete</span>
            </button>

            <div className="mt-auto w-full rounded border border-slate-800 bg-slate-950/60 p-1.5 text-center text-[9px] text-slate-400">
              <div>2D/3D Sync</div>
              <button
                type="button"
                onClick={() => setRoute("boq")}
                className="text-sky-400 hover:underline"
              >
                Open 5D BOQ
              </button>
            </div>
          </aside>
        )}

        {/* Center 2D / 3D Viewport Area */}
        <div className="flex flex-1 flex-col overflow-hidden">
          {/* Constant-height Contextual Tool Presets / Guidance Bar (prevents canvas jump) */}
          {viewMode !== "3d" && (
            <div className="flex h-9 flex-nowrap items-center gap-2 overflow-x-auto border-b border-slate-800 bg-slate-900/90 px-3 py-1 text-[11px]">
              {activeTool === "door" && (
                <>
                    <span className="font-semibold text-amber-300">Door Presets:</span>
                    {[0.75, 0.9, 1.0, 1.2].map((w) => (
                      <button
                        key={w}
                        type="button"
                        onClick={() => updatePreferences({ defaultDoorWidthM: w })}
                        className={`rounded border px-2 py-0.5 ${
                          Math.abs(preferences.defaultDoorWidthM - w) < 0.01
                            ? "border-amber-500 bg-amber-950 text-amber-200"
                            : "border-slate-700 bg-slate-950 text-slate-300"
                        }`}
                      >
                        {w.toFixed(2)}m
                      </button>
                    ))}
                    <select
                      aria-label="Door leaf count"
                      value={preferences.defaultDoorLeafCount}
                      onChange={(e) =>
                        updatePreferences({
                          defaultDoorLeafCount: Number(e.target.value) === 2 ? 2 : 1,
                        })
                      }
                      className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5"
                    >
                      <option value={1}>1-Leaf</option>
                      <option value={2}>2-Leaf</option>
                    </select>
                    <select
                      aria-label="Door swing direction"
                      value={preferences.defaultDoorSwing}
                      onChange={(e) =>
                        updatePreferences({
                          defaultDoorSwing: e.target.value as
                            | "left_in"
                            | "left_out"
                            | "right_in"
                            | "right_out",
                        })
                      }
                      className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5"
                    >
                      <option value="left_in">Left Inward</option>
                      <option value="left_out">Left Outward</option>
                      <option value="right_in">Right Inward</option>
                      <option value="right_out">Right Outward</option>
                    </select>
                  </>
                )}

                {activeTool === "window" && (
                  <>
                    <span className="font-semibold text-purple-300">Window Presets:</span>
                    {[0.6, 0.9, 1.2, 1.5].map((w) => (
                      <button
                        key={w}
                        type="button"
                        onClick={() => updatePreferences({ defaultWindowWidthM: w })}
                        className={`rounded border px-2 py-0.5 ${
                          Math.abs(preferences.defaultWindowWidthM - w) < 0.01
                            ? "border-purple-500 bg-purple-950 text-purple-200"
                            : "border-slate-700 bg-slate-950 text-slate-300"
                        }`}
                      >
                        {w.toFixed(2)}m
                      </button>
                    ))}
                    <span className="text-slate-400">
                      Sill {preferences.defaultWindowSillM.toFixed(2)}m • H{" "}
                      {preferences.defaultWindowHeightM.toFixed(2)}m
                    </span>
                  </>
                )}

                {activeTool === "column" && (
                  <>
                    <span className="font-semibold text-amber-300">Column (Conceptual):</span>
                    <button
                      type="button"
                      onClick={() =>
                        updatePreferences({
                          defaultColumnShape:
                            preferences.defaultColumnShape === "rectangular"
                              ? "circular"
                              : "rectangular",
                        })
                      }
                      className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5"
                    >
                      Shape: {preferences.defaultColumnShape}
                    </button>
                    {[
                      ["230×300", 0.23, 0.3],
                      ["300×300", 0.3, 0.3],
                      ["450×450", 0.45, 0.45],
                    ].map(([lbl, cw, cd]) => (
                      <button
                        key={String(lbl)}
                        type="button"
                        onClick={() =>
                          updatePreferences({
                            defaultColumnWidthM: Number(cw),
                            defaultColumnDepthM: Number(cd),
                          })
                        }
                        className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5"
                      >
                        {lbl} mm
                      </button>
                    ))}
                  </>
                )}
              {activeTool !== "door" && activeTool !== "window" && activeTool !== "column" && (
                <span className="text-slate-400">
                  Tool: <strong className="text-slate-200">{activeTool}</strong> — Wall thick{" "}
                  {(preferences.defaultWallThicknessM * 1000).toFixed(0)} mm • Height{" "}
                  {preferences.defaultWallHeightM.toFixed(2)} m
                </span>
              )}
            </div>
          )}

          {/* 3D Viewer Toolbar (shown when 3D or Split view is active) */}
          {viewMode !== "2d" && (
            <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-800 bg-slate-900/95 px-3 py-1 text-[11px]">
              <span className="font-semibold text-sky-300 mr-1">3D BIM:</span>
              <button
                type="button"
                onClick={() =>
                  updateViewer3D({
                    projection:
                      viewer3d.projection === "perspective" ? "orthographic" : "perspective",
                  })
                }
                className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 hover:bg-slate-700"
              >
                {viewer3d.projection === "perspective" ? "Perspective" : "Orthographic"}
              </button>

              {(["isometric", "top", "front", "side", "fit"] as const).map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => triggerCameraPreset(preset)}
                  className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5 capitalize hover:bg-slate-800"
                >
                  {preset}
                </button>
              ))}

              <select
                aria-label="3D floor visibility"
                value={viewer3d.floorVisibility}
                onChange={(e) =>
                  updateViewer3D({
                    floorVisibility: e.target.value as "all" | "active_only" | "active_highlight",
                  })
                }
                className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5"
              >
                <option value="all">All Floors</option>
                <option value="active_only">Active Floor Only</option>
                <option value="active_highlight">Ghost Inactive Floors</option>
              </select>

              {activeProject.levels.length > 1 && (
                <button
                  type="button"
                  onClick={() => toggleLevelVisibility(activeLevelId)}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5"
                  title="Toggle active floor hidden state"
                >
                  <Eye className="h-3 w-3" />
                  {viewer3d.hiddenLevelIds.includes(activeLevelId) ? "Show Flr" : "Hide Flr"}
                </button>
              )}

              <button
                type="button"
                onClick={() => updateViewer3D({ wireframe: !viewer3d.wireframe })}
                className={`rounded border px-1.5 py-0.5 ${
                  viewer3d.wireframe
                    ? "border-sky-500 bg-sky-950 text-sky-300"
                    : "border-slate-700 bg-slate-950 text-slate-300"
                }`}
              >
                Wire
              </button>
              <button
                type="button"
                onClick={() => updateViewer3D({ xRayWalls: !viewer3d.xRayWalls })}
                className={`rounded border px-1.5 py-0.5 ${
                  viewer3d.xRayWalls
                    ? "border-sky-500 bg-sky-950 text-sky-300"
                    : "border-slate-700 bg-slate-950 text-slate-300"
                }`}
              >
                X-Ray
              </button>
              <button
                type="button"
                onClick={() => updateViewer3D({ shadowsEnabled: !viewer3d.shadowsEnabled })}
                className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 ${
                  viewer3d.shadowsEnabled
                    ? "border-amber-500 bg-amber-950/60 text-amber-200"
                    : "border-slate-700 bg-slate-950 text-slate-300"
                }`}
              >
                <Sun className="h-3 w-3" /> Sun
              </button>
              <button
                type="button"
                onClick={() => updateViewer3D({ walkthroughMode: !viewer3d.walkthroughMode })}
                className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 ${
                  viewer3d.walkthroughMode
                    ? "border-emerald-500 bg-emerald-950 text-emerald-300"
                    : "border-slate-700 bg-slate-950 text-slate-300"
                }`}
              >
                <Footprints className="h-3 w-3" /> Walk
              </button>
              <button
                type="button"
                onClick={() => updateViewer3D({ sectionEnabled: !viewer3d.sectionEnabled })}
                className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 ${
                  viewer3d.sectionEnabled
                    ? "border-cyan-500 bg-cyan-950 text-cyan-200"
                    : "border-slate-700 bg-slate-950 text-slate-300"
                }`}
              >
                <Scissors className="h-3 w-3" /> Section
              </button>
              {viewer3d.sectionEnabled && (
                <>
                  <select
                    aria-label="Section axis"
                    value={viewer3d.sectionAxis}
                    onChange={(e) =>
                      updateViewer3D({ sectionAxis: e.target.value as "x" | "y" | "z" })
                    }
                    className="rounded border border-slate-700 bg-slate-950 px-1 py-0.5"
                  >
                    <option value="y">Horizontal Cut (Z)</option>
                    <option value="x">East Cut (X)</option>
                    <option value="z">North Cut (Y)</option>
                  </select>
                  <input
                    aria-label="Section cut offset meters"
                    type="range"
                    min="-5"
                    max="15"
                    step="0.2"
                    value={viewer3d.sectionOffsetM}
                    onChange={(e) =>
                      updateViewer3D({ sectionOffsetM: Number(e.target.value) })
                    }
                    className="w-24"
                  />
                  <span className="font-mono text-[10px]">
                    {viewer3d.sectionOffsetM.toFixed(1)}m
                  </span>
                </>
              )}
              <button
                type="button"
                data-testid="export-3d-png"
                onClick={() => requestScreenshot()}
                className="ml-auto inline-flex items-center gap-1 rounded border border-emerald-700 bg-emerald-950/70 px-2 py-0.5 text-emerald-200 hover:bg-emerald-900/70"
                title="Export 3D PNG Screenshot"
              >
                <Camera className="h-3 w-3" /> PNG
              </button>
            </div>
          )}

          {/* Split / 2D / 3D Canvas Area */}
          <div className="flex flex-1 overflow-hidden">
            {viewMode !== "3d" && (
              <div
                className={`relative overflow-hidden ${
                  viewMode === "split" ? "w-1/2 border-r border-slate-800" : "flex-1"
                }`}
              >
                <StudioCanvas project={activeProject} spacePanActive={spacePanActive} />
              </div>
            )}
            {viewMode !== "2d" && (
              <div
                className={`relative overflow-hidden ${viewMode === "split" ? "w-1/2" : "flex-1"}`}
              >
                <Suspense
                  fallback={
                    <div className="flex h-full items-center justify-center bg-slate-950 text-xs text-slate-400">
                      Loading 3D BIM viewport...
                    </div>
                  }
                >
                  <Viewer3DCanvas />
                </Suspense>
              </div>
            )}
          </div>
        </div>

        {/* Right Properties & Issues */}
        <PropertiesAndIssuesPanel project={activeProject} />
      </div>

      {/* Bottom Status Bar */}
      <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 bg-slate-900 px-3 py-1 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-4">
          <span className="font-mono">
            Cursor:{" "}
            {cursorWorld
              ? `X ${formatLength(cursorWorld.x, activeProject.units.lengthDisplayUnit)}, Y ${formatLength(cursorWorld.y, activeProject.units.lengthDisplayUnit)}`
              : "—"}
          </span>
          <span>Zoom: {zoomPercent}%</span>
          <span>Units: {activeProject.units.lengthDisplayUnit}</span>
          <span>
            Tool: <strong className="text-slate-200">{activeTool}</strong>
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <span>Grid: {preferences.gridVisible ? `ON (${preferences.gridSpacingM}m)` : "OFF"}</span>
          <span>
            Snap:{" "}
            {preferences.snapEnabled
              ? `ON${activeSnap && activeSnap.kind !== "none" ? ` (${activeSnap.kind})` : ""}`
              : "OFF"}
          </span>
          <span>Rev: {activeProject.revision}</span>
          <span className={errorCount === 0 ? "text-emerald-400" : "text-rose-400"}>
            {errorCount === 0 ? "Geometry Valid" : `${errorCount} Validation Error(s)`}
          </span>
        </div>
      </footer>

      {showLevelsModal && (
        <LevelManagerModal project={activeProject} onClose={() => setShowLevelsModal(false)} />
      )}
      {showMaterialsModal && (
        <MaterialManagerModal
          project={activeProject}
          selectedElement={selectedElement}
          onClose={() => setShowMaterialsModal(false)}
        />
      )}
      {showShortcutsModal && <ShortcutsDialog onClose={() => setShowShortcutsModal(false)} />}
    </div>
  );
};
