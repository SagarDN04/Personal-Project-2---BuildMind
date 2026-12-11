import React, { useState } from "react";
import { GitCompare, Save } from "lucide-react";
import { InteractiveGanttAndNetwork } from "../components/InteractiveGanttAndNetwork";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const GanttWorkspacePage: React.FC = () => {
  const {
    activeProject,
    activeSchedule,
    activeCpm,
    scheduleVersions,
    scheduleComparison,
    selectedActivityId,
    setSelectedActivityId,
    setRoute,
    executeScheduleCommandAction,
    saveScheduleBaselineAction,
    compareScheduleVersionsAction,
  } = useBuildMindStore();

  const [constraintType, setConstraintType] = useState<"asap" | "snet" | "fnlt" | "mso" | "mfo">(
    "asap"
  );
  const [constraintDate, setConstraintDate] = useState("2026-03-10");

  if (!activeProject || !activeSchedule || !activeCpm) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-xs">
        <h2 className="text-lg font-semibold text-slate-200">No Active Schedule Calculated</h2>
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

  const selResult = activeCpm.activities.find((a) => a.activityId === selectedActivityId);
  const selDef = activeSchedule.activities.find((a) => a.activityId === selectedActivityId);

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-base font-semibold text-slate-100">
            Interactive Gantt &amp; CPM Network — {activeSchedule.name} (rev{" "}
            {activeSchedule.revision})
          </h1>
          <p className="text-[11px] text-slate-400">
            Start {activeCpm.projectStartDate} • Finish {activeCpm.calculatedFinishDate} • Total{" "}
            {activeCpm.totalWorkingDurationDays} working days • Critical Path:{" "}
            {(activeCpm.criticalPaths[0] ?? []).join(" → ") || "None"}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void saveScheduleBaselineAction("baseline", "Snapshot from Gantt")}
            className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1.5 font-medium text-white"
          >
            <Save className="h-3.5 w-3.5" /> Save Baseline
          </button>
          <button
            type="button"
            disabled={scheduleVersions.length === 0}
            onClick={() => void compareScheduleVersionsAction()}
            className="inline-flex items-center gap-1 rounded bg-sky-600 px-3 py-1.5 font-medium text-white disabled:opacity-40"
          >
            <GitCompare className="h-3.5 w-3.5" /> Compare vs Baseline
          </button>
        </div>
      </div>

      <InteractiveGanttAndNetwork
        schedule={activeSchedule}
        cpm={activeCpm}
        selectedActivityId={selectedActivityId}
        onSelectActivity={(id) => {
          setSelectedActivityId(id);
          const def = activeSchedule.activities.find((a) => a.activityId === id);
          if (def) {
            setConstraintType(def.constraint.constraintType);
            setConstraintDate(def.constraint.constraintDate ?? activeSchedule.startDate);
          }
        }}
        onUpdateDuration={(activityId, durationDays) =>
          void executeScheduleCommandAction("UpdateActivity", { activityId, durationDays })
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Selected Activity Inspector */}
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
          <h3 className="font-semibold text-slate-200">Selected Activity Controls</h3>
          {selResult && selDef ? (
            <div className="space-y-2 text-[11px]">
              <div className="font-semibold text-sky-300">
                {selResult.code}: {selResult.name} ({selResult.activityType})
              </div>
              <div className="text-slate-400">
                ES {selResult.earlyStartDate} • EF {selResult.earlyFinishDate} | LS{" "}
                {selResult.lateStartDate} • LF {selResult.lateFinishDate} | TF{" "}
                {selResult.totalFloatDays}d | FF {selResult.freeFloatDays}d
              </div>
              <div className="text-slate-400">
                BIM Elements: {selDef.linkedElementIds.length} ({selDef.bimRole}) | BOQ Items:{" "}
                {selDef.linkedBoqItemIds.length}
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <select
                  value={constraintType}
                  onChange={(e) =>
                    setConstraintType(
                      e.target.value as "asap" | "snet" | "fnlt" | "mso" | "mfo"
                    )
                  }
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="asap">ASAP</option>
                  <option value="snet">Start No Earlier Than (SNET)</option>
                  <option value="fnlt">Finish No Later Than (FNLT)</option>
                  <option value="mso">Must Start On (MSO)</option>
                  <option value="mfo">Must Finish On (MFO)</option>
                </select>
                {constraintType !== "asap" && (
                  <input
                    type="date"
                    value={constraintDate}
                    onChange={(e) => setConstraintDate(e.target.value)}
                    className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                  />
                )}
                <button
                  type="button"
                  onClick={() =>
                    void executeScheduleCommandAction("UpdateActivity", {
                      activityId: selDef.activityId,
                      constraint: {
                        constraintType,
                        constraintDate: constraintType === "asap" ? null : constraintDate,
                      },
                    })
                  }
                  className="rounded bg-sky-600 px-2.5 py-1 font-medium text-white"
                >
                  Apply Constraint
                </button>
              </div>
            </div>
          ) : (
            <p className="text-slate-400">Click an activity row or bar above to inspect and edit.</p>
          )}
        </div>

        {/* Baseline Comparison Panel */}
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
          <h3 className="font-semibold text-slate-200">
            Baseline vs Current Comparison ({scheduleVersions.length} Saved Baselines)
          </h3>
          {scheduleComparison ? (
            <div className="space-y-2 text-[11px]">
              <div>
                <strong>{scheduleComparison.baselineLabel}</strong> Finish:{" "}
                <span className="font-mono text-emerald-300">
                  {scheduleComparison.baselineFinishDate}
                </span>{" "}
                vs <strong>{scheduleComparison.targetLabel}</strong>:{" "}
                <span className="font-mono text-amber-300">
                  {scheduleComparison.targetFinishDate}
                </span>{" "}
                (Delta: {scheduleComparison.durationDeltaDays >= 0 ? "+" : ""}
                {scheduleComparison.durationDeltaDays} working days)
              </div>
              <div className="max-h-32 overflow-y-auto space-y-1">
                {scheduleComparison.activityDeltas
                  .filter((d) => d.changeKind !== "unchanged")
                  .map((d) => (
                    <div key={d.activityId} className="rounded bg-slate-950 px-2 py-1">
                      <span className="font-mono text-sky-300">{d.code}</span>: {d.changeKind}{" "}
                      ({d.durationDeltaDays >= 0 ? "+" : ""}
                      {d.durationDeltaDays}d) • {d.finishDateBaseline ?? "—"} →{" "}
                      {d.finishDateCurrent ?? "—"}
                    </div>
                  ))}
              </div>
            </div>
          ) : (
            <p className="text-slate-400">
              Save a baseline and click &quot;Compare vs Baseline&quot; to audit schedule drift.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
