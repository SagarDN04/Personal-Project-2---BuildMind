import React, { Suspense, useEffect } from "react";
import { TopNav } from "../components/TopNav";
import { DashboardPage } from "../pages/DashboardPage";
import { ProjectsPage } from "../pages/ProjectsPage";
import { SettingsPage } from "../pages/SettingsPage";
import { VerificationConsole } from "../pages/VerificationConsole";
import { useBuildMindStore } from "../store/useBuildMindStore";

const DesignStudioPage = React.lazy(() =>
  import("../pages/DesignStudioPage").then((m) => ({ default: m.DesignStudioPage }))
);
const QuantityTakeoffPage = React.lazy(() =>
  import("../pages/QuantityTakeoffPage").then((m) => ({ default: m.QuantityTakeoffPage }))
);
const BOQWorkspacePage = React.lazy(() =>
  import("../pages/BOQWorkspacePage").then((m) => ({ default: m.BOQWorkspacePage }))
);
const MaterialsRatesPage = React.lazy(() =>
  import("../pages/MaterialsRatesPage").then((m) => ({ default: m.MaterialsRatesPage }))
);
const CostDashboardPage = React.lazy(() =>
  import("../pages/CostDashboardPage").then((m) => ({ default: m.CostDashboardPage }))
);
const ExportsCenterPage = React.lazy(() =>
  import("../pages/ExportsCenterPage").then((m) => ({ default: m.ExportsCenterPage }))
);
const ConstructionPlanningPage = React.lazy(() =>
  import("../pages/ConstructionPlanningPage").then((m) => ({
    default: m.ConstructionPlanningPage,
  }))
);
const GanttWorkspacePage = React.lazy(() =>
  import("../pages/GanttWorkspacePage").then((m) => ({ default: m.GanttWorkspacePage }))
);
const Simulation4DPage = React.lazy(() =>
  import("../pages/Simulation4DPage").then((m) => ({ default: m.Simulation4DPage }))
);
const ProgressTrackingPage = React.lazy(() =>
  import("../pages/ProgressTrackingPage").then((m) => ({ default: m.ProgressTrackingPage }))
);
const CashFlowSCurvePage = React.lazy(() =>
  import("../pages/CashFlowSCurvePage").then((m) => ({ default: m.CashFlowSCurvePage }))
);

export function App() {
  const { activeRoute, banner, clearBanner, refreshSystemAndProjects } = useBuildMindStore();

  useEffect(() => {
    void refreshSystemAndProjects();
  }, [refreshSystemAndProjects]);

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <TopNav />
      {banner &&
        activeRoute !== "studio" &&
        activeRoute !== "viewer3d" &&
        activeRoute !== "diagnostics" && (
        <div
          role="status"
          className={`flex items-center justify-between border-b px-4 py-1.5 text-xs ${
            banner.kind === "error"
              ? "border-rose-800 bg-rose-950/70 text-rose-200"
              : banner.kind === "success"
                ? "border-emerald-800 bg-emerald-950/60 text-emerald-200"
                : "border-sky-800 bg-sky-950/60 text-sky-200"
          }`}
        >
          <span>
            <strong>{banner.title}</strong>
            {banner.detail ? ` — ${banner.detail}` : ""}
          </span>
          <button
            type="button"
            onClick={clearBanner}
            className="ml-4 rounded px-1.5 py-0.5 text-[10px] hover:bg-slate-800"
          >
            Dismiss
          </button>
        </div>
      )}
      <div className="flex flex-1 flex-col overflow-hidden">
        <Suspense
          fallback={
            <div className="flex flex-1 items-center justify-center p-8 text-xs text-slate-400">
              Loading module...
            </div>
          }
        >
          {activeRoute === "dashboard" && <DashboardPage />}
          {activeRoute === "projects" && <ProjectsPage />}
          {activeRoute === "studio" && <DesignStudioPage />}
          {activeRoute === "viewer3d" && <DesignStudioPage />}
          {activeRoute === "quantity" && <QuantityTakeoffPage />}
          {activeRoute === "boq" && <BOQWorkspacePage />}
          {activeRoute === "rates" && <MaterialsRatesPage />}
          {activeRoute === "cost" && <CostDashboardPage />}
          {activeRoute === "planning" && <ConstructionPlanningPage />}
          {activeRoute === "gantt" && <GanttWorkspacePage />}
          {activeRoute === "sim4d" && <Simulation4DPage />}
          {activeRoute === "progress" && <ProgressTrackingPage />}
          {activeRoute === "cashflow" && <CashFlowSCurvePage />}
          {activeRoute === "exports" && <ExportsCenterPage />}
          {activeRoute === "settings" && <SettingsPage />}
          {activeRoute === "diagnostics" && <VerificationConsole />}
        </Suspense>
      </div>
    </div>
  );
}

export default App;
