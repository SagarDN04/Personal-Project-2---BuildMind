"""Hierarchical Work Breakdown Structure (WBS) validation, defaults & roll-ups."""

from __future__ import annotations

from collections import defaultdict

from buildmind_scheduling.models import ScheduledActivityResult, WBSNode


def default_residential_wbs(level_ids: list[str] | None = None) -> list[WBSNode]:
    """Return a structured residential construction WBS clearly separating measured vs unmodelled scope."""
    lvls = level_ids or []
    return [
        WBSNode(
            wbsId="wbs-1-planning",
            code="1",
            name="Project Planning & Approvals",
            sortOrder=1,
            scopeClassification="user_defined",
        ),
        WBSNode(
            wbsId="wbs-2-substructure",
            code="2",
            name="Site Prep, Excavation & Foundation (Unmodelled Template)",
            sortOrder=2,
            scopeClassification="allowance",
        ),
        WBSNode(
            wbsId="wbs-3-structure",
            code="3",
            name="Structural Frame, Slabs & Staircase",
            sortOrder=3,
            scopeClassification="measured",
            linkedLevelIds=lvls,
        ),
        WBSNode(
            wbsId="wbs-4-masonry",
            code="4",
            name="Masonry Walls",
            sortOrder=4,
            scopeClassification="measured",
            linkedLevelIds=lvls,
        ),
        WBSNode(
            wbsId="wbs-5-openings",
            code="5",
            name="Doors & Windows",
            sortOrder=5,
            scopeClassification="measured",
            linkedLevelIds=lvls,
        ),
        WBSNode(
            wbsId="wbs-6-mep",
            code="6",
            name="Plumbing & Electrical Rough-In (Allowance)",
            sortOrder=6,
            scopeClassification="allowance",
        ),
        WBSNode(
            wbsId="wbs-7-finishes",
            code="7",
            name="Plastering, Flooring & Painting Finishes",
            sortOrder=7,
            scopeClassification="measured",
            linkedLevelIds=lvls,
        ),
        WBSNode(
            wbsId="wbs-8-handover",
            code="8",
            name="Inspection & Handover",
            sortOrder=8,
            scopeClassification="user_defined",
        ),
    ]


def validate_wbs_tree(nodes: list[WBSNode]) -> None:
    """Validate unique WBS IDs, valid parent references, and zero parent-child cycles."""
    by_id: dict[str, WBSNode] = {}
    for n in nodes:
        if n.wbsId in by_id:
            raise ValueError(f"Duplicate WBS node ID '{n.wbsId}'.")
        by_id[n.wbsId] = n

    for n in nodes:
        if n.parentWbsId is not None and n.parentWbsId not in by_id:
            raise ValueError(
                f"WBS node '{n.wbsId}' references missing parent '{n.parentWbsId}'."
            )

    # Cycle detection
    for n in nodes:
        seen: set[str] = set()
        cur: str | None = n.wbsId
        while cur is not None:
            if cur in seen:
                raise ValueError(f"Cyclic WBS hierarchy detected involving '{cur}'.")
            seen.add(cur)
            cur = by_id[cur].parentWbsId


def rollup_wbs_metrics(
    nodes: list[WBSNode], scheduled: list[ScheduledActivityResult]
) -> dict[str, dict[str, object]]:
    """Roll up earliest start, latest finish, allocated cost, and weighted progress per WBS node."""
    children: dict[str | None, list[str]] = defaultdict(list)
    for n in nodes:
        children[n.parentWbsId].append(n.wbsId)

    direct_acts: dict[str, list[ScheduledActivityResult]] = defaultdict(list)
    for act in scheduled:
        if act.activityType != "summary":
            direct_acts[act.wbsId].append(act)

    cache: dict[str, dict[str, object]] = {}

    def _compute(wbs_id: str) -> dict[str, object]:
        if wbs_id in cache:
            return cache[wbs_id]
        bucket: list[ScheduledActivityResult] = list(direct_acts.get(wbs_id, []))
        starts = [a.earlyStartDate for a in bucket]
        finishes = [a.earlyFinishDate for a in bucket]
        cost_paise = sum(a.allocatedCostPaise for a in bucket)
        pct_num = sum(a.physicalPercentComplete * max(1, a.allocatedCostPaise) for a in bucket)
        pct_den = sum(max(1, a.allocatedCostPaise) for a in bucket)

        for cid in children.get(wbs_id, []):
            sub = _compute(cid)
            if sub["startDate"]:
                starts.append(str(sub["startDate"]))
            if sub["finishDate"]:
                finishes.append(str(sub["finishDate"]))
            cost_paise += int(sub["allocatedCostPaise"])  # type: ignore[arg-type]
            if int(sub["_weightDen"]) > 0:  # type: ignore[arg-type]
                pct_num += float(sub["_weightNum"])  # type: ignore[arg-type]
                pct_den += int(sub["_weightDen"])  # type: ignore[arg-type]

        res: dict[str, object] = {
            "startDate": min(starts) if starts else None,
            "finishDate": max(finishes) if finishes else None,
            "allocatedCostPaise": cost_paise,
            "allocatedCostInr": f"{cost_paise / 100:.2f}",
            "percentComplete": round(pct_num / pct_den, 2) if pct_den > 0 else 0.0,
            "_weightNum": pct_num,
            "_weightDen": pct_den,
        }
        cache[wbs_id] = res
        return res

    for n in nodes:
        _compute(n.wbsId)
    return {
        k: {key: val for key, val in v.items() if not key.startswith("_")}
        for k, v in cache.items()
    }
