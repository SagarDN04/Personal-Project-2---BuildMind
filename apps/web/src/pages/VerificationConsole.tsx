import React, { useEffect, useState } from "react";
import type { CommandType } from "@buildmind/schema";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  FolderPlus,
  History,
  Loader2,
  Play,
  Redo2,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Undo2,
  XCircle,
} from "lucide-react";
import { SchematicPreview } from "../components/SchematicPreview";
import { useBuildMindStore } from "../store/useBuildMindStore";

function generateUuid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export const VerificationConsole: React.FC = () => {
  const {
    health,
    ready,
    connectionError,
    projects,
    activeProject,
    canUndo,
    canRedo,
    history,
    previews,
    loading,
    banner,
    refreshSystemAndProjects,
    selectProject,
    createProject,
    executeCommand,
    createPreview,
    approvePreview,
    rejectPreview,
  } = useBuildMindStore();

  const [newName, setNewName] = useState("Kolhapur 2BHK Pilot");
  const [newPlotW, setNewPlotW] = useState("9.144");
  const [newPlotD, setNewPlotD] = useState("12.192");

  const [commandType, setCommandType] = useState<CommandType>("AddWall");
  const [commandId, setCommandId] = useState<string>(generateUuid);
  const [expectedRevision, setExpectedRevision] = useState("0");

  const [wallIdInput, setWallIdInput] = useState("");
  const [startX, setStartX] = useState("0");
  const [startY, setStartY] = useState("0");
  const [endX, setEndX] = useState("5");
  const [endY, setEndY] = useState("0");
  const [thicknessM, setThicknessM] = useState("0.23");
  const [heightM, setHeightM] = useState("3.0");

  const [hostWallId, setHostWallId] = useState("");
  const [openingType, setOpeningType] = useState<"door" | "window" | "opening">("door");
  const [offsetM, setOffsetM] = useState("1.0");
  const [openingWidthM, setOpeningWidthM] = useState("0.9");
  const [openingHeightM, setOpeningHeightM] = useState("2.1");
  const [sillHeightM, setSillHeightM] = useState("0.0");

  const [deleteElementId, setDeleteElementId] = useState("");
  const [rationale, setRationale] = useState("Phase 0 test proposal");

  useEffect(() => {
    void refreshSystemAndProjects();
  }, [refreshSystemAndProjects]);

  useEffect(() => {
    if (!activeProject) return;
    setExpectedRevision(String(activeProject.revision));
    const firstWall = activeProject.elements.walls[0];
    if (firstWall) {
      setHostWallId((prev) => prev || firstWall.id);
      setWallIdInput((prev) => prev || firstWall.id);
      setDeleteElementId((prev) => prev || firstWall.id);
    }
  }, [activeProject]);

  const buildPayload = (): Record<string, unknown> => {
    const levelId = activeProject?.levels[0]?.id ?? "level-ground";
    switch (commandType) {
      case "AddWall":
        return {
          ...(wallIdInput.trim() ? { wallId: wallIdInput.trim() } : {}),
          levelId,
          start: { x: Number(startX), y: Number(startY) },
          end: { x: Number(endX), y: Number(endY) },
          thicknessM: Number(thicknessM),
          heightM: Number(heightM),
          materialId: "mat-brick-masonry",
          isExternal: true,
        };
      case "MoveWall":
        return {
          wallId: wallIdInput.trim(),
          start: { x: Number(startX), y: Number(startY) },
          end: { x: Number(endX), y: Number(endY) },
        };
      case "AddOpening":
        return {
          openingType,
          levelId,
          hostWallId: hostWallId.trim(),
          offsetAlongWallM: Number(offsetM),
          widthM: Number(openingWidthM),
          heightM: Number(openingHeightM),
          sillHeightM: Number(sillHeightM),
          swingDirection: "left_in",
          materialId: openingType === "window" ? "mat-upvc-window" : "mat-timber-door",
        };
      case "DeleteElement":
        return {
          elementId: deleteElementId.trim(),
          cascadeHostedOpenings: true,
        };
      case "Undo":
      case "Redo":
      default:
        return { steps: 1 };
    }
  };

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    await createProject(
      {
        name: newName.trim() || "Untitled Project",
        description: "Created via Phase 0 Verification Console",
        buildingType: "residential",
        author: "",
        plotWidthM: Number(newPlotW),
        plotDepthM: Number(newPlotD),
        lengthDisplayUnit: "m",
        targetBudgetInrPaise: null,
      },
      false
    );
    setCommandId(generateUuid());
  };

  const handleExecute = async (overrideType?: CommandType) => {
    const typeToRun = overrideType ?? commandType;
    const cmdUuid = overrideType ? generateUuid() : commandId;
    await executeCommand({
      commandId: cmdUuid,
      commandType: typeToRun,
      payload: overrideType ? { steps: 1 } : buildPayload(),
      expectedRevision: Number(expectedRevision),
      source: "user_ui",
      metadata: { console: "phase0" },
    });
  };

  const handlePreview = async () => {
    if (
      commandType !== "AddWall" &&
      commandType !== "MoveWall" &&
      commandType !== "AddOpening" &&
      commandType !== "DeleteElement"
    ) {
      return;
    }
    await createPreview({
      commandType,
      payload: buildPayload(),
      baseRevision: Number(expectedRevision),
      source: "ai_proposal",
      rationale,
      assumptions: ["Phase 0 deterministic verification proposal."],
      ttlSeconds: 900,
    });
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800 bg-slate-900/90 px-4 py-3">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400 font-bold">
              BM
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-semibold tracking-tight">BuildMind</h1>
                <span className="rounded border border-sky-700 bg-sky-950/70 px-1.5 py-0.5 text-[10px] font-medium text-sky-300">
                  Phase 0 — Foundation
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Canonical Model • Command Bus • Optimistic Concurrency • Preview &amp; Approval
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            {health ? (
              <div className="flex items-center gap-2 rounded-md border border-slate-700 bg-slate-800/80 px-3 py-1.5">
                <Database className="h-3.5 w-3.5 text-emerald-400" />
                <span>
                  Backend: <strong className="text-emerald-400">{health.status}</strong> | DB:{" "}
                  <strong className={ready?.database.connected ? "text-emerald-400" : "text-rose-400"}>
                    {ready ? `ready (${ready.database.dialect})` : `not ready (${health.database.detail})`}
                  </strong>
                </span>
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-md border border-rose-800 bg-rose-950/60 px-3 py-1.5 text-rose-300">
                <AlertTriangle className="h-3.5 w-3.5" />
                <span>{connectionError ?? "Connecting to API..."}</span>
              </div>
            )}
            <button
              type="button"
              onClick={() => void refreshSystemAndProjects()}
              disabled={loading}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1.5 hover:bg-slate-700 disabled:opacity-50"
            >
              {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              Refresh
            </button>
          </div>
        </div>
      </header>

      {banner && (
        <div className="mx-auto mt-3 w-full max-w-7xl px-4">
          <div
            role="status"
            className={`flex items-start gap-2 rounded-lg border px-3 py-2 text-xs ${
              banner.kind === "success"
                ? "border-emerald-800 bg-emerald-950/60 text-emerald-200"
                : banner.kind === "error"
                ? "border-rose-800 bg-rose-950/60 text-rose-200"
                : "border-sky-800 bg-sky-950/60 text-sky-200"
            }`}
          >
            {banner.kind === "success" ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            ) : banner.kind === "error" ? (
              <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <Sparkles className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <div>
              <div className="font-semibold">{banner.title}</div>
              <div className="opacity-90">{banner.detail}</div>
            </div>
          </div>
        </div>
      )}

      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-12">
        {/* Left Column */}
        <section className="space-y-4 lg:col-span-4">
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <FolderPlus className="h-4 w-4 text-sky-400" />
              Projects
            </h2>
            <form onSubmit={(e) => void handleCreateProject(e)} className="space-y-2 text-xs">
              <div>
                <label className="mb-1 block text-slate-400" htmlFor="project-name">
                  Project Name
                </label>
                <input
                  id="project-name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-slate-400" htmlFor="plot-w">
                    Plot Width (m)
                  </label>
                  <input
                    id="plot-w"
                    type="number"
                    step="0.001"
                    value={newPlotW}
                    onChange={(e) => setNewPlotW(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-slate-400" htmlFor="plot-d">
                    Plot Depth (m)
                  </label>
                  <input
                    id="plot-d"
                    type="number"
                    step="0.001"
                    value={newPlotD}
                    onChange={(e) => setNewPlotD(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500 disabled:opacity-50"
              >
                Create Project
              </button>
            </form>

            <div className="mt-3 max-h-40 space-y-1.5 overflow-y-auto border-t border-slate-800 pt-3">
              {projects.length === 0 ? (
                <p className="text-xs text-slate-500">No projects persisted yet.</p>
              ) : (
                projects.map((p) => (
                  <button
                    key={p.projectId}
                    type="button"
                    onClick={() => void selectProject(p.projectId)}
                    className={`w-full rounded border px-2.5 py-1.5 text-left text-xs transition ${
                      activeProject?.projectId === p.projectId
                        ? "border-sky-500 bg-sky-950/50"
                        : "border-slate-800 bg-slate-950 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between font-medium">
                      <span className="truncate">{p.name}</span>
                      <span className="text-sky-400">rev {p.revision}</span>
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {p.wallCount} walls • {p.openingCount} openings • {p.city}
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-sm font-semibold">
                <Play className="h-4 w-4 text-emerald-400" />
                Command Bus
              </h2>
              <div className="flex gap-1">
                <button
                  type="button"
                  disabled={!activeProject || !canUndo || loading}
                  onClick={() => void handleExecute("Undo")}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-xs hover:bg-slate-700 disabled:opacity-40"
                >
                  <Undo2 className="h-3.5 w-3.5" /> Undo
                </button>
                <button
                  type="button"
                  disabled={!activeProject || !canRedo || loading}
                  onClick={() => void handleExecute("Redo")}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-xs hover:bg-slate-700 disabled:opacity-40"
                >
                  <Redo2 className="h-3.5 w-3.5" /> Redo
                </button>
              </div>
            </div>

            {!activeProject ? (
              <p className="text-xs text-slate-500">Select or create a project first.</p>
            ) : (
              <div className="space-y-2.5 text-xs">
                <div className="rounded border border-slate-800 bg-slate-950 p-2 text-[11px] text-slate-300 space-y-0.5">
                  <div>
                    ID: <span className="font-mono text-slate-400">{activeProject.projectId}</span>
                  </div>
                  <div>
                    Schema: <strong>{activeProject.schemaVersion}</strong> | Revision:{" "}
                    <strong className="text-sky-400">{activeProject.revision}</strong> | Walls:{" "}
                    <strong>{activeProject.elements.walls.length}</strong>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-slate-400" htmlFor="cmd-type">
                      Command Type
                    </label>
                    <select
                      id="cmd-type"
                      value={commandType}
                      onChange={(e) => setCommandType(e.target.value as CommandType)}
                      className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5"
                    >
                      <option value="AddWall">AddWall</option>
                      <option value="MoveWall">MoveWall</option>
                      <option value="AddOpening">AddOpening</option>
                      <option value="DeleteElement">DeleteElement</option>
                      <option value="Undo">Undo</option>
                      <option value="Redo">Redo</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-slate-400" htmlFor="expected-rev">
                      Expected Revision
                    </label>
                    <input
                      id="expected-rev"
                      type="number"
                      value={expectedRevision}
                      onChange={(e) => setExpectedRevision(e.target.value)}
                      className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5"
                    />
                  </div>
                </div>

                <div>
                  <div className="mb-1 flex items-center justify-between text-slate-400">
                    <label htmlFor="cmd-id">Command ID (UUID)</label>
                    <button
                      type="button"
                      onClick={() => setCommandId(generateUuid())}
                      className="text-sky-400 hover:underline"
                    >
                      New UUID
                    </button>
                  </div>
                  <input
                    id="cmd-id"
                    value={commandId}
                    onChange={(e) => setCommandId(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-[11px]"
                  />
                </div>

                {(commandType === "AddWall" || commandType === "MoveWall") && (
                  <>
                    <div>
                      <label className="mb-1 block text-slate-400">
                        Wall ID {commandType === "AddWall" ? "(optional)" : "(required)"}
                      </label>
                      <input
                        value={wallIdInput}
                        onChange={(e) => setWallIdInput(e.target.value)}
                        placeholder={commandType === "AddWall" ? "Auto-generated" : "wall-..."}
                        className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5"
                      />
                    </div>
                    <div className="grid grid-cols-4 gap-1.5">
                      <div>
                        <label className="mb-0.5 block text-slate-400">Start X</label>
                        <input
                          type="number"
                          step="0.1"
                          value={startX}
                          onChange={(e) => setStartX(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                      <div>
                        <label className="mb-0.5 block text-slate-400">Start Y</label>
                        <input
                          type="number"
                          step="0.1"
                          value={startY}
                          onChange={(e) => setStartY(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                      <div>
                        <label className="mb-0.5 block text-slate-400">End X</label>
                        <input
                          type="number"
                          step="0.1"
                          value={endX}
                          onChange={(e) => setEndX(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                      <div>
                        <label className="mb-0.5 block text-slate-400">End Y</label>
                        <input
                          type="number"
                          step="0.1"
                          value={endY}
                          onChange={(e) => setEndY(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                    </div>
                    {commandType === "AddWall" && (
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="mb-0.5 block text-slate-400">Thickness (m)</label>
                          <input
                            type="number"
                            step="0.01"
                            value={thicknessM}
                            onChange={(e) => setThicknessM(e.target.value)}
                            className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                          />
                        </div>
                        <div>
                          <label className="mb-0.5 block text-slate-400">Height (m)</label>
                          <input
                            type="number"
                            step="0.1"
                            value={heightM}
                            onChange={(e) => setHeightM(e.target.value)}
                            className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                          />
                        </div>
                      </div>
                    )}
                  </>
                )}

                {commandType === "AddOpening" && (
                  <>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="mb-0.5 block text-slate-400">Host Wall ID</label>
                        <input
                          value={hostWallId}
                          onChange={(e) => setHostWallId(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                        />
                      </div>
                      <div>
                        <label className="mb-0.5 block text-slate-400">Opening Type</label>
                        <select
                          value={openingType}
                          onChange={(e) =>
                            setOpeningType(e.target.value as "door" | "window" | "opening")
                          }
                          className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                        >
                          <option value="door">door</option>
                          <option value="window">window</option>
                          <option value="opening">opening</option>
                        </select>
                      </div>
                    </div>
                    <div className="grid grid-cols-4 gap-1.5">
                      <div>
                        <label className="mb-0.5 block text-slate-400">Offset</label>
                        <input
                          type="number"
                          step="0.1"
                          value={offsetM}
                          onChange={(e) => setOffsetM(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                      <div>
                        <label className="mb-0.5 block text-slate-400">Width</label>
                        <input
                          type="number"
                          step="0.1"
                          value={openingWidthM}
                          onChange={(e) => setOpeningWidthM(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                      <div>
                        <label className="mb-0.5 block text-slate-400">Height</label>
                        <input
                          type="number"
                          step="0.1"
                          value={openingHeightM}
                          onChange={(e) => setOpeningHeightM(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                      <div>
                        <label className="mb-0.5 block text-slate-400">Sill</label>
                        <input
                          type="number"
                          step="0.1"
                          value={sillHeightM}
                          onChange={(e) => setSillHeightM(e.target.value)}
                          className="w-full rounded border border-slate-700 bg-slate-950 px-1.5 py-1"
                        />
                      </div>
                    </div>
                  </>
                )}

                {commandType === "DeleteElement" && (
                  <div>
                    <label className="mb-1 block text-slate-400">Element ID</label>
                    <input
                      value={deleteElementId}
                      onChange={(e) => setDeleteElementId(e.target.value)}
                      className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5"
                    />
                  </div>
                )}

                <div>
                  <label className="mb-1 block text-slate-400">Preview Rationale</label>
                  <input
                    value={rationale}
                    onChange={(e) => setRationale(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                  />
                </div>

                <div className="grid grid-cols-2 gap-2 pt-1">
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => void handleExecute()}
                    className="rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
                  >
                    Execute Command
                  </button>
                  <button
                    type="button"
                    disabled={loading || commandType === "Undo" || commandType === "Redo"}
                    onClick={() => void handlePreview()}
                    className="rounded border border-amber-500/60 bg-amber-950/50 px-3 py-1.5 font-medium text-amber-200 hover:bg-amber-900/50 disabled:opacity-40"
                  >
                    Preview Command
                  </button>
                </div>
              </div>
            )}
          </div>
        </section>

        {/* Center Column */}
        <section className="space-y-4 lg:col-span-4">
          {activeProject ? (
            <>
              <SchematicPreview project={activeProject} />

              <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
                <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
                  <ShieldCheck className="h-4 w-4 text-amber-400" />
                  Previews &amp; Proposals ({previews.length})
                </h2>
                {previews.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No previews proposed yet. Click &ldquo;Preview Command&rdquo; to simulate without
                    modifying the canonical model.
                  </p>
                ) : (
                  <div className="max-h-80 space-y-2.5 overflow-y-auto">
                    {previews.map((p) => (
                      <div
                        key={p.previewId}
                        className="rounded border border-slate-800 bg-slate-950 p-3 text-xs space-y-1.5"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-200">
                            {p.commandType} (base rev {p.baseRevision})
                          </span>
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase text-amber-300">
                            {p.status}
                          </span>
                        </div>
                        <div className="text-slate-400">
                          Walls: {p.impact.beforeWallCount} → {p.impact.afterWallCount} | Openings:{" "}
                          {p.impact.beforeOpeningCount} → {p.impact.afterOpeningCount}
                        </div>
                        <div className="text-slate-400">
                          Validation:{" "}
                          <span className={p.validation.valid ? "text-emerald-400" : "text-rose-400"}>
                            {p.validation.valid ? "VALID" : `INVALID (${p.validation.errorCount} errors)`}
                          </span>
                        </div>
                        {p.status === "pending" && (
                          <div className="flex gap-2 pt-1">
                            <button
                              type="button"
                              disabled={loading || !p.validation.valid}
                              onClick={() => void approvePreview(p)}
                              className="flex-1 rounded bg-emerald-600 px-2 py-1 font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
                            >
                              Accept Preview
                            </button>
                            <button
                              type="button"
                              disabled={loading}
                              onClick={() => void rejectPreview(p)}
                              className="flex-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700"
                            >
                              Reject Preview
                            </button>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="rounded-lg border border-dashed border-slate-800 p-8 text-center text-xs text-slate-500">
              Create or select a project to inspect its schematic, previews, and JSON model.
            </div>
          )}
        </section>

        {/* Right Column */}
        <section className="space-y-4 lg:col-span-4">
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
            <h2 className="mb-2 flex items-center gap-2 text-sm font-semibold">
              <History className="h-4 w-4 text-sky-400" />
              Command History ({history.length})
            </h2>
            {history.length === 0 ? (
              <p className="text-xs text-slate-500">No commands executed yet.</p>
            ) : (
              <div className="max-h-48 space-y-1.5 overflow-y-auto text-xs">
                {history.map((h) => (
                  <div
                    key={h.id}
                    className="rounded border border-slate-800 bg-slate-950 px-2.5 py-1.5"
                  >
                    <div className="flex items-center justify-between font-medium">
                      <span>
                        {h.commandType} ({h.baseRevision} → {h.resultingRevision})
                      </span>
                      <span className="text-[11px] text-slate-400">{h.source}</span>
                    </div>
                    <div className="font-mono text-[10px] text-slate-500">
                      cmd: {h.commandId.slice(0, 12)}... | actor: {h.actorId}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Canonical Project JSON</h2>
              {activeProject && (
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-sky-400">
                  v{activeProject.schemaVersion} • rev {activeProject.revision}
                </span>
              )}
            </div>
            <pre className="max-h-96 overflow-auto rounded border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-slate-300">
              {activeProject ? JSON.stringify(activeProject, null, 2) : "{ /* Select a project */ }"}
            </pre>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-800 bg-slate-900/60 px-4 py-2.5 text-center text-[11px] text-slate-400">
        Disclaimer: BuildMind provides preliminary planning and verification tooling only. It is not a
        substitute for licensed architects, civil/structural engineers, or statutory building authorities.
      </footer>
    </div>
  );
};
