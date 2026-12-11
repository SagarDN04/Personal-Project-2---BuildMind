"""Engineering precision constants and geometric bounds (internal units: SI meters)."""

GEOMETRY_ENGINE_VERSION: str = "2.0.0"

LINEAR_TOLERANCE_M: float = 1e-4  # 0.1 mm strict geometric equality
SNAP_TOLERANCE_M: float = 1e-3  # 1.0 mm topology endpoint clustering tolerance
ANGLE_TOLERANCE_DEG: float = 0.05

MIN_WALL_LENGTH_M: float = 0.05
MIN_WALL_THICKNESS_M: float = 0.05
MAX_WALL_THICKNESS_M: float = 2.0
MIN_WALL_HEIGHT_M: float = 0.5
MAX_WALL_HEIGHT_M: float = 20.0

MIN_OPENING_WIDTH_M: float = 0.2
MAX_OPENING_WIDTH_M: float = 12.0
MIN_OPENING_HEIGHT_M: float = 0.2
MAX_OPENING_HEIGHT_M: float = 10.0

MIN_SLAB_THICKNESS_M: float = 0.05
MAX_SLAB_THICKNESS_M: float = 2.0
MIN_SLAB_AREA_SQM: float = 0.25

MIN_COLUMN_DIM_M: float = 0.10
MAX_COLUMN_DIM_M: float = 3.0
MIN_COLUMN_HEIGHT_M: float = 0.5
MAX_COLUMN_HEIGHT_M: float = 20.0

MIN_BEAM_LENGTH_M: float = 0.05
MIN_BEAM_DIM_M: float = 0.10
MAX_BEAM_DIM_M: float = 3.0

MIN_STAIR_WIDTH_M: float = 0.60
MAX_STAIR_WIDTH_M: float = 5.0
MIN_STAIR_RISE_M: float = 0.50
MAX_STAIR_RISE_M: float = 10.0
MIN_STAIR_RISER_COUNT: int = 2
MAX_STAIR_RISER_COUNT: int = 50
MIN_RISER_HEIGHT_M: float = 0.08
MAX_RISER_HEIGHT_M: float = 0.30
MIN_TREAD_DEPTH_M: float = 0.15
MAX_TREAD_DEPTH_M: float = 0.60

MIN_LEVEL_HEIGHT_M: float = 1.5
MAX_LEVEL_HEIGHT_M: float = 20.0

MIN_ROOM_AREA_SQM: float = 0.25

METERS_PER_FOOT: float = 0.3048
METERS_PER_INCH: float = 0.0254
SQFT_PER_SQM: float = 10.763910416709722
