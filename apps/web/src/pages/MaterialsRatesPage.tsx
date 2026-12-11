import React, { useEffect, useState } from "react";
import { BookOpen, Plus, Upload } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const MaterialsRatesPage: React.FC = () => {
  const {
    api,
    materialSpecs,
    rateCatalogs,
    rates,
    activeCatalogId,
    setActiveCatalogId,
    refreshCatalogsAndRates,
    recalculateEstimate,
  } = useBuildMindStore();

  const [tab, setTab] = useState<"rates" | "specs" | "import">("rates");
  const [catFilter, setCatFilter] = useState("all");
  const [includeInactive, setIncludeInactive] = useState(false);

  // Add / Version User Rate form
  const [itemCode, setItemCode] = useState("USR-MAS-01");
  const [description, setDescription] = useState("");
  const [workCategory, setWorkCategory] = useState("masonry");
  const [unit, setUnit] = useState("m3");
  const [rateAmountInr, setRateAmountInr] = useState("6800.00");
  const [sourceName, setSourceName] = useState("Kolhapur Local Vendor Quotation");
  const [rateMsg, setRateMsg] = useState<string | null>(null);

  // CSV Import Preview & Commit
  const [csvText, setCsvText] = useState(
    "itemCode,description,workCategory,unit,rateAmountInr,sourceName\nUSR-BRK-KOL,Kolhapur Wirecut Brick Masonry,masonry,m3,7150.00,Kolhapur Local Vendor"
  );
  const [csvPreview, setCsvPreview] = useState<{
    validRows: Record<string, unknown>[];
    errors: { row: number; message: string }[];
  } | null>(null);

  useEffect(() => {
    void refreshCatalogsAndRates();
  }, [activeCatalogId, refreshCatalogsAndRates]);

  const handleLoadRates = async (incl: boolean) => {
    setIncludeInactive(incl);
    const list = await api.listRates({
      catalogId: activeCatalogId,
      includeInactive: incl,
    });
    useBuildMindStore.setState({ rates: list });
  };

  const handleCreateRate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!itemCode.trim() || !description.trim()) return;
    setRateMsg(null);
    try {
      const created = await api.createOrVersionRate({
        catalogId: activeCatalogId,
        itemCode: itemCode.trim(),
        description: description.trim(),
        workCategory,
        unit,
        rateAmountInr,
        sourceName: sourceName.trim() || "User-Entered Rate",
        sourceType: "user_entered",
        verificationStatus: "user_verified",
      });
      setRateMsg(
        `Saved ${created.itemCode} v${created.rateVersion} (₹${created.rateAmountInr}/${created.unit}).`
      );
      setDescription("");
      await handleLoadRates(includeInactive);
      await recalculateEstimate({ save: false });
    } catch (err) {
      setRateMsg(err instanceof Error ? err.message : "Failed to save rate");
    }
  };

  const visibleRates = rates.filter(
    (r) => catFilter === "all" || r.workCategory === catFilter
  );

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-sky-400" />
            Material Specifications &amp; Regional Rate Catalog (Kolhapur / Maharashtra)
          </h1>
          <p className="text-[11px] text-slate-400">
            Immutable versioned unit rates with source traceability. Updating an item code creates a
            new rate version without erasing historical cost records.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Rate Catalog"
            value={activeCatalogId}
            onChange={(e) => setActiveCatalogId(e.target.value)}
            className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5"
          >
            {rateCatalogs.map((c) => (
              <option key={c.catalogId} value={c.catalogId}>
                {c.name} (v{c.activeVersion})
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="rounded-lg border border-amber-800/70 bg-amber-950/30 p-3 text-[11px] text-amber-200">
        Rates marked <strong>demonstration</strong> are illustrative testing datasets ONLY — not
        official Maharashtra PWD CSR schedules or live Kolhapur market quotes. Add or import verified
        user rates before formal project budgeting.
      </div>

      <div className="flex gap-2 border-b border-slate-800 pb-2">
        {(
          [
            ["rates", `Construction Rates (${rates.length})`],
            ["specs", `Material Specs (${materialSpecs.length})`],
            ["import", "CSV Rate Import"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded px-3 py-1.5 font-medium ${
              tab === id ? "bg-sky-600 text-white" : "bg-slate-900 text-slate-300 hover:bg-slate-800"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "rates" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => void handleCreateRate(e)}
            className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3"
          >
            <h2 className="font-semibold text-slate-200 flex items-center gap-1.5">
              <Plus className="h-3.5 w-3.5 text-emerald-400" /> Add User Rate / Create New Version
            </h2>
            <div className="grid grid-cols-2 gap-2 md:grid-cols-6">
              <div>
                <label className="mb-1 block text-slate-400">Item Code</label>
                <input
                  value={itemCode}
                  onChange={(e) => setItemCode(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div className="md:col-span-2">
                <label className="mb-1 block text-slate-400">Description</label>
                <input
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="e.g. Brick Masonry 230mm Kolhapur Supplier"
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-1 block text-slate-400">Work Category</label>
                <select
                  value={workCategory}
                  onChange={(e) => setWorkCategory(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="masonry">masonry</option>
                  <option value="concrete">concrete</option>
                  <option value="doors_windows">doors_windows</option>
                  <option value="flooring">flooring</option>
                  <option value="plastering">plastering</option>
                  <option value="painting">painting</option>
                  <option value="staircase">staircase</option>
                  <option value="preliminary_steel">preliminary_steel</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-slate-400">Unit</label>
                <select
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="m3">m3</option>
                  <option value="m2">m2</option>
                  <option value="m">m</option>
                  <option value="nos">nos</option>
                  <option value="kg">kg</option>
                  <option value="L">L</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-slate-400">Rate (INR ₹)</label>
                <input
                  type="number"
                  step="0.01"
                  value={rateAmountInr}
                  onChange={(e) => setRateAmountInr(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <input
                value={sourceName}
                onChange={(e) => setSourceName(e.target.value)}
                placeholder="Source reference"
                className="w-80 rounded border border-slate-700 bg-slate-950 px-2 py-1"
              />
              <button
                type="submit"
                disabled={!description.trim()}
                className="rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
              >
                Save / Version Rate
              </button>
              {rateMsg && <span className="text-emerald-300">{rateMsg}</span>}
            </div>
          </form>

          <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
            <div className="flex items-center gap-3">
              <select
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
              >
                <option value="all">All Work Categories</option>
                <option value="masonry">Masonry</option>
                <option value="concrete">Concrete</option>
                <option value="doors_windows">Doors &amp; Windows</option>
                <option value="flooring">Flooring</option>
                <option value="plastering">Plastering</option>
                <option value="painting">Painting</option>
                <option value="staircase">Staircase</option>
              </select>
              <label className="flex items-center gap-1.5 text-slate-300">
                <input
                  type="checkbox"
                  checked={includeInactive}
                  onChange={(e) => void handleLoadRates(e.target.checked)}
                />
                Show Superseded Historical Versions
              </label>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-[11px]">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2 pr-3">Code (Ver)</th>
                    <th className="py-2 pr-3">Description</th>
                    <th className="py-2 pr-3">Category</th>
                    <th className="py-2 pr-3 text-right">Rate (₹)</th>
                    <th className="py-2 pr-3">Unit</th>
                    <th className="py-2 pr-3">Inclusions</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleRates.map((r) => (
                    <tr
                      key={r.rateId}
                      className={`border-b border-slate-800/60 ${!r.active ? "opacity-50" : ""}`}
                    >
                      <td className="py-2 pr-3 font-mono text-sky-300">
                        {r.itemCode} v{r.rateVersion}
                      </td>
                      <td className="py-2 pr-3 text-slate-200">{r.description}</td>
                      <td className="py-2 pr-3">{r.workCategory}</td>
                      <td className="py-2 pr-3 text-right font-mono font-semibold text-emerald-300">
                        ₹{r.rateAmountInr}
                      </td>
                      <td className="py-2 pr-3">{r.unit}</td>
                      <td className="py-2 pr-3 text-[10px] text-slate-400">
                        {[
                          r.includesMaterial ? "Mat" : "",
                          r.includesLabour ? "Lab" : "",
                          r.includesTax ? "Tax" : "",
                        ]
                          .filter(Boolean)
                          .join("+") || r.rateKind}
                      </td>
                      <td className="py-2 pr-3">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] ${
                            r.verificationStatus === "demonstration"
                              ? "bg-amber-950 text-amber-300"
                              : "bg-emerald-950 text-emerald-300"
                          }`}
                        >
                          {r.verificationStatus}
                        </span>
                      </td>
                      <td className="py-2 text-[10px] text-slate-400">
                        {r.sourceName} ({r.city})
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === "specs" && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {materialSpecs.map((sp) => (
            <div key={sp.specId} className="rounded-lg border border-slate-800 bg-slate-900 p-3.5 space-y-1">
              <div className="flex items-center justify-between">
                <strong className="text-slate-100">{sp.name}</strong>
                <span className="rounded bg-amber-950 px-1.5 py-0.5 text-[10px] text-amber-300">
                  {sp.verificationStatus}
                </span>
              </div>
              <div className="text-slate-400">
                Category: {sp.category} • Unit: {sp.unit} • Default Wastage: {sp.defaultWastagePct}%
              </div>
              {sp.nominalDimensions && (
                <div className="text-slate-300">Dims: {sp.nominalDimensions}</div>
              )}
              <div className="text-[10px] text-slate-500">Source: {sp.sourceName}</div>
            </div>
          ))}
        </div>
      )}

      {tab === "import" && (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
          <h2 className="font-semibold text-slate-200 flex items-center gap-1.5">
            <Upload className="h-3.5 w-3.5 text-sky-400" /> Validated CSV Rate Import
          </h2>
          <textarea
            rows={6}
            value={csvText}
            onChange={(e) => setCsvText(e.target.value)}
            className="w-full rounded border border-slate-700 bg-slate-950 p-2 font-mono text-[11px]"
          />
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => void api.previewCsvRates(activeCatalogId, csvText).then(setCsvPreview)}
              className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 hover:bg-slate-700"
            >
              Preview CSV Rows
            </button>
            <button
              type="button"
              onClick={() =>
                void api.commitCsvRates(activeCatalogId, csvText).then(async (res) => {
                  setCsvPreview({ validRows: [], errors: res.errors });
                  setRateMsg(`Imported ${res.importedCount} rate(s), ${res.errorCount} error(s).`);
                  await handleLoadRates(includeInactive);
                })
              }
              className="rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500"
            >
              Commit Valid Rows
            </button>
          </div>
          {csvPreview && (
            <div className="rounded border border-slate-800 bg-slate-950 p-3 text-[11px] space-y-1">
              <div className="text-emerald-300">Valid rows: {csvPreview.validRows.length}</div>
              {csvPreview.errors.map((err, i) => (
                <div key={i} className="text-rose-300">
                  Row {err.row}: {err.message}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
