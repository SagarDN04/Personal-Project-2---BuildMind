import React, { useState } from "react";
import type { LengthDisplayUnit } from "@buildmind/schema";
import { FolderPlus, RefreshCw } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const ProjectsPage: React.FC = () => {
  const { projects, activeProject, loading, createProject, selectProject, refreshSystemAndProjects } =
    useBuildMindStore();

  const [name, setName] = useState("Kolhapur 2BHK Floor Plan");
  const [description, setDescription] = useState("30 x 40 ft plot residential design");
  const [plotWidthM, setPlotWidthM] = useState("9.144");
  const [plotDepthM, setPlotDepthM] = useState("12.192");
  const [unit, setUnit] = useState<LengthDisplayUnit>("m");

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    await createProject(
      {
        name: name.trim() || "Untitled Project",
        description: description.trim(),
        buildingType: "residential",
        author: "",
        plotWidthM: Number(plotWidthM),
        plotDepthM: Number(plotDepthM),
        lengthDisplayUnit: unit,
        targetBudgetInrPaise: null,
      },
      true
    );
  };

  return (
    <div className="mx-auto grid w-full max-w-6xl grid-cols-1 gap-6 p-6 lg:grid-cols-12">
      <section className="rounded-lg border border-slate-800 bg-slate-900 p-5 lg:col-span-5">
        <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold">
          <FolderPlus className="h-4 w-4 text-sky-400" />
          Create New Construction Project
        </h2>
        <form onSubmit={(e) => void handleCreate(e)} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block text-slate-400" htmlFor="new-proj-name">
              Project Name
            </label>
            <input
              id="new-proj-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-slate-400" htmlFor="new-proj-desc">
              Description
            </label>
            <input
              id="new-proj-desc"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-slate-400">Plot Width (m)</label>
              <input
                type="number"
                step="0.001"
                value={plotWidthM}
                onChange={(e) => setPlotWidthM(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
              />
            </div>
            <div>
              <label className="mb-1 block text-slate-400">Plot Depth (m)</label>
              <input
                type="number"
                step="0.001"
                value={plotDepthM}
                onChange={(e) => setPlotDepthM(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-slate-400">Display Units</label>
            <select
              value={unit}
              onChange={(e) => setUnit(e.target.value as LengthDisplayUnit)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
            >
              <option value="m">Meters (m)</option>
              <option value="mm">Millimeters (mm)</option>
              <option value="ft">Feet &amp; Inches (ft)</option>
            </select>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded bg-sky-600 px-4 py-2 font-medium text-white hover:bg-sky-500 disabled:opacity-50"
          >
            Create &amp; Launch 2D Studio
          </button>
        </form>
      </section>

      <section className="rounded-lg border border-slate-800 bg-slate-900 p-5 lg:col-span-7">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Saved PostgreSQL Projects ({projects.length})</h2>
          <button
            type="button"
            onClick={() => void refreshSystemAndProjects()}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs hover:bg-slate-700"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>

        <div className="space-y-2 text-xs">
          {projects.map((p) => (
            <div
              key={p.projectId}
              className={`flex items-center justify-between rounded border px-3.5 py-2.5 ${
                activeProject?.projectId === p.projectId
                  ? "border-sky-500 bg-sky-950/40"
                  : "border-slate-800 bg-slate-950"
              }`}
            >
              <div>
                <div className="font-semibold text-slate-100">{p.name}</div>
                <div className="text-[11px] text-slate-400">
                  rev {p.revision} • {p.wallCount} walls • {p.city}, {p.state}
                </div>
              </div>
              <button
                type="button"
                onClick={() => void selectProject(p.projectId, true)}
                className="rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500"
              >
                Open Studio
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
