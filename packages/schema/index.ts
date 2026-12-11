import { z } from "zod";

export const SCHEMA_VERSION = "1.0.0" as const;

export const finiteNumber = (min?: number, max?: number) => {
  let schema = z.number().finite();
  if (min !== undefined) schema = schema.min(min);
  if (max !== undefined) schema = schema.max(max);
  return schema;
};

export const LengthDisplayUnitSchema = z.enum(["m", "cm", "mm", "ft", "in"]);
export const AreaDisplayUnitSchema = z.enum(["sqm", "sqft"]);
export const VolumeDisplayUnitSchema = z.enum(["cum", "cuft"]);
export const BuildingTypeSchema = z.enum(["residential", "commercial", "mixed", "institutional"]);
export const EstimateScenarioSchema = z.enum(["economy", "standard", "premium", "custom"]);
export const OpeningKindSchema = z.enum(["door", "window", "opening"]);
export const SwingDirectionSchema = z.enum([
  "left_in",
  "right_in",
  "left_out",
  "right_out",
  "sliding",
  "none",
]);
export const MaterialCategorySchema = z.enum([
  "masonry",
  "concrete",
  "timber",
  "metal",
  "glazing",
  "finish",
  "stone",
  "other",
]);
export const ColumnShapeSchema = z.enum(["rectangular", "circular"]);
export const SlabSourceSchema = z.enum(["manual", "room_derived"]);

export const Point2DSchema = z
  .object({
    x: finiteNumber(-100000, 100000),
    y: finiteNumber(-100000, 100000),
  })
  .strict();

export const ProjectMetadataSchema = z
  .object({
    name: z.string().min(1).max(200),
    description: z.string().max(2000).default(""),
    buildingType: BuildingTypeSchema.default("residential"),
    clientName: z.string().max(200).default(""),
    author: z.string().max(200).default(""),
  })
  .strict();

export const UnitConfigSchema = z
  .object({
    internalLengthUnit: z.literal("m").default("m"),
    lengthDisplayUnit: LengthDisplayUnitSchema.default("m"),
    areaDisplayUnit: AreaDisplayUnitSchema.default("sqm"),
    volumeDisplayUnit: VolumeDisplayUnitSchema.default("cum"),
  })
  .strict();

export const RegionConfigSchema = z
  .object({
    country: z.string().min(1).max(100).default("India"),
    state: z.string().min(1).max(100).default("Maharashtra"),
    city: z.string().min(1).max(100).default("Kolhapur"),
    currency: z.literal("INR").default("INR"),
    timezone: z.string().min(1).max(64).default("Asia/Kolkata"),
  })
  .strict();

export const SiteConfigSchema = z
  .object({
    plotWidthM: finiteNumber(1, 10000).default(9.144),
    plotDepthM: finiteNumber(1, 10000).default(12.192),
    northAngleDeg: finiteNumber(0, 359.9999).default(0),
    coordinateSystem: z.literal("local_cartesian_meters").default("local_cartesian_meters"),
  })
  .strict();

export const LevelSchema = z
  .object({
    id: z.string().min(1).max(64),
    name: z.string().min(1).max(100),
    elevationM: finiteNumber(-100, 500).default(0),
    floorToFloorHeightM: finiteNumber(1.5, 20).default(3),
    orderIndex: z.number().int().min(-20).max(200).default(0),
  })
  .strict();

export const MaterialDefinitionSchema = z
  .object({
    id: z.string().min(1).max(64),
    name: z.string().min(1).max(120),
    category: MaterialCategorySchema,
    defaultThicknessM: z.number().finite().positive().max(5).nullable().optional(),
    colorHex: z.string().regex(/^#[0-9A-Fa-f]{6}$/).default("#cbd5e1"),
    roughness: finiteNumber(0, 1).default(0.8),
    metalness: finiteNumber(0, 1).default(0.05),
    opacity: finiteNumber(0.05, 1).default(1.0),
    textureHint: z.string().max(64).nullable().optional(),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const WallElementSchema = z
  .object({
    id: z.string().min(1).max(64),
    type: z.literal("wall").default("wall"),
    levelId: z.string().min(1).max(64),
    start: Point2DSchema,
    end: Point2DSchema,
    thicknessM: finiteNumber(0.05, 2.0).default(0.23),
    heightM: finiteNumber(0.5, 20.0).default(3.0),
    materialId: z.string().min(1).max(64).default("mat-brick-masonry"),
    isExternal: z.boolean().default(true),
    locked: z.boolean().default(false),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const OpeningElementSchema = z
  .object({
    id: z.string().min(1).max(64),
    type: OpeningKindSchema,
    levelId: z.string().min(1).max(64),
    hostWallId: z.string().min(1).max(64),
    offsetAlongWallM: finiteNumber(0, 10000),
    widthM: finiteNumber(0.2, 12.0),
    heightM: finiteNumber(0.2, 10.0),
    sillHeightM: finiteNumber(0, 15.0).default(0),
    swingDirection: SwingDirectionSchema.default("left_in"),
    leafCount: z.union([z.literal(1), z.literal(2)]).default(1),
    frameThicknessM: finiteNumber(0.01, 0.25).default(0.05),
    materialId: z.string().min(1).max(64).default("mat-timber-door"),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const RoomElementSchema = z
  .object({
    id: z.string().min(1).max(64),
    type: z.literal("room").default("room"),
    levelId: z.string().min(1).max(64),
    name: z.string().min(1).max(100),
    polygon: z.array(Point2DSchema).min(3),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const SlabElementSchema = z
  .object({
    id: z.string().min(1).max(64),
    type: z.literal("slab").default("slab"),
    levelId: z.string().min(1).max(64),
    polygon: z.array(Point2DSchema).min(3),
    thicknessM: finiteNumber(0.05, 2.0).default(0.15),
    elevationOffsetM: finiteNumber(-10, 20).default(0),
    materialId: z.string().min(1).max(64).default("mat-rcc-m25"),
    source: SlabSourceSchema.default("manual"),
    associatedRoomId: z.string().min(1).max(64).nullable().optional(),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const ColumnElementSchema = z
  .object({
    id: z.string().min(1).max(64),
    type: z.literal("column").default("column"),
    levelId: z.string().min(1).max(64),
    position: Point2DSchema,
    shape: ColumnShapeSchema.default("rectangular"),
    widthM: finiteNumber(0.1, 3.0).default(0.3),
    depthM: finiteNumber(0.1, 3.0).default(0.3),
    diameterM: finiteNumber(0.1, 3.0).nullable().optional(),
    heightM: finiteNumber(0.5, 20.0).default(3.0),
    rotationDeg: finiteNumber(-360, 360).default(0),
    materialId: z.string().min(1).max(64).default("mat-rcc-m25"),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const BeamElementSchema = z
  .object({
    id: z.string().min(1).max(64),
    type: z.literal("beam").default("beam"),
    levelId: z.string().min(1).max(64),
    start: Point2DSchema,
    end: Point2DSchema,
    widthM: finiteNumber(0.1, 2.0).default(0.23),
    depthM: finiteNumber(0.1, 3.0).default(0.45),
    elevationM: finiteNumber(0.5, 20.0).default(3.0),
    materialId: z.string().min(1).max(64).default("mat-rcc-m25"),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const StairElementSchema = z
  .object({
    id: z.string().min(1).max(64),
    type: z.literal("stair").default("stair"),
    levelId: z.string().min(1).max(64),
    destinationLevelId: z.string().min(1).max(64).nullable().optional(),
    start: Point2DSchema,
    directionDeg: finiteNumber(-360, 360).default(0),
    widthM: finiteNumber(0.6, 5.0).default(1.0),
    totalRiseM: finiteNumber(0.5, 10.0).default(3.0),
    riserCount: z.number().int().min(2).max(50).default(16),
    treadDepthM: finiteNumber(0.15, 0.6).default(0.25),
    landingLengthM: finiteNumber(0, 5.0).default(0),
    materialId: z.string().min(1).max(64).default("mat-rcc-m25"),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const ProjectElementsSchema = z
  .object({
    walls: z.array(WallElementSchema).default([]),
    openings: z.array(OpeningElementSchema).default([]),
    rooms: z.array(RoomElementSchema).default([]),
    columns: z.array(ColumnElementSchema).default([]),
    beams: z.array(BeamElementSchema).default([]),
    slabs: z.array(SlabElementSchema).default([]),
    stairs: z.array(StairElementSchema).default([]),
    roofs: z.array(z.record(z.unknown())).default([]),
    dimensions: z.array(z.record(z.unknown())).default([]),
    annotations: z.array(z.record(z.unknown())).default([]),
    draftingEntities: z.array(z.record(z.unknown())).default([]),
  })
  .strict();

export const PlanningParamsSchema = z
  .object({
    targetBudgetInrPaise: z.number().int().min(0).nullable().default(null),
    estimateScenario: EstimateScenarioSchema.default("standard"),
  })
  .strict();

export const ProjectModelSchema = z
  .object({
    schemaVersion: z.literal(SCHEMA_VERSION),
    revision: z.number().int().min(0),
    projectId: z.string().uuid(),
    createdAt: z.string().datetime({ offset: true }),
    updatedAt: z.string().datetime({ offset: true }),
    metadata: ProjectMetadataSchema,
    units: UnitConfigSchema,
    region: RegionConfigSchema,
    site: SiteConfigSchema,
    levels: z.array(LevelSchema).min(1),
    materials: z.array(MaterialDefinitionSchema).default([]),
    elements: ProjectElementsSchema,
    planningParams: PlanningParamsSchema,
    extensions: z.record(z.unknown()).default({}),
  })
  .strict()
  .superRefine((model, ctx) => {
    const ids = new Set<string>();
    for (const lvl of model.levels) {
      if (ids.has(lvl.id)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: `Duplicate level id '${lvl.id}'.`,
          path: ["levels"],
        });
      }
      ids.add(lvl.id);
    }
  });

export const CommandSourceSchema = z.enum([
  "user_ui",
  "api_client",
  "ai_proposal",
  "import",
  "system",
]);
export const ClientCommandSourceSchema = z.enum(["user_ui", "api_client", "import"]);
export const CommandTypeSchema = z.enum([
  "AddWall",
  "MoveWall",
  "UpdateWallProperties",
  "AddOpening",
  "UpdateOpening",
  "DeleteElement",
  "AddSlab",
  "UpdateSlab",
  "AddColumn",
  "UpdateColumn",
  "AddBeam",
  "UpdateBeam",
  "AddStair",
  "UpdateStair",
  "AddMaterial",
  "UpdateMaterial",
  "AssignMaterial",
  "AddLevel",
  "UpdateLevel",
  "DeleteLevel",
  "UpdateRoomMetadata",
  "UpdateProjectSettings",
  "BatchCommand",
  "Undo",
  "Redo",
]);

export const AddWallPayloadSchema = z
  .object({
    wallId: z.string().min(1).max(64).nullable().optional(),
    levelId: z.string().min(1).max(64).default("level-ground"),
    start: Point2DSchema,
    end: Point2DSchema,
    thicknessM: finiteNumber(0.05, 2.0).default(0.23),
    heightM: finiteNumber(0.5, 20.0).default(3.0),
    materialId: z.string().min(1).max(64).default("mat-brick-masonry"),
    isExternal: z.boolean().default(true),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const MoveWallPayloadSchema = z
  .object({
    wallId: z.string().min(1).max(64),
    start: Point2DSchema,
    end: Point2DSchema,
  })
  .strict();

export const AddOpeningPayloadSchema = z
  .object({
    openingId: z.string().min(1).max(64).nullable().optional(),
    openingType: OpeningKindSchema.default("door"),
    levelId: z.string().min(1).max(64).default("level-ground"),
    hostWallId: z.string().min(1).max(64),
    offsetAlongWallM: finiteNumber(0, 10000),
    widthM: finiteNumber(0.2, 12.0),
    heightM: finiteNumber(0.2, 10.0),
    sillHeightM: finiteNumber(0, 15.0).default(0),
    swingDirection: SwingDirectionSchema.default("left_in"),
    leafCount: z.union([z.literal(1), z.literal(2)]).default(1),
    frameThicknessM: finiteNumber(0.01, 0.25).default(0.05),
    materialId: z.string().min(1).max(64).default("mat-timber-door"),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const DeleteElementPayloadSchema = z
  .object({
    elementId: z.string().min(1).max(64),
    elementType: z.enum(["wall", "opening", "slab", "column", "beam", "stair"]).nullable().optional(),
    cascadeHostedOpenings: z.boolean().default(true),
  })
  .strict();

export const CommandRequestSchema = z
  .object({
    commandId: z.string().uuid(),
    commandType: CommandTypeSchema,
    payload: z.record(z.unknown()),
    expectedRevision: z.number().int().min(0),
    source: ClientCommandSourceSchema.default("user_ui"),
    timestamp: z.string().datetime({ offset: true }).nullable().optional(),
    metadata: z.record(z.unknown()).default({}),
  })
  .strict();

export const ValidationReportSchema = z.object({
  valid: z.boolean(),
  errorCount: z.number().int().min(0),
  warningCount: z.number().int().min(0),
  issues: z
    .array(
      z.object({
        code: z.string(),
        severity: z.string(),
        message: z.string(),
        elementId: z.string().nullable().optional(),
        elementType: z.string().nullable().optional(),
        details: z.record(z.unknown()).default({}),
      })
    )
    .default([]),
});

export const CommandExecutionResponseSchema = z.object({
  commandId: z.string().uuid(),
  projectId: z.string().uuid(),
  commandType: z.string(),
  baseRevision: z.number().int().min(0),
  resultingRevision: z.number().int().min(0),
  idempotentReplay: z.boolean(),
  actorId: z.string(),
  source: CommandSourceSchema,
  affectedElementIds: z.array(z.string()),
  canUndo: z.boolean(),
  canRedo: z.boolean(),
  validation: ValidationReportSchema,
  project: ProjectModelSchema,
  executedAt: z.string(),
});

export const CommandHistoryEntrySchema = z.object({
  id: z.string().uuid(),
  commandId: z.string().uuid(),
  projectId: z.string().uuid(),
  commandType: z.string(),
  payload: z.record(z.unknown()),
  baseRevision: z.number().int().min(0),
  resultingRevision: z.number().int().min(0),
  actorId: z.string(),
  source: CommandSourceSchema,
  status: z.string(),
  metadata: z.record(z.unknown()),
  createdAt: z.string(),
});

export const CreateProjectRequestSchema = z
  .object({
    name: z.string().min(1).max(200),
    description: z.string().max(2000).default(""),
    buildingType: BuildingTypeSchema.default("residential"),
    author: z.string().max(200).default(""),
    plotWidthM: finiteNumber(1, 10000).default(9.144),
    plotDepthM: finiteNumber(1, 10000).default(12.192),
    lengthDisplayUnit: LengthDisplayUnitSchema.default("m"),
    targetBudgetInrPaise: z.number().int().min(0).nullable().default(null),
  })
  .strict();

export const ProjectSummarySchema = z.object({
  projectId: z.string().uuid(),
  name: z.string(),
  description: z.string(),
  buildingType: BuildingTypeSchema,
  city: z.string(),
  state: z.string(),
  country: z.string(),
  revision: z.number().int().min(0),
  schemaVersion: z.string(),
  wallCount: z.number().int().min(0),
  openingCount: z.number().int().min(0),
  createdAt: z.string(),
  updatedAt: z.string(),
});

export const ProjectResponseSchema = z.object({
  project: ProjectModelSchema,
  canUndo: z.boolean(),
  canRedo: z.boolean(),
});

export const CreatePreviewRequestSchema = z
  .object({
    commandType: z.enum([
      "AddWall",
      "MoveWall",
      "UpdateWallProperties",
      "AddOpening",
      "UpdateOpening",
      "DeleteElement",
      "AddSlab",
      "AddColumn",
      "AddBeam",
      "AddStair",
      "BatchCommand",
    ]),
    payload: z.record(z.unknown()),
    baseRevision: z.number().int().min(0),
    source: z.enum(["user_ui", "api_client", "ai_proposal"]).default("ai_proposal"),
    rationale: z.string().max(1000).default(""),
    assumptions: z.array(z.string()).default([]),
    ttlSeconds: z.number().int().min(30).max(86400).default(900),
  })
  .strict();

export const PreviewResponseSchema = z.object({
  previewId: z.string().uuid(),
  projectId: z.string().uuid(),
  baseRevision: z.number().int().min(0),
  commandType: z.string(),
  payload: z.record(z.unknown()),
  proposalHash: z.string(),
  status: z.enum(["pending", "approved", "rejected", "expired"]),
  actorId: z.string(),
  source: z.string(),
  validation: ValidationReportSchema,
  impact: z.object({
    beforeWallCount: z.number().int().min(0),
    afterWallCount: z.number().int().min(0),
    beforeOpeningCount: z.number().int().min(0),
    afterOpeningCount: z.number().int().min(0),
    addedElementIds: z.array(z.string()),
    modifiedElementIds: z.array(z.string()),
    removedElementIds: z.array(z.string()),
    assumptions: z.array(z.string()),
    rationale: z.string(),
  }),
  beforeModel: ProjectModelSchema,
  afterModel: ProjectModelSchema,
  expiresAt: z.string(),
  createdAt: z.string(),
  decidedAt: z.string().nullable().optional(),
  decisionActorId: z.string().nullable().optional(),
  decisionReason: z.string().nullable().optional(),
  appliedCommandId: z.string().uuid().nullable().optional(),
});

export const ApprovePreviewResponseSchema = z.object({
  preview: PreviewResponseSchema,
  execution: CommandExecutionResponseSchema,
});

export const HealthResponseSchema = z.object({
  status: z.string(),
  service: z.string(),
  version: z.string(),
  environment: z.string(),
  database: z.object({
    connected: z.boolean(),
    detail: z.string(),
    dialect: z.string(),
  }),
  timestamp: z.string(),
});

export const DerivedRoomSchema = z.object({
  id: z.string(),
  levelId: z.string(),
  name: z.string(),
  roomType: z.string(),
  polygon: z.array(Point2DSchema),
  clearPolygon: z.array(Point2DSchema),
  centerlineAreaSqm: z.number(),
  centerlinePerimeterM: z.number(),
  clearAreaSqm: z.number(),
  clearPerimeterM: z.number(),
  wallIds: z.array(z.string()),
  metadata: z.record(z.unknown()).default({}),
});

export const LevelTopologySchema = z.object({
  levelId: z.string(),
  nodeCount: z.number().int(),
  junctions: z.array(
    z.object({
      kind: z.string(),
      x: z.number(),
      y: z.number(),
      wallIds: z.array(z.string()),
    })
  ),
  collinearOverlaps: z.array(z.record(z.unknown())).default([]),
  wallFootprints: z.array(
    z.object({
      wallId: z.string(),
      polygon: z.array(Point2DSchema),
    })
  ),
});

export const DerivedGeometryResponseSchema = z.object({
  projectId: z.string().uuid(),
  revision: z.number().int().min(0),
  validation: ValidationReportSchema,
  levels: z.array(
    z.object({
      levelId: z.string(),
      topology: LevelTopologySchema,
      roomDetection: z.object({
        levelId: z.string(),
        rooms: z.array(DerivedRoomSchema),
        grossAreaSqm: z.number(),
        unclosedWallIds: z.array(z.string()),
      }),
    })
  ),
  totalGrossAreaSqm: z.number(),
});

export const WallSegment3DDescriptorSchema = z.object({
  elementId: z.string(),
  subId: z.string(),
  levelId: z.string(),
  materialId: z.string(),
  footprint: z.array(Point2DSchema),
  baseElevationM: z.number(),
  topElevationM: z.number(),
  kind: z.enum(["solid", "spandrel", "header"]),
});

export const Opening3DDescriptorSchema = z.object({
  elementId: z.string(),
  levelId: z.string(),
  hostWallId: z.string(),
  openingType: OpeningKindSchema,
  materialId: z.string(),
  center: Point2DSchema,
  angleRad: z.number(),
  widthM: z.number(),
  heightM: z.number(),
  sillElevationM: z.number(),
  wallThicknessM: z.number(),
  leafCount: z.union([z.literal(1), z.literal(2)]),
  swingDirection: SwingDirectionSchema,
  frameThicknessM: z.number(),
});

export const Slab3DDescriptorSchema = z.object({
  elementId: z.string(),
  levelId: z.string(),
  materialId: z.string(),
  polygon: z.array(Point2DSchema),
  bottomElevationM: z.number(),
  topElevationM: z.number(),
  thicknessM: z.number(),
});

export const Column3DDescriptorSchema = z.object({
  elementId: z.string(),
  levelId: z.string(),
  materialId: z.string(),
  shape: ColumnShapeSchema,
  position: Point2DSchema,
  widthM: z.number(),
  depthM: z.number(),
  diameterM: z.number(),
  baseElevationM: z.number(),
  topElevationM: z.number(),
  rotationDeg: z.number(),
});

export const Beam3DDescriptorSchema = z.object({
  elementId: z.string(),
  levelId: z.string(),
  materialId: z.string(),
  start: Point2DSchema,
  end: Point2DSchema,
  widthM: z.number(),
  depthM: z.number(),
  bottomElevationM: z.number(),
  topElevationM: z.number(),
});

export const StairStepDescriptorSchema = z.object({
  stepIndex: z.number().int().min(0),
  polygon: z.array(Point2DSchema),
  bottomElevationM: z.number(),
  topElevationM: z.number(),
});

export const Stair3DDescriptorSchema = z.object({
  elementId: z.string(),
  levelId: z.string(),
  materialId: z.string(),
  baseElevationM: z.number(),
  totalRiseM: z.number(),
  riserHeightM: z.number(),
  treadDepthM: z.number(),
  totalRunM: z.number(),
  widthM: z.number(),
  steps: z.array(StairStepDescriptorSchema),
  landingPolygon: z.array(Point2DSchema).nullable().optional(),
  landingBottomM: z.number().nullable().optional(),
  landingTopM: z.number().nullable().optional(),
});

export const Geometry3DResponseSchema = z.object({
  projectId: z.string().uuid(),
  revision: z.number().int().min(0),
  geometryEngineVersion: z.string(),
  coordinateConvention: z.string(),
  units: z.literal("m"),
  wallSegments: z.array(WallSegment3DDescriptorSchema),
  openings: z.array(Opening3DDescriptorSchema),
  slabs: z.array(Slab3DDescriptorSchema),
  columns: z.array(Column3DDescriptorSchema),
  beams: z.array(Beam3DDescriptorSchema),
  stairs: z.array(Stair3DDescriptorSchema),
  boundingBox: z.object({
    minX: z.number(),
    minY: z.number(),
    minZ: z.number(),
    maxX: z.number(),
    maxY: z.number(),
    maxZ: z.number(),
  }),
  validation: ValidationReportSchema,
});

// Phase 3 Zod Schemas (Quantity Takeoff, BOQ, Material Specs, Rate Catalog, 5D Costing, Exports)

export const WorkCategorySchema = z.enum([
  "masonry",
  "concrete",
  "doors_windows",
  "flooring",
  "plastering",
  "painting",
  "staircase",
  "roofing",
  "preliminary_steel",
  "allowances",
]);

export const QuantityClassificationSchema = z.enum([
  "measured",
  "derived",
  "assumption",
  "allowance",
  "user_entered",
  "unsupported",
]);

export const OptionalAllowanceConfigSchema = z.object({
  allowanceId: z.string(),
  name: z.string(),
  workCategory: WorkCategorySchema.default("allowances"),
  basisDescription: z.string(),
  quantity: z.number().min(0),
  unit: z.string(),
  defaultRateInr: z.number().nullable().optional(),
  enabled: z.boolean().default(true),
  source: z.string(),
});

export const MeasurementConfigSchema = z.object({
  configId: z.string().default("default-geometric-policy"),
  configVersion: z.string().default("1.0.0"),
  minOpeningDeductionSqm: z.number().min(0).default(0),
  deductPlasterOpenings: z.boolean().default(true),
  clayBrickLengthM: z.number().positive().default(0.19),
  clayBrickWidthM: z.number().positive().default(0.09),
  clayBrickHeightM: z.number().positive().default(0.09),
  mortarJointM: z.number().min(0).default(0.01),
  aacBlockLengthM: z.number().positive().default(0.6),
  aacBlockWidthM: z.number().positive().default(0.2),
  aacBlockHeightM: z.number().positive().default(0.2),
  masonryWastagePct: z.number().min(0).default(5),
  concreteWastagePct: z.number().min(0).default(2),
  flooringTileWidthM: z.number().positive().default(0.6),
  flooringTileLengthM: z.number().positive().default(0.6),
  flooringWastagePct: z.number().min(0).default(7),
  skirtingHeightM: z.number().min(0).default(0.1),
  deductDoorsFromSkirting: z.boolean().default(true),
  plasterCoats: z.number().int().min(1).default(1),
  plasterWastagePct: z.number().min(0).default(3),
  paintCoats: z.number().int().min(1).default(2),
  paintCoverageSqmPerLiter: z.number().positive().default(11),
  paintWastagePct: z.number().min(0).default(5),
  includePreliminarySteelAllowance: z.boolean().default(false),
  steelKgPerCumConcrete: z.number().min(0).default(85),
  includeCeilingFinishWithRooms: z.boolean().default(true),
  concreteOverlapPrecedence: z.literal("column_then_slab_then_beam").default("column_then_slab_then_beam"),
  quantityRoundingDecimals: z.number().int().min(0).max(6).default(4),
  manualOverrides: z.record(z.number()).default({}),
  optionalAllowances: z.array(OptionalAllowanceConfigSchema).default([]),
});

export const MeasurementRuleSchema = z.object({
  ruleId: z.string(),
  name: z.string(),
  description: z.string(),
  version: z.string(),
  category: WorkCategorySchema,
  source: z.string(),
  verificationStatus: z.enum(["geometric_policy", "verified", "user_defined"]),
});

export const QuantityItemSchema = z.object({
  quantityId: z.string(),
  itemCode: z.string(),
  description: z.string(),
  workCategory: WorkCategorySchema,
  materialCategory: z.string(),
  quantity: z.number(),
  rawQuantity: z.number(),
  procurementQuantity: z.number(),
  wastagePct: z.number(),
  unit: z.string(),
  classification: QuantityClassificationSchema,
  calculationMethod: z.string(),
  elementIds: z.array(z.string()),
  levelIds: z.array(z.string()),
  materialId: z.string().nullable().optional(),
  assumptions: z.array(z.string()),
  ruleId: z.string(),
  engineVersion: z.string(),
  validationStatus: z.enum(["valid", "warning", "unsupported"]),
  missingData: z.string().nullable().optional(),
});

export const BOQLineItemSchema = z.object({
  boqLineId: z.string(),
  serialNo: z.number().int(),
  itemCode: z.string(),
  description: z.string(),
  workCategory: WorkCategorySchema,
  materialCategory: z.string(),
  measuredQuantity: z.number(),
  billableQuantity: z.number(),
  unit: z.string(),
  levelId: z.string(),
  levelName: z.string(),
  elementIds: z.array(z.string()),
  materialId: z.string().nullable().optional(),
  measurementRuleId: z.string(),
  calculationMethod: z.string(),
  classification: QuantityClassificationSchema,
  assumptions: z.array(z.string()),
  wastagePct: z.number(),
  isManualOverride: z.boolean(),
  rateId: z.string().nullable().optional(),
  rateStatus: z.enum(["unpriced", "priced", "unit_mismatch"]),
  unitRateInr: z.string().nullable().optional(),
  lineAmountInr: z.string().nullable().optional(),
});

export const QuantitySummarySchema = z.object({
  totalWallLengthM: z.number(),
  grossWallFaceAreaSqm: z.number(),
  netWallFaceAreaSqm: z.number(),
  grossMasonryVolumeCum: z.number(),
  netMasonryVolumeCum: z.number(),
  openingDeductionAreaSqm: z.number(),
  wallFootprintAreaSqm: z.number(),
  clearFloorAreaSqm: z.number(),
  centerlineFloorAreaSqm: z.number(),
  grossFloorAreaSqm: z.number(),
  slabAreaSqm: z.number(),
  ceilingAreaSqm: z.number(),
  skirtingLengthM: z.number(),
  plasterAreaSqm: z.number(),
  paintAreaSqm: z.number(),
  paintLiters: z.number(),
  concreteVolumeCum: z.number(),
  slabConcreteCum: z.number(),
  columnConcreteCum: z.number(),
  beamConcreteCum: z.number(),
  stairConcreteCum: z.number(),
  doorCount: z.number().int(),
  windowCount: z.number().int(),
  genericOpeningCount: z.number().int(),
  doorAreaSqm: z.number(),
  windowAreaSqm: z.number(),
  preliminaryBrickCount: z.number(),
  preliminaryAacBlockCount: z.number(),
  preliminaryTileCount: z.number(),
  preliminarySteelKg: z.number(),
});

export const QuantityAndBOQResponseSchema = z.object({
  runId: z.string(),
  projectId: z.string(),
  projectRevision: z.number().int(),
  schemaVersion: z.string(),
  geometryEngineVersion: z.string(),
  quantityEngineVersion: z.string(),
  measurementConfigVersion: z.string(),
  calculatedAt: z.string(),
  summary: QuantitySummarySchema,
  rulesApplied: z.array(MeasurementRuleSchema),
  quantityItems: z.array(QuantityItemSchema),
  boqLines: z.array(BOQLineItemSchema),
  missingSpecifications: z.array(z.string()),
  unsupportedItems: z.array(z.string()),
  disclaimers: z.array(z.string()),
});

export const MaterialSpecificationSchema = z.object({
  specId: z.string(),
  materialId: z.string(),
  name: z.string(),
  category: z.string(),
  unit: z.string(),
  nominalDimensions: z.string(),
  actualDimensions: z.string(),
  densityKgPerCum: z.number().nullable().optional(),
  coverageRateDesc: z.string().nullable().optional(),
  defaultWastagePct: z.number(),
  manufacturerRef: z.string(),
  sourceName: z.string(),
  verificationStatus: z.enum(["demonstration", "user_verified", "manufacturer_supplied"]),
});

export const RateCatalogSchema = z.object({
  catalogId: z.string(),
  name: z.string(),
  city: z.string(),
  state: z.string(),
  country: z.string(),
  currency: z.string(),
  activeVersion: z.number().int(),
  isDemonstration: z.boolean(),
  createdAt: z.string(),
});

export const ConstructionRateRecordSchema = z.object({
  rateId: z.string(),
  catalogId: z.string(),
  catalogVersion: z.number().int(),
  rateVersion: z.number().int(),
  supersedesRateId: z.string().nullable().optional(),
  itemCode: z.string(),
  description: z.string(),
  workCategory: z.string(),
  materialCategory: z.string(),
  unit: z.string(),
  rateAmountInr: z.string(),
  ratePaise: z.number().int(),
  currency: z.literal("INR"),
  country: z.string(),
  state: z.string(),
  city: z.string(),
  rateKind: z.enum(["material", "labour", "equipment", "composite", "transport", "user_defined"]),
  sourceType: z.enum(["official_schedule", "supplier_quote", "user_entered", "demonstration"]),
  sourceName: z.string(),
  sourceUrl: z.string().nullable().optional(),
  publicationDate: z.string().nullable().optional(),
  effectiveDate: z.string().nullable().optional(),
  retrievalDate: z.string().nullable().optional(),
  verificationStatus: z.enum(["demonstration", "user_verified", "official_verified", "unverified", "outdated"]),
  includesMaterial: z.boolean(),
  includesLabour: z.boolean(),
  includesEquipment: z.boolean(),
  includesTransport: z.boolean(),
  includesTax: z.boolean(),
  includesOverhead: z.boolean(),
  applicableAssumptions: z.array(z.string()),
  active: z.boolean(),
  createdAt: z.string(),
});

export const EstimateLineCostSchema = z.object({
  boqLineId: z.string(),
  itemCode: z.string(),
  description: z.string(),
  workCategory: z.string(),
  materialCategory: z.string(),
  levelId: z.string(),
  levelName: z.string(),
  measuredQuantity: z.number(),
  billableQuantity: z.number(),
  unit: z.string(),
  rateId: z.string().nullable().optional(),
  rateItemCode: z.string().nullable().optional(),
  rateKind: z.string().nullable().optional(),
  rateSourceType: z.string().nullable().optional(),
  rateVerificationStatus: z.string().nullable().optional(),
  rateAmountInr: z.string().nullable().optional(),
  lineAmountInr: z.string(),
  lineAmountPaise: z.number().int(),
  rateStatus: z.enum(["priced", "unpriced", "unit_mismatch"]),
  classification: z.string(),
  notes: z.array(z.string()),
});

export const EstimateCompletenessSchema = z.object({
  status: z.enum([
    "complete_for_modelled_scope",
    "partially_priced",
    "missing_required_data",
    "requires_professional_review",
  ]),
  totalBoqLines: z.number().int(),
  pricedLines: z.number().int(),
  unpricedLines: z.number().int(),
  unitMismatchLines: z.number().int(),
  unsupportedQuantities: z.number().int(),
  measuredScopeCount: z.number().int(),
  allowanceScopeCount: z.number().int(),
  missingScopeNotes: z.array(z.string()),
});

export const CostEstimateResultSchema = z.object({
  estimateId: z.string(),
  projectId: z.string(),
  projectRevision: z.number().int(),
  estimateVersion: z.number().int(),
  quantityRunId: z.string(),
  boqVersion: z.string(),
  rateCatalogId: z.string(),
  rateCatalogVersion: z.number().int(),
  costEngineVersion: z.string(),
  scenario: EstimateScenarioSchema,
  currency: z.literal("INR"),
  createdAt: z.string(),
  materialCostInr: z.string(),
  labourCostInr: z.string(),
  equipmentCostInr: z.string(),
  compositeWorkCostInr: z.string(),
  transportCostInr: z.string(),
  allowanceCostInr: z.string(),
  knownSubtotalInr: z.string(),
  overheadAmountInr: z.string(),
  profitAmountInr: z.string(),
  contingencyAmountInr: z.string(),
  escalationAmountInr: z.string(),
  discountInr: z.string(),
  preTaxTotalInr: z.string(),
  taxAmountInr: z.string(),
  grandTotalInr: z.string(),
  grandTotalPaise: z.number().int(),
  areaDenominatorKind: z.enum(["clear_floor_area", "gross_floor_area", "slab_area"]),
  areaDenominatorSqm: z.number(),
  areaDenominatorSqft: z.number(),
  costPerSqmInr: z.string().nullable().optional(),
  costPerSqftInr: z.string().nullable().optional(),
  completeness: EstimateCompletenessSchema,
  selectedRateIds: z.array(z.string()),
  lineItems: z.array(EstimateLineCostSchema),
  categoryBreakdown: z.record(z.string()),
  floorBreakdown: z.record(z.string()),
  materialBreakdown: z.record(z.string()),
  assumptions: z.array(z.string()),
  disclaimers: z.array(z.string()),
});

export const SavedEstimateSummarySchema = z.object({
  estimateId: z.string(),
  projectId: z.string(),
  projectRevision: z.number().int(),
  estimateVersion: z.number().int(),
  quantityRunId: z.string(),
  rateCatalogId: z.string(),
  rateCatalogVersion: z.number().int(),
  scenario: EstimateScenarioSchema,
  completenessStatus: z.string(),
  grandTotalInr: z.string(),
  grandTotalPaise: z.number().int(),
  notes: z.string(),
  createdBy: z.string(),
  createdAt: z.string(),
  isStaleRevision: z.boolean().optional(),
  currentProjectRevision: z.number().int().optional(),
  result: CostEstimateResultSchema,
});

export const ScenarioComparisonResultSchema = z.object({
  baselineEstimate: CostEstimateResultSchema,
  scenarioEstimate: CostEstimateResultSchema,
  absoluteDiffInr: z.string(),
  percentageDiff: z.number(),
  changedAssumptions: z.array(z.string()),
  affectedCategoryDiffsInr: z.record(z.string()),
});

export const CsvImportPreviewSchema = z.object({
  validRows: z.array(z.record(z.unknown())),
  errors: z.array(z.object({ row: z.number(), message: z.string() })),
});

export const ExportJobSchema = z.object({
  exportId: z.string(),
  projectId: z.string(),
  projectRevision: z.number().int(),
  estimateId: z.string().nullable().optional(),
  exportFormat: z.enum([
    "json",
    "xlsx",
    "pdf",
    "dxf",
    "ifc",
    "schedule_xlsx",
    "schedule_pdf",
    "schedule_csv",
    "schedule_json",
  ]),
  status: z.string(),
  fileName: z.string(),
  mimeType: z.string(),
  byteSize: z.number().int(),
  generationMs: z.number().int(),
  metadata: z.record(z.unknown()),
  errorMessage: z.string().nullable().optional(),
  createdAt: z.string(),
});

// --- Phase 4: Scheduling, WBS, Calendars, CPM, Resources, 4D Simulation, Cash Flow, S-Curve & EVM ---

export const ConstructionCalendarSchema = z.object({
  calendarId: z.string(),
  name: z.string(),
  calendarVersion: z.number().int(),
  timezone: z.string(),
  workingWeekdays: z.array(z.number().int()),
  hoursPerDay: z.number(),
  workStartHour: z.number().int(),
  templateKind: z.enum(["mon_sat", "mon_fri", "continuous", "custom"]),
  holidays: z.array(
    z.object({
      date: z.string(),
      name: z.string(),
      source: z.string(),
      year: z.number().int().nullable().optional(),
    })
  ),
  exceptions: z.array(z.record(z.unknown())).default([]),
  assumptions: z.string(),
});

export const ProductivityRecordSchema = z.object({
  productivityId: z.string(),
  activityCategory: z.string(),
  name: z.string(),
  quantityUnit: z.string(),
  outputPerCrewPerDay: z.number(),
  crewComposition: z.string(),
  region: z.string(),
  source: z.string(),
  sourceReference: z.string(),
  effectiveDate: z.string(),
  verificationStatus: z.enum(["demonstration", "user_verified"]),
  assumptions: z.string(),
});

export const WBSNodeSchema = z.object({
  wbsId: z.string(),
  parentWbsId: z.string().nullable().optional(),
  code: z.string(),
  name: z.string(),
  description: z.string().default(""),
  sortOrder: z.number().int().default(0),
  scopeClassification: z.enum(["measured", "user_defined", "allowance"]).default("measured"),
  linkedLevelIds: z.array(z.string()).default([]),
  linkedElementIds: z.array(z.string()).default([]),
});

export const ScheduleActivitySchema = z.object({
  activityId: z.string(),
  wbsId: z.string(),
  code: z.string(),
  name: z.string(),
  description: z.string().default(""),
  activityType: z.enum(["task", "milestone", "summary", "loe"]),
  category: z.string().default("general"),
  levelId: z.string().nullable().optional(),
  durationDays: z.number(),
  durationUnit: z.literal("working_days"),
  calendarId: z.string(),
  quantity: z.number().nullable().optional(),
  quantityUnit: z.string().nullable().optional(),
  productivityId: z.string().nullable().optional(),
  productivityRate: z.number().nullable().optional(),
  crewCount: z.number(),
  durationSource: z.enum(["quantity_derived", "user_entered", "milestone", "fixed", "allowance"]),
  assignedResourceIds: z.array(z.string()).default([]),
  linkedElementIds: z.array(z.string()).default([]),
  linkedBoqItemIds: z.array(z.string()).default([]),
  bimRole: z.enum(["primary_construction", "finish", "inspection", "procurement", "non_geometric"]),
  constraint: z.object({
    constraintType: z.enum(["asap", "snet", "fnlt", "mso", "mfo"]),
    constraintDate: z.string().nullable().optional(),
  }),
  costProfile: z.enum(["uniform", "front_loaded", "back_loaded", "milestone_end"]),
  sortOrder: z.number().int().default(0),
  notes: z.string().default(""),
  assumptions: z.array(z.string()).default([]),
});

export const ActivityDependencySchema = z.object({
  dependencyId: z.string(),
  predecessorActivityId: z.string(),
  successorActivityId: z.string(),
  relationshipType: z.enum(["FS", "SS", "FF", "SF"]),
  lagDays: z.number(),
  lagCalendarPolicy: z.enum(["successor", "predecessor", "continuous"]),
});

export const CostAllocationRecordSchema = z.object({
  allocationId: z.string(),
  scheduleId: z.string(),
  estimateVersionId: z.string(),
  activityId: z.string(),
  boqItemId: z.string(),
  itemCode: z.string(),
  allocationMethod: z.enum(["quantity", "percentage", "manual", "shared", "allowance"]),
  allocatedQuantity: z.number().nullable().optional(),
  allocationPercentage: z.number(),
  allocatedAmountInr: z.string(),
  allocatedAmountPaise: z.number().int(),
  assumptions: z.string().default(""),
});

export const ProgressRecordSchema = z.object({
  progressId: z.string(),
  activityId: z.string(),
  statusDate: z.string(),
  actualStart: z.string().nullable().optional(),
  actualFinish: z.string().nullable().optional(),
  physicalPercentComplete: z.number(),
  actualQuantity: z.number().nullable().optional(),
  remainingDurationDays: z.number().nullable().optional(),
  actualCostInr: z.string(),
  actualCostPaise: z.number().int(),
  status: z.enum(["not_started", "in_progress", "completed", "on_hold"]),
  notes: z.string().default(""),
  source: z.string(),
  recordedBy: z.string(),
  recordedAt: z.string(),
});

export const PlanningScheduleSchema = z.object({
  schemaVersion: z.string(),
  scheduleId: z.string(),
  projectId: z.string(),
  sourceProjectRevision: z.number().int(),
  sourceQuantityRunId: z.string().nullable().optional(),
  sourceEstimateVersionId: z.string().nullable().optional(),
  name: z.string(),
  scheduleVersion: z.number().int(),
  revision: z.number().int(),
  status: z.enum(["draft", "calculated", "baseline", "revised", "archived"]),
  startDate: z.string(),
  targetFinishDate: z.string().nullable().optional(),
  statusDate: z.string().nullable().optional(),
  calendarId: z.string(),
  timezone: z.string(),
  allowNegativeLag: z.boolean(),
  wbsNodes: z.array(WBSNodeSchema),
  activities: z.array(ScheduleActivitySchema),
  dependencies: z.array(ActivityDependencySchema),
  calendars: z.array(ConstructionCalendarSchema),
  productivityRecords: z.array(ProductivityRecordSchema),
  resources: z.array(
    z.object({
      resourceId: z.string(),
      name: z.string(),
      kind: z.enum(["labour_crew", "equipment", "subcontractor"]),
      unit: z.string(),
      maxUnitsPerDay: z.number(),
      calendarId: z.string(),
      notes: z.string().default(""),
    })
  ),
  resourceAssignments: z.array(
    z.object({
      assignmentId: z.string(),
      activityId: z.string(),
      resourceId: z.string(),
      unitsPerDay: z.number(),
    })
  ),
  costAllocations: z.array(CostAllocationRecordSchema),
  progressRecords: z.array(ProgressRecordSchema),
  paymentTerms: z.object({
    perspective: z.enum(["owner", "contractor"]),
    configured: z.boolean(),
    advancePct: z.number(),
    billingIntervalDays: z.number().int(),
    paymentLagDays: z.number().int(),
    retentionPct: z.number(),
    retentionReleaseAtEnd: z.boolean(),
  }),
  createdAt: z.string(),
  updatedAt: z.string(),
  engineVersion: z.string(),
  assumptions: z.array(z.string()),
});

export const ScheduledActivityResultSchema = z.object({
  activityId: z.string(),
  wbsId: z.string(),
  code: z.string(),
  name: z.string(),
  activityType: z.enum(["task", "milestone", "summary", "loe"]),
  calendarId: z.string(),
  durationDays: z.number(),
  earlyStartOffset: z.number(),
  earlyFinishOffset: z.number(),
  lateStartOffset: z.number(),
  lateFinishOffset: z.number(),
  earlyStartDate: z.string(),
  earlyFinishDate: z.string(),
  lateStartDate: z.string(),
  lateFinishDate: z.string(),
  totalFloatDays: z.number(),
  freeFloatDays: z.number(),
  isCritical: z.boolean(),
  isDrivingCritical: z.boolean(),
  drivingPredecessorIds: z.array(z.string()),
  constraintConflict: z.string().nullable().optional(),
  negativeFloatDays: z.number(),
  allocatedCostInr: z.string(),
  allocatedCostPaise: z.number().int(),
  progressStatus: z.enum(["not_started", "in_progress", "completed", "on_hold"]),
  physicalPercentComplete: z.number(),
  isDelayed: z.boolean(),
});

export const CPMCalculationResultSchema = z.object({
  scheduleId: z.string(),
  scheduleRevision: z.number().int(),
  scheduleVersion: z.number().int(),
  sourceProjectRevision: z.number().int(),
  sourceQuantityRunId: z.string().nullable().optional(),
  sourceEstimateVersionId: z.string().nullable().optional(),
  calendarVersion: z.number().int(),
  engineVersion: z.string(),
  calculatedAt: z.string(),
  projectStartDate: z.string(),
  calculatedFinishDate: z.string(),
  totalWorkingDurationDays: z.number(),
  totalElapsedCalendarDays: z.number().int(),
  resourceLeveled: z.boolean(),
  criticalActivityIds: z.array(z.string()),
  criticalPaths: z.array(z.array(z.string())),
  milestonesCount: z.number().int(),
  delayedCount: z.number().int(),
  negativeFloatCount: z.number().int(),
  constraintConflictCount: z.number().int(),
  issues: z.array(
    z.object({
      code: z.string(),
      severity: z.enum(["error", "warning", "info"]),
      message: z.string(),
      activityIds: z.array(z.string()),
    })
  ),
  activities: z.array(ScheduledActivityResultSchema),
  assumptions: z.array(z.string()),
});

export const ScheduleBundleResponseSchema = z.object({
  schedule: PlanningScheduleSchema,
  cpm: CPMCalculationResultSchema,
  isGeometryStale: z.boolean().optional(),
  isEstimateStale: z.boolean().optional(),
  currentProjectRevision: z.number().int().optional(),
  latestEstimateId: z.string().nullable().optional(),
});

export const ScheduleSummarySchema = z.object({
  scheduleId: z.string(),
  projectId: z.string(),
  name: z.string(),
  revision: z.number().int(),
  scheduleVersion: z.number().int(),
  status: z.string(),
  startDate: z.string(),
  targetFinishDate: z.string().nullable().optional(),
  calendarId: z.string(),
  sourceProjectRevision: z.number().int(),
  sourceEstimateVersionId: z.string().nullable().optional(),
  isGeometryStale: z.boolean(),
  isEstimateStale: z.boolean(),
  updatedAt: z.string(),
});

export const ScheduleVersionSummarySchema = z.object({
  versionId: z.string(),
  scheduleId: z.string(),
  scheduleVersion: z.number().int(),
  snapshotKind: z.string(),
  sourceProjectRevision: z.number().int(),
  sourceEstimateVersionId: z.string().nullable().optional(),
  calculatedFinishDate: z.string(),
  totalDurationDays: z.number(),
  allocatedBudgetPaise: z.number().int(),
  allocatedBudgetInr: z.string(),
  notes: z.string(),
  createdBy: z.string(),
  createdAt: z.string(),
});

export const GeneratedSchedulePreviewSchema = z.object({
  projectId: z.string(),
  sourceProjectRevision: z.number().int(),
  sourceQuantityRunId: z.string().nullable().optional(),
  sourceEstimateVersionId: z.string().nullable().optional(),
  wbsNodes: z.array(WBSNodeSchema),
  activities: z.array(ScheduleActivitySchema),
  dependencies: z.array(ActivityDependencySchema),
  resources: z.array(z.record(z.unknown())),
  resourceAssignments: z.array(z.record(z.unknown())),
  costAllocations: z.array(CostAllocationRecordSchema),
  missingInputs: z.array(z.string()),
  assumptions: z.array(z.string()),
});

export const ResourceDemandReportSchema = z.object({
  scheduleId: z.string(),
  resourceLeveled: z.boolean(),
  notice: z.string(),
  summaries: z.array(
    z.object({
      resourceId: z.string(),
      name: z.string(),
      kind: z.string(),
      maxUnitsPerDay: z.number(),
      peakDemandUnits: z.number(),
      overAllocatedDaysCount: z.number().int(),
      totalAssignedUnitsDays: z.number(),
    })
  ),
  overAllocationDates: z.array(
    z.object({
      date: z.string(),
      resourceId: z.string(),
      resourceName: z.string(),
      demandUnits: z.number(),
      capacityUnits: z.number(),
      overAllocated: z.boolean(),
    })
  ),
  dailyLoads: z.array(z.record(z.unknown())).default([]),
});

export const CashFlowReportSchema = z.object({
  scheduleId: z.string(),
  granularity: z.enum(["daily", "weekly", "monthly"]),
  perspective: z.enum(["owner", "contractor"]),
  paymentTermsConfigured: z.boolean(),
  classificationLabel: z.string(),
  allocatedBudgetInr: z.string(),
  allocatedBudgetPaise: z.number().int(),
  unallocatedBudgetInr: z.string(),
  unallocatedBudgetPaise: z.number().int(),
  peakFundingRequirementInr: z.string(),
  peakFundingRequirementPaise: z.number().int(),
  periods: z.array(
    z.object({
      periodKey: z.string(),
      label: z.string(),
      plannedExpenditureInr: z.string(),
      plannedExpenditurePaise: z.number().int(),
      cumulativeExpenditureInr: z.string(),
      cumulativeExpenditurePaise: z.number().int(),
      expectedPaymentInr: z.string(),
      expectedPaymentPaise: z.number().int(),
      cumulativePaymentInr: z.string(),
      cumulativePaymentPaise: z.number().int(),
      netCashInr: z.string(),
      netCashPaise: z.number().int(),
    })
  ),
  disclaimers: z.array(z.string()),
});

export const SCurveReportSchema = z.object({
  scheduleId: z.string(),
  granularity: z.enum(["daily", "weekly", "monthly"]),
  statusDate: z.string(),
  hasActualProgressData: z.boolean(),
  hasBaselineData: z.boolean(),
  points: z.array(
    z.object({
      periodKey: z.string(),
      label: z.string(),
      baselinePlannedInr: z.string().nullable().optional(),
      currentPlannedInr: z.string(),
      earnedValueInr: z.string().nullable().optional(),
      actualCostInr: z.string().nullable().optional(),
      physicalProgressPct: z.number().nullable().optional(),
      costWeightedProgressPct: z.number().nullable().optional(),
    })
  ),
  notes: z.array(z.string()),
});

export const EarnedValueReportSchema = z.object({
  scheduleId: z.string(),
  statusDate: z.string(),
  estimateVersionId: z.string().nullable().optional(),
  estimateCompleteness: z.string(),
  allocatedBudgetPaise: z.number().int(),
  unallocatedBudgetPaise: z.number().int(),
  bacInr: z.string(),
  pvInr: z.string(),
  evInr: z.string(),
  acInr: z.string(),
  cvInr: z.string(),
  svInr: z.string(),
  cpi: z.number().nullable().optional(),
  spi: z.number().nullable().optional(),
  eacInr: z.string().nullable().optional(),
  etcInr: z.string().nullable().optional(),
  vacInr: z.string().nullable().optional(),
  hasActualData: z.boolean(),
  statusNote: z.string(),
  assumptions: z.array(z.string()),
});

export const SimulationElementStatusSchema = z.object({
  elementId: z.string(),
  state: z.enum(["future", "in_progress", "completed", "delayed", "no_actual_data"]),
  activeActivityIds: z.array(z.string()),
  primaryActivityId: z.string().nullable().optional(),
  percentComplete: z.number(),
  label: z.string(),
});

export const SimulationFrameSchema = z.object({
  scheduleId: z.string(),
  mode: z.enum(["baseline", "current", "actual"]),
  queryDate: z.string(),
  projectStartDate: z.string(),
  projectFinishDate: z.string(),
  overallPercentComplete: z.number(),
  hasActualProgress: z.boolean(),
  elementStatuses: z.record(SimulationElementStatusSchema),
  activeActivities: z.array(ScheduledActivityResultSchema),
  nonGeometricActivities: z.array(ScheduledActivityResultSchema),
  milestones: z.array(ScheduledActivityResultSchema),
  notice: z.string(),
});

export const ScheduleComparisonResultSchema = z.object({
  baselineLabel: z.string(),
  targetLabel: z.string(),
  baselineFinishDate: z.string(),
  targetFinishDate: z.string(),
  durationDeltaDays: z.number(),
  finishCalendarDeltaDays: z.number().int(),
  criticalPathChanged: z.boolean(),
  changedAssumptions: z.array(z.string()),
  activityDeltas: z.array(
    z.object({
      activityId: z.string(),
      code: z.string(),
      name: z.string(),
      changeKind: z.enum(["unchanged", "modified", "added", "removed"]),
      durationDeltaDays: z.number(),
      finishDateBaseline: z.string().nullable().optional(),
      finishDateCurrent: z.string().nullable().optional(),
      totalFloatDeltaDays: z.number(),
      criticalityChanged: z.boolean(),
    })
  ),
});

export type ProjectModel = z.infer<typeof ProjectModelSchema>;
export type LengthDisplayUnit = z.infer<typeof LengthDisplayUnitSchema>;
export type MaterialDefinition = z.infer<typeof MaterialDefinitionSchema>;
export type WallElement = z.infer<typeof WallElementSchema>;
export type OpeningElement = z.infer<typeof OpeningElementSchema>;
export type RoomElement = z.infer<typeof RoomElementSchema>;
export type SlabElement = z.infer<typeof SlabElementSchema>;
export type ColumnElement = z.infer<typeof ColumnElementSchema>;
export type BeamElement = z.infer<typeof BeamElementSchema>;
export type StairElement = z.infer<typeof StairElementSchema>;
export type Level = z.infer<typeof LevelSchema>;
export type Point2D = z.infer<typeof Point2DSchema>;
export type ProjectSummary = z.infer<typeof ProjectSummarySchema>;
export type ProjectResponse = z.infer<typeof ProjectResponseSchema>;
export type CommandType = z.infer<typeof CommandTypeSchema>;
export type CommandRequest = z.infer<typeof CommandRequestSchema>;
export type CommandExecutionResponse = z.infer<typeof CommandExecutionResponseSchema>;
export type CommandHistoryEntry = z.infer<typeof CommandHistoryEntrySchema>;
export type CreateProjectRequest = z.infer<typeof CreateProjectRequestSchema>;
export type CreatePreviewRequest = z.infer<typeof CreatePreviewRequestSchema>;
export type PreviewResponse = z.infer<typeof PreviewResponseSchema>;
export type ApprovePreviewResponse = z.infer<typeof ApprovePreviewResponseSchema>;
export type HealthResponse = z.infer<typeof HealthResponseSchema>;
export type ValidationReport = z.infer<typeof ValidationReportSchema>;
export type DerivedRoom = z.infer<typeof DerivedRoomSchema>;
export type DerivedGeometryResponse = z.infer<typeof DerivedGeometryResponseSchema>;
export type WallSegment3DDescriptor = z.infer<typeof WallSegment3DDescriptorSchema>;
export type Opening3DDescriptor = z.infer<typeof Opening3DDescriptorSchema>;
export type Slab3DDescriptor = z.infer<typeof Slab3DDescriptorSchema>;
export type Column3DDescriptor = z.infer<typeof Column3DDescriptorSchema>;
export type Beam3DDescriptor = z.infer<typeof Beam3DDescriptorSchema>;
export type Stair3DDescriptor = z.infer<typeof Stair3DDescriptorSchema>;
export type Geometry3DResponse = z.infer<typeof Geometry3DResponseSchema>;
export type MeasurementConfig = z.infer<typeof MeasurementConfigSchema>;
export type QuantityItem = z.infer<typeof QuantityItemSchema>;
export type BOQLineItem = z.infer<typeof BOQLineItemSchema>;
export type QuantityAndBOQResponse = z.infer<typeof QuantityAndBOQResponseSchema>;
export type MaterialSpecification = z.infer<typeof MaterialSpecificationSchema>;
export type RateCatalog = z.infer<typeof RateCatalogSchema>;
export type ConstructionRateRecord = z.infer<typeof ConstructionRateRecordSchema>;
export type EstimateLineCost = z.infer<typeof EstimateLineCostSchema>;
export type CostEstimateResult = z.infer<typeof CostEstimateResultSchema>;
export type SavedEstimateSummary = z.infer<typeof SavedEstimateSummarySchema>;
export type ScenarioComparisonResult = z.infer<typeof ScenarioComparisonResultSchema>;
export type ExportJob = z.infer<typeof ExportJobSchema>;
export type EstimateScenario = z.infer<typeof EstimateScenarioSchema>;
export type ConstructionCalendar = z.infer<typeof ConstructionCalendarSchema>;
export type ProductivityRecord = z.infer<typeof ProductivityRecordSchema>;
export type WBSNode = z.infer<typeof WBSNodeSchema>;
export type ScheduleActivity = z.infer<typeof ScheduleActivitySchema>;
export type ActivityDependency = z.infer<typeof ActivityDependencySchema>;
export type CostAllocationRecord = z.infer<typeof CostAllocationRecordSchema>;
export type ProgressRecord = z.infer<typeof ProgressRecordSchema>;
export type PlanningSchedule = z.infer<typeof PlanningScheduleSchema>;
export type ScheduledActivityResult = z.infer<typeof ScheduledActivityResultSchema>;
export type CPMCalculationResult = z.infer<typeof CPMCalculationResultSchema>;
export type ScheduleBundleResponse = z.infer<typeof ScheduleBundleResponseSchema>;
export type ScheduleSummary = z.infer<typeof ScheduleSummarySchema>;
export type ScheduleVersionSummary = z.infer<typeof ScheduleVersionSummarySchema>;
export type GeneratedSchedulePreview = z.infer<typeof GeneratedSchedulePreviewSchema>;
export type ResourceDemandReport = z.infer<typeof ResourceDemandReportSchema>;
export type CashFlowReport = z.infer<typeof CashFlowReportSchema>;
export type SCurveReport = z.infer<typeof SCurveReportSchema>;
export type EarnedValueReport = z.infer<typeof EarnedValueReportSchema>;
export type SimulationElementStatus = z.infer<typeof SimulationElementStatusSchema>;
export type SimulationFrame = z.infer<typeof SimulationFrameSchema>;
export type ScheduleComparisonResult = z.infer<typeof ScheduleComparisonResultSchema>;
