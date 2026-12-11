"""OpenBIM IFC4 exporter powered by IfcOpenShell with reopen verification."""

from __future__ import annotations

import math
import time
import uuid
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.material
import ifcopenshell.api.owner
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.guid

from buildmind_exporters.common import ExportArtifact, sanitize_filename

_BM_NS = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")


def _stable_guid(tag: str) -> str:
    return ifcopenshell.guid.compress(uuid.uuid5(_BM_NS, tag).hex)


def _extruded_rect_rep(
    ifc: Any,
    body_ctx: Any,
    *,
    length_m: float,
    width_m: float,
    height_m: float,
    center_x: float = 0.0,
    center_y: float = 0.0,
) -> Any:
    pos2d = ifc.create_entity(
        "IfcAxis2Placement2D",
        Location=ifc.create_entity(
            "IfcCartesianPoint", Coordinates=(float(center_x), float(center_y))
        ),
    )
    prof = ifc.create_entity(
        "IfcRectangleProfileDef",
        ProfileType="AREA",
        Position=pos2d,
        XDim=float(length_m),
        YDim=float(width_m),
    )
    dir_z = ifc.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    solid = ifc.create_entity(
        "IfcExtrudedAreaSolid",
        SweptArea=prof,
        Position=ifc.create_entity(
            "IfcAxis2Placement3D",
            Location=ifc.create_entity(
                "IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)
            ),
        ),
        ExtrudedDirection=dir_z,
        Depth=float(height_m),
    )
    return ifc.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=body_ctx,
        RepresentationIdentifier="Body",
        RepresentationType="SweptSolid",
        Items=[solid],
    )


def _placement_3d(
    ifc: Any,
    origin: tuple[float, float, float],
    angle_rad: float = 0.0,
    relative_to: Any = None,
) -> Any:
    loc = ifc.create_entity("IfcCartesianPoint", Coordinates=[float(c) for c in origin])
    axis_z = ifc.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    ref_x = ifc.create_entity(
        "IfcDirection", DirectionRatios=(math.cos(angle_rad), math.sin(angle_rad), 0.0)
    )
    ax3d = ifc.create_entity(
        "IfcAxis2Placement3D", Location=loc, Axis=axis_z, RefDirection=ref_x
    )
    return ifc.create_entity(
        "IfcLocalPlacement", PlacementRelTo=relative_to, RelativePlacement=ax3d
    )


def export_ifc(project: Any) -> ExportArtifact:
    """Export canonical BuildMind project into validated IFC4 openBIM format."""
    t0 = time.perf_counter()
    unsupported_notes: list[str] = []

    ifc = ifcopenshell.file(schema="IFC4")
    proj_entity = ifcopenshell.api.root.create_entity(
        ifc, ifc_class="IfcProject", name=project.metadata.name
    )
    proj_entity.GlobalId = _stable_guid(f"project-{project.projectId}")
    ifcopenshell.api.unit.assign_unit(ifc, length={"is_metric": True, "raw": "METERS"})

    model_ctx = ifcopenshell.api.context.add_context(ifc, context_type="Model")
    body_ctx = ifcopenshell.api.context.add_context(
        ifc,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model_ctx,
    )

    site = ifcopenshell.api.root.create_entity(
        ifc, ifc_class="IfcSite", name="Kolhapur Plot Site"
    )
    site.GlobalId = _stable_guid(f"site-{project.projectId}")
    building = ifcopenshell.api.root.create_entity(
        ifc, ifc_class="IfcBuilding", name=project.metadata.name
    )
    building.GlobalId = _stable_guid(f"building-{project.projectId}")

    ifcopenshell.api.aggregate.assign_object(
        ifc, products=[site], relating_object=proj_entity
    )
    ifcopenshell.api.aggregate.assign_object(
        ifc, products=[building], relating_object=site
    )

    # Materials
    ifc_mats: dict[str, Any] = {}
    for mat in project.materials:
        m_ent = ifcopenshell.api.material.add_material(
            ifc, name=mat.name, category=mat.category
        )
        ifc_mats[mat.id] = m_ent

    storeys: dict[str, tuple[Any, Any]] = {}
    for lvl in project.levels:
        st = ifcopenshell.api.root.create_entity(
            ifc, ifc_class="IfcBuildingStorey", name=lvl.name
        )
        st.GlobalId = _stable_guid(f"storey-{project.projectId}-{lvl.id}")
        st.Elevation = float(lvl.elevationM)
        st_place = _placement_3d(ifc, (0.0, 0.0, float(lvl.elevationM)))
        st.ObjectPlacement = st_place
        ifcopenshell.api.aggregate.assign_object(
            ifc, products=[st], relating_object=building
        )
        storeys[lvl.id] = (st, st_place)

    def _assign_mat(elem: Any, mat_id: str) -> None:
        m = ifc_mats.get(mat_id)
        if m is not None:
            ifcopenshell.api.material.assign_material(ifc, products=[elem], material=m)

    # Walls & hosted openings
    openings_by_wall: dict[str, list[Any]] = {}
    for op in project.elements.openings:
        openings_by_wall.setdefault(op.hostWallId, []).append(op)

    exported_counts = {
        "walls": 0,
        "openings": 0,
        "slabs": 0,
        "columns": 0,
        "beams": 0,
        "stairs": 0,
    }

    for w in project.elements.walls:
        st, st_place = storeys.get(w.levelId, next(iter(storeys.values())))
        dx = float(w.end.x) - float(w.start.x)
        dy = float(w.end.y) - float(w.start.y)
        wlen = math.hypot(dx, dy)
        if wlen < 1e-4:
            continue
        ang = math.atan2(dy, dx)

        ifc_wall = ifcopenshell.api.root.create_entity(
            ifc, ifc_class="IfcWall", name=f"Wall {w.id}"
        )
        ifc_wall.GlobalId = _stable_guid(f"wall-{w.id}")
        wall_place = _placement_3d(
            ifc, (float(w.start.x), float(w.start.y), 0.0), ang, st_place
        )
        ifc_wall.ObjectPlacement = wall_place
        shape_rep = _extruded_rect_rep(
            ifc,
            body_ctx,
            length_m=wlen,
            width_m=float(w.thicknessM),
            height_m=float(w.heightM),
            center_x=wlen * 0.5,
            center_y=0.0,
        )
        ifc_wall.Representation = ifc.create_entity(
            "IfcProductDefinitionShape", Representations=[shape_rep]
        )
        ifcopenshell.api.spatial.assign_container(
            ifc, products=[ifc_wall], relating_structure=st
        )
        _assign_mat(ifc_wall, w.materialId)
        pset = ifcopenshell.api.pset.add_pset(
            ifc, product=ifc_wall, name="Pset_BuildMindWall"
        )
        ifcopenshell.api.pset.edit_pset(
            ifc,
            pset=pset,
            properties={"LengthM": round(wlen, 4), "ThicknessM": float(w.thicknessM)},
        )
        exported_counts["walls"] += 1

        for op in openings_by_wall.get(w.id, []):
            op_ent = ifcopenshell.api.root.create_entity(
                ifc, ifc_class="IfcOpeningElement", name=f"Opening {op.id}"
            )
            op_ent.GlobalId = _stable_guid(f"opening-{op.id}")
            op_cx = float(op.offsetAlongWallM) + float(op.widthM) * 0.5
            op_place = _placement_3d(
                ifc, (op_cx, 0.0, float(op.sillHeightM)), 0.0, wall_place
            )
            op_ent.ObjectPlacement = op_place
            op_rep = _extruded_rect_rep(
                ifc,
                body_ctx,
                length_m=float(op.widthM),
                width_m=float(w.thicknessM) * 1.1,
                height_m=float(op.heightM),
            )
            op_ent.Representation = ifc.create_entity(
                "IfcProductDefinitionShape", Representations=[op_rep]
            )
            ifc.create_entity(
                "IfcRelVoidsElement",
                GlobalId=_stable_guid(f"void-{w.id}-{op.id}"),
                RelatingBuildingElement=ifc_wall,
                RelatedOpeningElement=op_ent,
            )

            fill_cls = "IfcDoor" if op.type == "door" else "IfcWindow"
            fill_ent = ifcopenshell.api.root.create_entity(
                ifc, ifc_class=fill_cls, name=f"{op.type.title()} {op.id}"
            )
            fill_ent.GlobalId = _stable_guid(f"fill-{op.id}")
            fill_ent.OverallWidth = float(op.widthM)
            fill_ent.OverallHeight = float(op.heightM)
            fill_ent.ObjectPlacement = _placement_3d(
                ifc, (0.0, 0.0, 0.0), 0.0, op_place
            )
            fill_rep = _extruded_rect_rep(
                ifc,
                body_ctx,
                length_m=float(op.widthM),
                width_m=0.05,
                height_m=float(op.heightM),
            )
            fill_ent.Representation = ifc.create_entity(
                "IfcProductDefinitionShape", Representations=[fill_rep]
            )
            ifcopenshell.api.spatial.assign_container(
                ifc, products=[fill_ent], relating_structure=st
            )
            _assign_mat(fill_ent, op.materialId)
            ifc.create_entity(
                "IfcRelFillsElement",
                GlobalId=_stable_guid(f"fills-{op.id}"),
                RelatingOpeningElement=op_ent,
                RelatedBuildingElement=fill_ent,
            )
            exported_counts["openings"] += 1

    # Slabs
    for slab in project.elements.slabs:
        st, st_place = storeys.get(slab.levelId, next(iter(storeys.values())))
        if len(slab.polygon) < 3:
            continue
        pts = [
            ifc.create_entity("IfcCartesianPoint", Coordinates=(float(p.x), float(p.y)))
            for p in slab.polygon
        ]
        pts.append(pts[0])
        poly = ifc.create_entity("IfcPolyline", Points=pts)
        prof = ifc.create_entity(
            "IfcArbitraryClosedProfileDef", ProfileType="AREA", OuterCurve=poly
        )
        solid = ifc.create_entity(
            "IfcExtrudedAreaSolid",
            SweptArea=prof,
            Position=ifc.create_entity(
                "IfcAxis2Placement3D",
                Location=ifc.create_entity(
                    "IfcCartesianPoint",
                    Coordinates=(
                        0.0,
                        0.0,
                        float(slab.elevationOffsetM) - float(slab.thicknessM),
                    ),
                ),
            ),
            ExtrudedDirection=ifc.create_entity(
                "IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)
            ),
            Depth=float(slab.thicknessM),
        )
        rep = ifc.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=body_ctx,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[solid],
        )
        ent = ifcopenshell.api.root.create_entity(
            ifc, ifc_class="IfcSlab", name=f"Slab {slab.id}"
        )
        ent.GlobalId = _stable_guid(f"slab-{slab.id}")
        ent.ObjectPlacement = _placement_3d(ifc, (0.0, 0.0, 0.0), 0.0, st_place)
        ent.Representation = ifc.create_entity(
            "IfcProductDefinitionShape", Representations=[rep]
        )
        ifcopenshell.api.spatial.assign_container(
            ifc, products=[ent], relating_structure=st
        )
        _assign_mat(ent, slab.materialId)
        exported_counts["slabs"] += 1

    # Columns
    for col in project.elements.columns:
        st, st_place = storeys.get(col.levelId, next(iter(storeys.values())))
        ent = ifcopenshell.api.root.create_entity(
            ifc, ifc_class="IfcColumn", name=f"Column {col.id}"
        )
        ent.GlobalId = _stable_guid(f"col-{col.id}")
        ent.ObjectPlacement = _placement_3d(
            ifc,
            (float(col.position.x), float(col.position.y), 0.0),
            math.radians(float(col.rotationDeg)),
            st_place,
        )
        if col.shape == "circular":
            r = float(col.diameterM if col.diameterM is not None else col.widthM) * 0.5
            prof = ifc.create_entity(
                "IfcCircleProfileDef", ProfileType="AREA", Radius=r
            )
            solid = ifc.create_entity(
                "IfcExtrudedAreaSolid",
                SweptArea=prof,
                Position=ifc.create_entity(
                    "IfcAxis2Placement3D",
                    Location=ifc.create_entity(
                        "IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)
                    ),
                ),
                ExtrudedDirection=ifc.create_entity(
                    "IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)
                ),
                Depth=float(col.heightM),
            )
            rep = ifc.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=body_ctx,
                RepresentationIdentifier="Body",
                RepresentationType="SweptSolid",
                Items=[solid],
            )
        else:
            rep = _extruded_rect_rep(
                ifc,
                body_ctx,
                length_m=float(col.widthM),
                width_m=float(col.depthM),
                height_m=float(col.heightM),
            )
        ent.Representation = ifc.create_entity(
            "IfcProductDefinitionShape", Representations=[rep]
        )
        ifcopenshell.api.spatial.assign_container(
            ifc, products=[ent], relating_structure=st
        )
        _assign_mat(ent, col.materialId)
        exported_counts["columns"] += 1

    # Beams
    for beam in project.elements.beams:
        st, st_place = storeys.get(beam.levelId, next(iter(storeys.values())))
        dx, dy = (
            float(beam.end.x) - float(beam.start.x),
            float(beam.end.y) - float(beam.start.y),
        )
        blen = math.hypot(dx, dy)
        if blen < 1e-4:
            continue
        ent = ifcopenshell.api.root.create_entity(
            ifc, ifc_class="IfcBeam", name=f"Beam {beam.id}"
        )
        ent.GlobalId = _stable_guid(f"beam-{beam.id}")
        ent.ObjectPlacement = _placement_3d(
            ifc,
            (
                float(beam.start.x),
                float(beam.start.y),
                float(beam.elevationM) - float(beam.depthM),
            ),
            math.atan2(dy, dx),
            st_place,
        )
        rep = _extruded_rect_rep(
            ifc,
            body_ctx,
            length_m=blen,
            width_m=float(beam.widthM),
            height_m=float(beam.depthM),
            center_x=blen * 0.5,
            center_y=0.0,
        )
        ent.Representation = ifc.create_entity(
            "IfcProductDefinitionShape", Representations=[rep]
        )
        ifcopenshell.api.spatial.assign_container(
            ifc, products=[ent], relating_structure=st
        )
        _assign_mat(ent, beam.materialId)
        exported_counts["beams"] += 1

    # Straight Stairs (represented as IfcStair bounding flight envelope + metadata note)
    for stair in project.elements.stairs:
        st, st_place = storeys.get(stair.levelId, next(iter(storeys.values())))
        total_run = max(
            0.25, (stair.riserCount - 1) * float(stair.treadDepthM)
        ) + float(stair.landingLengthM)
        ent = ifcopenshell.api.root.create_entity(
            ifc, ifc_class="IfcStair", name=f"Stair {stair.id}"
        )
        ent.GlobalId = _stable_guid(f"stair-{stair.id}")
        ent.PredefinedType = "STRAIGHT_RUN_STAIR"
        ent.ObjectPlacement = _placement_3d(
            ifc,
            (float(stair.start.x), float(stair.start.y), 0.0),
            math.radians(float(stair.directionDeg)),
            st_place,
        )
        rep = _extruded_rect_rep(
            ifc,
            body_ctx,
            length_m=total_run,
            width_m=float(stair.widthM),
            height_m=float(stair.totalRiseM),
            center_x=total_run * 0.5,
            center_y=0.0,
        )
        ent.Representation = ifc.create_entity(
            "IfcProductDefinitionShape", Representations=[rep]
        )
        ifcopenshell.api.spatial.assign_container(
            ifc, products=[ent], relating_structure=st
        )
        _assign_mat(ent, stair.materialId)
        exported_counts["stairs"] += 1
        unsupported_notes.append(
            f"Stair '{stair.id}' exported as simplified IfcStair flight bounding envelope "
            f"(individual tread B-Rep steps deferred)."
        )

    ifc_text = ifc.to_string()
    raw = ifc_text.encode("utf-8")

    # Reopen generated IFC text with IfcOpenShell to verify structural validity
    reopened = ifcopenshell.file.from_string(ifc_text)
    if reopened.schema != "IFC4" or len(reopened.by_type("IfcProject")) != 1:
        raise RuntimeError("IFC4 validation failed after reopen.")

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return ExportArtifact(
        file_name=sanitize_filename(
            project.metadata.name, project.revision, "openbim-ifc4", "ifc"
        ),
        mime_type="application/x-step",
        export_format="ifc",
        data=raw,
        generation_ms=elapsed_ms,
        unsupported_notes=unsupported_notes,
        metadata={"schema": "IFC4", "exportedCounts": exported_counts},
    )
