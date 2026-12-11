import React, { useState } from "react";
import type { MaterialDefinition, ProjectModel } from "@buildmind/schema";
import { Palette, Plus, X } from "lucide-react";
import { type SelectedElement, useBuildMindStore } from "../store/useBuildMindStore";

interface Props {
  project: ProjectModel;
  selectedElement: SelectedElement | null;
  onClose: () => void;
}

const CATEGORIES: MaterialDefinition["category"][] = [
  "masonry",
  "concrete",
  "timber",
  "metal",
  "glazing",
  "finish",
  "stone",
  "other",
];

function isMaterialAssignable(
  sel: SelectedElement | null
): sel is SelectedElement & { kind: "wall" | "opening" | "slab" | "column" | "beam" | "stair" } {
  return Boolean(sel && sel.kind !== "room");
}

export const MaterialManagerModal: React.FC<Props> = ({ project, selectedElement, onClose }) => {
  const { dispatchStudioCommand, loading } = useBuildMindStore();
  const [name, setName] = useState("");
  const [category, setCategory] = useState<MaterialDefinition["category"]>("masonry");
  const [colorHex, setColorHex] = useState("#c26d53");
  const [roughness, setRoughness] = useState("0.8");
  const [metalness, setMetalness] = useState("0.05");
  const [opacity, setOpacity] = useState("1.0");

  const handleAddMaterial = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    const ok = await dispatchStudioCommand("AddMaterial", {
      name: name.trim(),
      category,
      colorHex,
      roughness: Number(roughness),
      metalness: Number(metalness),
      opacity: Number(opacity),
    });
    if (ok) {
      setName("");
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col rounded-xl border border-slate-700 bg-slate-900 text-xs shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
          <div className="flex items-center gap-2">
            <Palette className="h-4 w-4 text-sky-400" />
            <h3 className="text-sm font-semibold text-slate-100">Visual Material Library</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="border-b border-slate-800 bg-amber-950/30 px-4 py-2 text-[11px] text-amber-200">
          Architectural appearance library only. Visual colors and PBR roughness do not certify
          structural strength or Phase 3 unit rates.
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {/* Existing Materials */}
          <div className="space-y-2">
            <h4 className="font-semibold text-slate-300">
              Project Materials ({project.materials.length})
            </h4>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {project.materials.map((mat) => (
                <div
                  key={mat.id}
                  className="flex items-center justify-between rounded border border-slate-800 bg-slate-950 p-2.5"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <input
                      type="color"
                      aria-label={`Color for ${mat.name}`}
                      value={mat.colorHex}
                      disabled={loading}
                      onChange={(e) =>
                        void dispatchStudioCommand("UpdateMaterial", {
                          materialId: mat.id,
                          colorHex: e.target.value,
                        })
                      }
                      className="h-7 w-7 cursor-pointer rounded border border-slate-700 bg-transparent p-0"
                    />
                    <div className="min-w-0">
                      <div className="truncate font-medium text-slate-100">{mat.name}</div>
                      <div className="text-[10px] text-slate-400">
                        {mat.category} • rough {mat.roughness.toFixed(2)} • op{" "}
                        {mat.opacity.toFixed(2)}
                      </div>
                    </div>
                  </div>
                  {isMaterialAssignable(selectedElement) && (
                    <button
                      type="button"
                      disabled={loading}
                      onClick={() =>
                        void dispatchStudioCommand("AssignMaterial", {
                          elementId: selectedElement.id,
                          elementType: selectedElement.kind,
                          materialId: mat.id,
                        })
                      }
                      className="ml-2 shrink-0 rounded bg-sky-700 px-2 py-1 text-[11px] font-medium text-white hover:bg-sky-600 disabled:opacity-40"
                    >
                      Assign
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Add Custom Material */}
          <form
            onSubmit={(e) => void handleAddMaterial(e)}
            className="space-y-2.5 rounded border border-slate-800 bg-slate-950 p-3"
          >
            <h4 className="font-semibold text-slate-200 flex items-center gap-1.5">
              <Plus className="h-3.5 w-3.5 text-emerald-400" /> Add Custom Material
            </h4>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              <div>
                <label className="mb-0.5 block text-slate-400">Name</label>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Laterite Stone"
                  className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as MaterialDefinition["category"])}
                  className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Color</label>
                <input
                  type="color"
                  value={colorHex}
                  onChange={(e) => setColorHex(e.target.value)}
                  className="h-7 w-full cursor-pointer rounded border border-slate-700 bg-slate-900"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Roughness (0-1)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0"
                  max="1"
                  value={roughness}
                  onChange={(e) => setRoughness(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Metalness (0-1)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0"
                  max="1"
                  value={metalness}
                  onChange={(e) => setMetalness(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Opacity (0.05-1)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.05"
                  max="1"
                  value={opacity}
                  onChange={(e) => setOpacity(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={loading || !name.trim()}
              className="rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
            >
              Add Material
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
