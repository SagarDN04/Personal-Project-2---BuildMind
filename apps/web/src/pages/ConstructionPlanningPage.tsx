import React, { useState } from "react";
import {
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  Cpu,
  Download,
  GitCompare,
  Layers,
  Plus,
  Save,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const ConstructionPlanningPage: React.FC = () => {
  const {
    api,
    activeProject,
    savedEstimates,
    quantityReport,
    calendars,
    productivityRecords,
    schedules,
    activeSchedule,
    activeCpm,
    isScheduleGeometryStale,
    isScheduleEstimateStale,
    scheduleVersions,
    generatedSchedulePreview,
    resourceDemand,
    whatIfResult,
    loading,
    setRoute,
    createScheduleAction,
    selectScheduleAction,
    executeScheduleCommandAction,
    previewGenerateActivitiesAction,
    approveGenerateActivitiesAction,
    discardGeneratedPreviewAction,
    saveScheduleBaselineAction,
    evaluateWhatIfAction,
    generateExportAction,
  } = useBuildMindStore();

  const [newSchedName, setNewSchedName] = useState("Master Construction Plan");
  const [newStartDate, setNewStartDate] = useState("2026-03-02");
  const [newCalId, setNewCalId] = useState("cal-mon-sat");
  const [includeTemplates, setIncludeTemplates] = useState(true);

  // Add Activity Form
  const [actCode, setActCode] = useState("ACT-01");
  const [actName, setActName] = useState("");
  const [actWbsId, setActWbsId] = useState("wbs-4-masonry");
  const [actDur, setActDur] = useState("4");
  const [actType, setActType] = useState<"task" | "milestone">("task");

  // Add Dependency Form
  const [predId, setPredId] = useState("");
  const [succId, setSuccId] = useState("");
  const [relType, setRelType] = useState<"FS" | "SS" | "FF" | "SF">("FS");
  const [lagDays, setLagDays] = useState("0");

  // Add Holiday Form
  const [holidayDate, setHolidayDate] = useState("2026-03-19");
  const [holidayName, setHolidayName] = useState("Gudi Padwa (User Entry)");

  // Manual Cost Allocation Form
  const [allocActId, setAllocActId] = useState("");
  const [allocBoqId, setAllocBoqId] = useState("");
  const [allocPct, setAllocPct] = useState("100");

  // Baseline + What-If
  const [baselineNotes, setBaselineNotes] = useState("Approved Construction Baseline");
  const [whatIfCrewMult, setWhatIfCrewMult] = useState("2.0");

  if (!activeProject) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-xs">
        <h2 className="text-lg font-semibold text-slate-200">No Active Project Selected</h2>
        <button
          type="button"
          onClick={() => setRoute("projects")}
          className="mt-4 rounded bg-sky-600 px-4 py-2 font-medium text-white"
        >
          Go to Projects
        </button>
      </div>
    );
  }

  const estTotalPaise =
    savedEstimates.find((e) => e.estimateId === activeSchedule?.sourceEstimateVersionId)
      ?.grandTotalPaise ?? 0;
  const allocatedPaise =
    activeSchedule?.costAllocations.reduce((s, a) => s + a.allocatedAmountPaise, 0) ?? 0;
  const unallocatedPaise = Math.max(0, estTotalPaise - allocatedPaise);

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <CalendarDays className="h-4 w-4 text-sky-400" />
            4D/5D Construction Planning &amp; CPM — {activeProject.metadata.name} (rev{" "}
            {activeProject.revision})
          </h1>
          <p className="text-[11px] text-slate-400">
            Deterministic topological CPM scheduler • Timezone: Asia/Kolkata • Preliminary planning
            only (requires professional review; not resource-leveled).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {schedules.length > 0 && (
            <select
              aria-label="Select schedule"
              value={activeSchedule?.scheduleId ?? ""}
              onChange={(e) => void selectScheduleAction(e.target.value)}
              className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5"
            >
              {schedules.map((s) => (
                <option key={s.scheduleId} value={s.scheduleId}>
                  {s.name} (v{s.scheduleVersion} • rev {s.revision})
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={() => setRoute("gantt")}
            disabled={!activeSchedule}
            className="rounded bg-sky-600 px-3 py-1.5 font-medium text-white disabled:opacity-40"
          >
            Open Gantt &amp; Network
          </button>
          <button
            type="button"
            onClick={() => setRoute("sim4d")}
            disabled={!activeSchedule}
            className="rounded bg-indigo-600 px-3 py-1.5 font-medium text-white disabled:opacity-40"
          >
            4D BIM Simulation
          </button>
        </div>
      </div>

      {/* Stale Warnings */}
      {(isScheduleGeometryStale || isScheduleEstimateStale) && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-800/70 bg-amber-950/40 p-3 text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <strong>Stale Source Link Detected:</strong>{" "}
            {isScheduleGeometryStale &&
              "Building BIM geometry changed since this schedule was generated. "}
            {isScheduleEstimateStale &&
              "A newer Phase 3 Estimate snapshot exists. "}
            Historical saved baselines remain immutable; re-run Activity Generation Preview to merge updates.
          </div>
        </div>
      )}

      {/* Create Schedule Bar */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
        <h2 className="font-semibold text-slate-200 flex items-center gap-1.5">
          <Plus className="h-4 w-4 text-emerald-400" /> Create Construction Schedule
        </h2>
        <div className="flex flex-wrap items-end gap-2">
          <div>
            <label className="mb-1 block text-slate-400">Schedule Name</label>
            <input
              aria-label="Schedule name"
              value={newSchedName}
              onChange={(e) => setNewSchedName(e.target.value)}
              className="w-52 rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Start Date</label>
            <input
              type="date"
              aria-label="Schedule start date"
              value={newStartDate}
              onChange={(e) => setNewStartDate(e.target.value)}
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Calendar</label>
            <select
              aria-label="Schedule calendar"
              value={newCalId}
              onChange={(e) => setNewCalId(e.target.value)}
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
            >
              {(calendars.length > 0
                ? calendars
                : [{ calendarId: "cal-mon-sat", name: "Standard Mon-Sat" }]
              ).map((c) => (
                <option key={c.calendarId} value={c.calendarId}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={() =>
              void createScheduleAction({
                name: newSchedName,
                startDate: newStartDate,
                calendarId: newCalId,
                sourceEstimateVersionId: savedEstimates[0]?.estimateId,
              })
            }
            className="rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500"
          >
            Create Schedule
          </button>
        </div>
      </div>

      {activeSchedule && activeCpm && (
        <>
          {/* KPI Summary Strip */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <div className="text-[11px] text-slate-400">Calculated Finish</div>
              <div className="mt-1 text-sm font-bold text-sky-300">
                {activeCpm.calculatedFinishDate}
              </div>
              <div className="text-[10px] text-slate-400">
                Start {activeCpm.projectStartDate}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <div className="text-[11px] text-slate-400">Working Duration</div>
              <div className="mt-1 text-sm font-bold text-emerald-300">
                {activeCpm.totalWorkingDurationDays} days
              </div>
              <div className="text-[10px] text-slate-400">
                {activeCpm.totalElapsedCalendarDays} calendar days
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <div className="text-[11px] text-slate-400">Critical Activities</div>
              <div className="mt-1 text-sm font-bold text-rose-400">
                {activeCpm.criticalActivityIds.length} / {activeSchedule.activities.length}
              </div>
              <div className="text-[10px] text-slate-400">
                Paths: {activeCpm.criticalPaths.length} • Milestones: {activeCpm.milestonesCount}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <div className="text-[11px] text-slate-400">Allocated vs Unallocated</div>
              <div className="mt-1 text-sm font-bold text-slate-100">
                ₹{(allocatedPaise / 100).toFixed(0)}
              </div>
              <div className="text-[10px] text-amber-300">
                Unallocated: ₹{(unallocatedPaise / 100).toFixed(2)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <div className="text-[11px] text-slate-400">Resource Conflicts</div>
              <div className="mt-1 text-sm font-bold text-amber-300">
                {resourceDemand?.overAllocationDates.length ?? 0} over-alloc days
              </div>
              <div className="text-[10px] text-slate-400">Non-leveled CPM pass</div>
            </div>
          </div>

          {/* Human-in-the-loop Activity Generation */}
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-slate-200 flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4 text-sky-400" /> Deterministic BIM &amp; Quantity
                  Activity Generator
                </h2>
                <p className="text-[11px] text-slate-400">
                  Computes preliminary activities from BIM elements &amp; BOQ using demonstration
                  productivity rates. Preview &amp; approve before merging.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <label className="inline-flex items-center gap-1.5 text-slate-300">
                  <input
                    type="checkbox"
                    checked={includeTemplates}
                    onChange={(e) => setIncludeTemplates(e.target.checked)}
                  />
                  Include Unmodelled Templates (Site/Foundation/MEP)
                </label>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => void previewGenerateActivitiesAction(includeTemplates)}
                  className="rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500"
                >
                  Preview Generated Activities
                </button>
              </div>
            </div>

            {generatedSchedulePreview && (
              <div className="rounded border border-sky-700/70 bg-slate-950 p-3 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <strong className="text-sky-300">
                    Generation Preview: {generatedSchedulePreview.activities.length} Activities •{" "}
                    {generatedSchedulePreview.dependencies.length} Dependencies •{" "}
                    {generatedSchedulePreview.costAllocations.length} BOQ Allocations
                  </strong>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void approveGenerateActivitiesAction()}
                      className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1 font-medium text-white"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Merge Plan
                    </button>
                    <button
                      type="button"
                      onClick={discardGeneratedPreviewAction}
                      className="rounded border border-slate-700 px-3 py-1 text-slate-300"
                    >
                      Reject
                    </button>
                  </div>
                </div>
                <ul className="list-disc pl-4 text-[11px] text-amber-200/90 space-y-0.5">
                  {generatedSchedulePreview.assumptions.map((a, i) => (
                    <li key={i}>{a}</li>
                  ))}
                  {generatedSchedulePreview.missingInputs.map((m, i) => (
                    <li key={`m-${i}`} className="text-slate-400">
                      {m}
                    </li>
                  ))}
                </ul>
                <div className="max-h-40 overflow-y-auto border border-slate-800 rounded">
                  <table className="w-full text-left text-[11px]">
                    <thead className="bg-slate-900 text-slate-400">
                      <tr>
                        <th className="p-1.5">Code</th>
                        <th className="p-1.5">Activity</th>
                        <th className="p-1.5">Source Qty</th>
                        <th className="p-1.5">Dur (d)</th>
                        <th className="p-1.5">BIM Links</th>
                      </tr>
                    </thead>
                    <tbody>
                      {generatedSchedulePreview.activities.map((a) => (
                        <tr key={a.activityId} className="border-t border-slate-800/70">
                          <td className="p-1.5 font-mono text-sky-300">{a.code}</td>
                          <td className="p-1.5">{a.name}</td>
                          <td className="p-1.5 font-mono">
                            {a.quantity != null ? `${a.quantity} ${a.quantityUnit ?? ""}` : a.durationSource}
                          </td>
                          <td className="p-1.5 font-mono">{a.durationDays}</td>
                          <td className="p-1.5">{a.linkedElementIds.length} elems</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          {/* Add Activity & Add Dependency Forms */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
              <h3 className="font-semibold text-slate-200">Add Activity / Milestone</h3>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                <input
                  value={actCode}
                  onChange={(e) => setActCode(e.target.value)}
                  placeholder="Code"
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <input
                  value={actName}
                  onChange={(e) => setActName(e.target.value)}
                  placeholder="Activity Name"
                  className="col-span-2 rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <select
                  value={actWbsId}
                  onChange={(e) => setActWbsId(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  {activeSchedule.wbsNodes.map((w) => (
                    <option key={w.wbsId} value={w.wbsId}>
                      {w.code} {w.name}
                    </option>
                  ))}
                </select>
                <select
                  value={actType}
                  onChange={(e) => {
                    const v = e.target.value as "task" | "milestone";
                    setActType(v);
                    if (v === "milestone") setActDur("0");
                  }}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="task">Task</option>
                  <option value="milestone">Milestone (0d)</option>
                </select>
                <input
                  type="number"
                  min={0}
                  value={actDur}
                  disabled={actType === "milestone"}
                  onChange={(e) => setActDur(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <button
                type="button"
                onClick={() => {
                  if (!actName.trim()) return;
                  void executeScheduleCommandAction("AddActivity", {
                    wbsId: actWbsId,
                    code: actCode.trim(),
                    name: actName.trim(),
                    activityType: actType,
                    durationDays: actType === "milestone" ? 0 : Number(actDur),
                    calendarId: activeSchedule.calendarId,
                    durationSource: actType === "milestone" ? "milestone" : "user_entered",
                  });
                  setActName("");
                }}
                className="rounded bg-emerald-600 px-3 py-1 font-medium text-white"
              >
                Add Activity
              </button>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
              <h3 className="font-semibold text-slate-200">
                Add Precedence Dependency (FS / SS / FF / SF + Cycle Guard)
              </h3>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <select
                  aria-label="Predecessor activity"
                  value={predId}
                  onChange={(e) => setPredId(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="">Predecessor...</option>
                  {activeSchedule.activities.map((a) => (
                    <option key={a.activityId} value={a.activityId}>
                      {a.code} — {a.name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Successor activity"
                  value={succId}
                  onChange={(e) => setSuccId(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="">Successor...</option>
                  {activeSchedule.activities.map((a) => (
                    <option key={a.activityId} value={a.activityId}>
                      {a.code} — {a.name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Relationship type"
                  value={relType}
                  onChange={(e) => setRelType(e.target.value as "FS" | "SS" | "FF" | "SF")}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="FS">FS</option>
                  <option value="SS">SS</option>
                  <option value="FF">FF</option>
                  <option value="SF">SF</option>
                </select>
                <input
                  type="number"
                  value={lagDays}
                  onChange={(e) => setLagDays(e.target.value)}
                  placeholder="Lag (d)"
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <button
                type="button"
                onClick={() => {
                  if (!predId || !succId) return;
                  void executeScheduleCommandAction("AddDependency", {
                    predecessorActivityId: predId,
                    successorActivityId: succId,
                    relationshipType: relType,
                    lagDays: Number(lagDays) || 0,
                  });
                }}
                className="rounded bg-sky-600 px-3 py-1 font-medium text-white"
              >
                Add Dependency
              </button>
            </div>
          </div>

          {/* Calendar Holidays, Cost Allocation & Save Baseline */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
              <h3 className="font-semibold text-slate-200 flex items-center gap-1.5">
                <Layers className="h-4 w-4 text-sky-400" /> Calendar &amp; Holiday Config
              </h3>
              <p className="text-[11px] text-slate-400">
                Active Calendar: <strong>{activeSchedule.calendarId}</strong> (
                {activeSchedule.timezone})
              </p>
              <div className="flex gap-1.5">
                <input
                  type="date"
                  value={holidayDate}
                  onChange={(e) => setHolidayDate(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <input
                  value={holidayName}
                  onChange={(e) => setHolidayName(e.target.value)}
                  className="flex-1 rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <button
                  type="button"
                  onClick={() => {
                    const cal = activeSchedule.calendars.find(
                      (c) => c.calendarId === activeSchedule.calendarId
                    );
                    if (!cal) return;
                    const updated = {
                      ...cal,
                      holidays: [
                        ...cal.holidays,
                        { date: holidayDate, name: holidayName, source: "User Holiday" },
                      ],
                    };
                    void executeScheduleCommandAction("UpdateCalendar", {
                      calendar: updated,
                      setAsProjectCalendar: true,
                    });
                  }}
                  className="rounded bg-slate-800 px-2.5 py-1 hover:bg-slate-700"
                >
                  + Holiday
                </button>
              </div>
              <div className="text-[10px] text-slate-400">
                Productivity Rates: {productivityRecords.length} seeded (demonstration — linear crew
                scaling assumed).
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
              <h3 className="font-semibold text-slate-200">BOQ Cost Allocation</h3>
              <div className="grid grid-cols-2 gap-1.5">
                <select
                  value={allocActId}
                  onChange={(e) => setAllocActId(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="">Activity...</option>
                  {activeSchedule.activities
                    .filter((a) => a.activityType !== "summary")
                    .map((a) => (
                      <option key={a.activityId} value={a.activityId}>
                        {a.code} — {a.name}
                      </option>
                    ))}
                </select>
                <select
                  value={allocBoqId}
                  onChange={(e) => setAllocBoqId(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="">BOQ Item...</option>
                  {(quantityReport?.boqLines ?? []).map((b) => (
                    <option key={b.boqLineId} value={b.boqLineId}>
                      {b.itemCode} ({b.billableQuantity} {b.unit})
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex gap-2">
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={allocPct}
                  onChange={(e) => setAllocPct(e.target.value)}
                  className="w-20 rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <button
                  type="button"
                  onClick={() => {
                    if (!allocActId || !allocBoqId) return;
                    void executeScheduleCommandAction("AllocateCost", {
                      activityId: allocActId,
                      boqItemId: allocBoqId,
                      allocationMethod: "percentage",
                      allocationPercentage: Number(allocPct) || 100,
                    });
                  }}
                  className="rounded bg-emerald-600 px-3 py-1 font-medium text-white"
                >
                  Allocate BOQ %
                </button>
              </div>
              <div className="max-h-24 overflow-y-auto text-[10px] space-y-1">
                {activeSchedule.costAllocations.map((alc) => (
                  <div
                    key={alc.allocationId}
                    className="flex items-center justify-between rounded bg-slate-950 px-2 py-1"
                  >
                    <span>
                      {alc.itemCode} ({alc.allocationPercentage}%) → ₹{alc.allocatedAmountInr}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        void executeScheduleCommandAction("RemoveCostAllocation", {
                          allocationId: alc.allocationId,
                        })
                      }
                      className="text-rose-400"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
              <h3 className="font-semibold text-slate-200 flex items-center gap-1.5">
                <Save className="h-4 w-4 text-emerald-400" /> Baselines &amp; What-If Simulation
              </h3>
              <div className="flex gap-1.5">
                <input
                  value={baselineNotes}
                  onChange={(e) => setBaselineNotes(e.target.value)}
                  placeholder="Baseline notes..."
                  className="flex-1 rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <button
                  type="button"
                  onClick={() => void saveScheduleBaselineAction("baseline", baselineNotes)}
                  className="rounded bg-emerald-600 px-3 py-1 font-medium text-white"
                >
                  Save Baseline
                </button>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="text-slate-400">What-If Crew x:</span>
                <input
                  type="number"
                  step="0.5"
                  value={whatIfCrewMult}
                  onChange={(e) => setWhatIfCrewMult(e.target.value)}
                  className="w-16 rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <button
                  type="button"
                  onClick={() =>
                    void evaluateWhatIfAction({
                      crewMultiplier: Number(whatIfCrewMult) || 2.0,
                    })
                  }
                  className="inline-flex items-center gap-1 rounded bg-sky-700 px-2.5 py-1 text-white"
                >
                  <GitCompare className="h-3 w-3" /> Preview
                </button>
              </div>
              {whatIfResult && (
                <div className="rounded border border-sky-800 bg-slate-950 p-2 text-[10px]">
                  What-If Finish: <strong>{whatIfResult.previewCpm.calculatedFinishDate}</strong>{" "}
                  ({whatIfResult.comparison.durationDeltaDays >= 0 ? "+" : ""}
                  {whatIfResult.comparison.durationDeltaDays} d)
                </div>
              )}
              <div className="text-[10px] text-slate-400">
                Saved Immutable Versions: {scheduleVersions.length}
              </div>
            </div>
          </div>

          {/* Resource Conflicts & Schedule Deliverables Export */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2">
              <h3 className="font-semibold text-slate-200 flex items-center gap-1.5">
                <Cpu className="h-4 w-4 text-amber-400" /> Resource Demand Summary
              </h3>
              <p className="text-[11px] text-slate-400">{resourceDemand?.notice}</p>
              <div className="max-h-36 overflow-y-auto space-y-1">
                {(resourceDemand?.summaries ?? []).map((rs) => (
                  <div
                    key={rs.resourceId}
                    className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5"
                  >
                    <span>
                      {rs.name} (Cap {rs.maxUnitsPerDay}/d)
                    </span>
                    <span
                      className={
                        rs.overAllocatedDaysCount > 0 ? "text-amber-300 font-semibold" : "text-emerald-300"
                      }
                    >
                      Peak {rs.peakDemandUnits} • Over-alloc {rs.overAllocatedDaysCount}d
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5">
              <h3 className="font-semibold text-slate-200 flex items-center gap-1.5">
                <Download className="h-4 w-4 text-sky-400" /> Planning Deliverables Export
              </h3>
              <p className="text-[11px] text-slate-400">
                Exports comprehensive 13-sheet Schedule XLSX, Vector Gantt PDF, CSV, or JSON snapshot.
              </p>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    ["schedule_xlsx", "Schedule XLSX (13 Sheets)"],
                    ["schedule_pdf", "Schedule PDF Report"],
                    ["schedule_csv", "Activities CSV"],
                    ["schedule_json", "Schedule JSON"],
                  ] as const
                ).map(([fmt, lbl]) => (
                  <button
                    key={fmt}
                    type="button"
                    data-testid={`generate-export-${fmt}`}
                    onClick={async () => {
                      const job = await generateExportAction(fmt, {
                        scheduleId: activeSchedule.scheduleId,
                      });
                      if (job) {
                        window.open(
                          api.getExportDownloadUrl(activeProject.projectId, job.exportId),
                          "_blank"
                        );
                      }
                    }}
                    className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-medium text-sky-300 hover:bg-slate-800"
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
