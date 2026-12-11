import React, { Suspense, useEffect, useMemo, useState } from "react";
import {
  FastForward,
  Flag,
  Layers,
  Pause,
  Play,
  RotateCcw,
  SkipBack,
  SkipForward,
  Square,
} from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

const Viewer3DCanvas = React.lazy(() =>
  import("../viewer3d/Viewer3DCanvas").then((m) => ({ default: m.Viewer3DCanvas }))
);

function addDaysIso(iso: string, days: number): string {
  const dt = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  dt.setUTCDate(dt.getUTCDate() + days);
  return dt.toISOString().slice(0, 10);
}

function diffDaysIso(a: string, b: string): number {
  const d1 = new Date(`${a.slice(0, 10)}T00:00:00Z`).getTime();
  const d2 = new Date(`${b.slice(0, 10)}T00:00:00Z`).getTime();
  return Math.max(0, Math.round((d2 - d1) / 86_400_000));
}

export const Simulation4DPage: React.FC = () => {
  const {
    activeProject,
    activeSchedule,
    activeCpm,
    simulationFrame,
    activeLevelId,
    setActiveLevelId,
    setRoute,
    fetchSimulationFrameAction,
  } = useBuildMindStore();

  const [mode, setMode] = useState<"baseline" | "current" | "actual">("current");
  const [hideFuture, setHideFuture] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [speedMs, setSpeedMs] = useState(700);
  const [dayOffset, setDayOffset] = useState(0);

  const startDate = activeCpm?.projectStartDate ?? activeSchedule?.startDate ?? "2026-03-02";
  const finishDate = activeCpm?.calculatedFinishDate ?? startDate;
  const totalSpanDays = Math.max(1, diffDaysIso(startDate, finishDate));
  const queryDate = addDaysIso(startDate, Math.min(dayOffset, totalSpanDays));

  useEffect(() => {
    if (activeSchedule) {
      void fetchSimulationFrameAction(queryDate, mode);
    }
  }, [activeSchedule, queryDate, mode, fetchSimulationFrameAction]);

  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => {
      setDayOffset((prev) => {
        if (prev >= totalSpanDays) {
          setPlaying(false);
          return totalSpanDays;
        }
        return prev + 1;
      });
    }, speedMs);
    return () => window.clearInterval(id);
  }, [playing, speedMs, totalSpanDays]);

  const statusCounts = useMemo(() => {
    const vals = Object.values(simulationFrame?.elementStatuses ?? {});
    return {
      future: vals.filter((v) => v.state === "future").length,
      inProgress: vals.filter((v) => v.state === "in_progress").length,
      completed: vals.filter((v) => v.state === "completed").length,
      delayed: vals.filter((v) => v.state === "delayed").length,
      noData: vals.filter((v) => v.state === "no_actual_data").length,
    };
  }, [simulationFrame]);

  if (!activeProject || !activeSchedule || !activeCpm) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-xs">
        <h2 className="text-lg font-semibold text-slate-200">No Active Schedule for 4D Simulation</h2>
        <button
          type="button"
          onClick={() => setRoute("planning")}
          className="mt-4 rounded bg-sky-600 px-4 py-2 font-medium text-white"
        >
          Go to Construction Planning
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col overflow-hidden text-xs">
      {/* Top 4D Playback & Mode Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-slate-900 px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <strong className="text-sm text-slate-100">4D BIM Simulation</strong>
          <div className="flex rounded border border-slate-700 bg-slate-950 p-0.5">
            {(["baseline", "current", "actual"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`rounded px-2.5 py-1 capitalize font-medium ${
                  mode === m ? "bg-sky-600 text-white" : "text-slate-300"
                }`}
              >
                {m}
              </button>
            ))}
          </div>

          <button
            type="button"
            aria-label="Step backward"
            onClick={() => setDayOffset((d) => Math.max(0, d - 1))}
            className="rounded border border-slate-700 bg-slate-950 p-1.5"
          >
            <SkipBack className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            aria-label={playing ? "Pause 4D simulation" : "Play 4D simulation"}
            onClick={() => setPlaying((p) => !p)}
            className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1 font-medium text-white"
          >
            {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {playing ? "Pause" : "Play"}
          </button>
          <button
            type="button"
            aria-label="Stop simulation"
            onClick={() => {
              setPlaying(false);
              setDayOffset(0);
            }}
            className="rounded border border-slate-700 bg-slate-950 p-1.5"
          >
            <Square className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            aria-label="Step forward"
            onClick={() => setDayOffset((d) => Math.min(totalSpanDays, d + 1))}
            className="rounded border border-slate-700 bg-slate-950 p-1.5"
          >
            <SkipForward className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            aria-label="Restart timeline"
            onClick={() => setDayOffset(0)}
            className="rounded border border-slate-700 bg-slate-950 p-1.5"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setSpeedMs((s) => (s === 700 ? 300 : s === 300 ? 1200 : 700))}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <FastForward className="h-3 w-3 text-sky-400" />
            {speedMs === 300 ? "2x" : speedMs === 1200 ? "0.5x" : "1x"}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-1.5 text-slate-300">
            <input
              type="checkbox"
              checked={hideFuture}
              onChange={(e) => setHideFuture(e.target.checked)}
            />
            Hide Future Elements
          </label>
          <select
            aria-label="Floor filter"
            value={activeLevelId}
            onChange={(e) => setActiveLevelId(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
          >
            {activeProject.levels.map((lv) => (
              <option key={lv.id} value={lv.id}>
                {lv.name}
              </option>
            ))}
          </select>
          <span className="rounded bg-slate-950 px-2.5 py-1 font-mono text-sky-300">
            Date: {queryDate} ({dayOffset}/{totalSpanDays}d)
          </span>
        </div>
      </div>

      {/* Timeline Slider */}
      <div className="flex flex-wrap items-center gap-3 border-b border-slate-800 bg-slate-950 px-4 py-2">
        <span className="font-mono text-[11px] text-slate-400">{startDate}</span>
        <input
          type="range"
          aria-label="4D simulation timeline slider"
          min={0}
          max={totalSpanDays}
          value={Math.min(dayOffset, totalSpanDays)}
          onChange={(e) => setDayOffset(Number(e.target.value))}
          className="flex-1 accent-sky-500"
        />
        <span className="font-mono text-[11px] text-slate-400">{finishDate}</span>

        {/* Jump to Milestones */}
        <div className="flex items-center gap-1">
          <Flag className="h-3.5 w-3.5 text-amber-400" />
          {(simulationFrame?.milestones ?? []).map((ms) => (
            <button
              key={ms.activityId}
              type="button"
              onClick={() => setDayOffset(diffDaysIso(startDate, ms.earlyStartDate))}
              className="rounded border border-amber-800/70 bg-amber-950/50 px-2 py-0.5 text-[10px] text-amber-200 hover:bg-amber-900"
            >
              {ms.code} ({ms.earlyStartDate})
            </button>
          ))}
        </div>
      </div>

      {/* Main Split: Reused 3D Viewport + Side Timeline Inspector */}
      <div className="flex flex-1 overflow-hidden">
        <div className="relative flex-1">
          <Suspense
            fallback={
              <div className="flex h-full items-center justify-center bg-slate-950 text-slate-400">
                Loading 4D WebGL Viewport...
              </div>
            }
          >
            <Viewer3DCanvas
              simulationStatuses={simulationFrame?.elementStatuses}
              hideFutureIn4D={hideFuture}
            />
          </Suspense>
        </div>

        <aside className="w-80 shrink-0 overflow-y-auto border-l border-slate-800 bg-slate-900 p-3 space-y-3">
          {simulationFrame?.notice && (
            <div className="rounded border border-amber-700 bg-amber-950/50 p-2.5 text-[11px] text-amber-200">
              {simulationFrame.notice}
            </div>
          )}

          <div className="rounded border border-slate-800 bg-slate-950 p-2.5 space-y-1.5">
            <div className="font-semibold text-slate-200 flex items-center gap-1.5">
              <Layers className="h-3.5 w-3.5 text-sky-400" /> 4D Visual Policy &amp; Counts
            </div>
            <div className="grid grid-cols-2 gap-1 text-[10px]">
              <span className="text-slate-400">Future (Ghosted): {statusCounts.future}</span>
              <span className="text-amber-300">In Progress (Amber): {statusCounts.inProgress}</span>
              <span className="text-emerald-300">Completed (Material): {statusCounts.completed}</span>
              <span className="text-rose-400">Delayed (Red): {statusCounts.delayed}</span>
            </div>
            {statusCounts.noData > 0 && (
              <div className="text-[10px] text-slate-400">
                No Actual Progress Recorded: {statusCounts.noData} elements
              </div>
            )}
          </div>

          <div className="space-y-1.5">
            <h3 className="font-semibold text-slate-200">
              Active Activities on {queryDate} ({simulationFrame?.activeActivities.length ?? 0})
            </h3>
            {(simulationFrame?.activeActivities ?? []).length === 0 ? (
              <p className="text-slate-400">No physical construction activities active on this date.</p>
            ) : (
              (simulationFrame?.activeActivities ?? []).map((a) => (
                <div key={a.activityId} className="rounded border border-slate-800 bg-slate-950 p-2">
                  <div className="font-semibold text-amber-300">
                    {a.code}: {a.name}
                  </div>
                  <div className="text-[10px] text-slate-400">
                    {a.earlyStartDate} → {a.earlyFinishDate} • Progress {a.physicalPercentComplete}%
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="space-y-1">
            <h3 className="font-semibold text-slate-300">
              Non-Geometric / Allowance Tasks ({simulationFrame?.nonGeometricActivities.length ?? 0})
            </h3>
            <p className="text-[10px] text-slate-400">
              Procurement, inspection, and unmodelled templates are tracked separately without
              fabricating 3D elements.
            </p>
            <div className="max-h-36 overflow-y-auto space-y-1">
              {(simulationFrame?.nonGeometricActivities ?? []).map((a) => (
                <div
                  key={a.activityId}
                  className="rounded bg-slate-950 px-2 py-1 text-[10px] text-slate-300"
                >
                  {a.code}: {a.name}
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};
