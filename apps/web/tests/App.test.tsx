import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../src/app/App";
import { BuildMindApi, BuildMindApiError } from "../src/services/api";
import { useBuildMindStore } from "../src/store/useBuildMindStore";

vi.mock("../src/editor2d/StudioCanvas", () => ({
  StudioCanvas: () => <div data-testid="mock-konva-stage">Mock Studio Canvas</div>,
}));

vi.mock("../src/viewer3d/Viewer3DCanvas", () => ({
  Viewer3DCanvas: () => <div data-testid="mock-viewer-3d">Mock 3D BIM Viewport</div>,
}));

const sampleProject = {
  schemaVersion: "1.0.0" as const,
  revision: 1,
  projectId: "11111111-1111-4111-8111-111111111111",
  createdAt: "2026-12-10T00:00:00Z",
  updatedAt: "2026-12-10T00:00:00Z",
  metadata: {
    name: "Kolhapur Demo House",
    description: "",
    buildingType: "residential" as const,
    clientName: "",
    author: "dev-architect",
  },
  units: {
    internalLengthUnit: "m" as const,
    lengthDisplayUnit: "m" as const,
    areaDisplayUnit: "sqm" as const,
    volumeDisplayUnit: "cum" as const,
  },
  region: {
    country: "India",
    state: "Maharashtra",
    city: "Kolhapur",
    currency: "INR" as const,
    timezone: "Asia/Kolkata",
  },
  site: {
    plotWidthM: 9.144,
    plotDepthM: 12.192,
    northAngleDeg: 0,
    coordinateSystem: "local_cartesian_meters" as const,
  },
  levels: [
    {
      id: "level-ground",
      name: "Ground Floor",
      elevationM: 0,
      floorToFloorHeightM: 3,
      orderIndex: 0,
    },
  ],
  materials: [],
  elements: {
    walls: [],
    openings: [],
    rooms: [],
    columns: [],
    beams: [],
    slabs: [],
    stairs: [],
    roofs: [],
    dimensions: [],
    annotations: [],
    draftingEntities: [],
  },
  planningParams: {
    targetBudgetInrPaise: null,
    estimateScenario: "standard" as const,
  },
  extensions: {},
};

describe("BuildMind Phase 1 Workspace & Studio UI", () => {
  beforeEach(() => {
    useBuildMindStore.setState({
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
    });
  });

  it("loads dashboard, opens 2D Studio, and handles Dev Console revision conflict", async () => {
    const mockApi: BuildMindApi = {
      getHealth: vi.fn().mockResolvedValue({
        status: "ok",
        service: "BuildMind",
        version: "0.1.0-phase0",
        environment: "development",
        database: { connected: true, detail: "connected", dialect: "postgresql" },
        timestamp: "2026-12-10T00:00:00Z",
      }),
      getReady: vi.fn().mockResolvedValue({
        status: "ready",
        service: "BuildMind",
        version: "0.1.0-phase0",
        environment: "development",
        database: { connected: true, detail: "connected", dialect: "postgresql" },
        timestamp: "2026-12-10T00:00:00Z",
      }),
      listProjects: vi.fn().mockResolvedValue([
        {
          projectId: sampleProject.projectId,
          name: "Kolhapur Demo House",
          description: "",
          buildingType: "residential",
          city: "Kolhapur",
          state: "Maharashtra",
          country: "India",
          revision: 1,
          schemaVersion: "1.0.0",
          wallCount: 0,
          openingCount: 0,
          createdAt: "2026-12-10T00:00:00Z",
          updatedAt: "2026-12-10T00:00:00Z",
        },
      ]),
      createProject: vi.fn(),
      getProject: vi.fn().mockResolvedValue({
        project: sampleProject,
        canUndo: false,
        canRedo: false,
      }),
      getDerivedGeometry: vi.fn().mockResolvedValue({
        projectId: sampleProject.projectId,
        revision: 1,
        validation: { valid: true, errorCount: 0, warningCount: 0, issues: [] },
        levels: [
          {
            levelId: "level-ground",
            topology: {
              levelId: "level-ground",
              nodeCount: 0,
              junctions: [],
              collinearOverlaps: [],
              wallFootprints: [],
            },
            roomDetection: {
              levelId: "level-ground",
              rooms: [],
              grossAreaSqm: 0,
              unclosedWallIds: [],
            },
          },
        ],
        totalGrossAreaSqm: 0,
      }),
      get3DGeometry: vi.fn().mockResolvedValue({
        projectId: sampleProject.projectId,
        revision: 1,
        geometryEngineVersion: "2.0.0",
        coordinateConvention:
          "canonical(+X East, +Y North, +Z Elevation) -> threejs(+X East, +Y Elevation, -Z North)",
        units: "m",
        wallSegments: [],
        openings: [],
        slabs: [],
        columns: [],
        beams: [],
        stairs: [],
        boundingBox: { minX: 0, minY: 0, minZ: 0, maxX: 9, maxY: 12, maxZ: 3 },
        validation: { valid: true, errorCount: 0, warningCount: 0, issues: [] },
      }),
      listMaterials: vi.fn().mockResolvedValue([]),
      executeCommand: vi.fn().mockRejectedValue(
        new BuildMindApiError(409, {
          code: "REVISION_CONFLICT",
          message: "Stale revision",
          requestId: "req-1",
        })
      ),
      listHistory: vi.fn().mockResolvedValue([]),
      createPreview: vi.fn(),
      listPreviews: vi.fn().mockResolvedValue([]),
      approvePreview: vi.fn(),
      rejectPreview: vi.fn(),
      getQuantities: vi.fn().mockResolvedValue({
        runId: "run-1",
        projectId: sampleProject.projectId,
        projectRevision: 1,
        schemaVersion: "1.0.0",
        geometryEngineVersion: "2.0.0",
        quantityEngineVersion: "3.0.0",
        measurementConfigVersion: "1.0.0",
        calculatedAt: "2026-12-11T00:00:00Z",
        summary: {
          totalWallLengthM: 0,
          grossWallFaceAreaSqm: 0,
          netWallFaceAreaSqm: 0,
          grossMasonryVolumeCum: 0,
          netMasonryVolumeCum: 0,
          openingDeductionAreaSqm: 0,
          wallFootprintAreaSqm: 0,
          clearFloorAreaSqm: 0,
          centerlineFloorAreaSqm: 0,
          grossFloorAreaSqm: 0,
          slabAreaSqm: 0,
          ceilingAreaSqm: 0,
          skirtingLengthM: 0,
          plasterAreaSqm: 0,
          paintAreaSqm: 0,
          paintLiters: 0,
          concreteVolumeCum: 0,
          slabConcreteCum: 0,
          columnConcreteCum: 0,
          beamConcreteCum: 0,
          stairConcreteCum: 0,
          doorCount: 0,
          windowCount: 0,
          genericOpeningCount: 0,
          doorAreaSqm: 0,
          windowAreaSqm: 0,
          preliminaryBrickCount: 0,
          preliminaryAacBlockCount: 0,
          preliminaryTileCount: 0,
          preliminarySteelKg: 0,
        },
        rulesApplied: [],
        quantityItems: [],
        boqLines: [],
        missingSpecifications: [],
        unsupportedItems: [],
        disclaimers: [],
      }),
      calculateQuantities: vi.fn(),
      listMaterialSpecs: vi.fn().mockResolvedValue([]),
      listRateCatalogs: vi.fn().mockResolvedValue([]),
      createRateCatalog: vi.fn(),
      listRates: vi.fn().mockResolvedValue([]),
      createOrVersionRate: vi.fn(),
      previewCsvRates: vi.fn(),
      commitCsvRates: vi.fn(),
      listEstimates: vi.fn().mockResolvedValue([]),
      calculateOrSaveEstimate: vi.fn().mockResolvedValue({
        estimateId: "est-1",
        projectId: sampleProject.projectId,
        projectRevision: 1,
        estimateVersion: 0,
        quantityRunId: "run-1",
        boqVersion: "3.0.0",
        rateCatalogId: "cat-kolhapur-demo",
        rateCatalogVersion: 1,
        costEngineVersion: "3.0.0",
        scenario: "standard",
        currency: "INR",
        createdAt: "2026-12-11T00:00:00Z",
        materialCostInr: "0.00",
        labourCostInr: "0.00",
        equipmentCostInr: "0.00",
        compositeWorkCostInr: "0.00",
        transportCostInr: "0.00",
        allowanceCostInr: "0.00",
        knownSubtotalInr: "0.00",
        overheadAmountInr: "0.00",
        profitAmountInr: "0.00",
        contingencyAmountInr: "0.00",
        escalationAmountInr: "0.00",
        discountInr: "0.00",
        preTaxTotalInr: "0.00",
        taxAmountInr: "0.00",
        grandTotalInr: "0.00",
        grandTotalPaise: 0,
        areaDenominatorKind: "clear_floor_area",
        areaDenominatorSqm: 0,
        areaDenominatorSqft: 0,
        costPerSqmInr: null,
        costPerSqftInr: null,
        completeness: {
          status: "missing_required_data",
          totalBoqLines: 0,
          pricedLines: 0,
          unpricedLines: 0,
          unitMismatchLines: 0,
          unsupportedQuantities: 0,
          measuredScopeCount: 0,
          allowanceScopeCount: 0,
          missingScopeNotes: [],
        },
        selectedRateIds: [],
        lineItems: [],
        categoryBreakdown: {},
        floorBreakdown: {},
        materialBreakdown: {},
        assumptions: [],
        disclaimers: [],
      }),
      compareEstimates: vi.fn(),
      createExport: vi.fn(),
      listExports: vi.fn().mockResolvedValue([]),
      getExportDownloadUrl: vi.fn(() => "/api/v1/projects/1/exports/e1/download"),
      listCalendars: vi.fn().mockResolvedValue([]),
      listProductivityRecords: vi.fn().mockResolvedValue([]),
      listSchedules: vi.fn().mockResolvedValue([]),
      createSchedule: vi.fn(),
      getSchedule: vi.fn(),
      executeScheduleCommand: vi.fn(),
      previewGenerateActivities: vi.fn(),
      approveGenerateActivities: vi.fn(),
      calculateSchedule: vi.fn(),
      listScheduleVersions: vi.fn().mockResolvedValue([]),
      saveScheduleBaseline: vi.fn(),
      compareSchedules: vi.fn(),
      evaluateWhatIf: vi.fn(),
      getSimulationFrame: vi.fn(),
      getResourceDemand: vi.fn(),
      getCashFlow: vi.fn(),
      getSCurve: vi.fn(),
      getEarnedValue: vi.fn(),
      recordProgress: vi.fn(),
      listProgress: vi.fn().mockResolvedValue([]),
    };

    useBuildMindStore.getState().setApi(mockApi);
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/ready \(postgresql\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Kolhapur Demo House/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Open in 2D Studio/i }));
    await waitFor(() => {
      expect(screen.getByTestId("mock-konva-stage")).toBeInTheDocument();
      expect(screen.getByTestId("mock-viewer-3d")).toBeInTheDocument();
      expect(screen.getByText(/Saved • rev 1/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId("view-mode-3d"));
    expect(screen.queryByTestId("mock-konva-stage")).not.toBeInTheDocument();
    expect(screen.getByTestId("mock-viewer-3d")).toBeInTheDocument();

    // Switch to Dev Console and verify Phase 0 diagnostics still works
    fireEvent.click(screen.getByRole("button", { name: /Dev Console/i }));
    await waitFor(() => {
      expect(screen.getByText(/Canonical Project JSON/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Execute Command/i }));
    await waitFor(() => {
      expect(screen.getByText(/REVISION_CONFLICT/i)).toBeInTheDocument();
    });
  });
});
