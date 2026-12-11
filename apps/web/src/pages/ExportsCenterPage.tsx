import React, { useState } from "react";
import { Download, FileSpreadsheet, FileText, Layers, PackageCheck } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const ExportsCenterPage: React.FC = () => {
  const {
    api,
    activeProject,
    activeLevelId,
    savedEstimates,
    exportJobs,
    loading,
    setRoute,
    generateExportAction,
  } = useBuildMindStore();

  const [selectedEstimateId, setSelectedEstimateId] = useState<string>("");
  const [selectedLevelId, setSelectedLevelId] = useState<string>("");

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

  const estOpt = selectedEstimateId || undefined;
  const lvlOpt = selectedLevelId || activeLevelId;

  const formats = [
    {
      fmt: "xlsx" as const,
      title: "Excel BOQ & Cost Workbook (.xlsx)",
      desc: "8 worksheets with summary, BOQ, quantity formulas, rate sources, and INR formatting.",
      icon: <FileSpreadsheet className="h-5 w-5 text-emerald-400" />,
    },
    {
      fmt: "pdf" as const,
      title: "Executive Estimate & BOQ Report (.pdf)",
      desc: "Multi-page branded report with canonical vector plan, BOQ table, completeness & disclaimers.",
      icon: <FileText className="h-5 w-5 text-rose-400" />,
    },
    {
      fmt: "dxf" as const,
      title: "2D CAD Plan Drawing (.dxf R2010)",
      desc: "True SI-meter CAD layers (WALLS, DOORS, WINDOWS, ROOMS, SLABS, COLUMNS, BEAMS, STAIRS).",
      icon: <Layers className="h-5 w-5 text-sky-400" />,
    },
    {
      fmt: "ifc" as const,
      title: "openBIM Model (.ifc IFC4)",
      desc: "Spatial hierarchy (IfcProject -> Site -> Building -> Storey) with walls, voids, slabs, columns, beams.",
      icon: <PackageCheck className="h-5 w-5 text-amber-400" />,
    },
    {
      fmt: "json" as const,
      title: "Native Canonical Project (.json)",
      desc: "Authoritative single-source-of-truth canonical JSON model snapshot.",
      icon: <FileText className="h-5 w-5 text-slate-300" />,
    },
    {
      fmt: "schedule_xlsx" as const,
      title: "4D/5D Schedule & EVM Workbook (.xlsx)",
      desc: "13-sheet workbook (Summary, WBS, Activities, Dependencies, Critical Path, Cash Flow, S-Curve, EVM).",
      icon: <FileSpreadsheet className="h-5 w-5 text-indigo-400" />,
    },
    {
      fmt: "schedule_pdf" as const,
      title: "Construction Planning & Gantt Report (.pdf)",
      desc: "Landscape report with vector CPM Gantt chart, EVM, resource notices & planning disclaimers.",
      icon: <FileText className="h-5 w-5 text-amber-400" />,
    },
    {
      fmt: "schedule_csv" as const,
      title: "Activities & Dates Table (.csv)",
      desc: "Structured activity schedule, ES/EF/LS/LF dates, float & allocated costs.",
      icon: <FileSpreadsheet className="h-5 w-5 text-sky-400" />,
    },
    {
      fmt: "schedule_json" as const,
      title: "Versioned Schedule Snapshot (.json)",
      desc: "Complete canonical PlanningSchedule + deterministic CPM calculation output.",
      icon: <Download className="h-5 w-5 text-emerald-400" />,
    },
  ];

  return (
    <div className="flex-1 overflow-y-auto p-5 text-xs space-y-5">
      <div>
        <h1 className="text-base font-semibold text-slate-100">
          Reports &amp; Exports Center — {activeProject.metadata.name} (rev {activeProject.revision})
        </h1>
        <p className="text-[11px] text-slate-400">
          All exports are generated on the backend from verified canonical geometry, quantities, and
          Decimal estimates. Zero mock downloads.
        </p>
      </div>

      {/* Options */}
      <div className="flex flex-wrap items-center gap-4 rounded-lg border border-slate-800 bg-slate-900 p-3.5">
        <div>
          <label className="mb-1 block text-slate-400">Estimate Version (XLSX / PDF)</label>
          <select
            value={selectedEstimateId}
            onChange={(e) => setSelectedEstimateId(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1"
          >
            <option value="">Live Preview Estimate (Rev {activeProject.revision})</option>
            {savedEstimates.map((sv) => (
              <option key={sv.estimateId} value={sv.estimateId}>
                Estimate v{sv.estimateVersion} ({sv.scenario}) — ₹{sv.grandTotalInr}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-slate-400">Target Floor (DXF)</label>
          <select
            value={lvlOpt}
            onChange={(e) => setSelectedLevelId(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1"
          >
            {activeProject.levels.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name} ({l.elevationM.toFixed(1)} m)
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Format Cards */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3 lg:grid-cols-5">
        {formats.map((f) => (
          <div
            key={f.fmt}
            className="flex flex-col justify-between rounded-lg border border-slate-800 bg-slate-900 p-3.5 space-y-3"
          >
            <div className="space-y-1.5">
              <div className="flex items-center gap-2 font-semibold text-slate-100">
                {f.icon}
                <span>{f.title}</span>
              </div>
              <p className="text-[11px] text-slate-400">{f.desc}</p>
            </div>
            <button
              type="button"
              disabled={loading}
              data-testid={`generate-export-${f.fmt}`}
              onClick={() =>
                void generateExportAction(f.fmt, { estimateId: estOpt, levelId: lvlOpt })
              }
              className="w-full rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500 disabled:opacity-50"
            >
              Generate {f.fmt.toUpperCase()}
            </button>
          </div>
        ))}
      </div>

      {/* Generated Artifacts Table */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-4 space-y-3">
        <h2 className="font-semibold text-slate-200">Generated Export Artifacts ({exportJobs.length})</h2>
        {exportJobs.length === 0 ? (
          <p className="text-slate-400">Generate any export above to download verified artifacts.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-3">File Name</th>
                  <th className="py-2 pr-3">Format</th>
                  <th className="py-2 pr-3">Model Rev</th>
                  <th className="py-2 pr-3">Size</th>
                  <th className="py-2 pr-3">Gen Time</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Download</th>
                </tr>
              </thead>
              <tbody>
                {exportJobs.map((job) => (
                  <tr key={job.exportId} className="border-b border-slate-800/60">
                    <td className="py-2 pr-3 font-mono text-slate-200">{job.fileName}</td>
                    <td className="py-2 pr-3 uppercase text-sky-300">{job.exportFormat}</td>
                    <td className="py-2 pr-3">rev {job.projectRevision}</td>
                    <td className="py-2 pr-3">{(job.byteSize / 1024).toFixed(1)} KB</td>
                    <td className="py-2 pr-3">{job.generationMs} ms</td>
                    <td className="py-2 pr-3 text-emerald-300">{job.status}</td>
                    <td className="py-2">
                      <a
                        href={api.getExportDownloadUrl(job.projectId, job.exportId)}
                        download={job.fileName}
                        data-testid={`download-export-${job.exportFormat}`}
                        className="inline-flex items-center gap-1 rounded bg-emerald-700 px-2.5 py-1 font-medium text-white hover:bg-emerald-600"
                      >
                        <Download className="h-3 w-3" /> Download
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
