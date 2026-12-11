import React, { useMemo, useState } from "react";
import { Calculator, ExternalLink, Info, RefreshCw, Sliders } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";
import { formatArea } from "../utils/units";

export const QuantityTakeoffPage: React.FC = () => {
  const {
    activeProject,
    quantityReport,
    loading,
    setRoute,
    setSelectedElement,
    recalculateQuantitiesWithConfig,
    refreshEstimationData,
  } = useBuildMindStore();

  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [levelFilter, setLevelFilter] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Configurable measurement policy parameters
  const [brickLenMm, setBrickLenMm] = useState("190");
  const [mortarMm, setMortarMm] = useState("10");
  const [paintCoverage, setPaintCoverage] = useState("11");
  const [includeSteelAllowance, setIncludeSteelAllowance] = useState(false);
  const [steelKgPerCum, setSteelKgPerCum] = useState("85");
  const [customAllowanceName, setCustomAllowanceName] = useState("");
  const [customAllowanceQty, setCustomAllowanceQty] = useState("");
  const customAllowanceUnit = "ls";

  const filteredItems = useMemo(() => {
    if (!quantityReport) return [];
    const q = search.trim().toLowerCase();
    return quantityReport.quantityItems.filter((item) => {
      if (categoryFilter !== "all" && item.workCategory !== categoryFilter) return false;
      if (levelFilter !== "all" && !item.levelIds.includes(levelFilter)) return false;
      if (
        q &&
        !item.description.toLowerCase().includes(q) &&
        !item.itemCode.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [quantityReport, categoryFilter, levelFilter, search]);

  if (!activeProject) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-xs">
        <h2 className="text-lg font-semibold text-slate-200">No Active Project Selected</h2>
        <p className="mt-1 text-slate-400">Open a project to inspect deterministic quantity takeoff.</p>
        <button
          type="button"
          onClick={() => setRoute("projects")}
          className="mt-4 rounded bg-sky-600 px-4 py-2 font-medium text-white hover:bg-sky-500"
        >
          Go to Projects
        </button>
      </div>
    );
  }

  const s = quantityReport?.summary;

  const handleRecalculate = async (e: React.FormEvent) => {
    e.preventDefault();
    const allowances = [];
    if (customAllowanceName.trim() && Number(customAllowanceQty) > 0) {
      allowances.push({
        allowanceId: `usr-${Date.now()}`,
        name: customAllowanceName.trim(),
        workCategory: "allowances" as const,
        basisDescription: "User-entered unmodelled construction allowance",
        quantity: Number(customAllowanceQty),
        unit: customAllowanceUnit.trim() || "ls",
        enabled: true,
        source: "User-entered allowance (not measured from geometry)",
      });
    }
    await recalculateQuantitiesWithConfig({
      clayBrickLengthM: Math.max(0.05, Number(brickLenMm) / 1000),
      mortarJointM: Math.max(0, Number(mortarMm) / 1000),
      paintCoverageSqmPerLiter: Math.max(1, Number(paintCoverage)),
      includePreliminarySteelAllowance: includeSteelAllowance,
      steelKgPerCumConcrete: Math.max(0, Number(steelKgPerCum)),
      optionalAllowances: allowances,
    });
  };

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <Calculator className="h-4 w-4 text-sky-400" />
            Quantity Takeoff — {activeProject.metadata.name} (rev {activeProject.revision})
          </h1>
          <p className="text-[11px] text-slate-400">
            Authoritative physical geometry takeoff (Engine v{quantityReport?.quantityEngineVersion ?? "3.0.0"} •
            Geometry v{quantityReport?.geometryEngineVersion ?? "2.0.0"}).
          </p>
        </div>
        <button
          type="button"
          disabled={loading}
          onClick={() => void refreshEstimationData()}
          className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3 py-1.5 font-medium hover:bg-slate-700"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh Quantities
        </button>
      </div>

      {/* Professional Disclaimer */}
      <div className="rounded-lg border border-amber-800/70 bg-amber-950/30 p-3 text-[11px] text-amber-200 flex items-start gap-2">
        <Info className="h-4 w-4 shrink-0 mt-0.5 text-amber-400" />
        <div>
          BuildMind provides preliminary quantities strictly from modelled canonical geometry.
          Brick/tile counts, paint liters, and steel allowances rely on configured assumptions.
          Foundations and MEP are excluded unless added as explicit allowances. Verify with a
          qualified Quantity Surveyor before tendering.
        </div>
      </div>

      {/* Building KPI Summary Cards */}
      {s && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Wall Centerline Length</div>
            <div className="mt-1 text-base font-semibold text-slate-100">{s.totalWallLengthM.toFixed(2)} m</div>
            <div className="text-[10px] text-slate-400">Net Masonry: {s.netMasonryVolumeCum.toFixed(3)} m³</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Clear Internal Floor</div>
            <div className="mt-1 text-base font-semibold text-sky-300">
              {formatArea(s.clearFloorAreaSqm, activeProject.units.areaDisplayUnit)}
            </div>
            <div className="text-[10px] text-slate-400">
              Centerline: {formatArea(s.centerlineFloorAreaSqm, activeProject.units.areaDisplayUnit)}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Plaster / Paint Area</div>
            <div className="mt-1 text-base font-semibold text-slate-100">{s.plasterAreaSqm.toFixed(2)} m²</div>
            <div className="text-[10px] text-slate-400">Paint ~{s.paintLiters.toFixed(1)} L</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Modelled Concrete</div>
            <div className="mt-1 text-base font-semibold text-emerald-300">{s.concreteVolumeCum.toFixed(3)} m³</div>
            <div className="text-[10px] text-slate-400">
              Slab {s.slabConcreteCum.toFixed(2)} • Col {s.columnConcreteCum.toFixed(2)} • Beam {s.beamConcreteCum.toFixed(2)}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="text-slate-400">Openings & Steel Allow.</div>
            <div className="mt-1 text-base font-semibold text-amber-300">
              {s.doorCount} Doors • {s.windowCount} Win
            </div>
            <div className="text-[10px] text-slate-400">
              {s.preliminarySteelKg > 0 ? `Steel Allow: ${s.preliminarySteelKg.toFixed(1)} kg` : "Steel allowance: OFF"}
            </div>
          </div>
        </div>
      )}

      {/* Configurable Measurement Rules & Optional Allowance Panel */}
      <form
        onSubmit={(e) => void handleRecalculate(e)}
        className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3"
      >
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-slate-200 flex items-center gap-1.5">
            <Sliders className="h-3.5 w-3.5 text-sky-400" />
            Measurement Configuration & Optional Allowances
          </h2>
          <button
            type="submit"
            disabled={loading}
            className="rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500 disabled:opacity-50"
          >
            Recalculate Quantities
          </button>
        </div>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
          <div>
            <label className="mb-1 block text-slate-400">Brick Length (mm)</label>
            <input
              type="number"
              value={brickLenMm}
              onChange={(e) => setBrickLenMm(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Mortar Joint (mm)</label>
            <input
              type="number"
              value={mortarMm}
              onChange={(e) => setMortarMm(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Paint Coverage (m²/L)</label>
            <input
              type="number"
              step="0.5"
              value={paintCoverage}
              onChange={(e) => setPaintCoverage(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
            />
          </div>
          <label className="flex items-center gap-2 mt-5 text-slate-200">
            <input
              type="checkbox"
              checked={includeSteelAllowance}
              onChange={(e) => setIncludeSteelAllowance(e.target.checked)}
            />
            Steel Allowance
          </label>
          <div>
            <label className="mb-1 block text-slate-400">Steel Ratio (kg/m³)</label>
            <input
              type="number"
              disabled={!includeSteelAllowance}
              value={steelKgPerCum}
              onChange={(e) => setSteelKgPerCum(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 disabled:opacity-40"
            />
          </div>
          <div className="grid grid-cols-3 gap-1">
            <div className="col-span-2">
              <label className="mb-1 block text-slate-400">Add Allowance</label>
              <input
                placeholder="e.g. Substructure"
                value={customAllowanceName}
                onChange={(e) => setCustomAllowanceName(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </div>
            <div>
              <label className="mb-1 block text-slate-400">Qty ({customAllowanceUnit})</label>
              <input
                type="number"
                placeholder="1"
                value={customAllowanceQty}
                onChange={(e) => setCustomAllowanceQty(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </div>
          </div>
        </div>
      </form>

      {/* Filters + Quantity Table */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search item code or description..."
            className="w-64 rounded border border-slate-700 bg-slate-950 px-2.5 py-1"
          />
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <option value="all">All Categories</option>
            <option value="masonry">Masonry</option>
            <option value="concrete">Concrete</option>
            <option value="doors_windows">Doors &amp; Windows</option>
            <option value="flooring">Flooring</option>
            <option value="plastering">Plastering</option>
            <option value="painting">Painting</option>
            <option value="staircase">Staircase</option>
            <option value="preliminary_steel">Preliminary Steel</option>
            <option value="allowances">Allowances</option>
          </select>
          <select
            value={levelFilter}
            onChange={(e) => setLevelFilter(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <option value="all">All Floors</option>
            {activeProject.levels.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[11px]">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2 pr-3">Code</th>
                <th className="py-2 pr-3">Description</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3 text-right">Measured</th>
                <th className="py-2 pr-3 text-right">Procurement (w/ Waste)</th>
                <th className="py-2 pr-3">Unit</th>
                <th className="py-2 pr-3">Classification</th>
                <th className="py-2">Inspect</th>
              </tr>
            </thead>
            <tbody>
              {filteredItems.map((item) => {
                const isExp = expandedId === item.quantityId;
                return (
                  <React.Fragment key={item.quantityId}>
                    <tr className="border-b border-slate-800/60 hover:bg-slate-950/60">
                      <td className="py-2 pr-3 font-mono text-sky-300">{item.itemCode}</td>
                      <td className="py-2 pr-3 text-slate-200">{item.description}</td>
                      <td className="py-2 pr-3 text-slate-400">{item.workCategory}</td>
                      <td className="py-2 pr-3 text-right font-mono">{item.quantity}</td>
                      <td className="py-2 pr-3 text-right font-mono text-emerald-300">
                        {item.procurementQuantity}
                      </td>
                      <td className="py-2 pr-3">{item.unit}</td>
                      <td className="py-2 pr-3">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] ${
                            item.classification === "measured"
                              ? "bg-emerald-950 text-emerald-300"
                              : item.classification === "allowance" || item.classification === "assumption"
                                ? "bg-amber-950 text-amber-300"
                                : "bg-sky-950 text-sky-300"
                          }`}
                        >
                          {item.classification}
                        </span>
                      </td>
                      <td className="py-2 flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setExpandedId(isExp ? null : item.quantityId)}
                          className="text-sky-400 hover:underline"
                        >
                          {isExp ? "Hide Formula" : "Formula"}
                        </button>
                        {item.elementIds[0] && (
                          <button
                            type="button"
                            onClick={() => {
                              const eid = item.elementIds[0]!;
                              const kind =
                                item.workCategory === "doors_windows"
                                  ? "opening"
                                  : item.workCategory === "flooring"
                                    ? "room"
                                    : item.workCategory === "staircase"
                                      ? "stair"
                                      : "wall";
                              setSelectedElement({ kind, id: eid });
                              setRoute("studio");
                            }}
                            className="inline-flex items-center gap-0.5 text-emerald-400 hover:underline"
                            title="Jump to element in 2D/3D Studio"
                          >
                            <ExternalLink className="h-3 w-3" /> Studio
                          </button>
                        )}
                      </td>
                    </tr>
                    {isExp && (
                      <tr className="bg-slate-950/90 border-b border-slate-800">
                        <td colSpan={8} className="p-2.5 text-[11px] text-slate-300 space-y-1">
                          <div>
                            <strong>Rule:</strong> {item.ruleId} | <strong>Method:</strong>{" "}
                            <span className="font-mono">{item.calculationMethod}</span>
                          </div>
                          <div>
                            <strong>Assumptions:</strong> {item.assumptions.join(" • ")}
                          </div>
                          <div>
                            <strong>Element IDs ({item.elementIds.length}):</strong>{" "}
                            <span className="font-mono text-slate-400">
                              {item.elementIds.join(", ") || "building-wide"}
                            </span>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
