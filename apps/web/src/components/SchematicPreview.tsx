import React from "react";
import type { ProjectModel } from "@buildmind/schema";

interface SchematicPreviewProps {
  project: ProjectModel;
}

/**
 * Read-only SVG schematic derived strictly from canonical ProjectModel.
 * Phase 0 diagnostic viewer — interactive Konva CAD editor starts in Phase 1.
 */
export const SchematicPreview: React.FC<SchematicPreviewProps> = ({ project }) => {
  const { plotWidthM, plotDepthM } = project.site;
  const paddingM = 1.0;
  const viewWidth = Math.max(plotWidthM + paddingM * 2, 12);
  const viewHeight = Math.max(plotDepthM + paddingM * 2, 12);

  const walls = project.elements.walls;
  const openings = project.elements.openings;
  const wallById = new Map(walls.map((w) => [w.id, w]));

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/90 p-3">
      <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
        <span>
          Read-Only Canonical Schematic (SI Meters) — Plot {plotWidthM.toFixed(2)}m ×{" "}
          {plotDepthM.toFixed(2)}m
        </span>
        <span>
          Walls: {walls.length} | Openings: {openings.length}
        </span>
      </div>
      <svg
        viewBox={`${-paddingM} ${-paddingM} ${viewWidth} ${viewHeight}`}
        className="h-60 w-full rounded border border-slate-800 bg-slate-900"
        role="img"
        aria-label="Canonical project schematic"
      >
        <defs>
          <pattern id="grid-1m" width="1" height="1" patternUnits="userSpaceOnUse">
            <path
              d="M 1 0 L 0 0 0 1"
              fill="none"
              stroke="rgba(148,163,184,0.14)"
              strokeWidth="0.03"
            />
          </pattern>
        </defs>

        <rect
          x={-paddingM}
          y={-paddingM}
          width={viewWidth}
          height={viewHeight}
          fill="url(#grid-1m)"
        />
        <rect
          x={0}
          y={0}
          width={plotWidthM}
          height={plotDepthM}
          fill="rgba(16, 185, 129, 0.04)"
          stroke="#10b981"
          strokeDasharray="0.2 0.15"
          strokeWidth="0.06"
        />

        {walls.map((wall) => {
          const midX = (wall.start.x + wall.end.x) / 2;
          const midY = (wall.start.y + wall.end.y) / 2;
          const len = Math.hypot(wall.end.x - wall.start.x, wall.end.y - wall.start.y);
          return (
            <g key={wall.id}>
              <line
                x1={wall.start.x}
                y1={wall.start.y}
                x2={wall.end.x}
                y2={wall.end.y}
                stroke="#38bdf8"
                strokeWidth={wall.thicknessM}
                strokeLinecap="square"
              />
              <circle cx={wall.start.x} cy={wall.start.y} r="0.09" fill="#e2e8f0" />
              <circle cx={wall.end.x} cy={wall.end.y} r="0.09" fill="#e2e8f0" />
              <text x={midX} y={midY - 0.18} fill="#cbd5e1" fontSize="0.32" textAnchor="middle">
                {wall.id.slice(0, 10)} ({len.toFixed(2)}m)
              </text>
            </g>
          );
        })}

        {openings.map((opening) => {
          const host = wallById.get(opening.hostWallId);
          if (!host) return null;
          const dx = host.end.x - host.start.x;
          const dy = host.end.y - host.start.y;
          const len = Math.hypot(dx, dy);
          if (len <= 0) return null;
          const ux = dx / len;
          const uy = dy / len;
          const x1 = host.start.x + ux * opening.offsetAlongWallM;
          const y1 = host.start.y + uy * opening.offsetAlongWallM;
          const x2 = x1 + ux * opening.widthM;
          const y2 = y1 + uy * opening.widthM;
          return (
            <line
              key={opening.id}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke={opening.type === "door" ? "#f59e0b" : "#a855f7"}
              strokeWidth={host.thicknessM * 1.15}
            />
          );
        })}
      </svg>
    </div>
  );
};
