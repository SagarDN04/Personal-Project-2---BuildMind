# BuildMind Deterministic Quantity Takeoff Engine (`QUANTITY_ENGINE_VERSION = "3.0.0"`)

## Overview
Implemented in [packages/quantity/buildmind_quantity/](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/quantity/buildmind_quantity/engine.py), the Quantity Takeoff Engine computes authoritative construction quantities directly from the canonical `ProjectModel` (`schemaVersion: "1.0.0"`) and Shapely physical geometry — never from canvas pixels, screenshots, Three.js bounding boxes, or LLM output.

## Classification Taxonomy
Every computed `QuantityItem` and `BOQLineItem` carries an explicit `classification`:
- `measured`: Directly computed from explicit canonical element dimensions and Shapely solid footprints (walls, openings, room clear floor area, slabs, columns, beams, stairs).
- `derived`: Material-unit counts computed deterministically from measured geometry plus explicit physical parameters (brick/AAC block counts with mortar joints, floor tile counts, paint liters from coverage rate & coats).
- `assumption` / `allowance`: User-enabled preliminary items (`preliminary_steel`, site/foundation/MEP allowances) separated from directly measured scope and stamped with professional review warnings.
- `user_entered` / `unsupported`: User-supplied quantities or unmodelled building elements.

## Core Geometric Measurement Rules
1. **Walls & Masonry** ([wall_quantities.py](file:///C:/Users/sagar/..)) -> see [wall_quantities.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/quantity/buildmind_quantity/wall_quantities.py):
   - Computes joined physical Shapely footprints per level (`STRtree` junction ownership), eliminating L-corner and T-junction double counting.
   - Deducts hosted opening volumes (`opening_width * opening_height * wall_thickness`) without deducting across unrelated adjacent walls.
2. **Concrete Elements** ([concrete_quantities.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/quantity/buildmind_quantity/concrete_quantities.py)):
   - Applies strict 3D intersection precedence **`Column > Slab > Beam`** per level (intersecting 2D Shapely footprints with Z-elevation interval overlap) so columns are never double-counted inside slabs/beams and slabs are never double-counted inside beams.
   - Supports rectangular/circular columns, polygonal slabs, rectangular beams, and straight-flight stair waist/step volumes (`StairElement`).
3. **Flooring, Skirting, Plaster & Paint** ([room_quantities.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/quantity/buildmind_quantity/room_quantities.py), [finish_quantities.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/quantity/buildmind_quantity/finish_quantities.py)):
   - Flooring uses **Clear Internal Area** (`clear_area_sqm`), strictly distinct from centerline-bounded area.
   - Skirting deducts sill-level door openings (`sillHeightM <= 0.15m`) from clear perimeter.
   - Wall plaster/paint uses physical exposed face lengths + configurable small-opening deduction thresholds (`smallOpeningDeductionThresholdSqm`).

## Disclaimer
Quantities derived from conceptual architectural BIM elements do not replace engineered structural takeoff, bar bending schedules, or statutory measurement certifications.
