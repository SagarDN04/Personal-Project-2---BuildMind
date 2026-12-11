import React, { useState } from "react";
import type { ProjectModel } from "@buildmind/schema";
import { Layers, Plus, Trash2, X } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";

interface Props {
  project: ProjectModel;
  onClose: () => void;
}

export const LevelManagerModal: React.FC<Props> = ({ project, onClose }) => {
  const { activeLevelId, setActiveLevelId, dispatchStudioCommand, loading } = useBuildMindStore();
  const [name, setName] = useState("First Floor");
  const [elevationM, setElevationM] = useState("3.0");
  const [heightM, setHeightM] = useState("3.0");
  const [renameId, setRenameId] = useState<string | null>(null);
  const [renameText, setRenameText] = useState("");

  const handleAddLevel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    const ok = await dispatchStudioCommand("AddLevel", {
      name: name.trim(),
      elevationM: Number(elevationM),
      floorToFloorHeightM: Number(heightM),
    });
    if (ok) {
      setName(`Level ${project.levels.length + 1}`);
      setElevationM(String(Number(elevationM) + Number(heightM)));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="w-full max-w-lg rounded-lg border border-slate-700 bg-slate-900 p-4 text-xs shadow-2xl">
        <div className="mb-3 flex items-center justify-between border-b border-slate-800 pb-2">
          <h3 className="flex items-center gap-2 text-sm font-semibold">
            <Layers className="h-4 w-4 text-sky-400" />
            Floor &amp; Level Manager
          </h3>
          <button type="button" onClick={onClose} className="rounded p-1 hover:bg-slate-800">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mb-4 max-h-56 space-y-2 overflow-y-auto">
          {project.levels.map((lvl) => {
            const wallCount = project.elements.walls.filter((w) => w.levelId === lvl.id).length;
            return (
              <div
                key={lvl.id}
                className={`flex items-center justify-between rounded border px-3 py-2 ${
                  lvl.id === activeLevelId
                    ? "border-sky-500 bg-sky-950/40"
                    : "border-slate-800 bg-slate-950"
                }`}
              >
                {renameId === lvl.id ? (
                  <div className="flex flex-1 items-center gap-2">
                    <input
                      value={renameText}
                      onChange={(e) => setRenameText(e.target.value)}
                      className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        void dispatchStudioCommand("UpdateLevel", {
                          levelId: lvl.id,
                          name: renameText.trim(),
                        }).then((ok) => {
                          if (ok) setRenameId(null);
                        })
                      }
                      className="rounded bg-emerald-600 px-2 py-1 text-white"
                    >
                      Save
                    </button>
                  </div>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() => setActiveLevelId(lvl.id)}
                      className="text-left flex-1"
                    >
                      <div className="font-semibold text-slate-200">{lvl.name}</div>
                      <div className="text-[11px] text-slate-400">
                        Elev: {lvl.elevationM.toFixed(2)}m | Height: {lvl.floorToFloorHeightM.toFixed(2)}m |{" "}
                        {wallCount} walls
                      </div>
                    </button>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          setRenameId(lvl.id);
                          setRenameText(lvl.name);
                        }}
                        className="rounded border border-slate-700 bg-slate-800 px-2 py-1 hover:bg-slate-700"
                      >
                        Rename
                      </button>
                      <button
                        type="button"
                        disabled={loading || project.levels.length <= 1}
                        onClick={() =>
                          void dispatchStudioCommand("DeleteLevel", { levelId: lvl.id })
                        }
                        className="rounded border border-rose-800 bg-rose-950/60 p-1 text-rose-300 hover:bg-rose-900/60 disabled:opacity-40"
                        title="Delete empty level"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </>
                )}
              </div>
            );
          })}
        </div>

        <form onSubmit={(e) => void handleAddLevel(e)} className="border-t border-slate-800 pt-3 space-y-2">
          <div className="font-semibold text-slate-300">Add New Level</div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="mb-0.5 block text-slate-400">Name</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                required
              />
            </div>
            <div>
              <label className="mb-0.5 block text-slate-400">Elevation (m)</label>
              <input
                type="number"
                step="0.1"
                value={elevationM}
                onChange={(e) => setElevationM(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </div>
            <div>
              <label className="mb-0.5 block text-slate-400">Height (m)</label>
              <input
                type="number"
                step="0.1"
                value={heightM}
                onChange={(e) => setHeightM(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-1 rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500"
          >
            <Plus className="h-3.5 w-3.5" /> Add Building Level
          </button>
        </form>
      </div>
    </div>
  );
};
