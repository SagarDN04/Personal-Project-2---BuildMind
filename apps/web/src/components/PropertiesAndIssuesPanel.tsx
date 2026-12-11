import React, { useEffect, useState } from "react";
import type {
  BeamElement,
  ColumnElement,
  DerivedRoom,
  OpeningElement,
  ProjectModel,
  SlabElement,
  StairElement,
  WallElement,
} from "@buildmind/schema";
import { AlertCircle, AlertTriangle, CheckCircle2, Lock, Trash2, Unlock } from "lucide-react";
import { useBuildMindStore } from "../store/useBuildMindStore";
import { formatArea, formatLength } from "../utils/units";

interface Props {
  project: ProjectModel;
}

const ROOM_NAME_PRESETS = [
  "Living Room",
  "Kitchen",
  "Bedroom",
  "Bathroom",
  "Dining Room",
  "Utility Room",
];

export const PropertiesAndIssuesPanel: React.FC<Props> = ({ project }) => {
  const {
    activeLevelId,
    selectedElement,
    derivedGeometry,
    lastValidation,
    preferences,
    banner,
    loading,
    setSelectedElement,
    dispatchStudioCommand,
  } = useBuildMindStore();

  const selectedWall: WallElement | undefined =
    selectedElement?.kind === "wall"
      ? project.elements.walls.find((w) => w.id === selectedElement.id)
      : undefined;

  const selectedOpening: OpeningElement | undefined =
    selectedElement?.kind === "opening"
      ? project.elements.openings.find((o) => o.id === selectedElement.id)
      : undefined;

  const selectedSlab: SlabElement | undefined =
    selectedElement?.kind === "slab"
      ? project.elements.slabs.find((s) => s.id === selectedElement.id)
      : undefined;

  const selectedColumn: ColumnElement | undefined =
    selectedElement?.kind === "column"
      ? project.elements.columns.find((c) => c.id === selectedElement.id)
      : undefined;

  const selectedBeam: BeamElement | undefined =
    selectedElement?.kind === "beam"
      ? project.elements.beams.find((b) => b.id === selectedElement.id)
      : undefined;

  const selectedStair: StairElement | undefined =
    selectedElement?.kind === "stair"
      ? project.elements.stairs.find((s) => s.id === selectedElement.id)
      : undefined;

  const activeLevelGeo = derivedGeometry?.levels.find((l) => l.levelId === activeLevelId);
  const selectedRoom: DerivedRoom | undefined =
    selectedElement?.kind === "room"
      ? activeLevelGeo?.roomDetection.rooms.find((r) => r.id === selectedElement.id)
      : undefined;

  // Local editable form state for selected wall
  const [sx, setSx] = useState("");
  const [sy, setSy] = useState("");
  const [ex, setEx] = useState("");
  const [ey, setEy] = useState("");
  const [thicknessMm, setThicknessMm] = useState("230");
  const [heightM, setHeightM] = useState("3.0");
  const [isExternal, setIsExternal] = useState(true);

  // Room naming state
  const [roomName, setRoomName] = useState("");
  const [roomPreset, setRoomPreset] = useState("Custom");

  // Opening form state
  const [opOffsetM, setOpOffsetM] = useState("");
  const [opWidthM, setOpWidthM] = useState("");
  const [opHeightM, setOpHeightM] = useState("");
  const [opSillM, setOpSillM] = useState("");
  const [opSwing, setOpSwing] = useState<OpeningElement["swingDirection"]>("left_in");
  const [opLeaves, setOpLeaves] = useState<1 | 2>(1);

  // Slab form state
  const [slabThickM, setSlabThickM] = useState("");
  const [slabElevOffsetM, setSlabElevOffsetM] = useState("");

  // Column form state
  const [colX, setColX] = useState("");
  const [colY, setColY] = useState("");
  const [colShape, setColShape] = useState<ColumnElement["shape"]>("rectangular");
  const [colW, setColW] = useState("");
  const [colD, setColD] = useState("");
  const [colDiam, setColDiam] = useState("");
  const [colH, setColH] = useState("");
  const [colRot, setColRot] = useState("");

  // Beam form state
  const [beamW, setBeamW] = useState("");
  const [beamD, setBeamD] = useState("");
  const [beamElev, setBeamElev] = useState("");

  // Stair form state
  const [stairDir, setStairDir] = useState("");
  const [stairW, setStairW] = useState("");
  const [stairRise, setStairRise] = useState("");
  const [stairRisers, setStairRisers] = useState("");
  const [stairTread, setStairTread] = useState("");
  const [stairLanding, setStairLanding] = useState("");

  useEffect(() => {
    if (!selectedWall) return;
    setSx(String(selectedWall.start.x));
    setSy(String(selectedWall.start.y));
    setEx(String(selectedWall.end.x));
    setEy(String(selectedWall.end.y));
    setThicknessMm(String(Math.round(selectedWall.thicknessM * 1000)));
    setHeightM(String(selectedWall.heightM));
    setIsExternal(selectedWall.isExternal);
  }, [selectedWall]);

  useEffect(() => {
    if (!selectedRoom) return;
    setRoomName(selectedRoom.name);
    setRoomPreset(ROOM_NAME_PRESETS.includes(selectedRoom.name) ? selectedRoom.name : "Custom");
  }, [selectedRoom]);

  useEffect(() => {
    if (!selectedOpening) return;
    setOpOffsetM(String(selectedOpening.offsetAlongWallM));
    setOpWidthM(String(selectedOpening.widthM));
    setOpHeightM(String(selectedOpening.heightM));
    setOpSillM(String(selectedOpening.sillHeightM));
    setOpSwing(selectedOpening.swingDirection);
    setOpLeaves(selectedOpening.leafCount);
  }, [selectedOpening]);

  useEffect(() => {
    if (!selectedSlab) return;
    setSlabThickM(String(selectedSlab.thicknessM));
    setSlabElevOffsetM(String(selectedSlab.elevationOffsetM));
  }, [selectedSlab]);

  useEffect(() => {
    if (!selectedColumn) return;
    setColX(String(selectedColumn.position.x));
    setColY(String(selectedColumn.position.y));
    setColShape(selectedColumn.shape);
    setColW(String(selectedColumn.widthM));
    setColD(String(selectedColumn.depthM));
    setColDiam(String(selectedColumn.diameterM ?? selectedColumn.widthM));
    setColH(String(selectedColumn.heightM));
    setColRot(String(selectedColumn.rotationDeg));
  }, [selectedColumn]);

  useEffect(() => {
    if (!selectedBeam) return;
    setBeamW(String(selectedBeam.widthM));
    setBeamD(String(selectedBeam.depthM));
    setBeamElev(String(selectedBeam.elevationM));
  }, [selectedBeam]);

  useEffect(() => {
    if (!selectedStair) return;
    setStairDir(String(selectedStair.directionDeg));
    setStairW(String(selectedStair.widthM));
    setStairRise(String(selectedStair.totalRiseM));
    setStairRisers(String(selectedStair.riserCount));
    setStairTread(String(selectedStair.treadDepthM));
    setStairLanding(String(selectedStair.landingLengthM));
  }, [selectedStair]);

  const handleApplyWallChanges = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedWall) return;

    const nextSx = Number(sx);
    const nextSy = Number(sy);
    const nextEx = Number(ex);
    const nextEy = Number(ey);
    const nextThickM = Number(thicknessMm) / 1000;
    const nextHeightM = Number(heightM);

    const coordsChanged =
      Math.abs(nextSx - selectedWall.start.x) > 1e-5 ||
      Math.abs(nextSy - selectedWall.start.y) > 1e-5 ||
      Math.abs(nextEx - selectedWall.end.x) > 1e-5 ||
      Math.abs(nextEy - selectedWall.end.y) > 1e-5;

    const propsChanged =
      Math.abs(nextThickM - selectedWall.thicknessM) > 1e-5 ||
      Math.abs(nextHeightM - selectedWall.heightM) > 1e-5 ||
      isExternal !== selectedWall.isExternal;

    if (coordsChanged && propsChanged) {
      await dispatchStudioCommand("BatchCommand", {
        commands: [
          {
            commandType: "MoveWall",
            payload: {
              wallId: selectedWall.id,
              start: { x: nextSx, y: nextSy },
              end: { x: nextEx, y: nextEy },
            },
          },
          {
            commandType: "UpdateWallProperties",
            payload: {
              wallId: selectedWall.id,
              thicknessM: nextThickM,
              heightM: nextHeightM,
              isExternal,
            },
          },
        ],
      });
    } else if (coordsChanged) {
      await dispatchStudioCommand("MoveWall", {
        wallId: selectedWall.id,
        start: { x: nextSx, y: nextSy },
        end: { x: nextEx, y: nextEy },
      });
    } else if (propsChanged) {
      await dispatchStudioCommand("UpdateWallProperties", {
        wallId: selectedWall.id,
        thicknessM: nextThickM,
        heightM: nextHeightM,
        isExternal,
      });
    }
  };

  const handleSaveRoomName = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRoom || !roomName.trim()) return;
    await dispatchStudioCommand("UpdateRoomMetadata", {
      roomId: selectedRoom.id,
      name: roomName.trim(),
      roomType: roomPreset.toLowerCase().replace(/\s+/g, "_"),
    });
  };

  const issues = lastValidation?.issues ?? [];
  const unclosedWalls = activeLevelGeo?.roomDetection.unclosedWallIds ?? [];
  const activeLevel = project.levels.find((l) => l.id === activeLevelId);

  return (
    <aside className="flex h-full w-80 shrink-0 flex-col border-l border-slate-800 bg-slate-900 text-xs overflow-y-auto">
      {/* Properties Section */}
      <div className="border-b border-slate-800 p-3.5">
        <h2 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Properties
        </h2>

        {selectedWall ? (
          <form onSubmit={(e) => void handleApplyWallChanges(e)} className="space-y-2.5">
            <div className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5">
              <div>
                <div className="font-semibold text-sky-300">Wall</div>
                <div className="font-mono text-[10px] text-slate-400">{selectedWall.id}</div>
              </div>
              <div className="flex gap-1">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() =>
                    void dispatchStudioCommand("UpdateWallProperties", {
                      wallId: selectedWall.id,
                      locked: !selectedWall.locked,
                    })
                  }
                  className="rounded border border-slate-700 bg-slate-800 p-1 hover:bg-slate-700"
                  title={selectedWall.locked ? "Unlock wall" : "Lock wall"}
                >
                  {selectedWall.locked ? (
                    <Lock className="h-3.5 w-3.5 text-amber-400" />
                  ) : (
                    <Unlock className="h-3.5 w-3.5 text-slate-300" />
                  )}
                </button>
                <button
                  type="button"
                  disabled={loading || selectedWall.locked}
                  onClick={() =>
                    void dispatchStudioCommand("DeleteElement", {
                      elementId: selectedWall.id,
                      cascadeHostedOpenings: true,
                    }).then((ok) => {
                      if (ok) setSelectedElement(null);
                    })
                  }
                  className="rounded border border-rose-800 bg-rose-950/60 p-1 text-rose-300 hover:bg-rose-900/60 disabled:opacity-40"
                  title="Delete wall"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-300">
              <div>
                <span className="text-slate-400">Level:</span> {activeLevel?.name ?? selectedWall.levelId}
              </div>
              <div>
                <span className="text-slate-400">Length:</span>{" "}
                {formatLength(
                  Math.hypot(
                    selectedWall.end.x - selectedWall.start.x,
                    selectedWall.end.y - selectedWall.start.y
                  ),
                  project.units.lengthDisplayUnit
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-0.5 block text-slate-400">Start X (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={sx}
                  onChange={(e) => setSx(e.target.value)}
                  disabled={selectedWall.locked}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Start Y (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={sy}
                  onChange={(e) => setSy(e.target.value)}
                  disabled={selectedWall.locked}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">End X (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={ex}
                  onChange={(e) => setEx(e.target.value)}
                  disabled={selectedWall.locked}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">End Y (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={ey}
                  onChange={(e) => setEy(e.target.value)}
                  disabled={selectedWall.locked}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-slate-400">Thickness Preset (mm)</label>
              <div className="mb-1.5 grid grid-cols-3 gap-1">
                {[115, 150, 230].map((mm) => (
                  <button
                    key={mm}
                    type="button"
                    disabled={selectedWall.locked}
                    onClick={() => setThicknessMm(String(mm))}
                    className={`rounded border px-2 py-1 text-[11px] ${
                      Number(thicknessMm) === mm
                        ? "border-sky-500 bg-sky-950 text-sky-300"
                        : "border-slate-700 bg-slate-950 text-slate-300"
                    }`}
                  >
                    {mm} mm
                  </button>
                ))}
              </div>
              <input
                type="number"
                step="1"
                min="50"
                max="2000"
                value={thicknessMm}
                onChange={(e) => setThicknessMm(e.target.value)}
                disabled={selectedWall.locked}
                aria-label="Wall thickness mm"
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </div>

            <div className="grid grid-cols-2 gap-2 items-center">
              <div>
                <label className="mb-0.5 block text-slate-400">Height (m)</label>
                <input
                  type="number"
                  step="0.1"
                  min="0.5"
                  max="20"
                  value={heightM}
                  onChange={(e) => setHeightM(e.target.value)}
                  disabled={selectedWall.locked}
                  aria-label="Wall height m"
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <label className="mt-4 flex items-center gap-2 text-slate-300">
                <input
                  type="checkbox"
                  checked={isExternal}
                  onChange={(e) => setIsExternal(e.target.checked)}
                  disabled={selectedWall.locked}
                />
                External Wall
              </label>
            </div>

            <div>
              <label className="mb-0.5 block text-slate-400">Material</label>
              <select
                value={selectedWall.materialId}
                disabled={loading || selectedWall.locked}
                onChange={(e) =>
                  void dispatchStudioCommand("AssignMaterial", {
                    elementId: selectedWall.id,
                    elementType: "wall",
                    materialId: e.target.value,
                  })
                }
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200"
              >
                {project.materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.category})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={loading || selectedWall.locked}
              className="w-full rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500 disabled:opacity-40"
            >
              Apply Wall Changes
            </button>
          </form>
        ) : selectedOpening ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void dispatchStudioCommand("UpdateOpening", {
                openingId: selectedOpening.id,
                offsetAlongWallM: Number(opOffsetM),
                widthM: Number(opWidthM),
                heightM: Number(opHeightM),
                sillHeightM: Number(opSillM),
                swingDirection: opSwing,
                leafCount: opLeaves,
              });
            }}
            className="space-y-2.5"
          >
            <div className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5">
              <div>
                <div className="font-semibold text-amber-300 capitalize">
                  {selectedOpening.type}
                </div>
                <div className="font-mono text-[10px] text-slate-400">{selectedOpening.id}</div>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={() =>
                  void dispatchStudioCommand("DeleteElement", {
                    elementId: selectedOpening.id,
                  }).then((ok) => {
                    if (ok) setSelectedElement(null);
                  })
                }
                className="rounded border border-rose-800 bg-rose-950/60 p-1 text-rose-300 hover:bg-rose-900/60"
                title="Delete opening"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="text-[11px] text-slate-400">
              Host Wall: <span className="font-mono text-slate-300">{selectedOpening.hostWallId}</span>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-0.5 block text-slate-400">Offset (m)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0"
                  value={opOffsetM}
                  onChange={(e) => setOpOffsetM(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Width (m)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.2"
                  value={opWidthM}
                  onChange={(e) => setOpWidthM(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Height (m)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.2"
                  value={opHeightM}
                  onChange={(e) => setOpHeightM(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Sill Height (m)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0"
                  value={opSillM}
                  onChange={(e) => setOpSillM(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
            </div>

            {selectedOpening.type === "door" && (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-0.5 block text-slate-400">Swing</label>
                  <select
                    value={opSwing}
                    onChange={(e) =>
                      setOpSwing(e.target.value as OpeningElement["swingDirection"])
                    }
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                  >
                    <option value="left_in">Left Inward</option>
                    <option value="left_out">Left Outward</option>
                    <option value="right_in">Right Inward</option>
                    <option value="right_out">Right Outward</option>
                  </select>
                </div>
                <div>
                  <label className="mb-0.5 block text-slate-400">Leaves</label>
                  <select
                    value={opLeaves}
                    onChange={(e) => setOpLeaves(Number(e.target.value) === 2 ? 2 : 1)}
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                  >
                    <option value={1}>Single Leaf</option>
                    <option value={2}>Double Leaf</option>
                  </select>
                </div>
              </div>
            )}

            <div>
              <label className="mb-0.5 block text-slate-400">Material</label>
              <select
                value={selectedOpening.materialId}
                disabled={loading}
                onChange={(e) =>
                  void dispatchStudioCommand("AssignMaterial", {
                    elementId: selectedOpening.id,
                    elementType: "opening",
                    materialId: e.target.value,
                  })
                }
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              >
                {project.materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.category})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded bg-amber-600 px-3 py-1.5 font-medium text-white hover:bg-amber-500 disabled:opacity-40"
            >
              Apply Opening Changes
            </button>
          </form>
        ) : selectedSlab ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void dispatchStudioCommand("UpdateSlab", {
                slabId: selectedSlab.id,
                thicknessM: Number(slabThickM),
                elevationOffsetM: Number(slabElevOffsetM),
              });
            }}
            className="space-y-2.5"
          >
            <div className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5">
              <div>
                <div className="font-semibold text-sky-300">Floor Slab</div>
                <div className="font-mono text-[10px] text-slate-400">{selectedSlab.id}</div>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={() =>
                  void dispatchStudioCommand("DeleteElement", {
                    elementId: selectedSlab.id,
                  }).then((ok) => {
                    if (ok) setSelectedElement(null);
                  })
                }
                className="rounded border border-rose-800 bg-rose-950/60 p-1 text-rose-300 hover:bg-rose-900/60"
                title="Delete slab"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-0.5 block text-slate-400">Thickness (m)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.05"
                  value={slabThickM}
                  onChange={(e) => setSlabThickM(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Elev. Offset (m)</label>
                <input
                  type="number"
                  step="0.05"
                  value={slabElevOffsetM}
                  onChange={(e) => setSlabElevOffsetM(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
            </div>
            <div>
              <label className="mb-0.5 block text-slate-400">Material</label>
              <select
                value={selectedSlab.materialId}
                disabled={loading}
                onChange={(e) =>
                  void dispatchStudioCommand("AssignMaterial", {
                    elementId: selectedSlab.id,
                    elementType: "slab",
                    materialId: e.target.value,
                  })
                }
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              >
                {project.materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.category})
                  </option>
                ))}
              </select>
            </div>
            <p className="rounded border border-amber-900/60 bg-amber-950/30 p-2 text-[10px] text-amber-200">
              Conceptual architectural slab geometry — thickness is not structurally engineered.
            </p>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500 disabled:opacity-40"
            >
              Apply Slab Changes
            </button>
          </form>
        ) : selectedColumn ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void dispatchStudioCommand("UpdateColumn", {
                columnId: selectedColumn.id,
                position: { x: Number(colX), y: Number(colY) },
                shape: colShape,
                widthM: Number(colW),
                depthM: Number(colD),
                diameterM: colShape === "circular" ? Number(colDiam) : null,
                heightM: Number(colH),
                rotationDeg: Number(colRot),
              });
            }}
            className="space-y-2.5"
          >
            <div className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5">
              <div>
                <div className="font-semibold text-amber-300">Column (Conceptual)</div>
                <div className="font-mono text-[10px] text-slate-400">{selectedColumn.id}</div>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={() =>
                  void dispatchStudioCommand("DeleteElement", {
                    elementId: selectedColumn.id,
                  }).then((ok) => {
                    if (ok) setSelectedElement(null);
                  })
                }
                className="rounded border border-rose-800 bg-rose-950/60 p-1 text-rose-300 hover:bg-rose-900/60"
                title="Delete column"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-0.5 block text-slate-400">Pos X (m)</label>
                <input
                  type="number"
                  step="0.05"
                  value={colX}
                  onChange={(e) => setColX(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Pos Y (m)</label>
                <input
                  type="number"
                  step="0.05"
                  value={colY}
                  onChange={(e) => setColY(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Shape</label>
                <select
                  value={colShape}
                  onChange={(e) => setColShape(e.target.value as ColumnElement["shape"])}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                >
                  <option value="rectangular">Rectangular</option>
                  <option value="circular">Circular</option>
                </select>
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Height (m)</label>
                <input
                  type="number"
                  step="0.1"
                  min="0.5"
                  value={colH}
                  onChange={(e) => setColH(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              {colShape === "circular" ? (
                <div>
                  <label className="mb-0.5 block text-slate-400">Diameter (m)</label>
                  <input
                    type="number"
                    step="0.05"
                    min="0.1"
                    value={colDiam}
                    onChange={(e) => setColDiam(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                  />
                </div>
              ) : (
                <>
                  <div>
                    <label className="mb-0.5 block text-slate-400">Width (m)</label>
                    <input
                      type="number"
                      step="0.05"
                      min="0.1"
                      value={colW}
                      onChange={(e) => setColW(e.target.value)}
                      className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                    />
                  </div>
                  <div>
                    <label className="mb-0.5 block text-slate-400">Depth (m)</label>
                    <input
                      type="number"
                      step="0.05"
                      min="0.1"
                      value={colD}
                      onChange={(e) => setColD(e.target.value)}
                      className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                    />
                  </div>
                </>
              )}
              <div>
                <label className="mb-0.5 block text-slate-400">Rotation (°)</label>
                <input
                  type="number"
                  step="5"
                  value={colRot}
                  onChange={(e) => setColRot(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
            </div>
            <div>
              <label className="mb-0.5 block text-slate-400">Material</label>
              <select
                value={selectedColumn.materialId}
                disabled={loading}
                onChange={(e) =>
                  void dispatchStudioCommand("AssignMaterial", {
                    elementId: selectedColumn.id,
                    elementType: "column",
                    materialId: e.target.value,
                  })
                }
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              >
                {project.materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.category})
                  </option>
                ))}
              </select>
            </div>
            <p className="rounded border border-amber-900/60 bg-amber-950/30 p-2 text-[10px] text-amber-200">
              Conceptual column massing only — does not establish structural adequacy or reinforcement.
            </p>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded bg-amber-600 px-3 py-1.5 font-medium text-white hover:bg-amber-500 disabled:opacity-40"
            >
              Apply Column Changes
            </button>
          </form>
        ) : selectedBeam ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void dispatchStudioCommand("UpdateBeam", {
                beamId: selectedBeam.id,
                widthM: Number(beamW),
                depthM: Number(beamD),
                elevationM: Number(beamElev),
              });
            }}
            className="space-y-2.5"
          >
            <div className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5">
              <div>
                <div className="font-semibold text-purple-300">Beam (Conceptual)</div>
                <div className="font-mono text-[10px] text-slate-400">{selectedBeam.id}</div>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={() =>
                  void dispatchStudioCommand("DeleteElement", {
                    elementId: selectedBeam.id,
                  }).then((ok) => {
                    if (ok) setSelectedElement(null);
                  })
                }
                className="rounded border border-rose-800 bg-rose-950/60 p-1 text-rose-300 hover:bg-rose-900/60"
                title="Delete beam"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-0.5 block text-slate-400">Width (m)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.1"
                  value={beamW}
                  onChange={(e) => setBeamW(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Depth (m)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.1"
                  value={beamD}
                  onChange={(e) => setBeamD(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Elev (m)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.5"
                  value={beamElev}
                  onChange={(e) => setBeamElev(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
            </div>
            <div>
              <label className="mb-0.5 block text-slate-400">Material</label>
              <select
                value={selectedBeam.materialId}
                disabled={loading}
                onChange={(e) =>
                  void dispatchStudioCommand("AssignMaterial", {
                    elementId: selectedBeam.id,
                    elementType: "beam",
                    materialId: e.target.value,
                  })
                }
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
              >
                {project.materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.category})
                  </option>
                ))}
              </select>
            </div>
            <p className="rounded border border-amber-900/60 bg-amber-950/30 p-2 text-[10px] text-amber-200">
              Conceptual architectural beam only — verify structural spans with a licensed engineer.
            </p>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded bg-purple-600 px-3 py-1.5 font-medium text-white hover:bg-purple-500 disabled:opacity-40"
            >
              Apply Beam Changes
            </button>
          </form>
        ) : selectedStair ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void dispatchStudioCommand("UpdateStair", {
                stairId: selectedStair.id,
                directionDeg: Number(stairDir),
                widthM: Number(stairW),
                totalRiseM: Number(stairRise),
                riserCount: Math.round(Number(stairRisers)),
                treadDepthM: Number(stairTread),
                landingLengthM: Number(stairLanding),
              });
            }}
            className="space-y-2.5"
          >
            <div className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5">
              <div>
                <div className="font-semibold text-teal-300">Staircase (Straight MVP)</div>
                <div className="font-mono text-[10px] text-slate-400">{selectedStair.id}</div>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={() =>
                  void dispatchStudioCommand("DeleteElement", {
                    elementId: selectedStair.id,
                  }).then((ok) => {
                    if (ok) setSelectedElement(null);
                  })
                }
                className="rounded border border-rose-800 bg-rose-950/60 p-1 text-rose-300 hover:bg-rose-900/60"
                title="Delete stair"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-0.5 block text-slate-400">Width (m)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.6"
                  value={stairW}
                  onChange={(e) => setStairW(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Direction (°)</label>
                <input
                  type="number"
                  step="15"
                  value={stairDir}
                  onChange={(e) => setStairDir(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Total Rise (m)</label>
                <input
                  type="number"
                  step="0.1"
                  min="0.5"
                  value={stairRise}
                  onChange={(e) => setStairRise(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Riser Count</label>
                <input
                  type="number"
                  step="1"
                  min="2"
                  max="50"
                  value={stairRisers}
                  onChange={(e) => setStairRisers(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Tread Depth (m)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.15"
                  value={stairTread}
                  onChange={(e) => setStairTread(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
              <div>
                <label className="mb-0.5 block text-slate-400">Landing (m)</label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  value={stairLanding}
                  onChange={(e) => setStairLanding(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </div>
            </div>
            <div className="rounded bg-slate-950 p-2 text-[11px] text-slate-300">
              Riser height:{" "}
              <strong>
                {Number(stairRisers) > 0
                  ? (Number(stairRise) / Number(stairRisers)).toFixed(3)
                  : "—"}
                m
              </strong>{" "}
              | Treads: {Math.max(1, Number(stairRisers) - 1)} | Run:{" "}
              {(
                Math.max(1, Number(stairRisers) - 1) * Number(stairTread) +
                Number(stairLanding)
              ).toFixed(2)}
              m
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded bg-teal-600 px-3 py-1.5 font-medium text-white hover:bg-teal-500 disabled:opacity-40"
            >
              Apply Stair Changes
            </button>
          </form>
        ) : selectedRoom ? (
          <form onSubmit={(e) => void handleSaveRoomName(e)} className="space-y-2.5">
            <div className="rounded bg-slate-950 px-2.5 py-1.5">
              <div className="font-semibold text-emerald-300">Detected Room</div>
              <div className="font-mono text-[10px] text-slate-400">{selectedRoom.id}</div>
            </div>

            <div>
              <label className="mb-1 block text-slate-400">Room Preset</label>
              <select
                value={roomPreset}
                onChange={(e) => {
                  const val = e.target.value;
                  setRoomPreset(val);
                  if (val !== "Custom") setRoomName(val);
                }}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5"
              >
                {ROOM_NAME_PRESETS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
                <option value="Custom">Custom</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-slate-400" htmlFor="room-name-input">
                Room Name
              </label>
              <input
                id="room-name-input"
                value={roomName}
                onChange={(e) => setRoomName(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5"
              />
            </div>

            <div className="space-y-1 rounded border border-slate-800 bg-slate-950 p-2.5 text-[11px]">
              <div className="flex justify-between">
                <span className="text-slate-400">Clear Internal Area:</span>
                <strong className="text-sky-300">
                  {formatArea(selectedRoom.clearAreaSqm, project.units.areaDisplayUnit)}
                </strong>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Clear Perimeter:</span>
                <span>{formatLength(selectedRoom.clearPerimeterM, project.units.lengthDisplayUnit)}</span>
              </div>
              <div className="flex justify-between border-t border-slate-800 pt-1">
                <span className="text-slate-400">Centerline Area:</span>
                <span>{formatArea(selectedRoom.centerlineAreaSqm, project.units.areaDisplayUnit)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Centerline Perimeter:</span>
                <span>
                  {formatLength(selectedRoom.centerlinePerimeterM, project.units.lengthDisplayUnit)}
                </span>
              </div>
              <div className="text-[10px] text-slate-500 pt-1">
                Walls ({selectedRoom.wallIds.length}): {selectedRoom.wallIds.join(", ")}
              </div>
            </div>

            <button
              type="submit"
              disabled={loading || !roomName.trim()}
              className="w-full rounded bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
            >
              Update Room Name
            </button>

            <button
              type="button"
              disabled={loading || selectedRoom.polygon.length < 3}
              onClick={() =>
                void dispatchStudioCommand("AddSlab", {
                  levelId: activeLevelId,
                  polygon: selectedRoom.polygon,
                  thicknessM: preferences.defaultSlabThicknessM,
                  elevationOffsetM: 0,
                  materialId: "mat-rcc-m25",
                  source: "room_derived",
                  associatedRoomId: selectedRoom.id,
                })
              }
              className="w-full rounded border border-sky-700 bg-sky-950/70 px-3 py-1.5 font-medium text-sky-200 hover:bg-sky-900/70 disabled:opacity-40"
            >
              Generate Room Slab ({preferences.defaultSlabThicknessM.toFixed(2)}m)
            </button>
          </form>
        ) : (
          <div className="space-y-2 text-slate-400">
            <p>
              Select a wall, opening, slab, column, beam, stair, or room in 2D or 3D to inspect
              and edit its properties.
            </p>
            {activeLevel && (
              <div className="rounded border border-slate-800 bg-slate-950 p-2.5 space-y-1 text-[11px]">
                <div className="font-semibold text-slate-200">Active Level: {activeLevel.name}</div>
                <div>Elevation: {activeLevel.elevationM.toFixed(2)} m</div>
                <div>Floor Height: {activeLevel.floorToFloorHeightM.toFixed(2)} m</div>
                <div>
                  Rooms Detected: {activeLevelGeo?.roomDetection.rooms.length ?? 0} | Gross Area:{" "}
                  {formatArea(
                    activeLevelGeo?.roomDetection.grossAreaSqm ?? 0,
                    project.units.areaDisplayUnit
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Issues & Validation Panel */}
      <div className="flex-1 p-3.5 space-y-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Validation &amp; Issues
        </h2>

        {banner?.kind === "error" && (
          <div className="rounded border border-rose-800 bg-rose-950/60 p-2 text-rose-200">
            <div className="font-semibold flex items-center gap-1.5">
              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
              {banner.title}
            </div>
            <div className="mt-0.5 text-[11px] opacity-90">{banner.detail}</div>
          </div>
        )}

        {issues.length === 0 && unclosedWalls.length === 0 ? (
          <div className="flex items-center gap-2 rounded border border-emerald-900 bg-emerald-950/40 p-2.5 text-emerald-300">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>No geometry errors or unclosed wall warnings on this level.</span>
          </div>
        ) : (
          <div className="space-y-1.5">
            {issues.map((issue, idx) => (
              <button
                key={`${issue.code}-${idx}`}
                type="button"
                onClick={() => {
                  const t = issue.elementType;
                  if (
                    issue.elementId &&
                    (t === "wall" ||
                      t === "opening" ||
                      t === "slab" ||
                      t === "column" ||
                      t === "beam" ||
                      t === "stair")
                  ) {
                    setSelectedElement({ kind: t, id: issue.elementId });
                  }
                }}
                className="w-full rounded border border-rose-800 bg-rose-950/40 p-2 text-left text-rose-200 hover:bg-rose-950/70"
              >
                <div className="font-semibold flex items-center gap-1">
                  <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                  {issue.code}
                </div>
                <div className="text-[11px] opacity-90">{issue.message}</div>
              </button>
            ))}

            {unclosedWalls.length > 0 && (
              <div className="rounded border border-amber-800/70 bg-amber-950/40 p-2 text-amber-200">
                <div className="font-semibold flex items-center gap-1">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  Unclosed Wall Boundaries ({unclosedWalls.length})
                </div>
                <div className="mt-1 text-[11px] opacity-90">
                  Close walls into loops to detect rooms. Unclosed:{" "}
                  {unclosedWalls.map((wid, i) => (
                    <button
                      key={wid}
                      type="button"
                      onClick={() => setSelectedElement({ kind: "wall", id: wid })}
                      className="underline hover:text-amber-100 mr-1.5"
                    >
                      {wid.slice(0, 10)}
                      {i < unclosedWalls.length - 1 ? "," : ""}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  );
};
