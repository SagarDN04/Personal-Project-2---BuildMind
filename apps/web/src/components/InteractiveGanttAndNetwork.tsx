import React, { useMemo, useState } from "react";
import type {
  ActivityDependency,
  CPMCalculationResult,
  PlanningSchedule,
  ScheduledActivityResult,
} from "@buildmind/schema";
import { GitBranch, SlidersHorizontal } from "lucide-react";

interface Props {
  schedule: PlanningSchedule;
  cpm: CPMCalculationResult;
  baselineCpm?: CPMCalculationResult | null;
  selectedActivityId: string | null;
  onSelectActivity: (id: string) => void;
  onUpdateDuration?: (activityId: string, durationDays: number) => void;
}

export const InteractiveGanttAndNetwork: React.FC<Props> = ({
  schedule,
  cpm,
  baselineCpm,
  selectedActivityId,
  onSelectActivity,
  onUpdateDuration,
}) => {
  const [subView, setSubView] = useState<"gantt" | "network">("gantt");
  const [scale, setScale] = useState<"day" | "week" | "month">("day");
  const [criticalOnly, setCriticalOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [collapsedWbs, setCollapsedWbs] = useState<Set<string>>(new Set());

  const pxPerDay = scale === "day" ? 26 : scale === "week" ? 11 : 4.5;
  const maxDays = Math.max(18, Math.ceil(cpm.totalWorkingDurationDays) + 3);
  const timelineWidth = Math.max(540, maxDays * pxPerDay);

  const wbsNameMap = useMemo(() => {
    const m = new Map<string, string>();
    for (const w of schedule.wbsNodes) m.set(w.wbsId, `${w.code} ${w.name}`);
    return m;
  }, [schedule.wbsNodes]);

  const actDefMap = useMemo(() => {
    const m = new Map<string, (typeof schedule.activities)[number]>();
    for (const a of schedule.activities) m.set(a.activityId, a);
    return m;
  }, [schedule.activities]);

  const predMap = useMemo(() => {
    const m = new Map<string, ActivityDependency[]>();
    for (const d of schedule.dependencies) {
      const list = m.get(d.successorActivityId) ?? [];
      list.push(d);
      m.set(d.successorActivityId, list);
    }
    return m;
  }, [schedule.dependencies]);

  const baseMap = useMemo(() => {
    const m = new Map<string, ScheduledActivityResult>();
    for (const a of baselineCpm?.activities ?? []) m.set(a.activityId, a);
    return m;
  }, [baselineCpm]);

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    return cpm.activities.filter((r) => {
      if (collapsedWbs.has(r.wbsId)) return false;
      if (criticalOnly && !r.isCritical) return false;
      if (q && !r.name.toLowerCase().includes(q) && !r.code.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [cpm.activities, collapsedWbs, criticalOnly, search]);

  const rowIndexMap = useMemo(() => {
    const m = new Map<string, number>();
    filteredRows.forEach((r, idx) => m.set(r.activityId, idx));
    return m;
  }, [filteredRows]);

  // CPM Network Layout grouped by earlyStartOffset columns
  const networkLayout = useMemo(() => {
    const leafRows = filteredRows.filter((r) => r.activityType !== "summary");
    const colBuckets = new Map<number, ScheduledActivityResult[]>();
    for (const r of leafRows) {
      const key = Math.round(r.earlyStartOffset);
      const list = colBuckets.get(key) ?? [];
      list.push(r);
      colBuckets.set(key, list);
    }
    const sortedCols = Array.from(colBuckets.keys()).sort((a, b) => a - b);
    const posMap = new Map<string, { x: number; y: number }>();
    let maxY = 260;
    sortedCols.forEach((colKey, cIdx) => {
      const bucket = colBuckets.get(colKey) ?? [];
      bucket.forEach((item, rIdx) => {
        const x = 30 + cIdx * 210;
        const y = 30 + rIdx * 105;
        posMap.set(item.activityId, { x, y });
        maxY = Math.max(maxY, y + 120);
      });
    });
    const width = Math.max(680, sortedCols.length * 210 + 80);
    return { leafRows, posMap, width, height: maxY };
  }, [filteredRows]);

  const toggleWbs = (wid: string) => {
    setCollapsedWbs((prev) => {
      const next = new Set(prev);
      if (next.has(wid)) next.delete(wid);
      else next.add(wid);
      return next;
    });
  };

  const rowH = 34;

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900 text-xs">
      {/* Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-3 py-2">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setSubView("gantt")}
            className={`rounded px-2.5 py-1 font-medium ${
              subView === "gantt" ? "bg-sky-600 text-white" : "bg-slate-800 text-slate-300"
            }`}
          >
            Gantt Chart
          </button>
          <button
            type="button"
            onClick={() => setSubView("network")}
            className={`inline-flex items-center gap-1 rounded px-2.5 py-1 font-medium ${
              subView === "network" ? "bg-sky-600 text-white" : "bg-slate-800 text-slate-300"
            }`}
          >
            <GitBranch className="h-3.5 w-3.5" />
            CPM Network Diagram
          </button>
          {subView === "gantt" && (
            <div className="ml-2 flex items-center gap-1 rounded border border-slate-700 bg-slate-950 p-0.5">
              {(["day", "week", "month"] as const).map((sc) => (
                <button
                  key={sc}
                  type="button"
                  onClick={() => setScale(sc)}
                  className={`rounded px-2 py-0.5 capitalize ${
                    scale === sc ? "bg-sky-700 text-white" : "text-slate-400"
                  }`}
                >
                  {sc}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter code / activity..."
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200"
          />
          <label className="inline-flex items-center gap-1.5 text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={criticalOnly}
              onChange={(e) => setCriticalOnly(e.target.checked)}
            />
            Critical Path Only
          </label>
          <span className="inline-flex items-center gap-1 rounded bg-slate-950 px-2 py-1 text-[10px] text-slate-400">
            <SlidersHorizontal className="h-3 w-3 text-rose-400" />
            Red = Critical • Amber = Delayed • Gold Diamond = Milestone
          </span>
        </div>
      </div>

      {/* WBS collapse chips */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-800/80 bg-slate-950/60 px-3 py-1.5 text-[10px]">
        <span className="text-slate-400">WBS Groups:</span>
        {schedule.wbsNodes.map((w) => (
          <button
            key={w.wbsId}
            type="button"
            onClick={() => toggleWbs(w.wbsId)}
            className={`rounded px-1.5 py-0.5 border ${
              collapsedWbs.has(w.wbsId)
                ? "border-slate-700 bg-slate-900 text-slate-500 line-through"
                : "border-slate-700 bg-slate-800 text-slate-200"
            }`}
          >
            {w.code}. {w.name.slice(0, 22)}
          </button>
        ))}
      </div>

      {subView === "gantt" ? (
        <div className="flex overflow-x-auto">
          {/* Left Grid */}
          <div className="min-w-[600px] shrink-0 border-r border-slate-800">
            <div className="grid grid-cols-[64px_175px_54px_76px_76px_52px_48px_72px] items-center border-b border-slate-800 bg-slate-950 px-2 py-1.5 text-[10px] font-semibold text-slate-400">
              <span>Code</span>
              <span>Activity (WBS)</span>
              <span>Dur(d)</span>
              <span>Start</span>
              <span>Finish</span>
              <span>Preds</span>
              <span>TF(d)</span>
              <span>Cost ₹</span>
            </div>
            {filteredRows.map((r) => {
              const preds = (predMap.get(r.activityId) ?? [])
                .map((d) => actDefMap.get(d.predecessorActivityId)?.code ?? d.predecessorActivityId)
                .join(",");
              const isSel = selectedActivityId === r.activityId;
              return (
                <div
                  key={r.activityId}
                  data-testid={`gantt-row-${r.code}`}
                  onClick={() => onSelectActivity(r.activityId)}
                  style={{ height: rowH }}
                  className={`grid grid-cols-[64px_175px_54px_76px_76px_52px_48px_72px] items-center border-b border-slate-800/60 px-2 text-[11px] cursor-pointer ${
                    isSel ? "bg-sky-950/60" : "hover:bg-slate-800/40"
                  }`}
                >
                  <span
                    className={`font-mono font-semibold ${
                      r.isCritical ? "text-rose-400" : "text-sky-300"
                    }`}
                  >
                    {r.code}
                  </span>
                  <span className="truncate pr-1" title={`${wbsNameMap.get(r.wbsId) ?? ""}: ${r.name}`}>
                    {r.name}
                  </span>
                  <span>
                    {onUpdateDuration && r.activityType === "task" ? (
                      <input
                        type="number"
                        min={0}
                        step={1}
                        aria-label={`Duration ${r.code}`}
                        defaultValue={r.durationDays}
                        onBlur={(e) => {
                          const v = Number(e.target.value);
                          if (Number.isFinite(v) && v >= 0 && Math.abs(v - r.durationDays) > 1e-4) {
                            onUpdateDuration(r.activityId, v);
                          }
                        }}
                        onClick={(e) => e.stopPropagation()}
                        className="w-11 rounded border border-slate-700 bg-slate-950 px-1 py-0.5 text-center font-mono"
                      />
                    ) : (
                      <span className="font-mono">{r.durationDays}</span>
                    )}
                  </span>
                  <span className="font-mono text-[10px] text-slate-300">{r.earlyStartDate}</span>
                  <span className="font-mono text-[10px] text-slate-300">{r.earlyFinishDate}</span>
                  <span className="truncate font-mono text-[10px] text-slate-400" title={preds}>
                    {preds || "—"}
                  </span>
                  <span
                    className={`font-mono text-[10px] ${
                      r.totalFloatDays < 0
                        ? "text-rose-400 font-bold"
                        : r.totalFloatDays === 0
                          ? "text-amber-300"
                          : "text-emerald-300"
                    }`}
                  >
                    {r.totalFloatDays}
                  </span>
                  <span className="font-mono text-[10px] text-slate-200">{r.allocatedCostInr}</span>
                </div>
              );
            })}
          </div>

          {/* Right SVG Timeline */}
          <div className="flex-1 overflow-x-auto bg-slate-950">
            <svg width={timelineWidth} height={Math.max(120, filteredRows.length * rowH + 28)}>
              {/* Header ticks */}
              <rect x={0} y={0} width={timelineWidth} height={26} fill="#020617" />
              {Array.from({ length: maxDays + 1 }).map((_, dayIdx) => {
                const showTick =
                  scale === "day" ||
                  (scale === "week" && dayIdx % 5 === 0) ||
                  (scale === "month" && dayIdx % 20 === 0);
                if (!showTick) return null;
                const x = dayIdx * pxPerDay;
                return (
                  <g key={dayIdx}>
                    <line
                      x1={x}
                      y1={0}
                      x2={x}
                      y2={filteredRows.length * rowH + 28}
                      stroke="#1e293b"
                      strokeWidth={1}
                    />
                    <text x={x + 3} y={17} fill="#94a3b8" fontSize={10} fontFamily="monospace">
                      D{dayIdx}
                    </text>
                  </g>
                );
              })}

              {/* Dependency Arrows */}
              {schedule.dependencies.map((d) => {
                const iPred = rowIndexMap.get(d.predecessorActivityId);
                const iSucc = rowIndexMap.get(d.successorActivityId);
                if (iPred === undefined || iSucc === undefined) return null;
                const rp = filteredRows[iPred];
                const rs = filteredRows[iSucc];
                if (!rp || !rs) return null;
                const x1 =
                  d.relationshipType === "SS" || d.relationshipType === "SF"
                    ? rp.earlyStartOffset * pxPerDay
                    : rp.earlyFinishOffset * pxPerDay;
                const y1 = 26 + iPred * rowH + rowH / 2;
                const x2 =
                  d.relationshipType === "FF" || d.relationshipType === "SF"
                    ? rs.earlyFinishOffset * pxPerDay
                    : rs.earlyStartOffset * pxPerDay;
                const y2 = 26 + iSucc * rowH + rowH / 2;
                const isCritEdge = rp.isCritical && rs.isCritical;
                const pathD = `M ${x1} ${y1} L ${x1 + 8} ${y1} L ${x1 + 8} ${y2} L ${x2} ${y2}`;
                return (
                  <path
                    key={d.dependencyId}
                    d={pathD}
                    fill="none"
                    stroke={isCritEdge ? "#fb7185" : "#475569"}
                    strokeWidth={isCritEdge ? 1.5 : 1}
                    opacity={0.8}
                  />
                );
              })}

              {/* Activity Bars + Baseline Ghost Bars + Progress Fill */}
              {filteredRows.map((r, idx) => {
                const yTop = 26 + idx * rowH;
                const x0 = r.earlyStartOffset * pxPerDay;
                const bw = Math.max(4, (r.earlyFinishOffset - r.earlyStartOffset) * pxPerDay);
                const base = baseMap.get(r.activityId);
                const barColor = r.isDelayed
                  ? "#f59e0b"
                  : r.isCritical
                    ? "#e11d48"
                    : r.activityType === "summary"
                      ? "#64748b"
                      : "#0ea5e9";

                return (
                  <g
                    key={r.activityId}
                    onClick={() => onSelectActivity(r.activityId)}
                    style={{ cursor: "pointer" }}
                  >
                    {base && (
                      <rect
                        x={base.earlyStartOffset * pxPerDay}
                        y={yTop + 21}
                        width={Math.max(4, (base.earlyFinishOffset - base.earlyStartOffset) * pxPerDay)}
                        height={4}
                        rx={2}
                        fill="#94a3b8"
                        opacity={0.5}
                      />
                    )}
                    {r.activityType === "milestone" ? (
                      <polygon
                        points={`${x0},${yTop + 8} ${x0 + 8},${yTop + 16} ${x0},${yTop + 24} ${x0 - 8},${yTop + 16}`}
                        fill="#eab308"
                        stroke="#fef08a"
                        strokeWidth={1}
                      />
                    ) : (
                      <>
                        <rect
                          x={x0}
                          y={yTop + 6}
                          width={bw}
                          height={14}
                          rx={3}
                          fill={barColor}
                          stroke={selectedActivityId === r.activityId ? "#ffffff" : "none"}
                          strokeWidth={1.5}
                        />
                        {r.physicalPercentComplete > 0 && (
                          <rect
                            x={x0}
                            y={yTop + 6}
                            width={(bw * Math.min(100, r.physicalPercentComplete)) / 100}
                            height={14}
                            rx={3}
                            fill="#10b981"
                            opacity={0.85}
                          />
                        )}
                      </>
                    )}
                    <text
                      x={x0 + (r.activityType === "milestone" ? 12 : bw + 5)}
                      y={yTop + 16}
                      fill="#cbd5e1"
                      fontSize={9}
                      fontFamily="monospace"
                    >
                      {r.code} ({r.physicalPercentComplete}%)
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        </div>
      ) : (
        /* CPM Network Diagram (ES / EF / LS / LF / TF Nodes) */
        <div className="overflow-auto bg-slate-950 p-3">
          <svg width={networkLayout.width} height={networkLayout.height}>
            <defs>
              <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                <path d="M0,0 L0,6 L8,3 z" fill="#64748b" />
              </marker>
              <marker id="arrow-crit" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                <path d="M0,0 L0,6 L8,3 z" fill="#fb7185" />
              </marker>
            </defs>
            {schedule.dependencies.map((d) => {
              const p1 = networkLayout.posMap.get(d.predecessorActivityId);
              const p2 = networkLayout.posMap.get(d.successorActivityId);
              if (!p1 || !p2) return null;
              const isCrit =
                cpm.criticalActivityIds.includes(d.predecessorActivityId) &&
                cpm.criticalActivityIds.includes(d.successorActivityId);
              return (
                <line
                  key={d.dependencyId}
                  x1={p1.x + 172}
                  y1={p1.y + 38}
                  x2={p2.x - 2}
                  y2={p2.y + 38}
                  stroke={isCrit ? "#fb7185" : "#475569"}
                  strokeWidth={isCrit ? 2 : 1.2}
                  markerEnd={isCrit ? "url(#arrow-crit)" : "url(#arrow)"}
                />
              );
            })}
            {networkLayout.leafRows.map((r) => {
              const pos = networkLayout.posMap.get(r.activityId);
              if (!pos) return null;
              return (
                <g
                  key={r.activityId}
                  transform={`translate(${pos.x},${pos.y})`}
                  onClick={() => onSelectActivity(r.activityId)}
                  style={{ cursor: "pointer" }}
                >
                  <rect
                    width={172}
                    height={76}
                    rx={6}
                    fill={r.isCritical ? "#4c0519" : "#0f172a"}
                    stroke={
                      selectedActivityId === r.activityId
                        ? "#ffffff"
                        : r.isCritical
                          ? "#f43f5e"
                          : "#38bdf8"
                    }
                    strokeWidth={r.isCritical ? 2 : 1.2}
                  />
                  <text x={8} y={16} fill="#f8fafc" fontSize={10} fontWeight="bold">
                    {r.code} ({r.durationDays}d)
                  </text>
                  <text x={8} y={32} fill="#cbd5e1" fontSize={9}>
                    {r.name.slice(0, 24)}
                  </text>
                  <text x={8} y={50} fill="#94a3b8" fontSize={9} fontFamily="monospace">
                    ES:{r.earlyStartOffset} EF:{r.earlyFinishOffset}
                  </text>
                  <text x={8} y={65} fill="#fbbf24" fontSize={9} fontFamily="monospace">
                    LS:{r.lateStartOffset} LF:{r.lateFinishOffset} TF:{r.totalFloatDays}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}
    </div>
  );
};
