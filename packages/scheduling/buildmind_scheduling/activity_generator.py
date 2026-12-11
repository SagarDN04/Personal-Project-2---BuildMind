"""Deterministic activity & dependency generator from canonical BIM + Quantity/BOQ + Estimate."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from buildmind_costing.decimal_utils import fmt_inr, to_paise
from buildmind_scheduling.models import (
    ActivityDependency,
    CostAllocationRecord,
    GeneratedSchedulePreview,
    PlanningSchedule,
    ResourceAssignment,
    ResourceDefinition,
    ScheduleActivity,
)
from buildmind_scheduling.productivity import (
    compute_duration_from_productivity,
    default_productivity_records,
)
from buildmind_scheduling.wbs import default_residential_wbs


def default_resources(calendar_id: str = "cal-mon-sat") -> list[ResourceDefinition]:
    return [
        ResourceDefinition(
            resourceId="res-masonry-crew",
            name="Masonry Crew (1 Mason + 2 Helpers)",
            kind="labour_crew",
            maxUnitsPerDay=2.0,
            calendarId=calendar_id,
        ),
        ResourceDefinition(
            resourceId="res-rcc-crew",
            name="RCC Structural Crew",
            kind="labour_crew",
            maxUnitsPerDay=2.0,
            calendarId=calendar_id,
        ),
        ResourceDefinition(
            resourceId="res-carpenter-crew",
            name="Door & Window Carpentry Crew",
            kind="labour_crew",
            maxUnitsPerDay=2.0,
            calendarId=calendar_id,
        ),
        ResourceDefinition(
            resourceId="res-finish-crew",
            name="Plaster & Tile Finishing Crew",
            kind="labour_crew",
            maxUnitsPerDay=2.0,
            calendarId=calendar_id,
        ),
        ResourceDefinition(
            resourceId="res-paint-crew",
            name="Painting Crew",
            kind="labour_crew",
            maxUnitsPerDay=2.0,
            calendarId=calendar_id,
        ),
    ]


def preview_generated_activities(
    project: Any,
    takeoff: Any,
    estimate: Any | None = None,
    *,
    schedule_id: str = "sched-preview",
    calendar_id: str = "cal-mon-sat",
    include_non_modelled_templates: bool = True,
) -> GeneratedSchedulePreview:
    """
    Generate a preview of residential construction WBS, activities, dependencies & allocations
    from the canonical BIM elements + Quantity/BOQ report. Requires explicit user approval.
    """
    levels = sorted(project.levels, key=lambda lv: lv.orderIndex)
    level_ids = [lv.id for lv in levels]
    wbs_nodes = default_residential_wbs(level_ids)
    prod_by_cat = {p.activityCategory: p for p in default_productivity_records()}
    resources = default_resources(calendar_id)

    activities: list[ScheduleActivity] = []
    deps: list[ActivityDependency] = []
    assignments: list[ResourceAssignment] = []
    allocations: list[CostAllocationRecord] = []
    missing_inputs: list[str] = []

    sort_idx = 1

    def _add_act(act: ScheduleActivity, res_id: str | None = None) -> ScheduleActivity:
        nonlocal sort_idx
        act.sortOrder = sort_idx
        sort_idx += 1
        activities.append(act)
        if res_id and act.activityType != "milestone":
            act.assignedResourceIds.append(res_id)
            assignments.append(
                ResourceAssignment(
                    assignmentId=f"asg-{act.activityId}-{res_id}",
                    activityId=act.activityId,
                    resourceId=res_id,
                    unitsPerDay=act.crewCount,
                )
            )
        return act

    # Milestone: Project Start / Mobilization
    m_start = _add_act(
        ScheduleActivity(
            activityId="act-start-ms",
            wbsId="wbs-1-planning",
            code="MS-00",
            name="Project Mobilization & Start",
            activityType="milestone",
            category="planning",
            durationDays=0.0,
            calendarId=calendar_id,
            durationSource="milestone",
            bimRole="non_geometric",
            assumptions=["Project start milestone."],
        )
    )

    prev_foundation_anchor = m_start
    if include_non_modelled_templates:
        site_prep = _add_act(
            ScheduleActivity(
                activityId="act-tpl-site",
                wbsId="wbs-2-substructure",
                code="TPL-01",
                name="Site Clearing & Layout Marking [Unmodelled Template]",
                activityType="task",
                category="site_prep",
                durationDays=2.0,
                calendarId=calendar_id,
                durationSource="allowance",
                bimRole="non_geometric",
                assumptions=[
                    "Optional user-approved template for non-modelled site clearing (not measured BIM geometry)."
                ],
            )
        )
        exc = _add_act(
            ScheduleActivity(
                activityId="act-tpl-excavation",
                wbsId="wbs-2-substructure",
                code="TPL-02",
                name="Excavation & Substructure Foundation [Unmodelled Template]",
                activityType="task",
                category="foundation",
                durationDays=6.0,
                calendarId=calendar_id,
                durationSource="allowance",
                bimRole="non_geometric",
                assumptions=[
                    "Optional user-approved template — footing geometry is NOT modelled in canonical BIM."
                ],
            )
        )
        deps.append(
            ActivityDependency(
                dependencyId=f"dep-{m_start.activityId}-{site_prep.activityId}",
                predecessorActivityId=m_start.activityId,
                successorActivityId=site_prep.activityId,
            )
        )
        deps.append(
            ActivityDependency(
                dependencyId=f"dep-{site_prep.activityId}-{exc.activityId}",
                predecessorActivityId=site_prep.activityId,
                successorActivityId=exc.activityId,
            )
        )
        prev_foundation_anchor = exc
        missing_inputs.append(
            "Substructure & MEP activities are unmodelled planning templates until explicitly engineered."
        )

    # Index BOQ lines by (workCategory, levelId) for quantity & cost linking
    boq_by_cat_lvl: dict[tuple[str, str], list[Any]] = defaultdict(list)
    for ln in takeoff.boqLines:
        # Skip sub-supply lines to prevent double counting against composite BOQ items
        if ln.itemCode.startswith(("BRK-", "BLK-", "TIL-", "PNT-LTR-")):
            continue
        boq_by_cat_lvl[(ln.workCategory, ln.levelId)].append(ln)

    est_line_by_code: dict[str, Any] = {}
    est_ver_id = ""
    if estimate is not None:
        est_ver_id = estimate.estimateId
        for ec in estimate.lineItems:
            est_line_by_code[ec.boqLineId] = ec

    def _link_boq_and_cost(
        act: ScheduleActivity, boq_items: list[Any], *, pct: float = 100.0
    ) -> None:
        for b in boq_items:
            if b.boqLineId not in act.linkedBoqItemIds:
                act.linkedBoqItemIds.append(b.boqLineId)
            ec = est_line_by_code.get(b.boqLineId)
            if ec is not None and ec.lineAmountPaise > 0 and est_ver_id:
                amt = (Decimal(ec.lineAmountInr) * Decimal(str(pct)) / Decimal("100")).quantize(
                    Decimal("0.01")
                )
                paise = to_paise(amt)
                if paise > 0:
                    allocations.append(
                        CostAllocationRecord(
                            allocationId=f"alc-{act.activityId}-{b.boqLineId}",
                            scheduleId=schedule_id,
                            estimateVersionId=est_ver_id,
                            activityId=act.activityId,
                            boqItemId=b.boqLineId,
                            itemCode=b.itemCode,
                            allocationMethod="quantity",
                            allocatedQuantity=b.billableQuantity,
                            allocationPercentage=pct,
                            allocatedAmountInr=fmt_inr(amt),
                            allocatedAmountPaise=paise,
                            assumptions=f"Auto-allocated 100% from BOQ line {b.itemCode}.",
                        )
                    )

    prev_floor_finish_anchor = prev_foundation_anchor
    last_finishes_nodes: list[ScheduleActivity] = []

    for idx, lvl in enumerate(levels):
        lid = lvl.id
        lname = lvl.name
        floor_tag = f"L{idx + 1}"

        lvl_cols = [c.id for c in project.elements.columns if c.levelId == lid]
        lvl_beams = [b.id for b in project.elements.beams if b.levelId == lid]
        lvl_slabs = [s.id for s in project.elements.slabs if s.levelId == lid]
        lvl_stairs = [st.id for st in project.elements.stairs if st.levelId == lid]
        lvl_walls = [w.id for w in project.elements.walls if w.levelId == lid]
        lvl_openings = [o.id for o in project.elements.openings if o.levelId == lid]
        lvl_rooms = [r.id for r in project.elements.rooms if r.levelId == lid]

        conc_boq = boq_by_cat_lvl.get(("concrete", lid), [])
        col_boq = [b for b in conc_boq if "COL" in b.itemCode]
        slab_beam_boq = [b for b in conc_boq if "COL" not in b.itemCode]
        stair_boq = boq_by_cat_lvl.get(("staircase", lid), [])
        mas_boq = boq_by_cat_lvl.get(("masonry", lid), [])
        open_boq = boq_by_cat_lvl.get(("doors_windows", lid), [])
        plast_boq = boq_by_cat_lvl.get(("plastering", lid), [])
        floor_boq = boq_by_cat_lvl.get(("flooring", lid), [])
        paint_boq = boq_by_cat_lvl.get(("painting", lid), [])

        floor_struct_anchor = prev_floor_finish_anchor

        # 1. Columns
        if lvl_cols or col_boq:
            q_col = sum(float(b.billableQuantity) for b in col_boq)
            p_col = prod_by_cat["concrete_column"]
            dur = compute_duration_from_productivity(
                q_col, p_col.outputPerCrewPerDay, 1.0, min_days=2.0
            )
            col_act = _add_act(
                ScheduleActivity(
                    activityId=f"act-{lid}-columns",
                    wbsId="wbs-3-structure",
                    code=f"{floor_tag}-COL",
                    name=f"{lname} — Column Construction",
                    category="concrete_column",
                    levelId=lid,
                    durationDays=dur,
                    calendarId=calendar_id,
                    quantity=round(q_col, 3),
                    quantityUnit="m3",
                    productivityId=p_col.productivityId,
                    productivityRate=p_col.outputPerCrewPerDay,
                    crewCount=1.0,
                    durationSource="quantity_derived",
                    linkedElementIds=lvl_cols,
                    bimRole="primary_construction",
                    assumptions=[
                        f"Derived from {round(q_col, 3)} m3 @ {p_col.outputPerCrewPerDay} m3/crew-day (demonstration rate)."
                    ],
                ),
                "res-rcc-crew",
            )
            _link_boq_and_cost(col_act, col_boq)
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{floor_struct_anchor.activityId}-{col_act.activityId}",
                    predecessorActivityId=floor_struct_anchor.activityId,
                    successorActivityId=col_act.activityId,
                )
            )
            floor_struct_anchor = col_act

        # 2. Slabs, Beams & Stairs
        if lvl_slabs or lvl_beams or lvl_stairs or slab_beam_boq or stair_boq:
            q_sb = sum(float(b.billableQuantity) for b in (slab_beam_boq + stair_boq))
            p_sb = prod_by_cat["concrete_slab"]
            dur = compute_duration_from_productivity(
                q_sb, p_sb.outputPerCrewPerDay, 1.0, min_days=3.0
            )
            slab_act = _add_act(
                ScheduleActivity(
                    activityId=f"act-{lid}-slab-beam",
                    wbsId="wbs-3-structure",
                    code=f"{floor_tag}-SLB",
                    name=f"{lname} — Slabs, Beams & Stair RCC",
                    category="concrete_slab",
                    levelId=lid,
                    durationDays=dur,
                    calendarId=calendar_id,
                    quantity=round(q_sb, 3),
                    quantityUnit="m3",
                    productivityId=p_sb.productivityId,
                    productivityRate=p_sb.outputPerCrewPerDay,
                    crewCount=1.0,
                    durationSource="quantity_derived",
                    linkedElementIds=lvl_slabs + lvl_beams + lvl_stairs,
                    bimRole="primary_construction",
                    assumptions=[
                        f"Derived from {round(q_sb, 3)} m3 (Column>Slab>Beam precedence) @ {p_sb.outputPerCrewPerDay} m3/crew-day."
                    ],
                ),
                "res-rcc-crew",
            )
            _link_boq_and_cost(slab_act, slab_beam_boq + stair_boq)
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{floor_struct_anchor.activityId}-{slab_act.activityId}",
                    predecessorActivityId=floor_struct_anchor.activityId,
                    successorActivityId=slab_act.activityId,
                )
            )
            floor_struct_anchor = slab_act

        # 3. Masonry Walls
        mas_act: ScheduleActivity | None = None
        if lvl_walls or mas_boq:
            q_mas = sum(float(b.billableQuantity) for b in mas_boq)
            p_mas = prod_by_cat["masonry"]
            dur = compute_duration_from_productivity(
                q_mas, p_mas.outputPerCrewPerDay, 1.0, min_days=2.0
            )
            mas_act = _add_act(
                ScheduleActivity(
                    activityId=f"act-{lid}-masonry",
                    wbsId="wbs-4-masonry",
                    code=f"{floor_tag}-MAS",
                    name=f"{lname} — Masonry Walls",
                    category="masonry",
                    levelId=lid,
                    durationDays=dur,
                    calendarId=calendar_id,
                    quantity=round(q_mas, 3),
                    quantityUnit="m3",
                    productivityId=p_mas.productivityId,
                    productivityRate=p_mas.outputPerCrewPerDay,
                    crewCount=1.0,
                    durationSource="quantity_derived",
                    linkedElementIds=lvl_walls,
                    bimRole="primary_construction",
                    assumptions=[
                        f"Derived from {round(q_mas, 3)} m3 net masonry @ {p_mas.outputPerCrewPerDay} m3/crew-day."
                    ],
                ),
                "res-masonry-crew",
            )
            _link_boq_and_cost(mas_act, mas_boq)
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{floor_struct_anchor.activityId}-{mas_act.activityId}",
                    predecessorActivityId=floor_struct_anchor.activityId,
                    successorActivityId=mas_act.activityId,
                )
            )

        anchor_after_mas = mas_act or floor_struct_anchor

        # 4. Doors & Windows
        open_act: ScheduleActivity | None = None
        if lvl_openings or open_boq:
            q_op = max(float(len(lvl_openings)), sum(float(b.billableQuantity) for b in open_boq))
            p_op = prod_by_cat["doors_windows"]
            dur = compute_duration_from_productivity(
                q_op, p_op.outputPerCrewPerDay, 1.0, min_days=1.0
            )
            open_act = _add_act(
                ScheduleActivity(
                    activityId=f"act-{lid}-openings",
                    wbsId="wbs-5-openings",
                    code=f"{floor_tag}-DRW",
                    name=f"{lname} — Door & Window Installation",
                    category="doors_windows",
                    levelId=lid,
                    durationDays=dur,
                    calendarId=calendar_id,
                    quantity=round(q_op, 1),
                    quantityUnit="nos",
                    productivityId=p_op.productivityId,
                    productivityRate=p_op.outputPerCrewPerDay,
                    crewCount=1.0,
                    durationSource="quantity_derived",
                    linkedElementIds=lvl_openings,
                    bimRole="primary_construction",
                    assumptions=[
                        f"Derived from {int(q_op)} openings @ {p_op.outputPerCrewPerDay} nos/crew-day."
                    ],
                ),
                "res-carpenter-crew",
            )
            _link_boq_and_cost(open_act, open_boq)
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{anchor_after_mas.activityId}-{open_act.activityId}",
                    predecessorActivityId=anchor_after_mas.activityId,
                    successorActivityId=open_act.activityId,
                )
            )

        # Optional MEP rough-in template per floor (non-geometric allowance)
        finish_pred = open_act or anchor_after_mas
        if include_non_modelled_templates and idx == 0:
            mep_act = _add_act(
                ScheduleActivity(
                    activityId="act-tpl-mep",
                    wbsId="wbs-6-mep",
                    code="TPL-MEP",
                    name="Electrical & Plumbing Rough-In [Unmodelled Template]",
                    category="mep",
                    durationDays=4.0,
                    calendarId=calendar_id,
                    durationSource="allowance",
                    bimRole="non_geometric",
                    assumptions=[
                        "Optional non-geometric MEP rough-in template; piping/conduits are not BIM-modelled."
                    ],
                )
            )
            mep_boq = [b for b in takeoff.boqLines if b.workCategory == "allowances"]
            _link_boq_and_cost(mep_act, mep_boq)
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{anchor_after_mas.activityId}-{mep_act.activityId}",
                    predecessorActivityId=anchor_after_mas.activityId,
                    successorActivityId=mep_act.activityId,
                )
            )
            finish_pred = mep_act

        # 5. Plastering
        plast_act: ScheduleActivity | None = None
        if plast_boq:
            q_pl = sum(float(b.billableQuantity) for b in plast_boq)
            p_pl = prod_by_cat["plastering"]
            dur = compute_duration_from_productivity(
                q_pl, p_pl.outputPerCrewPerDay, 1.0, min_days=2.0
            )
            plast_act = _add_act(
                ScheduleActivity(
                    activityId=f"act-{lid}-plaster",
                    wbsId="wbs-7-finishes",
                    code=f"{floor_tag}-PLS",
                    name=f"{lname} — Internal & External Plastering",
                    category="plastering",
                    levelId=lid,
                    durationDays=dur,
                    calendarId=calendar_id,
                    quantity=round(q_pl, 2),
                    quantityUnit="m2",
                    productivityId=p_pl.productivityId,
                    productivityRate=p_pl.outputPerCrewPerDay,
                    crewCount=1.0,
                    durationSource="quantity_derived",
                    linkedElementIds=lvl_walls,
                    bimRole="finish",
                    assumptions=[
                        f"Finish activity derived from {round(q_pl, 2)} m2 plaster area @ {p_pl.outputPerCrewPerDay} m2/crew-day."
                    ],
                ),
                "res-finish-crew",
            )
            _link_boq_and_cost(plast_act, plast_boq)
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{finish_pred.activityId}-{plast_act.activityId}",
                    predecessorActivityId=finish_pred.activityId,
                    successorActivityId=plast_act.activityId,
                )
            )
            if open_act is not None and finish_pred.activityId != open_act.activityId:
                deps.append(
                    ActivityDependency(
                        dependencyId=f"dep-{open_act.activityId}-{plast_act.activityId}",
                        predecessorActivityId=open_act.activityId,
                        successorActivityId=plast_act.activityId,
                    )
                )

        # 6. Flooring & Skirting
        flr_act: ScheduleActivity | None = None
        if floor_boq:
            q_fl = sum(float(b.billableQuantity) for b in floor_boq if b.unit == "m2")
            p_fl = prod_by_cat["flooring"]
            dur = compute_duration_from_productivity(
                q_fl, p_fl.outputPerCrewPerDay, 1.0, min_days=2.0
            )
            flr_act = _add_act(
                ScheduleActivity(
                    activityId=f"act-{lid}-flooring",
                    wbsId="wbs-7-finishes",
                    code=f"{floor_tag}-FLR",
                    name=f"{lname} — Flooring & Skirting",
                    category="flooring",
                    levelId=lid,
                    durationDays=dur,
                    calendarId=calendar_id,
                    quantity=round(q_fl, 2),
                    quantityUnit="m2",
                    productivityId=p_fl.productivityId,
                    productivityRate=p_fl.outputPerCrewPerDay,
                    crewCount=1.0,
                    durationSource="quantity_derived",
                    linkedElementIds=lvl_slabs or lvl_rooms,
                    bimRole="finish",
                    assumptions=[
                        f"Derived from {round(q_fl, 2)} m2 clear internal flooring area."
                    ],
                ),
                "res-finish-crew",
            )
            _link_boq_and_cost(flr_act, floor_boq)
            pred_for_flr = plast_act or finish_pred
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{pred_for_flr.activityId}-{flr_act.activityId}",
                    predecessorActivityId=pred_for_flr.activityId,
                    successorActivityId=flr_act.activityId,
                )
            )

        # 7. Painting
        pnt_act: ScheduleActivity | None = None
        if paint_boq:
            q_pt = sum(float(b.billableQuantity) for b in paint_boq if b.unit == "m2")
            p_pt = prod_by_cat["painting"]
            dur = compute_duration_from_productivity(
                q_pt, p_pt.outputPerCrewPerDay, 1.0, min_days=1.0
            )
            pnt_act = _add_act(
                ScheduleActivity(
                    activityId=f"act-{lid}-painting",
                    wbsId="wbs-7-finishes",
                    code=f"{floor_tag}-PNT",
                    name=f"{lname} — Interior Painting",
                    category="painting",
                    levelId=lid,
                    durationDays=dur,
                    calendarId=calendar_id,
                    quantity=round(q_pt, 2),
                    quantityUnit="m2",
                    productivityId=p_pt.productivityId,
                    productivityRate=p_pt.outputPerCrewPerDay,
                    crewCount=1.0,
                    durationSource="quantity_derived",
                    linkedElementIds=lvl_walls,
                    bimRole="finish",
                    assumptions=[
                        f"Derived from {round(q_pt, 2)} m2 paint area @ {p_pt.outputPerCrewPerDay} m2/crew-day."
                    ],
                ),
                "res-paint-crew",
            )
            _link_boq_and_cost(pnt_act, paint_boq)
            pred_for_pnt = flr_act or plast_act or finish_pred
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{pred_for_pnt.activityId}-{pnt_act.activityId}",
                    predecessorActivityId=pred_for_pnt.activityId,
                    successorActivityId=pnt_act.activityId,
                )
            )

        last_finishes_nodes.append(pnt_act or flr_act or plast_act or finish_pred)
        # Upper level structure starts after previous level slab/structure completes
        prev_floor_finish_anchor = floor_struct_anchor

    # Final Inspection & Handover Milestone
    insp = _add_act(
        ScheduleActivity(
            activityId="act-final-inspection",
            wbsId="wbs-8-handover",
            code="QA-99",
            name="Final Quality Inspection & Snagging",
            category="inspection",
            durationDays=2.0,
            calendarId=calendar_id,
            durationSource="user_entered",
            bimRole="inspection",
            assumptions=["Inspection activity does not alter geometric build status."],
        )
    )
    for lf_node in last_finishes_nodes:
        if lf_node.activityId != insp.activityId:
            deps.append(
                ActivityDependency(
                    dependencyId=f"dep-{lf_node.activityId}-{insp.activityId}",
                    predecessorActivityId=lf_node.activityId,
                    successorActivityId=insp.activityId,
                )
            )
    handover = _add_act(
        ScheduleActivity(
            activityId="act-handover-ms",
            wbsId="wbs-8-handover",
            code="MS-99",
            name="Project Handover Milestone",
            activityType="milestone",
            category="handover",
            durationDays=0.0,
            calendarId=calendar_id,
            durationSource="milestone",
            bimRole="non_geometric",
        )
    )
    deps.append(
        ActivityDependency(
            dependencyId=f"dep-{insp.activityId}-{handover.activityId}",
            predecessorActivityId=insp.activityId,
            successorActivityId=handover.activityId,
        )
    )

    if len(activities) <= 3:
        missing_inputs.append(
            "Model currently has sparse BIM elements; draw walls/slabs/columns for full quantity-derived schedule."
        )

    return GeneratedSchedulePreview(
        projectId=str(project.projectId),
        sourceProjectRevision=project.revision,
        sourceQuantityRunId=takeoff.runId,
        sourceEstimateVersionId=est_ver_id or None,
        wbsNodes=wbs_nodes,
        activities=activities,
        dependencies=deps,
        resources=resources,
        resourceAssignments=assignments,
        costAllocations=allocations,
        missingInputs=missing_inputs,
        assumptions=[
            "All productivity-based durations use clearly labelled ILLUSTRATIVE demonstration rates.",
            "Linear crew scaling assumed; actual site productivity depends on logistics, curing & approvals.",
            "Approval merges activities cleanly without duplicating existing activityIds.",
        ],
    )


def merge_generated_preview_into_schedule(
    schedule: PlanningSchedule, preview: GeneratedSchedulePreview
) -> PlanningSchedule:
    """Idempotently merge approved preview items into `schedule` without duplicating IDs."""
    existing_wbs = {w.wbsId for w in schedule.wbsNodes}
    for w in preview.wbsNodes:
        if w.wbsId not in existing_wbs:
            schedule.wbsNodes.append(w)

    existing_res = {r.resourceId for r in schedule.resources}
    for r in preview.resources:
        if r.resourceId not in existing_res:
            schedule.resources.append(r)

    existing_acts = {a.activityId for a in schedule.activities}
    for a in preview.activities:
        if a.activityId not in existing_acts:
            schedule.activities.append(a)

    existing_deps = {
        (d.predecessorActivityId, d.successorActivityId, d.relationshipType)
        for d in schedule.dependencies
    }
    for d in preview.dependencies:
        k = (d.predecessorActivityId, d.successorActivityId, d.relationshipType)
        if k not in existing_deps:
            schedule.dependencies.append(d)

    existing_asg = {(x.activityId, x.resourceId) for x in schedule.resourceAssignments}
    for x in preview.resourceAssignments:
        if (x.activityId, x.resourceId) not in existing_asg:
            schedule.resourceAssignments.append(x)

    existing_alc = {(a.activityId, a.boqItemId) for a in schedule.costAllocations}
    for alc in preview.costAllocations:
        if (alc.activityId, alc.boqItemId) not in existing_alc:
            alc_copy = alc.model_copy(update={"scheduleId": schedule.scheduleId})
            schedule.costAllocations.append(alc_copy)

    schedule.sourceProjectRevision = preview.sourceProjectRevision
    if preview.sourceQuantityRunId:
        schedule.sourceQuantityRunId = preview.sourceQuantityRunId
    if preview.sourceEstimateVersionId:
        schedule.sourceEstimateVersionId = preview.sourceEstimateVersionId
    return schedule
