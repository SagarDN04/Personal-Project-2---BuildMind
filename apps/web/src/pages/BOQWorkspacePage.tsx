import React, { useMemo, useState } from "react";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  type SortingState,
  useReactTable,
} from "@tanstack/react-table";
import type { EstimateLineCost } from "@buildmind/schema";
import { ArrowUpDown, ClipboardList, FileDown, Save } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

const colHelper = createColumnHelper<EstimateLineCost>();

export const BOQWorkspacePage: React.FC = () => {
  const {
    activeProject,
    costEstimate,
    rates,
    rateOverrides,
    loading,
    setRoute,
    setRateOverride,
    recalculateEstimate,
    recalculateQuantitiesWithConfig,
  } = useBuildMindStore();

  const [sorting, setSorting] = useState<SortingState>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [overrideItem, setOverrideItem] = useState<EstimateLineCost | null>(null);
  const [overrideValue, setOverrideValue] = useState("");

  const filteredData = useMemo(() => {
    const lines = costEstimate?.lineItems ?? [];
    const q = search.trim().toLowerCase();
    return lines.filter((ln) => {
      if (statusFilter !== "all" && ln.rateStatus !== statusFilter) return false;
      if (
        q &&
        !ln.description.toLowerCase().includes(q) &&
        !ln.itemCode.toLowerCase().includes(q) &&
        !ln.workCategory.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [costEstimate, search, statusFilter]);

  const columns = useMemo(
    () => [
      colHelper.display({
        id: "sr",
        header: "Sr",
        cell: (info) => info.row.index + 1,
      }),
      colHelper.accessor("itemCode", {
        header: "Item Code",
        cell: (info) => <span className="font-mono text-sky-300">{info.getValue()}</span>,
      }),
      colHelper.accessor("description", {
        header: "Description",
        cell: (info) => <span className="text-slate-100">{info.getValue()}</span>,
      }),
      colHelper.accessor("workCategory", {
        header: "Category",
      }),
      colHelper.accessor("levelName", {
        header: "Floor",
      }),
      colHelper.accessor("measuredQuantity", {
        header: "Measured",
        cell: (info) => <span className="font-mono">{info.getValue().toFixed(3)}</span>,
      }),
      colHelper.accessor("billableQuantity", {
        header: "Billable",
        cell: (info) => (
          <button
            type="button"
            onClick={() => {
              setOverrideItem(info.row.original);
              setOverrideValue(String(info.getValue()));
            }}
            className="font-mono text-emerald-300 underline decoration-dotted"
            title="Click to enter explicit manual billable override (measured value stays preserved)"
          >
            {info.getValue().toFixed(3)}
          </button>
        ),
      }),
      colHelper.accessor("unit", {
        header: "Unit",
      }),
      colHelper.display({
        id: "rateAssign",
        header: "Assigned Rate",
        cell: (info) => {
          const line = info.row.original;
          const compatibleRates = rates.filter((r) => r.unit === line.unit);
          return (
            <select
              aria-label={`Rate for ${line.itemCode}`}
              value={rateOverrides[line.itemCode] ?? line.rateId ?? ""}
              onChange={(e) => {
                setRateOverride(line.itemCode, e.target.value);
                void recalculateEstimate({ save: false });
              }}
              className="max-w-[180px] rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5 text-[11px]"
            >
              <option value="">{line.rateAmountInr ? `Auto (₹${line.rateAmountInr})` : "Unassigned"}</option>
              {compatibleRates.map((r) => (
                <option key={r.rateId} value={r.rateId}>
                  {r.itemCode} — ₹{r.rateAmountInr}/{r.unit}
                </option>
              ))}
            </select>
          );
        },
      }),
      colHelper.accessor("lineAmountInr", {
        header: "Amount (₹)",
        cell: (info) => <span className="font-mono font-semibold text-slate-100">₹{info.getValue()}</span>,
      }),
      colHelper.accessor("rateStatus", {
        header: "Status",
        cell: (info) => {
          const val = info.getValue();
          return (
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] ${
                val === "priced"
                  ? "bg-emerald-950 text-emerald-300"
                  : val === "unit_mismatch"
                    ? "bg-rose-950 text-rose-300"
                    : "bg-amber-950 text-amber-300"
              }`}
            >
              {val}
            </span>
          );
        },
      }),
    ],
    [rates, rateOverrides, setRateOverride, recalculateEstimate]
  );

  const table = useReactTable({
    data: filteredData,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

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

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <ClipboardList className="h-4 w-4 text-sky-400" />
            Bill of Quantities (BOQ) — {activeProject.metadata.name} (rev {activeProject.revision})
          </h1>
          <p className="text-[11px] text-slate-400">
            Completeness: <strong className="text-amber-300">{costEstimate?.completeness.status ?? "loading"}</strong>{" "}
            • Grand Total (incl. adjustments/tax):{" "}
            <strong className="text-emerald-300">₹{costEstimate?.grandTotalInr ?? "0.00"}</strong>
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={loading}
            onClick={() =>
              void recalculateEstimate({
                save: true,
                notes: `Saved from BOQ workspace at rev ${activeProject.revision}`,
              })
            }
            className="inline-flex items-center gap-1.5 rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Save className="h-3.5 w-3.5" /> Save Estimate Revision
          </button>
          <button
            type="button"
            onClick={() => setRoute("exports")}
            className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3 py-1.5 hover:bg-slate-700"
          >
            <FileDown className="h-3.5 w-3.5" /> Exports Center
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 p-3">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter BOQ lines..."
          className="w-64 rounded border border-slate-700 bg-slate-950 px-2.5 py-1"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded border border-slate-700 bg-slate-950 px-2 py-1"
        >
          <option value="all">All Rate Statuses</option>
          <option value="priced">Priced</option>
          <option value="unpriced">Unpriced</option>
          <option value="unit_mismatch">Unit Mismatch</option>
        </select>
        <span className="ml-auto text-[11px] text-slate-400">
          Showing {filteredData.length} lines • Preliminary estimate — requires Quantity Surveyor review
        </span>
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-900">
        <table className="w-full border-collapse text-left text-[11px]">
          <thead>
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id} className="border-b border-slate-800 bg-slate-950 text-slate-400">
                {hg.headers.map((header) => (
                  <th
                    key={header.id}
                    onClick={header.column.getToggleSortingHandler()}
                    className="cursor-pointer px-3 py-2.5 font-semibold select-none hover:text-slate-200"
                  >
                    <span className="inline-flex items-center gap-1">
                      {flexRender(header.column.columnDef.header, header.getContext())}
                      {header.column.getCanSort() && <ArrowUpDown className="h-3 w-3 opacity-40" />}
                    </span>
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id} className="border-b border-slate-800/60 hover:bg-slate-950/60">
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id} className="px-3 py-2">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {overrideItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const val = Number(overrideValue);
              if (!Number.isFinite(val) || val < 0) return;
              void recalculateQuantitiesWithConfig({
                manualOverrides: { [overrideItem.itemCode]: val },
              }).then(() => setOverrideItem(null));
            }}
            className="w-full max-w-sm rounded-lg border border-slate-700 bg-slate-900 p-4 space-y-3"
          >
            <h3 className="font-semibold text-slate-100">Manual Billable Quantity Override</h3>
            <p className="text-[11px] text-slate-400">
              Item: <strong>{overrideItem.itemCode}</strong> — Original Measured Quantity:{" "}
              <strong>
                {overrideItem.measuredQuantity} {overrideItem.unit}
              </strong>{" "}
              remains untouched.
            </p>
            <input
              type="number"
              step="0.001"
              min="0"
              value={overrideValue}
              onChange={(e) => setOverrideValue(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setOverrideItem(null)}
                className="rounded border border-slate-700 px-3 py-1"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded bg-sky-600 px-3 py-1 font-medium text-white"
              >
                Save Override
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
