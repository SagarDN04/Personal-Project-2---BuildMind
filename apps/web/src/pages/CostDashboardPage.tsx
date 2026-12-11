import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { EstimateScenario } from "@buildmind/schema";
import { AlertTriangle, GitCompare, IndianRupee, Save } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const CostDashboardPage: React.FC = () => {
  const {
    activeProject,
    costEstimate,
    previousCostEstimate,
    savedEstimates,
    scenarioComparison,
    activeScenario,
    areaDenominatorKind,
    costAdjustments,
    loading,
    setRoute,
    setActiveScenario,
    setAreaDenominatorKind,
    updateCostAdjustments,
    recalculateEstimate,
    compareScenariosAction,
  } = useBuildMindStore();

  const [estimateNotes, setEstimateNotes] = useState("");
  const [compareBaseline, setCompareBaseline] = useState<EstimateScenario>("standard");
  const [compareTarget, setCompareTarget] = useState<EstimateScenario>("economy");

  const categoryChartData = useMemo(() => {
    if (!costEstimate) return [];
    return Object.entries(costEstimate.categoryBreakdown).map(([cat, val]) => ({
      category: cat,
      amountInr: Number(val),
    }));
  }, [costEstimate]);

  const floorChartData = useMemo(() => {
    if (!costEstimate) return [];
    return Object.entries(costEstimate.floorBreakdown).map(([floor, val]) => ({
      floor,
      amountInr: Number(val),
    }));
  }, [costEstimate]);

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

  const est = costEstimate;
  const targetBudgetPaise = activeProject.planningParams.targetBudgetInrPaise;
  const targetBudgetInr = targetBudgetPaise != null ? targetBudgetPaise / 100 : null;
  const currentTotalNum = est ? Number(est.grandTotalInr) : 0;
  const budgetDiffInr = targetBudgetInr != null ? targetBudgetInr - currentTotalNum : null;

  const prevTotalNum = previousCostEstimate ? Number(previousCostEstimate.grandTotalInr) : null;
  const liveDeltaInr =
    prevTotalNum != null && est && previousCostEstimate?.projectRevision !== est.projectRevision
      ? currentTotalNum - prevTotalNum
      : null;

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <IndianRupee className="h-4 w-4 text-emerald-400" />
            5D BIM Cost Estimation Dashboard — {activeProject.metadata.name} (rev{" "}
            {activeProject.revision})
          </h1>
          <p className="text-[11px] text-slate-400">
            Fixed-precision Decimal engine v{est?.costEngineVersion ?? "3.0.0"} • Catalog{" "}
            {est?.rateCatalogId ?? "cat-kolhapur-demo"} (v{est?.rateCatalogVersion ?? 1})
          </p>
        </div>

        <div className="flex items-center gap-2">
          <input
            value={estimateNotes}
            onChange={(e) => setEstimateNotes(e.target.value)}
            placeholder="Estimate revision notes..."
            className="w-56 rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5"
          />
          <button
            type="button"
            disabled={loading}
            onClick={() => {
              void recalculateEstimate({ save: true, notes: estimateNotes });
              setEstimateNotes("");
            }}
            className="inline-flex items-center gap-1.5 rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Save className="h-3.5 w-3.5" /> Save Immutable Estimate
          </button>
        </div>
      </div>

      {/* Completeness & Disclaimer */}
      {est && (
        <div
          className={`rounded-lg border p-3 text-[11px] flex items-start gap-2 ${
            est.completeness.status === "complete_for_modelled_scope"
              ? "border-emerald-800/70 bg-emerald-950/30 text-emerald-200"
              : "border-amber-800/70 bg-amber-950/30 text-amber-200"
          }`}
        >
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          <div>
            <strong>Completeness: {est.completeness.status}</strong> — {est.completeness.pricedLines}{" "}
            priced / {est.completeness.unpricedLines} unpriced /{" "}
            {est.completeness.unitMismatchLines} unit-mismatch lines. Preliminary estimate only —
            regional demonstration rates, unmodelled scope (foundations/MEP), and tax configuration
            require qualified Quantity Surveyor review.
          </div>
        </div>
      )}

      {/* Live Cost Impact Banner when design revision changed */}
      {liveDeltaInr !== null && previousCostEstimate && est && (
        <div className="rounded-lg border border-sky-700 bg-sky-950/40 p-3 text-[11px] text-sky-100">
          <strong>Live Cost Impact:</strong> Revision {previousCostEstimate.projectRevision} (₹
          {previousCostEstimate.grandTotalInr}) → Revision {est.projectRevision} (₹
          {est.grandTotalInr}) | Delta:{" "}
          <strong className={liveDeltaInr >= 0 ? "text-amber-300" : "text-emerald-300"}>
            {liveDeltaInr >= 0 ? "+" : ""}₹{liveDeltaInr.toFixed(2)}
          </strong>
        </div>
      )}

      {/* Financial KPIs */}
      {est && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Known Grand Total</div>
            <div className="mt-1 text-lg font-bold text-emerald-300">₹{est.grandTotalInr}</div>
            <div className="text-[10px] text-slate-400">Base Subtotal: ₹{est.knownSubtotalInr}</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Cost / Area ({est.areaDenominatorKind})</div>
            <div className="mt-1 text-base font-semibold text-sky-300">
              {est.costPerSqftInr ? `₹${est.costPerSqftInr} / sq.ft` : "N/A"}
            </div>
            <div className="text-[10px] text-slate-400">
              {est.costPerSqmInr ? `₹${est.costPerSqmInr} / m²` : "No area denominator"}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Work Composition</div>
            <div className="mt-1 text-slate-200 font-semibold">
              Comp ₹{est.compositeWorkCostInr}
            </div>
            <div className="text-[10px] text-slate-400">
              Mat ₹{est.materialCostInr} • Lab ₹{est.labourCostInr}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Adjustments &amp; Tax</div>
            <div className="mt-1 text-slate-200 font-semibold">Tax ₹{est.taxAmountInr}</div>
            <div className="text-[10px] text-slate-400">
              OH ₹{est.overheadAmountInr} • Prof ₹{est.profitAmountInr} • Cont ₹{est.contingencyAmountInr}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Target Budget Variance</div>
            <div className="mt-1 text-base font-semibold text-slate-100">
              {budgetDiffInr != null
                ? `${budgetDiffInr >= 0 ? "Under" : "Over"} ₹${Math.abs(budgetDiffInr).toFixed(2)}`
                : "No Target Set"}
            </div>
            <div className="text-[10px] text-slate-400">
              {targetBudgetInr != null ? `Budget: ₹${targetBudgetInr.toFixed(2)}` : "Set in Settings"}
            </div>
          </div>
        </div>
      )}

      {/* Scenario & Financial Settings Controls */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold text-slate-200">Scenario &amp; Adjustment Parameters</h2>
          <button
            type="button"
            disabled={loading}
            onClick={() => void recalculateEstimate({ save: false })}
            className="rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500"
          >
            Recalculate Preview
          </button>
        </div>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
          <div>
            <label className="mb-1 block text-slate-400">Scenario</label>
            <select
              value={activeScenario}
              onChange={(e) => setActiveScenario(e.target.value as EstimateScenario)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            >
              <option value="economy">Economy</option>
              <option value="standard">Standard</option>
              <option value="premium">Premium</option>
              <option value="custom">Custom</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Area Denominator</label>
            <select
              value={areaDenominatorKind}
              onChange={(e) =>
                setAreaDenominatorKind(
                  e.target.value as "clear_floor_area" | "gross_floor_area" | "slab_area"
                )
              }
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            >
              <option value="clear_floor_area">Clear Floor Area</option>
              <option value="gross_floor_area">Gross Floor Area</option>
              <option value="slab_area">Slab Area</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Overhead (%)</label>
            <input
              type="number"
              step="0.5"
              value={costAdjustments.overheadPct}
              onChange={(e) => updateCostAdjustments({ overheadPct: Number(e.target.value) })}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Profit (%)</label>
            <input
              type="number"
              step="0.5"
              value={costAdjustments.contractorProfitPct}
              onChange={(e) =>
                updateCostAdjustments({ contractorProfitPct: Number(e.target.value) })
              }
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Contingency (%)</label>
            <input
              type="number"
              step="0.5"
              value={costAdjustments.contingencyPct}
              onChange={(e) => updateCostAdjustments({ contingencyPct: Number(e.target.value) })}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Tax % ({costAdjustments.taxTreatment})</label>
            <input
              type="number"
              step="1"
              value={costAdjustments.defaultTaxRatePct}
              onChange={(e) =>
                updateCostAdjustments({ defaultTaxRatePct: Number(e.target.value) })
              }
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <h3 className="mb-3 font-semibold text-slate-200">Work Category Cost Breakdown (₹)</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categoryChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="category" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={10} />
                <Tooltip />
                <Legend />
                <Bar dataKey="amountInr" name="Cost (INR)" fill="#38bdf8" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <h3 className="mb-3 font-semibold text-slate-200">Floor-wise Cost Comparison (₹)</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={floorChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="floor" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={10} />
                <Tooltip />
                <Legend />
                <Bar dataKey="amountInr" name="Floor Cost (INR)" fill="#34d399" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Scenario Comparison + Saved Estimate History */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-slate-200 flex items-center gap-1.5">
              <GitCompare className="h-4 w-4 text-sky-400" /> Scenario Comparison
            </h3>
            <div className="flex items-center gap-2">
              <select
                value={compareBaseline}
                onChange={(e) => setCompareBaseline(e.target.value as EstimateScenario)}
                className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
              >
                <option value="standard">Standard</option>
                <option value="economy">Economy</option>
                <option value="premium">Premium</option>
              </select>
              <span>vs</span>
              <select
                value={compareTarget}
                onChange={(e) => setCompareTarget(e.target.value as EstimateScenario)}
                className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
              >
                <option value="economy">Economy</option>
                <option value="standard">Standard</option>
                <option value="premium">Premium</option>
              </select>
              <button
                type="button"
                onClick={() => void compareScenariosAction(compareBaseline, compareTarget)}
                className="rounded bg-sky-600 px-2.5 py-1 font-medium text-white hover:bg-sky-500"
              >
                Compare
              </button>
            </div>
          </div>
          {scenarioComparison ? (
            <div className="rounded border border-slate-800 bg-slate-950 p-3 space-y-1.5 text-[11px]">
              <div>
                Baseline ({scenarioComparison.baselineEstimate.scenario}):{" "}
                <strong>₹{scenarioComparison.baselineEstimate.grandTotalInr}</strong> vs Target (
                {scenarioComparison.scenarioEstimate.scenario}):{" "}
                <strong>₹{scenarioComparison.scenarioEstimate.grandTotalInr}</strong>
              </div>
              <div>
                Difference:{" "}
                <strong className="text-amber-300">
                  ₹{scenarioComparison.absoluteDiffInr} ({scenarioComparison.percentageDiff}%)
                </strong>
              </div>
              <div className="text-slate-400">
                {scenarioComparison.changedAssumptions.join(" • ")}
              </div>
            </div>
          ) : (
            <p className="text-slate-400">
              Select two scenarios to compare financial impact without modifying architectural
              geometry.
            </p>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
          <h3 className="font-semibold text-slate-200">
            Saved Immutable Estimate Revisions ({savedEstimates.length})
          </h3>
          {savedEstimates.length === 0 ? (
            <p className="text-slate-400">
              No saved estimates yet. Click &quot;Save Immutable Estimate&quot; to archive a snapshot.
            </p>
          ) : (
            <div className="space-y-2 max-h-56 overflow-y-auto">
              {savedEstimates.map((sv) => (
                <div
                  key={sv.estimateId}
                  className="flex items-center justify-between rounded border border-slate-800 bg-slate-950 p-2.5"
                >
                  <div>
                    <div className="font-semibold text-slate-100">
                      Estimate v{sv.estimateVersion} ({sv.scenario}) —{" "}
                      <span className="text-emerald-300">₹{sv.grandTotalInr}</span>
                    </div>
                    <div className="text-[10px] text-slate-400">
                      Model rev {sv.projectRevision} • {sv.completenessStatus} • {sv.notes || "No notes"}
                    </div>
                  </div>
                  {sv.isStaleRevision && (
                    <span className="rounded bg-amber-950 px-2 py-0.5 text-[10px] text-amber-300">
                      Older Model Rev
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
