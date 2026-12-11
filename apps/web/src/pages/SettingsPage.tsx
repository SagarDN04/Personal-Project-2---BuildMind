import React, { useEffect, useState } from "react";
import type { LengthDisplayUnit } from "@buildmind/schema";
import { Sliders } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

export const SettingsPage: React.FC = () => {
  const { activeProject, preferences, updatePreferences, dispatchStudioCommand, loading } =
    useBuildMindStore();

  const [projName, setProjName] = useState("");
  const [plotW, setPlotW] = useState("9.144");
  const [plotD, setPlotD] = useState("12.192");
  const [unit, setUnit] = useState<LengthDisplayUnit>("m");

  useEffect(() => {
    if (!activeProject) return;
    setProjName(activeProject.metadata.name);
    setPlotW(String(activeProject.site.plotWidthM));
    setPlotD(String(activeProject.site.plotDepthM));
    setUnit(activeProject.units.lengthDisplayUnit);
  }, [activeProject]);

  const handleSaveProjectSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject) return;
    await dispatchStudioCommand("UpdateProjectSettings", {
      name: projName.trim(),
      plotWidthM: Number(plotW),
      plotDepthM: Number(plotD),
      lengthDisplayUnit: unit,
      areaDisplayUnit: unit === "ft" || unit === "in" ? "sqft" : "sqm",
    });
  };

  return (
    <div className="mx-auto grid w-full max-w-4xl grid-cols-1 gap-6 p-6 md:grid-cols-2 text-xs">
      <section className="rounded-lg border border-slate-800 bg-slate-900 p-5 space-y-3">
        <h2 className="flex items-center gap-2 text-sm font-semibold">
          <Sliders className="h-4 w-4 text-sky-400" />
          2D Studio &amp; Snapping Preferences
        </h2>

        <div>
          <label className="mb-1 block text-slate-400">Grid Spacing (m)</label>
          <select
            value={preferences.gridSpacingM}
            onChange={(e) => updatePreferences({ gridSpacingM: Number(e.target.value) })}
            className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
          >
            <option value={0.25}>0.25 m</option>
            <option value={0.5}>0.50 m</option>
            <option value={1.0}>1.00 m</option>
          </select>
        </div>

        <div>
          <label className="mb-1 block text-slate-400">Snap Tolerance (screen px)</label>
          <input
            type="number"
            min={4}
            max={40}
            value={preferences.snapTolerancePx}
            onChange={(e) => updatePreferences({ snapTolerancePx: Number(e.target.value) })}
            className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
          />
        </div>

        <div>
          <label className="mb-1 block text-slate-400">Default Wall Thickness Preset</label>
          <div className="mb-2 grid grid-cols-3 gap-1.5">
            {[0.115, 0.15, 0.23].map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => updatePreferences({ defaultWallThicknessM: t })}
                className={`rounded border px-2 py-1 ${
                  Math.abs(preferences.defaultWallThicknessM - t) < 1e-4
                    ? "border-sky-500 bg-sky-950 text-sky-300"
                    : "border-slate-700 bg-slate-950"
                }`}
              >
                {Math.round(t * 1000)} mm
              </button>
            ))}
          </div>
          <input
            type="number"
            step="0.005"
            min="0.05"
            max="2.0"
            value={preferences.defaultWallThicknessM}
            onChange={(e) => updatePreferences({ defaultWallThicknessM: Number(e.target.value) })}
            className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
          />
        </div>

        <div>
          <label className="mb-1 block text-slate-400">
            Default Preliminary Wall Height (m)
          </label>
          <input
            type="number"
            step="0.1"
            min="0.5"
            max="20"
            value={preferences.defaultWallHeightM}
            onChange={(e) => updatePreferences({ defaultWallHeightM: Number(e.target.value) })}
            className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
          />
        </div>

        <div className="space-y-1.5 pt-1 text-slate-300">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={preferences.showInactiveLevels}
              onChange={(e) => updatePreferences({ showInactiveLevels: e.target.checked })}
            />
            Show ghosted walls from inactive levels
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={preferences.enableEndpointSnap}
              onChange={(e) => updatePreferences({ enableEndpointSnap: e.target.checked })}
            />
            Endpoint snapping
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={preferences.enableIntersectionSnap}
              onChange={(e) => updatePreferences({ enableIntersectionSnap: e.target.checked })}
            />
            Intersection snapping
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={preferences.enableMidpointSnap}
              onChange={(e) => updatePreferences({ enableMidpointSnap: e.target.checked })}
            />
            Midpoint snapping
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={preferences.enableGridSnap}
              onChange={(e) => updatePreferences({ enableGridSnap: e.target.checked })}
            />
            Grid snapping
          </label>
        </div>
      </section>

      <section className="rounded-lg border border-slate-800 bg-slate-900 p-5 space-y-3">
        <h2 className="text-sm font-semibold">Active Project Settings (CommandBus)</h2>
        {!activeProject ? (
          <p className="text-slate-500">Select or create a project to modify project settings.</p>
        ) : (
          <form onSubmit={(e) => void handleSaveProjectSettings(e)} className="space-y-3">
            <div>
              <label className="mb-1 block text-slate-400">Project Name</label>
              <input
                value={projName}
                onChange={(e) => setProjName(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-slate-400">Plot Width (m)</label>
                <input
                  type="number"
                  step="0.001"
                  value={plotW}
                  onChange={(e) => setPlotW(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="mb-1 block text-slate-400">Plot Depth (m)</label>
                <input
                  type="number"
                  step="0.001"
                  value={plotD}
                  onChange={(e) => setPlotD(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-slate-400">Display Units</label>
              <select
                value={unit}
                onChange={(e) => setUnit(e.target.value as LengthDisplayUnit)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5"
              >
                <option value="m">Meters (m)</option>
                <option value="mm">Millimeters (mm)</option>
                <option value="ft">Feet &amp; Inches (ft)</option>
              </select>
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded bg-sky-600 px-3 py-2 font-medium text-white hover:bg-sky-500 disabled:opacity-50"
            >
              Save Project Settings
            </button>
          </form>
        )}
      </section>
    </div>
  );
};
