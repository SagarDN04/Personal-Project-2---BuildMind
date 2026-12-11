import React from "react";
import {
  AlertTriangle,
  BookOpen,
  Box,
  Calculator,
  CalendarDays,
  ClipboardCheck,
  ClipboardList,
  Database,
  FileDown,
  FolderKanban,
  GanttChart,
  IndianRupee,
  LayoutDashboard,
  PenTool,
  PlayCircle,
  Settings,
  Terminal,
  TrendingUp,
} from "lucide-react";
import { type AppRoute, useBuildMindStore } from "../store/useBuildMindStore";

export const TopNav: React.FC = () => {
  const { activeRoute, setRoute, setViewMode, health, ready, connectionError } = useBuildMindStore();

  const navItems: { id: AppRoute; label: string; icon: React.ReactNode }[] = [
    { id: "dashboard", label: "Dashboard", icon: <LayoutDashboard className="h-3.5 w-3.5" /> },
    { id: "projects", label: "Projects", icon: <FolderKanban className="h-3.5 w-3.5" /> },
    { id: "studio", label: "2D Studio", icon: <PenTool className="h-3.5 w-3.5" /> },
    { id: "viewer3d", label: "3D View", icon: <Box className="h-3.5 w-3.5" /> },
    { id: "quantity", label: "Quantities", icon: <Calculator className="h-3.5 w-3.5" /> },
    { id: "boq", label: "BOQ", icon: <ClipboardList className="h-3.5 w-3.5" /> },
    { id: "rates", label: "Rates", icon: <BookOpen className="h-3.5 w-3.5" /> },
    { id: "cost", label: "Costing", icon: <IndianRupee className="h-3.5 w-3.5" /> },
    { id: "planning", label: "Planning", icon: <CalendarDays className="h-3.5 w-3.5" /> },
    { id: "gantt", label: "Gantt", icon: <GanttChart className="h-3.5 w-3.5" /> },
    { id: "sim4d", label: "4D Sim", icon: <PlayCircle className="h-3.5 w-3.5" /> },
    { id: "progress", label: "Progress", icon: <ClipboardCheck className="h-3.5 w-3.5" /> },
    { id: "cashflow", label: "Cash Flow", icon: <TrendingUp className="h-3.5 w-3.5" /> },
    { id: "exports", label: "Exports", icon: <FileDown className="h-3.5 w-3.5" /> },
    { id: "settings", label: "Settings", icon: <Settings className="h-3.5 w-3.5" /> },
    { id: "diagnostics", label: "Dev Console", icon: <Terminal className="h-3.5 w-3.5" /> },
  ];

  return (
    <header className="border-b border-slate-800 bg-slate-950 px-2.5 py-1.5 text-[11px]">
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5">
            <div className="flex h-6 w-6 items-center justify-center rounded-md bg-sky-500/20 text-sky-400 font-bold">
              BM
            </div>
            <span className="text-xs font-semibold text-slate-100">BuildMind</span>
            <span className="rounded border border-sky-800 bg-sky-950/60 px-1 py-0.5 text-[10px] text-sky-300">
              P4
            </span>
          </div>

          <nav className="flex flex-wrap items-center gap-0.5" aria-label="Main navigation">
            {navItems.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setRoute(item.id);
                  if (item.id === "viewer3d") setViewMode("3d");
                }}
                className={`inline-flex items-center gap-1 rounded px-1.5 py-1 font-medium transition ${
                  activeRoute === item.id
                    ? "bg-sky-600 text-white"
                    : "text-slate-300 hover:bg-slate-800"
                }`}
              >
                {item.icon}
                {item.label}
              </button>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          {health ? (
            <div className="flex items-center gap-1.5 rounded border border-slate-800 bg-slate-900 px-2.5 py-1">
              <Database className="h-3.5 w-3.5 text-emerald-400" />
              <span>
                API: <strong className="text-emerald-400">{health.status}</strong> | DB:{" "}
                <strong className={ready?.database.connected ? "text-emerald-400" : "text-rose-400"}>
                  {ready ? `ready (${ready.database.dialect})` : "not ready"}
                </strong>
              </span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 rounded border border-rose-800 bg-rose-950/60 px-2.5 py-1 text-rose-300">
              <AlertTriangle className="h-3.5 w-3.5" />
              <span>{connectionError ?? "Connecting..."}</span>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
