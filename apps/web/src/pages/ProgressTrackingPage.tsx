import React, { useState } from "react";
import { Activity, CheckCircle2, ClipboardCheck } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const ProgressTrackingPage: React.FC = () => {
  const {
    activeProject,
    activeSchedule,
    activeCpm,
    earnedValueReport,
    progressRecords,
    loading,
    setRoute,
    recordProgressAction,
  } = useBuildMindStore();

  const [activityId, setActivityId] = useState("");
  const [statusDate, setStatusDate] = useState(
    activeSchedule?.statusDate ?? activeSchedule?.startDate ?? "2026-03-10"
  );
  const [actualStart, setActualStart] = useState(activeSchedule?.startDate ?? "2026-03-02");
  const [pct, setPct] = useState("50");
  const [actualCostInr, setActualCostInr] = useState("25000.00");
  const [status, setStatus] = useState<"not_started" | "in_progress" | "completed" | "on_hold">(
    "in_progress"
  );
  const [notes, setNotes] = useState("");

  if (!activeProject || !activeSchedule || !activeCpm) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-xs">
        <h2 className="text-lg font-semibold text-slate-200">
          Create a Schedule Before Recording Site Progress
        </h2>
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

  const ev = earnedValueReport;

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-5">
      <div>
        <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
          <ClipboardCheck className="h-4 w-4 text-emerald-400" />
          Actual Progress Tracking &amp; Earned Value Management (EVM)
        </h1>
        <p className="text-[11px] text-slate-400">
          Append-only progress logs — never invented from wall-clock dates. EAC strictly assumes
          constant CPI.
        </p>
      </div>

      {/* EVM KPI Dashboard */}
      {ev && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">BAC (Allocated)</div>
            <div className="mt-1 text-sm font-bold text-slate-100">₹{ev.bacInr}</div>
            <div className="text-[10px] text-amber-300">
              Unallocated: ₹{(ev.unallocatedBudgetPaise / 100).toFixed(2)}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Planned Value (PV)</div>
            <div className="mt-1 text-sm font-bold text-sky-300">₹{ev.pvInr}</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Earned Value (EV)</div>
            <div className="mt-1 text-sm font-bold text-emerald-300">₹{ev.evInr}</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Actual Cost (AC)</div>
            <div className="mt-1 text-sm font-bold text-amber-300">₹{ev.acInr}</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">CPI / SPI</div>
            <div className="mt-1 text-sm font-bold text-slate-100">
              {ev.cpi != null ? ev.cpi.toFixed(3) : "Unavailable"} /{" "}
              {ev.spi != null ? ev.spi.toFixed(3) : "Unavailable"}
            </div>
            <div className="text-[10px] text-slate-400">
              CV ₹{ev.cvInr} • SV ₹{ev.svInr}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">EAC (Constant CPI)</div>
            <div className="mt-1 text-sm font-bold text-rose-300">
              {ev.eacInr ? `₹${ev.eacInr}` : "Unavailable"}
            </div>
            <div className="text-[10px] text-slate-400">
              VAC: {ev.vacInr ? `₹${ev.vacInr}` : "—"}
            </div>
          </div>
        </div>
      )}

      {ev && (
        <div className="rounded border border-slate-800 bg-slate-900/70 p-2.5 text-[11px] text-slate-300">
          <Activity className="mr-1.5 inline h-3.5 w-3.5 text-sky-400" />
          {ev.statusNote} (Estimate status: <strong>{ev.estimateCompleteness}</strong>)
        </div>
      )}

      {/* Record Progress Entry Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const aid =
            activityId ||
            activeSchedule.activities.find((a) => a.activityType === "task")?.activityId;
          if (!aid) return;
          void recordProgressAction({
            activityId: aid,
            statusDate,
            actualStart: actualStart || null,
            physicalPercentComplete: Number(pct),
            actualCostInr,
            status,
            notes,
          });
        }}
        className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3"
      >
        <h2 className="font-semibold text-slate-200 flex items-center gap-1.5">
          <CheckCircle2 className="h-4 w-4 text-emerald-400" /> Record Append-Only Site Progress
        </h2>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-6">
          <div className="col-span-2">
            <label className="mb-1 block text-slate-400">Activity</label>
            <select
              aria-label="Progress activity"
              value={activityId}
              onChange={(e) => setActivityId(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            >
              {activeSchedule.activities
                .filter((a) => a.activityType !== "summary")
                .map((a) => (
                  <option key={a.activityId} value={a.activityId}>
                    {a.code} — {a.name}
                  </option>
                ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Status Date</label>
            <input
              type="date"
              aria-label="Progress status date"
              value={statusDate}
              onChange={(e) => setStatusDate(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Physical % (0-100)</label>
            <input
              type="number"
              min={0}
              max={100}
              aria-label="Physical percent complete"
              value={pct}
              onChange={(e) => setPct(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Actual Cost (INR)</label>
            <input
              aria-label="Actual cost INR"
              value={actualCostInr}
              onChange={(e) => setActualCostInr(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">State</label>
            <select
              aria-label="Progress state"
              value={status}
              onChange={(e) =>
                setStatus(
                  e.target.value as "not_started" | "in_progress" | "completed" | "on_hold"
                )
              }
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            >
              <option value="not_started">Not Started</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
              <option value="on_hold">On Hold</option>
            </select>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            aria-label="Actual start"
            value={actualStart}
            onChange={(e) => setActualStart(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Progress evidence / site log notes..."
            className="flex-1 rounded border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded bg-emerald-600 px-4 py-1.5 font-medium text-white hover:bg-emerald-500"
          >
            Record Site Progress
          </button>
        </div>
      </form>

      {/* Historical Progress Log */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2">
        <h3 className="font-semibold text-slate-200">
          Recorded Progress History ({progressRecords.length})
        </h3>
        {progressRecords.length === 0 ? (
          <p className="text-slate-400">No site progress recorded yet.</p>
        ) : (
          <table className="w-full text-left text-[11px]">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-1.5">Status Date</th>
                <th>Activity ID</th>
                <th>Status</th>
                <th>Physical %</th>
                <th>Actual Cost (INR)</th>
                <th>Source / Notes</th>
              </tr>
            </thead>
            <tbody>
              {progressRecords.map((pr) => (
                <tr key={pr.progressId} className="border-b border-slate-800/50">
                  <td className="py-1.5 font-mono">{pr.statusDate}</td>
                  <td className="font-mono text-sky-300">{pr.activityId}</td>
                  <td>{pr.status}</td>
                  <td className="font-mono">{pr.physicalPercentComplete}%</td>
                  <td className="font-mono text-amber-300">₹{pr.actualCostInr}</td>
                  <td className="text-slate-400">
                    {pr.source} {pr.notes ? `— ${pr.notes}` : ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
