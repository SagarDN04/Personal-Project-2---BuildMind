import React from "react";
import { ArrowRight, Building2, FolderKanban, Layers, PlusCircle } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const DashboardPage: React.FC = () => {
  const { projects, activeProject, selectProject, setRoute, createProject, loading } =
    useBuildMindStore();

  const totalWalls = projects.reduce((sum, p) => sum + p.wallCount, 0);

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">BuildMind Workspace</h1>
          <p className="text-xs text-slate-400">
            Kolhapur / Maharashtra BIM &amp; 2D Architectural Design Studio (Phase 1)
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={loading}
            onClick={() =>
              void createProject(
                {
                  name: `Kolhapur Residence ${projects.length + 1}`,
                  description: "30×40 ft residential pilot",
                  buildingType: "residential",
                  author: "",
                  plotWidthM: 9.144,
                  plotDepthM: 12.192,
                  lengthDisplayUnit: "m",
                  targetBudgetInrPaise: null,
                },
                true
              )
            }
            className="inline-flex items-center gap-1.5 rounded bg-sky-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sky-500 disabled:opacity-50"
          >
            <PlusCircle className="h-4 w-4" /> Quick Create &amp; Open Studio
          </button>
          {activeProject && (
            <button
              type="button"
              onClick={() => setRoute("studio")}
              className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              Resume Active Studio <ArrowRight className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Metrics backed strictly by persisted PostgreSQL project summaries */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <FolderKanban className="h-4 w-4 text-sky-400" />
            Persisted Projects
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-100">{projects.length}</div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Building2 className="h-4 w-4 text-emerald-400" />
            Total Modelled Walls
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-100">{totalWalls}</div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Layers className="h-4 w-4 text-amber-400" />
            Active Studio Revision
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-100">
            {activeProject ? `rev ${activeProject.revision}` : "—"}
          </div>
        </div>
      </div>

      {/* Recent Projects */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
        <h2 className="mb-3 text-sm font-semibold text-slate-200">Recent Projects</h2>
        {projects.length === 0 ? (
          <p className="text-xs text-slate-500">
            No projects in PostgreSQL yet. Create a project to start designing in the 2D CAD Studio.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {projects.map((p) => (
              <div
                key={p.projectId}
                className="flex flex-col justify-between rounded-lg border border-slate-800 bg-slate-950 p-3.5 text-xs"
              >
                <div>
                  <div className="flex items-center justify-between font-semibold text-slate-100">
                    <span className="truncate">{p.name}</span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-sky-400">
                      rev {p.revision}
                    </span>
                  </div>
                  <div className="mt-1 text-slate-400">
                    {p.city}, {p.state} • {p.wallCount} walls • {p.openingCount} openings
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void selectProject(p.projectId, true)}
                  className="mt-3 w-full rounded border border-sky-700/70 bg-sky-950/40 px-2.5 py-1.5 font-medium text-sky-300 hover:bg-sky-900/50"
                >
                  Open in 2D Studio
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
