import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { TrendingUp } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const CashFlowSCurvePage: React.FC = () => {
  const {
    activeProject,
    activeSchedule,
    cashFlowReport,
    sCurveReport,
    cashFlowGranularity,
    setCashFlowGranularity,
    executeScheduleCommandAction,
    setRoute,
  } = useBuildMindStore();

  const [configured, setConfigured] = useState(
    activeSchedule?.paymentTerms.configured ?? false
  );
  const [perspective, setPerspective] = useState<"owner" | "contractor">(
    activeSchedule?.paymentTerms.perspective ?? "owner"
  );
  const [advancePct, setAdvancePct] = useState(
    String(activeSchedule?.paymentTerms.advancePct ?? 10)
  );
  const [billingDays, setBillingDays] = useState(
    String(activeSchedule?.paymentTerms.billingIntervalDays ?? 30)
  );
  const [lagDays, setLagDays] = useState(
    String(activeSchedule?.paymentTerms.paymentLagDays ?? 15)
  );
  const [retentionPct, setRetentionPct] = useState(
    String(activeSchedule?.paymentTerms.retentionPct ?? 5)
  );

  const sCurveChartData = useMemo(
    () =>
      (sCurveReport?.points ?? []).map((p) => ({
        label: p.label,
        currentPlanned: Number(p.currentPlannedInr),
        baselinePlanned: p.baselinePlannedInr != null ? Number(p.baselinePlannedInr) : null,
        earnedValue: p.earnedValueInr != null ? Number(p.earnedValueInr) : null,
        actualCost: p.actualCostInr != null ? Number(p.actualCostInr) : null,
      })),
    [sCurveReport]
  );

  const cashFlowChartData = useMemo(
    () =>
      (cashFlowReport?.periods ?? []).map((p) => ({
        label: p.label,
        expenditure: Number(p.plannedExpenditureInr),
        expectedPayment: Number(p.expectedPaymentInr),
      })),
    [cashFlowReport]
  );

  if (!activeProject || !activeSchedule || !cashFlowReport || !sCurveReport) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-xs">
        <h2 className="text-lg font-semibold text-slate-200">
          Create &amp; Calculate a Schedule First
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

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-sky-400" />
            Cash-Flow Forecast &amp; Cumulative S-Curves — {activeSchedule.name}
          </h1>
          <p className="text-[11px] text-amber-300/90">{cashFlowReport.classificationLabel}</p>
        </div>

        <div className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 p-0.5">
          {(["daily", "weekly", "monthly"] as const).map((g) => (
            <button
              key={g}
              type="button"
              onClick={() => setCashFlowGranularity(g)}
              className={`rounded px-2.5 py-1 capitalize ${
                cashFlowGranularity === g ? "bg-sky-600 text-white" : "text-slate-300"
              }`}
            >
              {g}
            </button>
          ))}
        </div>
      </div>

      {/* Budget Reconciliation & Payment Terms Configurator */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-1.5">
          <div className="text-slate-400">Schedule Budget Reconciliation</div>
          <div>
            Allocated Schedule Budget:{" "}
            <strong className="text-emerald-300">₹{cashFlowReport.allocatedBudgetInr}</strong>
          </div>
          <div>
            Unallocated Estimate Balance:{" "}
            <strong className="text-amber-300">₹{cashFlowReport.unallocatedBudgetInr}</strong>
          </div>
          <div>
            Peak Funding Requirement:{" "}
            <strong className="text-sky-300">₹{cashFlowReport.peakFundingRequirementInr}</strong>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void executeScheduleCommandAction("UpdatePaymentTerms", {
              perspective,
              configured,
              advancePct: Number(advancePct) || 0,
              billingIntervalDays: Number(billingDays) || 30,
              paymentLagDays: Number(lagDays) || 15,
              retentionPct: Number(retentionPct) || 0,
              retentionReleaseAtEnd: true,
            });
          }}
          className="col-span-2 rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-2.5"
        >
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-200">Contractual Payment Assumptions</h2>
            <label className="inline-flex items-center gap-1.5 text-slate-300">
              <input
                type="checkbox"
                checked={configured}
                onChange={(e) => setConfigured(e.target.checked)}
              />
              Enable Contractual Cash-Flow Timing
            </label>
          </div>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
            <select
              value={perspective}
              onChange={(e) => setPerspective(e.target.value as "owner" | "contractor")}
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
            >
              <option value="owner">Owner Perspective</option>
              <option value="contractor">Contractor Perspective</option>
            </select>
            <input
              type="number"
              value={advancePct}
              onChange={(e) => setAdvancePct(e.target.value)}
              placeholder="Advance %"
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
            <input
              type="number"
              value={billingDays}
              onChange={(e) => setBillingDays(e.target.value)}
              placeholder="Billing Interval (d)"
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
            <input
              type="number"
              value={lagDays}
              onChange={(e) => setLagDays(e.target.value)}
              placeholder="Payment Lag (d)"
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
            <div className="flex gap-1">
              <input
                type="number"
                value={retentionPct}
                onChange={(e) => setRetentionPct(e.target.value)}
                placeholder="Ret %"
                className="w-16 rounded border border-slate-700 bg-slate-950 px-2 py-1"
              />
              <button
                type="submit"
                className="flex-1 rounded bg-sky-600 px-2 py-1 font-medium text-white"
              >
                Apply
              </button>
            </div>
          </div>
        </form>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <h3 className="mb-3 font-semibold text-slate-200">
            Cumulative S-Curve: Planned vs Baseline vs EV vs AC (₹)
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={sCurveChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="label" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={10} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="currentPlanned" name="Current Planned (PV)" stroke="#38bdf8" strokeWidth={2} />
                {sCurveReport.hasBaselineData && (
                  <Line type="monotone" dataKey="baselinePlanned" name="Baseline Planned" stroke="#94a3b8" strokeDasharray="4 4" />
                )}
                {sCurveReport.hasActualProgressData && (
                  <>
                    <Line type="monotone" dataKey="earnedValue" name="Earned Value (EV)" stroke="#34d399" strokeWidth={2} />
                    <Line type="monotone" dataKey="actualCost" name="Actual Cost (AC)" stroke="#f59e0b" strokeWidth={2} />
                  </>
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <h3 className="mb-3 font-semibold text-slate-200">
            Period Planned Expenditure vs Expected Payment (₹)
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cashFlowChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="label" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={10} />
                <Tooltip />
                <Legend />
                <Bar dataKey="expenditure" name="Planned Expenditure" fill="#38bdf8" />
                {cashFlowReport.paymentTermsConfigured && (
                  <Bar dataKey="expectedPayment" name="Expected Payment" fill="#34d399" />
                )}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="rounded border border-slate-800 bg-slate-900/60 p-3 text-[11px] text-slate-400 space-y-1">
        {sCurveReport.notes.map((n, i) => (
          <div key={i}>• {n}</div>
        ))}
        {cashFlowReport.disclaimers.map((d, i) => (
          <div key={`d-${i}`}>• {d}</div>
        ))}
      </div>
    </div>
  );
};
