import { create } from "zustand";
import type {
  CPMCalculationResult,
  CashFlowReport,
  CommandHistoryEntry,
  CommandRequest,
  ConstructionCalendar,
  ConstructionRateRecord,
  CostEstimateResult,
  CreatePreviewRequest,
  CreateProjectRequest,
  DerivedGeometryResponse,
  EarnedValueReport,
  EstimateScenario,
  ExportJob,
  GeneratedSchedulePreview,
  Geometry3DResponse,
  HealthResponse,
  MaterialSpecification,
  MeasurementConfig,
  PlanningSchedule,
  PreviewResponse,
  ProductivityRecord,
  ProgressRecord,
  ProjectModel,
  ProjectSummary,
  QuantityAndBOQResponse,
  RateCatalog,
  ResourceDemandReport,
  SCurveReport,
  SavedEstimateSummary,
  ScenarioComparisonResult,
  ScheduleComparisonResult,
  ScheduleSummary,
  ScheduleVersionSummary,
  SimulationFrame,
  ValidationReport,
} from "@buildmind/schema";
import { BuildMindApi, BuildMindApiError, defaultApi } from "../services/api";
import type { ViewportTransform } from "../editor2d/coords";
import type { SnapResult } from "../editor2d/snapping";

export type AppRoute =
  | "dashboard"
  | "projects"
  | "studio"
  | "viewer3d"
  | "quantity"
  | "boq"
  | "rates"
  | "cost"
  | "planning"
  | "gantt"
  | "sim4d"
  | "progress"
  | "cashflow"
  | "exports"
  | "settings"
  | "diagnostics";
export type WorkspaceViewMode = "2d" | "3d" | "split";
export type StudioTool =
  | "select"
  | "wall"
  | "rect_room"
  | "door"
  | "window"
  | "slab"
  | "column"
  | "beam"
  | "stair"
  | "room"
  | "measure"
  | "pan";
export type SaveStatus = "idle" | "saving" | "saved" | "conflict" | "error";
export type CameraPreset = "isometric" | "top" | "front" | "side" | "fit" | "reset";
export type FloorVisibilityMode = "all" | "active_only" | "active_highlight";

export interface SelectedElement {
  kind: "wall" | "opening" | "room" | "slab" | "column" | "beam" | "stair";
  id: string;
}

export interface Viewer3DPreferences {
  projection: "perspective" | "orthographic";
  wireframe: boolean;
  xRayWalls: boolean;
  showGrid: boolean;
  showRoomLabels: boolean;
  shadowsEnabled: boolean;
  walkthroughMode: boolean;
  sectionEnabled: boolean;
  sectionAxis: "x" | "y" | "z";
  sectionOffsetM: number;
  floorVisibility: FloorVisibilityMode;
  hiddenLevelIds: string[];
}

export interface StatusBanner {
  kind: "success" | "error" | "info";
  title: string;
  detail: string;
}

export interface StudioPreferences {
  gridVisible: boolean;
  gridSpacingM: number;
  snapEnabled: boolean;
  snapTolerancePx: number;
  enableGridSnap: boolean;
  enableEndpointSnap: boolean;
  enableMidpointSnap: boolean;
  enableIntersectionSnap: boolean;
  orthoEnabled: boolean;
  showInactiveLevels: boolean;
  defaultWallThicknessM: number;
  defaultWallHeightM: number;
  defaultWallIsExternal: boolean;
  defaultDoorWidthM: number;
  defaultDoorHeightM: number;
  defaultDoorLeafCount: 1 | 2;
  defaultDoorSwing: "left_in" | "left_out" | "right_in" | "right_out";
  defaultWindowWidthM: number;
  defaultWindowHeightM: number;
  defaultWindowSillM: number;
  defaultSlabThicknessM: number;
  defaultColumnWidthM: number;
  defaultColumnDepthM: number;
  defaultColumnShape: "rectangular" | "circular";
  defaultBeamWidthM: number;
  defaultBeamDepthM: number;
  defaultStairWidthM: number;
  defaultStairRisers: number;
  defaultStairTreadM: number;
}

function elementExistsInModel(
  project: ProjectModel,
  derived: DerivedGeometryResponse | null,
  sel: SelectedElement | null
): boolean {
  if (!sel) return false;
  switch (sel.kind) {
    case "wall":
      return project.elements.walls.some((w) => w.id === sel.id);
    case "opening":
      return project.elements.openings.some((o) => o.id === sel.id);
    case "slab":
      return project.elements.slabs.some((s) => s.id === sel.id);
    case "column":
      return project.elements.columns.some((c) => c.id === sel.id);
    case "beam":
      return project.elements.beams.some((b) => b.id === sel.id);
    case "stair":
      return project.elements.stairs.some((s) => s.id === sel.id);
    case "room":
      return (
        project.elements.rooms.some((r) => r.id === sel.id) ||
        Boolean(derived?.levels.some((lvl) => lvl.roomDetection.rooms.some((r) => r.id === sel.id)))
      );
    default:
      return false;
  }
}

function makeCommandId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function formatError(err: unknown, fallbackTitle: string): StatusBanner {
  if (err instanceof BuildMindApiError) {
    return {
      kind: "error",
      title: `${fallbackTitle} (${err.code})`,
      detail: `${err.message}${err.requestId ? ` [requestId: ${err.requestId}]` : ""}`,
    };
  }
  return {
    kind: "error",
    title: fallbackTitle,
    detail: err instanceof Error ? err.message : "Unknown error",
  };
}

interface BuildMindState {
  api: BuildMindApi;
  activeRoute: AppRoute;
  health: HealthResponse | null;
  ready: HealthResponse | null;
  connectionError: string | null;
  projects: ProjectSummary[];
  activeProject: ProjectModel | null;
  derivedGeometry: DerivedGeometryResponse | null;
  geometry3d: Geometry3DResponse | null;
  lastValidation: ValidationReport | null;
  canUndo: boolean;
  canRedo: boolean;
  history: CommandHistoryEntry[];
  previews: PreviewResponse[];
  loading: boolean;
  saveStatus: SaveStatus;
  banner: StatusBanner | null;

  // 2D / 3D Studio transient UI state (never authoritative geometry)
  viewMode: WorkspaceViewMode;
  activeLevelId: string;
  activeTool: StudioTool;
  selectedElement: SelectedElement | null;
  viewport: ViewportTransform;
  cursorWorld: { x: number; y: number } | null;
  activeSnap: SnapResult | null;
  preferences: StudioPreferences;
  viewer3d: Viewer3DPreferences;
  cameraCommand: { preset: CameraPreset; seq: number } | null;
  screenshotSeq: number;

  // Phase 3: Quantity, BOQ, Catalogs, 5D Costing, Scenarios & Exports
  quantityReport: QuantityAndBOQResponse | null;
  costEstimate: CostEstimateResult | null;
  previousCostEstimate: CostEstimateResult | null;
  savedEstimates: SavedEstimateSummary[];
  scenarioComparison: ScenarioComparisonResult | null;
  materialSpecs: MaterialSpecification[];
  rateCatalogs: RateCatalog[];
  rates: ConstructionRateRecord[];
  activeCatalogId: string;
  activeScenario: EstimateScenario;
  areaDenominatorKind: "clear_floor_area" | "gross_floor_area" | "slab_area";
  rateOverrides: Record<string, string>;
  costAdjustments: {
    overheadPct: number;
    contractorProfitPct: number;
    contingencyPct: number;
    escalationPct: number;
    transportationPct: number;
    taxTreatment: "exclusive" | "inclusive" | "exempt";
    defaultTaxRatePct: number;
  };
  exportJobs: ExportJob[];

  // Phase 4: Scheduling, CPM, WBS, 4D Simulation, Resources, Cash Flow, S-Curve & EVM
  calendars: ConstructionCalendar[];
  productivityRecords: ProductivityRecord[];
  schedules: ScheduleSummary[];
  activeSchedule: PlanningSchedule | null;
  activeCpm: CPMCalculationResult | null;
  isScheduleGeometryStale: boolean;
  isScheduleEstimateStale: boolean;
  scheduleVersions: ScheduleVersionSummary[];
  scheduleComparison: ScheduleComparisonResult | null;
  whatIfResult: { previewCpm: CPMCalculationResult; comparison: ScheduleComparisonResult } | null;
  generatedSchedulePreview: GeneratedSchedulePreview | null;
  resourceDemand: ResourceDemandReport | null;
  cashFlowReport: CashFlowReport | null;
  sCurveReport: SCurveReport | null;
  earnedValueReport: EarnedValueReport | null;
  progressRecords: ProgressRecord[];
  simulationFrame: SimulationFrame | null;
  selectedActivityId: string | null;
  cashFlowGranularity: "daily" | "weekly" | "monthly";

  setApi: (api: BuildMindApi) => void;
  setRoute: (route: AppRoute) => void;
  setViewMode: (mode: WorkspaceViewMode) => void;
  setActiveTool: (tool: StudioTool) => void;
  setActiveLevelId: (levelId: string) => void;
  setSelectedElement: (sel: SelectedElement | null) => void;
  setViewport: (vp: ViewportTransform) => void;
  setCursorWorld: (pt: { x: number; y: number } | null, snap?: SnapResult | null) => void;
  updatePreferences: (patch: Partial<StudioPreferences>) => void;
  updateViewer3D: (patch: Partial<Viewer3DPreferences>) => void;
  toggleLevelVisibility: (levelId: string) => void;
  triggerCameraPreset: (preset: CameraPreset) => void;
  requestScreenshot: () => void;
  clearBanner: () => void;

  setActiveCatalogId: (id: string) => void;
  setActiveScenario: (s: EstimateScenario) => void;
  setAreaDenominatorKind: (k: "clear_floor_area" | "gross_floor_area" | "slab_area") => void;
  setRateOverride: (itemCode: string, rateId: string) => void;
  updateCostAdjustments: (patch: Partial<BuildMindState["costAdjustments"]>) => void;

  refreshSystemAndProjects: () => Promise<void>;
  refreshCatalogsAndRates: () => Promise<void>;
  refreshEstimationData: () => Promise<void>;
  recalculateQuantitiesWithConfig: (cfg: Partial<MeasurementConfig>) => Promise<void>;
  recalculateEstimate: (opts?: { save?: boolean; notes?: string }) => Promise<void>;
  compareScenariosAction: (
    baseline: EstimateScenario,
    target: EstimateScenario,
    ids?: { baselineEstimateId?: string; scenarioEstimateId?: string }
  ) => Promise<void>;
  generateExportAction: (
    exportFormat:
      | "json"
      | "xlsx"
      | "pdf"
      | "dxf"
      | "ifc"
      | "schedule_xlsx"
      | "schedule_pdf"
      | "schedule_csv"
      | "schedule_json",
    opts?: { estimateId?: string; scheduleId?: string; levelId?: string }
  ) => Promise<ExportJob | null>;
  refreshSchedulingData: (scheduleId?: string) => Promise<void>;
  createScheduleAction: (input: {
    name: string;
    startDate: string;
    targetFinishDate?: string;
    calendarId?: string;
    sourceEstimateVersionId?: string;
  }) => Promise<void>;
  selectScheduleAction: (scheduleId: string) => Promise<void>;
  executeScheduleCommandAction: (
    commandType: string,
    payload: Record<string, unknown>
  ) => Promise<boolean>;
  previewGenerateActivitiesAction: (includeTemplates: boolean) => Promise<void>;
  approveGenerateActivitiesAction: () => Promise<void>;
  discardGeneratedPreviewAction: () => void;
  saveScheduleBaselineAction: (
    snapshotKind?: "baseline" | "revised" | "archived",
    notes?: string
  ) => Promise<void>;
  compareScheduleVersionsAction: (
    baselineVersionId?: string,
    targetVersionId?: string
  ) => Promise<void>;
  evaluateWhatIfAction: (input: {
    newStartDate?: string;
    calendarId?: string;
    crewMultiplier?: number;
    delayActivityId?: string;
    delayDays?: number;
  }) => Promise<void>;
  fetchSimulationFrameAction: (
    queryDate: string | undefined,
    mode: "baseline" | "current" | "actual"
  ) => Promise<void>;
  recordProgressAction: (input: Record<string, unknown>) => Promise<void>;
  setCashFlowGranularity: (g: "daily" | "weekly" | "monthly") => void;
  setSelectedActivityId: (id: string | null) => void;
  selectProject: (projectId: string, openInStudio?: boolean) => Promise<void>;
  reloadActiveProject: () => Promise<void>;
  createProject: (input: CreateProjectRequest, openInStudio?: boolean) => Promise<void>;
  executeCommand: (command: CommandRequest) => Promise<number | null>;
  dispatchStudioCommand: (
    commandType: CommandRequest["commandType"],
    payload: Record<string, unknown>
  ) => Promise<boolean>;
  createPreview: (input: CreatePreviewRequest) => Promise<void>;
  approvePreview: (preview: PreviewResponse) => Promise<void>;
  rejectPreview: (preview: PreviewResponse, reason?: string) => Promise<void>;
}

export const useBuildMindStore = create<BuildMindState>((set, get) => ({
  api: defaultApi,
  activeRoute: "dashboard",
  health: null,
  ready: null,
  connectionError: null,
  projects: [],
  activeProject: null,
  derivedGeometry: null,
  geometry3d: null,
  lastValidation: null,
  canUndo: false,
  canRedo: false,
  history: [],
  previews: [],
  loading: false,
  saveStatus: "idle",
  banner: null,

  viewMode: "split",
  activeLevelId: "level-ground",
  activeTool: "select",
  selectedElement: null,
  viewport: { offsetX: 120, offsetY: 460, pixelsPerMeter: 45 },
  cursorWorld: null,
  activeSnap: null,
  preferences: {
    gridVisible: true,
    gridSpacingM: 0.5,
    snapEnabled: true,
    snapTolerancePx: 14,
    enableGridSnap: true,
    enableEndpointSnap: true,
    enableMidpointSnap: true,
    enableIntersectionSnap: true,
    orthoEnabled: false,
    showInactiveLevels: true,
    defaultWallThicknessM: 0.23,
    defaultWallHeightM: 3.0,
    defaultWallIsExternal: true,
    defaultDoorWidthM: 0.9,
    defaultDoorHeightM: 2.1,
    defaultDoorLeafCount: 1,
    defaultDoorSwing: "left_in",
    defaultWindowWidthM: 1.2,
    defaultWindowHeightM: 1.2,
    defaultWindowSillM: 0.9,
    defaultSlabThicknessM: 0.15,
    defaultColumnWidthM: 0.3,
    defaultColumnDepthM: 0.3,
    defaultColumnShape: "rectangular",
    defaultBeamWidthM: 0.23,
    defaultBeamDepthM: 0.45,
    defaultStairWidthM: 1.0,
    defaultStairRisers: 16,
    defaultStairTreadM: 0.25,
  },
  viewer3d: {
    projection: "perspective",
    wireframe: false,
    xRayWalls: false,
    showGrid: true,
    showRoomLabels: true,
    shadowsEnabled: true,
    walkthroughMode: false,
    sectionEnabled: false,
    sectionAxis: "y",
    sectionOffsetM: 3.5,
    floorVisibility: "all",
    hiddenLevelIds: [],
  },
  cameraCommand: null,
  screenshotSeq: 0,

  quantityReport: null,
  costEstimate: null,
  previousCostEstimate: null,
  savedEstimates: [],
  scenarioComparison: null,
  materialSpecs: [],
  rateCatalogs: [],
  rates: [],
  activeCatalogId: "cat-kolhapur-demo",
  activeScenario: "standard",
  areaDenominatorKind: "clear_floor_area",
  rateOverrides: {},
  costAdjustments: {
    overheadPct: 10,
    contractorProfitPct: 10,
    contingencyPct: 5,
    escalationPct: 0,
    transportationPct: 0,
    taxTreatment: "exclusive",
    defaultTaxRatePct: 18,
  },
  exportJobs: [],

  calendars: [],
  productivityRecords: [],
  schedules: [],
  activeSchedule: null,
  activeCpm: null,
  isScheduleGeometryStale: false,
  isScheduleEstimateStale: false,
  scheduleVersions: [],
  scheduleComparison: null,
  whatIfResult: null,
  generatedSchedulePreview: null,
  resourceDemand: null,
  cashFlowReport: null,
  sCurveReport: null,
  earnedValueReport: null,
  progressRecords: [],
  simulationFrame: null,
  selectedActivityId: null,
  cashFlowGranularity: "monthly",

  setApi: (api) => set({ api }),
  setRoute: (activeRoute) => set({ activeRoute }),
  setViewMode: (viewMode) => set({ viewMode }),
  setActiveTool: (activeTool) => set({ activeTool }),
  setActiveLevelId: (activeLevelId) => set({ activeLevelId, selectedElement: null }),
  setSelectedElement: (selectedElement) => set({ selectedElement }),
  setViewport: (viewport) => set({ viewport }),
  setCursorWorld: (cursorWorld, activeSnap = null) => set({ cursorWorld, activeSnap }),
  updatePreferences: (patch) =>
    set((state) => ({ preferences: { ...state.preferences, ...patch } })),
  updateViewer3D: (patch) =>
    set((state) => ({ viewer3d: { ...state.viewer3d, ...patch } })),
  toggleLevelVisibility: (levelId) =>
    set((state) => {
      const exists = state.viewer3d.hiddenLevelIds.includes(levelId);
      const hiddenLevelIds = exists
        ? state.viewer3d.hiddenLevelIds.filter((id) => id !== levelId)
        : [...state.viewer3d.hiddenLevelIds, levelId];
      return { viewer3d: { ...state.viewer3d, hiddenLevelIds } };
    }),
  triggerCameraPreset: (preset) =>
    set((state) => ({
      cameraCommand: { preset, seq: (state.cameraCommand?.seq ?? 0) + 1 },
    })),
  requestScreenshot: () => set((state) => ({ screenshotSeq: state.screenshotSeq + 1 })),
  clearBanner: () => set({ banner: null }),

  setActiveCatalogId: (activeCatalogId) => set({ activeCatalogId }),
  setActiveScenario: (activeScenario) => set({ activeScenario }),
  setAreaDenominatorKind: (areaDenominatorKind) => set({ areaDenominatorKind }),
  setRateOverride: (itemCode, rateId) =>
    set((state) => ({
      rateOverrides: { ...state.rateOverrides, [itemCode]: rateId },
    })),
  updateCostAdjustments: (patch) =>
    set((state) => ({ costAdjustments: { ...state.costAdjustments, ...patch } })),

  refreshCatalogsAndRates: async () => {
    const { api, activeCatalogId } = get();
    try {
      const [specs, cats, rates] = await Promise.all([
        api.listMaterialSpecs(),
        api.listRateCatalogs(),
        api.listRates({ catalogId: activeCatalogId }),
      ]);
      set({ materialSpecs: specs, rateCatalogs: cats, rates });
    } catch {
      // ignore if endpoint mocked out in isolated tests
    }
  },

  refreshEstimationData: async () => {
    const { api, activeProject, activeCatalogId, activeScenario, rateOverrides, areaDenominatorKind, costAdjustments } = get();
    if (!activeProject) return;
    try {
      const [qty, est, saved, exportsList] = await Promise.all([
        api.getQuantities(activeProject.projectId),
        api.calculateOrSaveEstimate(activeProject.projectId, {
          rateCatalogId: activeCatalogId,
          scenario: activeScenario,
          explicitRateOverrides: rateOverrides,
          save: false,
          adjustments: {
            overheadPct: costAdjustments.overheadPct,
            contractorProfitPct: costAdjustments.contractorProfitPct,
            contingencyPct: costAdjustments.contingencyPct,
            escalationPct: costAdjustments.escalationPct,
            transportationPct: costAdjustments.transportationPct,
            areaDenominatorKind,
            scenario: activeScenario,
            tax: {
              treatment: costAdjustments.taxTreatment,
              defaultTaxRatePct: costAdjustments.defaultTaxRatePct,
            },
          },
        }),
        api.listEstimates(activeProject.projectId),
        api.listExports(activeProject.projectId),
      ]);
      const latestRev = get().activeProject?.revision ?? activeProject.revision;
      if (qty.projectRevision < latestRev || est.projectRevision < latestRev) return;
      set({
        quantityReport: qty,
        costEstimate: est,
        savedEstimates: saved,
        exportJobs: exportsList,
      });
    } catch (err) {
      set({ banner: formatError(err, "Estimation Refresh Failed") });
    }
  },

  recalculateQuantitiesWithConfig: async (cfg) => {
    const { api, activeProject, refreshEstimationData } = get();
    if (!activeProject) return;
    set({ loading: true });
    try {
      const qty = await api.calculateQuantities(activeProject.projectId, cfg);
      set({ quantityReport: qty, loading: false });
      await refreshEstimationData();
    } catch (err) {
      set({ banner: formatError(err, "Quantity Recalculation Failed"), loading: false });
    }
  },

  recalculateEstimate: async (opts) => {
    const {
      api,
      activeProject,
      activeCatalogId,
      activeScenario,
      rateOverrides,
      areaDenominatorKind,
      costAdjustments,
    } = get();
    if (!activeProject) return;
    set({ loading: true });
    try {
      const est = await api.calculateOrSaveEstimate(activeProject.projectId, {
        rateCatalogId: activeCatalogId,
        scenario: activeScenario,
        explicitRateOverrides: rateOverrides,
        save: Boolean(opts?.save),
        notes: opts?.notes ?? "",
        expectedRevision: opts?.save ? activeProject.revision : undefined,
        adjustments: {
          overheadPct: costAdjustments.overheadPct,
          contractorProfitPct: costAdjustments.contractorProfitPct,
          contingencyPct: costAdjustments.contingencyPct,
          escalationPct: costAdjustments.escalationPct,
          transportationPct: costAdjustments.transportationPct,
          areaDenominatorKind,
          scenario: activeScenario,
          tax: {
            treatment: costAdjustments.taxTreatment,
            defaultTaxRatePct: costAdjustments.defaultTaxRatePct,
          },
        },
      });
      const saved = opts?.save ? await api.listEstimates(activeProject.projectId) : get().savedEstimates;
      set({
        costEstimate: est,
        savedEstimates: saved,
        loading: false,
        ...(opts?.save
          ? {
              banner: {
                kind: "success",
                title: `Saved Estimate v${est.estimateVersion} (rev ${est.projectRevision})`,
                detail: `Total: INR ${est.grandTotalInr} • Completeness: ${est.completeness.status}`,
              },
            }
          : {}),
      });
    } catch (err) {
      set({ banner: formatError(err, "Estimate Calculation Failed"), loading: false });
    }
  },

  compareScenariosAction: async (baseline, target, ids) => {
    const { api, activeProject, activeCatalogId } = get();
    if (!activeProject) return;
    set({ loading: true });
    try {
      const cmp = await api.compareEstimates(activeProject.projectId, {
        baselineScenario: baseline,
        targetScenario: target,
        rateCatalogId: activeCatalogId,
        baselineEstimateId: ids?.baselineEstimateId,
        scenarioEstimateId: ids?.scenarioEstimateId,
      });
      set({ scenarioComparison: cmp, loading: false });
    } catch (err) {
      set({ banner: formatError(err, "Scenario Comparison Failed"), loading: false });
    }
  },

  generateExportAction: async (exportFormat, opts) => {
    const { api, activeProject, activeCatalogId, activeScenario, activeSchedule } = get();
    if (!activeProject) return null;
    set({ loading: true });
    try {
      const job = await api.createExport(activeProject.projectId, {
        exportFormat,
        estimateId: opts?.estimateId,
        scheduleId: opts?.scheduleId ?? activeSchedule?.scheduleId,
        levelId: opts?.levelId,
        rateCatalogId: activeCatalogId,
        scenario: activeScenario,
      });
      const list = await api.listExports(activeProject.projectId);
      set({
        exportJobs: list,
        loading: false,
        banner: {
          kind: "success",
          title: `Generated ${exportFormat.toUpperCase()} Export`,
          detail: `${job.fileName} (${(job.byteSize / 1024).toFixed(1)} KB in ${job.generationMs} ms)`,
        },
      });
      return job;
    } catch (err) {
      set({ banner: formatError(err, `Export ${exportFormat.toUpperCase()} Failed`), loading: false });
      return null;
    }
  },

  setCashFlowGranularity: (g) => {
    set({ cashFlowGranularity: g });
    void get().refreshSchedulingData(get().activeSchedule?.scheduleId);
  },

  setSelectedActivityId: (id) => set({ selectedActivityId: id }),

  discardGeneratedPreviewAction: () => set({ generatedSchedulePreview: null }),

  refreshSchedulingData: async (scheduleId) => {
    const { api, activeProject, cashFlowGranularity } = get();
    if (!activeProject) return;
    try {
      const [cals, prods, schedList] = await Promise.all([
        api.listCalendars(),
        api.listProductivityRecords(),
        api.listSchedules(activeProject.projectId),
      ]);
      const targetId =
        scheduleId ??
        get().activeSchedule?.scheduleId ??
        schedList[0]?.scheduleId;

      if (!targetId || !schedList.some((s) => s.scheduleId === targetId)) {
        set({
          calendars: cals,
          productivityRecords: prods,
          schedules: schedList,
          activeSchedule: null,
          activeCpm: null,
          scheduleVersions: [],
          resourceDemand: null,
          cashFlowReport: null,
          sCurveReport: null,
          earnedValueReport: null,
          progressRecords: [],
          simulationFrame: null,
        });
        return;
      }

      const [bundle, vers, resRep, cfRep, scRep, evRep, prList, simFrame] =
        await Promise.all([
          api.getSchedule(activeProject.projectId, targetId),
          api.listScheduleVersions(activeProject.projectId, targetId),
          api.getResourceDemand(activeProject.projectId, targetId),
          api.getCashFlow(activeProject.projectId, targetId, cashFlowGranularity),
          api.getSCurve(activeProject.projectId, targetId, cashFlowGranularity),
          api.getEarnedValue(activeProject.projectId, targetId),
          api.listProgress(activeProject.projectId, targetId),
          api.getSimulationFrame(activeProject.projectId, targetId, { mode: "current" }),
        ]);

      set({
        calendars: cals,
        productivityRecords: prods,
        schedules: schedList,
        activeSchedule: bundle.schedule,
        activeCpm: bundle.cpm,
        isScheduleGeometryStale: Boolean(bundle.isGeometryStale),
        isScheduleEstimateStale: Boolean(bundle.isEstimateStale),
        scheduleVersions: vers,
        resourceDemand: resRep,
        cashFlowReport: cfRep,
        sCurveReport: scRep,
        earnedValueReport: evRep,
        progressRecords: prList,
        simulationFrame: simFrame,
      });
    } catch (err) {
      set({ banner: formatError(err, "Scheduling Refresh Failed") });
    }
  },

  createScheduleAction: async (input) => {
    const { api, activeProject, refreshSchedulingData } = get();
    if (!activeProject) return;
    set({ loading: true });
    try {
      const bundle = await api.createSchedule(activeProject.projectId, input);
      set({
        activeSchedule: bundle.schedule,
        activeCpm: bundle.cpm,
        loading: false,
        banner: {
          kind: "success",
          title: `Created Schedule: ${bundle.schedule.name}`,
          detail: `Start ${bundle.schedule.startDate} • Finish ${bundle.cpm.calculatedFinishDate}`,
        },
      });
      await refreshSchedulingData(bundle.schedule.scheduleId);
    } catch (err) {
      set({ banner: formatError(err, "Create Schedule Failed"), loading: false });
    }
  },

  selectScheduleAction: async (scheduleId) => {
    set({ loading: true });
    await get().refreshSchedulingData(scheduleId);
    set({ loading: false });
  },

  executeScheduleCommandAction: async (commandType, payload) => {
    const { api, activeProject, activeSchedule, refreshSchedulingData } = get();
    if (!activeProject || !activeSchedule) return false;
    set({ loading: true });
    try {
      const res = await api.executeScheduleCommand(
        activeProject.projectId,
        activeSchedule.scheduleId,
        {
          commandType,
          payload,
          expectedRevision: activeSchedule.revision,
        }
      );
      set({
        activeSchedule: res.schedule,
        activeCpm: res.cpm,
        loading: false,
      });
      await refreshSchedulingData(res.schedule.scheduleId);
      return true;
    } catch (err) {
      set({ banner: formatError(err, `Schedule ${commandType} Rejected`), loading: false });
      return false;
    }
  },

  previewGenerateActivitiesAction: async (includeTemplates) => {
    const { api, activeProject, activeSchedule, savedEstimates } = get();
    if (!activeProject || !activeSchedule) return;
    set({ loading: true });
    try {
      const estId =
        activeSchedule.sourceEstimateVersionId ?? savedEstimates[0]?.estimateId;
      const preview = await api.previewGenerateActivities(
        activeProject.projectId,
        activeSchedule.scheduleId,
        { includeNonModelledTemplates: includeTemplates, estimateVersionId: estId }
      );
      set({ generatedSchedulePreview: preview, loading: false });
    } catch (err) {
      set({ banner: formatError(err, "Activity Generation Preview Failed"), loading: false });
    }
  },

  approveGenerateActivitiesAction: async () => {
    const {
      api,
      activeProject,
      activeSchedule,
      generatedSchedulePreview,
      refreshSchedulingData,
    } = get();
    if (!activeProject || !activeSchedule || !generatedSchedulePreview) return;
    set({ loading: true });
    try {
      const res = await api.approveGenerateActivities(
        activeProject.projectId,
        activeSchedule.scheduleId,
        {
          expectedRevision: activeSchedule.revision,
          preview: generatedSchedulePreview,
        }
      );
      set({
        activeSchedule: res.schedule,
        activeCpm: res.cpm,
        generatedSchedulePreview: null,
        loading: false,
        banner: {
          kind: "success",
          title: `Generated Plan Approved (${res.schedule.activities.length} activities)`,
          detail: `Finish ${res.cpm.calculatedFinishDate} • ${res.cpm.totalWorkingDurationDays} working days`,
        },
      });
      await refreshSchedulingData(res.schedule.scheduleId);
    } catch (err) {
      set({ banner: formatError(err, "Approve Generated Plan Failed"), loading: false });
    }
  },

  saveScheduleBaselineAction: async (snapshotKind = "baseline", notes = "") => {
    const { api, activeProject, activeSchedule, refreshSchedulingData } = get();
    if (!activeProject || !activeSchedule) return;
    set({ loading: true });
    try {
      const ver = await api.saveScheduleBaseline(
        activeProject.projectId,
        activeSchedule.scheduleId,
        { snapshotKind, notes }
      );
      set({
        loading: false,
        banner: {
          kind: "success",
          title: `Saved Immutable Schedule v${ver.scheduleVersion} (${ver.snapshotKind})`,
          detail: `Finish ${ver.calculatedFinishDate} • Budget INR ${ver.allocatedBudgetInr}`,
        },
      });
      await refreshSchedulingData(activeSchedule.scheduleId);
    } catch (err) {
      set({ banner: formatError(err, "Save Baseline Failed"), loading: false });
    }
  },

  compareScheduleVersionsAction: async (baselineVersionId, targetVersionId) => {
    const { api, activeProject, activeSchedule } = get();
    if (!activeProject || !activeSchedule) return;
    set({ loading: true });
    try {
      const cmp = await api.compareSchedules(
        activeProject.projectId,
        activeSchedule.scheduleId,
        { baselineVersionId, targetVersionId }
      );
      set({ scheduleComparison: cmp, loading: false });
    } catch (err) {
      set({ banner: formatError(err, "Schedule Comparison Failed"), loading: false });
    }
  },

  evaluateWhatIfAction: async (input) => {
    const { api, activeProject, activeSchedule } = get();
    if (!activeProject || !activeSchedule) return;
    set({ loading: true });
    try {
      const res = await api.evaluateWhatIf(
        activeProject.projectId,
        activeSchedule.scheduleId,
        input
      );
      set({ whatIfResult: res, loading: false });
    } catch (err) {
      set({ banner: formatError(err, "What-If Evaluation Failed"), loading: false });
    }
  },

  fetchSimulationFrameAction: async (queryDate, mode) => {
    const { api, activeProject, activeSchedule } = get();
    if (!activeProject || !activeSchedule) return;
    try {
      const frame = await api.getSimulationFrame(
        activeProject.projectId,
        activeSchedule.scheduleId,
        { queryDate, mode }
      );
      set({ simulationFrame: frame });
    } catch (err) {
      set({ banner: formatError(err, "4D Simulation Frame Failed") });
    }
  },

  recordProgressAction: async (input) => {
    const { api, activeProject, activeSchedule, refreshSchedulingData } = get();
    if (!activeProject || !activeSchedule) return;
    set({ loading: true });
    try {
      const pr = await api.recordProgress(
        activeProject.projectId,
        activeSchedule.scheduleId,
        input
      );
      set({
        loading: false,
        banner: {
          kind: "success",
          title: `Recorded Site Progress (${pr.physicalPercentComplete}%)`,
          detail: `Status ${pr.status} as of ${pr.statusDate} (INR ${pr.actualCostInr})`,
        },
      });
      await refreshSchedulingData(activeSchedule.scheduleId);
    } catch (err) {
      set({ banner: formatError(err, "Record Progress Failed"), loading: false });
    }
  },

  refreshSystemAndProjects: async () => {
    const { api } = get();
    set({ loading: true });
    try {
      const [health, list] = await Promise.all([api.getHealth(), api.listProjects()]);
      let ready: HealthResponse | null = null;
      try {
        ready = await api.getReady();
      } catch {
        ready = null;
      }
      set({
        health,
        ready,
        projects: list,
        connectionError: null,
        loading: false,
      });
      void get().refreshCatalogsAndRates();
    } catch (err) {
      set({
        connectionError: err instanceof Error ? err.message : "Backend API unreachable",
        loading: false,
      });
    }
  },

  selectProject: async (projectId: string, openInStudio = false) => {
    const { api } = get();
    set({ loading: true });
    try {
      const [projResp, history, previews, derived, geom3d] = await Promise.all([
        api.getProject(projectId),
        api.listHistory(projectId),
        api.listPreviews(projectId),
        api.getDerivedGeometry(projectId),
        api.get3DGeometry(projectId),
      ]);
      const firstLevel = projResp.project.levels[0]?.id ?? "level-ground";
      set((state) => ({
        activeProject: projResp.project,
        derivedGeometry: derived,
        geometry3d: geom3d,
        lastValidation: derived.validation,
        canUndo: projResp.canUndo,
        canRedo: projResp.canRedo,
        history,
        previews,
        activeLevelId: projResp.project.levels.some((l) => l.id === state.activeLevelId)
          ? state.activeLevelId
          : firstLevel,
        selectedElement: null,
        saveStatus: "saved",
        loading: false,
        previousCostEstimate: null,
        activeRoute: openInStudio ? "studio" : state.activeRoute,
      }));
      void get().refreshEstimationData();
      void get().refreshSchedulingData();
    } catch (err) {
      set({
        banner: formatError(err, "Load Project Failed"),
        saveStatus: "error",
        loading: false,
      });
    }
  },

  reloadActiveProject: async () => {
    const { activeProject, selectProject } = get();
    if (!activeProject) return;
    await selectProject(activeProject.projectId, false);
    set({
      banner: {
        kind: "info",
        title: "Reloaded Authoritative Project",
        detail: "Synchronized state from PostgreSQL.",
      },
    });
  },

  createProject: async (input: CreateProjectRequest, openInStudio = true) => {
    const { api } = get();
    set({ loading: true, saveStatus: "saving" });
    try {
      const created = await api.createProject(input);
      const [list, derived, geom3d] = await Promise.all([
        api.listProjects(),
        api.getDerivedGeometry(created.project.projectId),
        api.get3DGeometry(created.project.projectId),
      ]);
      set((state) => ({
        projects: list,
        activeProject: created.project,
        derivedGeometry: derived,
        geometry3d: geom3d,
        lastValidation: derived.validation,
        canUndo: created.canUndo,
        canRedo: created.canRedo,
        history: [],
        previews: [],
        activeLevelId: created.project.levels[0]?.id ?? "level-ground",
        selectedElement: null,
        saveStatus: "saved",
        loading: false,
        previousCostEstimate: null,
        activeRoute: openInStudio ? "studio" : state.activeRoute,
        banner: {
          kind: "success",
          title: "Project Created",
          detail: `Created '${created.project.metadata.name}' (rev ${created.project.revision}).`,
        },
      }));
      void get().refreshEstimationData();
      void get().refreshSchedulingData();
    } catch (err) {
      set({
        banner: formatError(err, "Create Project Failed"),
        saveStatus: "error",
        loading: false,
      });
    }
  },

  executeCommand: async (command: CommandRequest) => {
    const { api, activeProject } = get();
    if (!activeProject) return null;
    set({ loading: true, saveStatus: "saving" });
    try {
      const res = await api.executeCommand(activeProject.projectId, command);
      const [history, previews, list, derived, geom3d] = await Promise.all([
        api.listHistory(activeProject.projectId),
        api.listPreviews(activeProject.projectId),
        api.listProjects(),
        api.getDerivedGeometry(activeProject.projectId),
        api.get3DGeometry(activeProject.projectId),
      ]);

      // Discard stale derived results if another revision superseded it
      const validDerived =
        derived.revision >= res.project.revision ? derived : get().derivedGeometry;
      const validGeom3d =
        geom3d.revision >= res.project.revision ? geom3d : get().geometry3d;
      const prevCost = get().costEstimate;

      set((state) => {
        const currentLvlExists = res.project.levels.some((l) => l.id === state.activeLevelId);
        const keepSel = elementExistsInModel(res.project, validDerived, state.selectedElement);
        return {
          activeProject: res.project,
          derivedGeometry: validDerived,
          geometry3d: validGeom3d,
          previousCostEstimate: prevCost,
          lastValidation: res.validation,
          canUndo: res.canUndo,
          canRedo: res.canRedo,
          history,
          previews,
          projects: list,
          activeLevelId: currentLvlExists
            ? state.activeLevelId
            : (res.project.levels[0]?.id ?? "level-ground"),
          selectedElement: keepSel ? state.selectedElement : null,
          saveStatus: "saved",
          loading: false,
          banner: {
            kind: res.idempotentReplay ? "info" : "success",
            title: res.idempotentReplay
              ? `Idempotent Replay (${res.commandType})`
              : `Saved ${res.commandType} (rev ${res.resultingRevision})`,
            detail: res.idempotentReplay
              ? `Duplicate commandId returned revision ${res.resultingRevision} without re-mutating.`
              : `Affected: ${res.affectedElementIds.join(", ") || "none"}`,
          },
        };
      });
      void get().refreshEstimationData();
      return res.resultingRevision;
    } catch (err) {
      const isConflict =
        err instanceof BuildMindApiError && err.code === "REVISION_CONFLICT";
      set({
        banner: formatError(err, `Command ${command.commandType} Rejected`),
        saveStatus: isConflict ? "conflict" : "error",
        loading: false,
      });
      return null;
    }
  },

  dispatchStudioCommand: async (commandType, payload) => {
    const { activeProject, executeCommand } = get();
    if (!activeProject) return false;
    const nextRev = await executeCommand({
      commandId: makeCommandId(),
      commandType,
      payload,
      expectedRevision: activeProject.revision,
      source: "user_ui",
      metadata: { studio: "phase2" },
    });
    return nextRev !== null;
  },

  createPreview: async (input: CreatePreviewRequest) => {
    const { api, activeProject } = get();
    if (!activeProject) return;
    set({ loading: true });
    try {
      const preview = await api.createPreview(activeProject.projectId, input);
      const previews = await api.listPreviews(activeProject.projectId);
      set({
        previews,
        loading: false,
        banner: {
          kind: preview.validation.valid ? "info" : "error",
          title: `Preview Created (${preview.status}) — Canonical Model Unchanged`,
          detail: `Base rev ${preview.baseRevision} | Valid: ${preview.validation.valid}`,
        },
      });
    } catch (err) {
      set({ banner: formatError(err, "Create Preview Failed"), loading: false });
    }
  },

  approvePreview: async (preview: PreviewResponse) => {
    const { api, activeProject } = get();
    if (!activeProject) return;
    set({ loading: true, saveStatus: "saving" });
    try {
      const res = await api.approvePreview(activeProject.projectId, preview.previewId, {
        expectedBaseRevision: preview.baseRevision,
        proposalHash: preview.proposalHash,
      });
      const [history, previews, list, derived, geom3d] = await Promise.all([
        api.listHistory(activeProject.projectId),
        api.listPreviews(activeProject.projectId),
        api.listProjects(),
        api.getDerivedGeometry(activeProject.projectId),
        api.get3DGeometry(activeProject.projectId),
      ]);
      set((state) => ({
        activeProject: res.execution.project,
        derivedGeometry: derived,
        geometry3d: geom3d,
        lastValidation: res.execution.validation,
        canUndo: res.execution.canUndo,
        canRedo: res.execution.canRedo,
        history,
        previews,
        projects: list,
        selectedElement: elementExistsInModel(
          res.execution.project,
          derived,
          state.selectedElement
        )
          ? state.selectedElement
          : null,
        saveStatus: "saved",
        loading: false,
        banner: {
          kind: "success",
          title: `Preview Approved -> Revision ${res.execution.resultingRevision}`,
          detail: `Applied via CommandBus (${res.execution.commandType}).`,
        },
      }));
    } catch (err) {
      set({
        banner: formatError(err, "Approve Preview Failed"),
        saveStatus: "error",
        loading: false,
      });
    }
  },

  rejectPreview: async (preview: PreviewResponse, reason = "Rejected in console") => {
    const { api, activeProject } = get();
    if (!activeProject) return;
    set({ loading: true });
    try {
      await api.rejectPreview(activeProject.projectId, preview.previewId, reason);
      const previews = await api.listPreviews(activeProject.projectId);
      set({
        previews,
        loading: false,
        banner: {
          kind: "info",
          title: "Preview Rejected",
          detail: `Proposal ${preview.previewId.slice(0, 8)} rejected without mutating project.`,
        },
      });
    } catch (err) {
      set({ banner: formatError(err, "Reject Preview Failed"), loading: false });
    }
  },
}));
