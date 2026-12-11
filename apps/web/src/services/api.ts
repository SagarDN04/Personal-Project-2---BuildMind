import {
  ApprovePreviewResponse,
  ApprovePreviewResponseSchema,
  CPMCalculationResult,
  CPMCalculationResultSchema,
  CashFlowReport,
  CashFlowReportSchema,
  CommandExecutionResponse,
  CommandExecutionResponseSchema,
  CommandHistoryEntry,
  CommandHistoryEntrySchema,
  CommandRequest,
  ConstructionCalendar,
  ConstructionCalendarSchema,
  ConstructionRateRecord,
  ConstructionRateRecordSchema,
  CostEstimateResult,
  CostEstimateResultSchema,
  CreatePreviewRequest,
  CreateProjectRequest,
  CsvImportPreviewSchema,
  DerivedGeometryResponse,
  DerivedGeometryResponseSchema,
  EarnedValueReport,
  EarnedValueReportSchema,
  EstimateScenario,
  ExportJob,
  ExportJobSchema,
  GeneratedSchedulePreview,
  GeneratedSchedulePreviewSchema,
  Geometry3DResponse,
  Geometry3DResponseSchema,
  HealthResponse,
  HealthResponseSchema,
  MaterialDefinition,
  MaterialDefinitionSchema,
  MaterialSpecification,
  MaterialSpecificationSchema,
  MeasurementConfig,
  PreviewResponse,
  PreviewResponseSchema,
  ProductivityRecord,
  ProductivityRecordSchema,
  ProgressRecord,
  ProgressRecordSchema,
  ProjectResponse,
  ProjectResponseSchema,
  ProjectSummary,
  ProjectSummarySchema,
  QuantityAndBOQResponse,
  QuantityAndBOQResponseSchema,
  RateCatalog,
  RateCatalogSchema,
  ResourceDemandReport,
  ResourceDemandReportSchema,
  SCurveReport,
  SCurveReportSchema,
  SavedEstimateSummary,
  SavedEstimateSummarySchema,
  ScenarioComparisonResult,
  ScenarioComparisonResultSchema,
  ScheduleBundleResponse,
  ScheduleBundleResponseSchema,
  ScheduleComparisonResult,
  ScheduleComparisonResultSchema,
  ScheduleSummary,
  ScheduleSummarySchema,
  ScheduleVersionSummary,
  ScheduleVersionSummarySchema,
  SimulationFrame,
  SimulationFrameSchema,
} from "@buildmind/schema";
import { z } from "zod";

export interface ApiErrorPayload {
  code: string;
  message: string;
  requestId?: string | null;
  details?: Record<string, unknown>;
}

export class BuildMindApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly requestId: string | null;
  public readonly details: Record<string, unknown>;

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message);
    this.name = "BuildMindApiError";
    this.status = status;
    this.code = payload.code;
    this.requestId = payload.requestId ?? null;
    this.details = payload.details ?? {};
  }
}

export interface BuildMindApi {
  getHealth(): Promise<HealthResponse>;
  getReady(): Promise<HealthResponse>;
  listProjects(): Promise<ProjectSummary[]>;
  createProject(input: CreateProjectRequest): Promise<ProjectResponse>;
  getProject(projectId: string): Promise<ProjectResponse>;
  getDerivedGeometry(projectId: string): Promise<DerivedGeometryResponse>;
  get3DGeometry(projectId: string): Promise<Geometry3DResponse>;
  listMaterials(projectId: string): Promise<MaterialDefinition[]>;
  executeCommand(projectId: string, command: CommandRequest): Promise<CommandExecutionResponse>;
  listHistory(projectId: string): Promise<CommandHistoryEntry[]>;
  createPreview(projectId: string, input: CreatePreviewRequest): Promise<PreviewResponse>;
  listPreviews(projectId: string): Promise<PreviewResponse[]>;
  approvePreview(
    projectId: string,
    previewId: string,
    input: { expectedBaseRevision: number; proposalHash: string; commandId?: string }
  ): Promise<ApprovePreviewResponse>;
  rejectPreview(projectId: string, previewId: string, reason?: string): Promise<PreviewResponse>;

  // Phase 3: Quantities, BOQ, Materials/Rates, Costing & Exports
  getQuantities(projectId: string): Promise<QuantityAndBOQResponse>;
  calculateQuantities(
    projectId: string,
    config?: Partial<MeasurementConfig>
  ): Promise<QuantityAndBOQResponse>;
  listMaterialSpecs(): Promise<MaterialSpecification[]>;
  listRateCatalogs(): Promise<RateCatalog[]>;
  createRateCatalog(input: {
    catalogId?: string;
    name: string;
    city?: string;
    state?: string;
  }): Promise<RateCatalog>;
  listRates(params?: {
    catalogId?: string;
    workCategory?: string;
    city?: string;
    includeInactive?: boolean;
  }): Promise<ConstructionRateRecord[]>;
  createOrVersionRate(input: Record<string, unknown>): Promise<ConstructionRateRecord>;
  previewCsvRates(
    catalogId: string,
    csvText: string
  ): Promise<{ validRows: Record<string, unknown>[]; errors: { row: number; message: string }[] }>;
  commitCsvRates(
    catalogId: string,
    csvText: string
  ): Promise<{ importedCount: number; errorCount: number; errors: { row: number; message: string }[] }>;
  listEstimates(projectId: string): Promise<SavedEstimateSummary[]>;
  calculateOrSaveEstimate(
    projectId: string,
    input: {
      rateCatalogId?: string;
      scenario?: EstimateScenario;
      adjustments?: Record<string, unknown>;
      explicitRateOverrides?: Record<string, string>;
      save?: boolean;
      notes?: string;
      expectedRevision?: number;
    }
  ): Promise<CostEstimateResult>;
  compareEstimates(
    projectId: string,
    input: {
      baselineEstimateId?: string;
      scenarioEstimateId?: string;
      baselineScenario?: EstimateScenario;
      targetScenario?: EstimateScenario;
      rateCatalogId?: string;
    }
  ): Promise<ScenarioComparisonResult>;
  createExport(
    projectId: string,
    input: {
      exportFormat:
        | "json"
        | "xlsx"
        | "pdf"
        | "dxf"
        | "ifc"
        | "schedule_xlsx"
        | "schedule_pdf"
        | "schedule_csv"
        | "schedule_json";
      estimateId?: string;
      scheduleId?: string;
      levelId?: string;
      rateCatalogId?: string;
      scenario?: EstimateScenario;
    }
  ): Promise<ExportJob>;
  listExports(projectId: string): Promise<ExportJob[]>;
  getExportDownloadUrl(projectId: string, exportId: string): string;

  // Phase 4: 4D Scheduling, CPM, Resources, Simulation, Cash Flow, S-Curves, EVM & Progress
  listCalendars(): Promise<ConstructionCalendar[]>;
  listProductivityRecords(): Promise<ProductivityRecord[]>;
  listSchedules(projectId: string): Promise<ScheduleSummary[]>;
  createSchedule(
    projectId: string,
    input: {
      name: string;
      startDate: string;
      targetFinishDate?: string;
      calendarId?: string;
      sourceEstimateVersionId?: string;
    }
  ): Promise<ScheduleBundleResponse>;
  getSchedule(projectId: string, scheduleId: string): Promise<ScheduleBundleResponse>;
  executeScheduleCommand(
    projectId: string,
    scheduleId: string,
    input: { commandType: string; payload: Record<string, unknown>; expectedRevision: number }
  ): Promise<ScheduleBundleResponse>;
  previewGenerateActivities(
    projectId: string,
    scheduleId: string,
    input: { includeNonModelledTemplates: boolean; estimateVersionId?: string }
  ): Promise<GeneratedSchedulePreview>;
  approveGenerateActivities(
    projectId: string,
    scheduleId: string,
    input: { expectedRevision: number; preview: GeneratedSchedulePreview }
  ): Promise<ScheduleBundleResponse>;
  calculateSchedule(projectId: string, scheduleId: string): Promise<CPMCalculationResult>;
  listScheduleVersions(projectId: string, scheduleId: string): Promise<ScheduleVersionSummary[]>;
  saveScheduleBaseline(
    projectId: string,
    scheduleId: string,
    input: { snapshotKind?: "baseline" | "revised" | "archived"; notes?: string }
  ): Promise<ScheduleVersionSummary>;
  compareSchedules(
    projectId: string,
    scheduleId: string,
    input: { baselineVersionId?: string; targetVersionId?: string }
  ): Promise<ScheduleComparisonResult>;
  evaluateWhatIf(
    projectId: string,
    scheduleId: string,
    input: {
      newStartDate?: string;
      calendarId?: string;
      crewMultiplier?: number;
      delayActivityId?: string;
      delayDays?: number;
    }
  ): Promise<{ previewCpm: CPMCalculationResult; comparison: ScheduleComparisonResult }>;
  getSimulationFrame(
    projectId: string,
    scheduleId: string,
    params: { queryDate?: string; mode: "baseline" | "current" | "actual" }
  ): Promise<SimulationFrame>;
  getResourceDemand(projectId: string, scheduleId: string): Promise<ResourceDemandReport>;
  getCashFlow(
    projectId: string,
    scheduleId: string,
    granularity?: "daily" | "weekly" | "monthly"
  ): Promise<CashFlowReport>;
  getSCurve(
    projectId: string,
    scheduleId: string,
    granularity?: "daily" | "weekly" | "monthly"
  ): Promise<SCurveReport>;
  getEarnedValue(
    projectId: string,
    scheduleId: string,
    statusDate?: string
  ): Promise<EarnedValueReport>;
  recordProgress(
    projectId: string,
    scheduleId: string,
    input: Record<string, unknown>
  ): Promise<ProgressRecord>;
  listProgress(projectId: string, scheduleId: string): Promise<ProgressRecord[]>;
}

export class HttpBuildMindApi implements BuildMindApi {
  private readonly baseUrl: string;

  constructor(baseUrl = "/api/v1") {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
  }

  private async request<T>(
    path: string,
    schema: z.ZodType<T, z.ZodTypeDef, unknown>,
    init?: RequestInit
  ): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
    const text = await response.text();
    const json = text ? (JSON.parse(text) as unknown) : null;

    if (!response.ok) {
      const errObj =
        json && typeof json === "object" && "error" in json
          ? (json as { error: ApiErrorPayload }).error
          : {
              code: `HTTP_${response.status}`,
              message: response.statusText || "Request failed",
            };
      throw new BuildMindApiError(response.status, errObj);
    }

    return schema.parse(json);
  }

  getHealth(): Promise<HealthResponse> {
    return this.request("/health", HealthResponseSchema);
  }

  getReady(): Promise<HealthResponse> {
    return this.request("/ready", HealthResponseSchema);
  }

  listProjects(): Promise<ProjectSummary[]> {
    return this.request("/projects", z.array(ProjectSummarySchema));
  }

  createProject(input: CreateProjectRequest): Promise<ProjectResponse> {
    return this.request("/projects", ProjectResponseSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  getProject(projectId: string): Promise<ProjectResponse> {
    return this.request(`/projects/${projectId}`, ProjectResponseSchema);
  }

  getDerivedGeometry(projectId: string): Promise<DerivedGeometryResponse> {
    return this.request(`/projects/${projectId}/geometry`, DerivedGeometryResponseSchema);
  }

  get3DGeometry(projectId: string): Promise<Geometry3DResponse> {
    return this.request(`/projects/${projectId}/geometry/3d`, Geometry3DResponseSchema);
  }

  listMaterials(projectId: string): Promise<MaterialDefinition[]> {
    return this.request(`/projects/${projectId}/materials`, z.array(MaterialDefinitionSchema));
  }

  executeCommand(projectId: string, command: CommandRequest): Promise<CommandExecutionResponse> {
    return this.request(`/projects/${projectId}/commands`, CommandExecutionResponseSchema, {
      method: "POST",
      body: JSON.stringify(command),
    });
  }

  listHistory(projectId: string): Promise<CommandHistoryEntry[]> {
    return this.request(`/projects/${projectId}/history`, z.array(CommandHistoryEntrySchema));
  }

  createPreview(projectId: string, input: CreatePreviewRequest): Promise<PreviewResponse> {
    return this.request(`/projects/${projectId}/previews`, PreviewResponseSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  listPreviews(projectId: string): Promise<PreviewResponse[]> {
    return this.request(`/projects/${projectId}/previews`, z.array(PreviewResponseSchema));
  }

  approvePreview(
    projectId: string,
    previewId: string,
    input: { expectedBaseRevision: number; proposalHash: string; commandId?: string }
  ): Promise<ApprovePreviewResponse> {
    return this.request(
      `/projects/${projectId}/previews/${previewId}/approve`,
      ApprovePreviewResponseSchema,
      {
        method: "POST",
        body: JSON.stringify(input),
      }
    );
  }

  rejectPreview(
    projectId: string,
    previewId: string,
    reason = "Rejected by user"
  ): Promise<PreviewResponse> {
    const q = encodeURIComponent(reason);
    return this.request(`/projects/${projectId}/previews/${previewId}?reason=${q}`, PreviewResponseSchema, {
      method: "DELETE",
    });
  }

  getQuantities(projectId: string): Promise<QuantityAndBOQResponse> {
    return this.request(`/projects/${projectId}/quantities`, QuantityAndBOQResponseSchema);
  }

  calculateQuantities(
    projectId: string,
    config?: Partial<MeasurementConfig>
  ): Promise<QuantityAndBOQResponse> {
    return this.request(`/projects/${projectId}/quantities/calculate`, QuantityAndBOQResponseSchema, {
      method: "POST",
      body: JSON.stringify({ config: config ?? null, forceRecalculate: true }),
    });
  }

  listMaterialSpecs(): Promise<MaterialSpecification[]> {
    return this.request("/materials", z.array(MaterialSpecificationSchema));
  }

  listRateCatalogs(): Promise<RateCatalog[]> {
    return this.request("/rate-catalogs", z.array(RateCatalogSchema));
  }

  createRateCatalog(input: {
    catalogId?: string;
    name: string;
    city?: string;
    state?: string;
  }): Promise<RateCatalog> {
    return this.request("/rate-catalogs", RateCatalogSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  listRates(params?: {
    catalogId?: string;
    workCategory?: string;
    city?: string;
    includeInactive?: boolean;
  }): Promise<ConstructionRateRecord[]> {
    const sp = new URLSearchParams();
    if (params?.catalogId) sp.set("catalogId", params.catalogId);
    if (params?.workCategory) sp.set("workCategory", params.workCategory);
    if (params?.city) sp.set("city", params.city);
    if (params?.includeInactive) sp.set("includeInactive", "true");
    const qs = sp.toString();
    return this.request(`/rates${qs ? `?${qs}` : ""}`, z.array(ConstructionRateRecordSchema));
  }

  createOrVersionRate(input: Record<string, unknown>): Promise<ConstructionRateRecord> {
    return this.request("/rates", ConstructionRateRecordSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  previewCsvRates(
    catalogId: string,
    csvText: string
  ): Promise<{ validRows: Record<string, unknown>[]; errors: { row: number; message: string }[] }> {
    return this.request("/rates/import/preview", CsvImportPreviewSchema, {
      method: "POST",
      body: JSON.stringify({ catalogId, csvText }),
    });
  }

  commitCsvRates(
    catalogId: string,
    csvText: string
  ): Promise<{ importedCount: number; errorCount: number; errors: { row: number; message: string }[] }> {
    return this.request(
      "/rates/import/commit",
      z.object({
        importedCount: z.number(),
        errorCount: z.number(),
        errors: z.array(z.object({ row: z.number(), message: z.string() })),
      }),
      {
        method: "POST",
        body: JSON.stringify({ catalogId, csvText }),
      }
    );
  }

  listEstimates(projectId: string): Promise<SavedEstimateSummary[]> {
    return this.request(`/projects/${projectId}/estimates`, z.array(SavedEstimateSummarySchema));
  }

  calculateOrSaveEstimate(
    projectId: string,
    input: {
      rateCatalogId?: string;
      scenario?: EstimateScenario;
      adjustments?: Record<string, unknown>;
      explicitRateOverrides?: Record<string, string>;
      save?: boolean;
      notes?: string;
      expectedRevision?: number;
    }
  ): Promise<CostEstimateResult> {
    return this.request(`/projects/${projectId}/estimates`, CostEstimateResultSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  compareEstimates(
    projectId: string,
    input: {
      baselineEstimateId?: string;
      scenarioEstimateId?: string;
      baselineScenario?: EstimateScenario;
      targetScenario?: EstimateScenario;
      rateCatalogId?: string;
    }
  ): Promise<ScenarioComparisonResult> {
    return this.request(`/projects/${projectId}/estimates/compare`, ScenarioComparisonResultSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  createExport(
    projectId: string,
    input: {
      exportFormat:
        | "json"
        | "xlsx"
        | "pdf"
        | "dxf"
        | "ifc"
        | "schedule_xlsx"
        | "schedule_pdf"
        | "schedule_csv"
        | "schedule_json";
      estimateId?: string;
      scheduleId?: string;
      levelId?: string;
      rateCatalogId?: string;
      scenario?: EstimateScenario;
    }
  ): Promise<ExportJob> {
    return this.request(`/projects/${projectId}/exports`, ExportJobSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  listExports(projectId: string): Promise<ExportJob[]> {
    return this.request(`/projects/${projectId}/exports`, z.array(ExportJobSchema));
  }

  getExportDownloadUrl(projectId: string, exportId: string): string {
    return `${this.baseUrl}/projects/${projectId}/exports/${exportId}/download`;
  }

  listCalendars(): Promise<ConstructionCalendar[]> {
    return this.request("/calendars", z.array(ConstructionCalendarSchema));
  }

  listProductivityRecords(): Promise<ProductivityRecord[]> {
    return this.request("/productivity-records", z.array(ProductivityRecordSchema));
  }

  listSchedules(projectId: string): Promise<ScheduleSummary[]> {
    return this.request(`/projects/${projectId}/schedules`, z.array(ScheduleSummarySchema));
  }

  createSchedule(
    projectId: string,
    input: {
      name: string;
      startDate: string;
      targetFinishDate?: string;
      calendarId?: string;
      sourceEstimateVersionId?: string;
    }
  ): Promise<ScheduleBundleResponse> {
    return this.request(`/projects/${projectId}/schedules`, ScheduleBundleResponseSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  getSchedule(projectId: string, scheduleId: string): Promise<ScheduleBundleResponse> {
    return this.request(`/projects/${projectId}/schedules/${scheduleId}`, ScheduleBundleResponseSchema);
  }

  executeScheduleCommand(
    projectId: string,
    scheduleId: string,
    input: { commandType: string; payload: Record<string, unknown>; expectedRevision: number }
  ): Promise<ScheduleBundleResponse> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/commands`,
      ScheduleBundleResponseSchema,
      { method: "POST", body: JSON.stringify(input) }
    );
  }

  previewGenerateActivities(
    projectId: string,
    scheduleId: string,
    input: { includeNonModelledTemplates: boolean; estimateVersionId?: string }
  ): Promise<GeneratedSchedulePreview> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/generate/preview`,
      GeneratedSchedulePreviewSchema,
      { method: "POST", body: JSON.stringify(input) }
    );
  }

  approveGenerateActivities(
    projectId: string,
    scheduleId: string,
    input: { expectedRevision: number; preview: GeneratedSchedulePreview }
  ): Promise<ScheduleBundleResponse> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/generate/approve`,
      ScheduleBundleResponseSchema,
      { method: "POST", body: JSON.stringify(input) }
    );
  }

  calculateSchedule(projectId: string, scheduleId: string): Promise<CPMCalculationResult> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/calculate`,
      CPMCalculationResultSchema,
      { method: "POST" }
    );
  }

  listScheduleVersions(projectId: string, scheduleId: string): Promise<ScheduleVersionSummary[]> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/versions`,
      z.array(ScheduleVersionSummarySchema)
    );
  }

  saveScheduleBaseline(
    projectId: string,
    scheduleId: string,
    input: { snapshotKind?: "baseline" | "revised" | "archived"; notes?: string }
  ): Promise<ScheduleVersionSummary> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/baselines`,
      ScheduleVersionSummarySchema,
      { method: "POST", body: JSON.stringify(input) }
    );
  }

  compareSchedules(
    projectId: string,
    scheduleId: string,
    input: { baselineVersionId?: string; targetVersionId?: string }
  ): Promise<ScheduleComparisonResult> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/compare`,
      ScheduleComparisonResultSchema,
      { method: "POST", body: JSON.stringify(input) }
    );
  }

  evaluateWhatIf(
    projectId: string,
    scheduleId: string,
    input: {
      newStartDate?: string;
      calendarId?: string;
      crewMultiplier?: number;
      delayActivityId?: string;
      delayDays?: number;
    }
  ): Promise<{ previewCpm: CPMCalculationResult; comparison: ScheduleComparisonResult }> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/what-if`,
      z.object({
        previewCpm: CPMCalculationResultSchema,
        comparison: ScheduleComparisonResultSchema,
      }),
      { method: "POST", body: JSON.stringify(input) }
    );
  }

  getSimulationFrame(
    projectId: string,
    scheduleId: string,
    params: { queryDate?: string; mode: "baseline" | "current" | "actual" }
  ): Promise<SimulationFrame> {
    const qs = new URLSearchParams({ mode: params.mode });
    if (params.queryDate) qs.set("queryDate", params.queryDate);
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/simulation?${qs.toString()}`,
      SimulationFrameSchema
    );
  }

  getResourceDemand(projectId: string, scheduleId: string): Promise<ResourceDemandReport> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/resources`,
      ResourceDemandReportSchema
    );
  }

  getCashFlow(
    projectId: string,
    scheduleId: string,
    granularity: "daily" | "weekly" | "monthly" = "monthly"
  ): Promise<CashFlowReport> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/cashflow?granularity=${granularity}`,
      CashFlowReportSchema
    );
  }

  getSCurve(
    projectId: string,
    scheduleId: string,
    granularity: "daily" | "weekly" | "monthly" = "monthly"
  ): Promise<SCurveReport> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/s-curve?granularity=${granularity}`,
      SCurveReportSchema
    );
  }

  getEarnedValue(
    projectId: string,
    scheduleId: string,
    statusDate?: string
  ): Promise<EarnedValueReport> {
    const qs = statusDate ? `?statusDate=${encodeURIComponent(statusDate)}` : "";
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/earned-value${qs}`,
      EarnedValueReportSchema
    );
  }

  recordProgress(
    projectId: string,
    scheduleId: string,
    input: Record<string, unknown>
  ): Promise<ProgressRecord> {
    return this.request(`/projects/${projectId}/schedules/${scheduleId}/progress`, ProgressRecordSchema, {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  listProgress(projectId: string, scheduleId: string): Promise<ProgressRecord[]> {
    return this.request(
      `/projects/${projectId}/schedules/${scheduleId}/progress`,
      z.array(ProgressRecordSchema)
    );
  }
}

export const defaultApi = new HttpBuildMindApi("/api/v1");
