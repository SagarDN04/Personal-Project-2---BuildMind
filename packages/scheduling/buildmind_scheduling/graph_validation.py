"""Dependency graph validation, cycle path reporting & topological sorting."""

from __future__ import annotations

from collections import defaultdict, deque

from buildmind_scheduling.models import (
    ActivityDependency,
    PlanningSchedule,
    ScheduleActivity,
    ScheduleIssue,
)


class ScheduleGraphError(ValueError):
    """Raised when dependency topology, calendars, or references are invalid."""

    def __init__(self, code: str, message: str, cycle_path: list[str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.cycle_path = cycle_path or []


def validate_dependency_graph(
    schedule: PlanningSchedule,
) -> tuple[list[ScheduleActivity], list[ActivityDependency], list[str], list[ScheduleIssue]]:
    """
    Validate activities & dependencies, verify DAG acyclicity (returning exact cycle path on error),
    and compute deterministic topological order over non-summary activities.
    """
    issues: list[ScheduleIssue] = []
    act_by_id: dict[str, ScheduleActivity] = {}
    for a in schedule.activities:
        if a.activityId in act_by_id:
            raise ScheduleGraphError(
                "DUPLICATE_ACTIVITY_ID",
                f"Duplicate activityId '{a.activityId}'.",
            )
        act_by_id[a.activityId] = a

    wbs_ids = {w.wbsId for w in schedule.wbsNodes}
    if wbs_ids:
        for a in schedule.activities:
            if a.wbsId not in wbs_ids:
                raise ScheduleGraphError(
                    "MISSING_WBS_REFERENCE",
                    f"Activity '{a.code}' references missing WBS node '{a.wbsId}'.",
                )

    seen_edges: set[tuple[str, str, str]] = set()
    valid_deps: list[ActivityDependency] = []
    adj: dict[str, list[str]] = defaultdict(list)
    indegree: dict[str, int] = {
        a.activityId: 0 for a in schedule.activities if a.activityType != "summary"
    }

    for d in schedule.dependencies:
        if d.predecessorActivityId not in act_by_id:
            raise ScheduleGraphError(
                "MISSING_ACTIVITY_REFERENCE",
                f"Dependency '{d.dependencyId}' references missing predecessor '{d.predecessorActivityId}'.",
            )
        if d.successorActivityId not in act_by_id:
            raise ScheduleGraphError(
                "MISSING_ACTIVITY_REFERENCE",
                f"Dependency '{d.dependencyId}' references missing successor '{d.successorActivityId}'.",
            )
        if d.predecessorActivityId == d.successorActivityId:
            raise ScheduleGraphError(
                "SELF_DEPENDENCY",
                f"Activity '{d.predecessorActivityId}' cannot depend on itself.",
            )
        if act_by_id[d.predecessorActivityId].activityType == "summary" or (
            act_by_id[d.successorActivityId].activityType == "summary"
        ):
            raise ScheduleGraphError(
                "SUMMARY_DEPENDENCY_UNSUPPORTED",
                "Summary activities derive dates from children and cannot hold direct dependencies.",
            )
        key = (d.predecessorActivityId, d.successorActivityId, d.relationshipType)
        if key in seen_edges:
            raise ScheduleGraphError(
                "DUPLICATE_DEPENDENCY",
                f"Duplicate {d.relationshipType} dependency between '{d.predecessorActivityId}' and '{d.successorActivityId}'.",
            )
        seen_edges.add(key)

        if d.lagDays < 0 and not schedule.allowNegativeLag:
            raise ScheduleGraphError(
                "NEGATIVE_LAG_DISABLED",
                f"Negative lag ({d.lagDays}d) rejected because allowNegativeLag is disabled.",
            )

        pred_cal = act_by_id[d.predecessorActivityId].calendarId or schedule.calendarId
        succ_cal = act_by_id[d.successorActivityId].calendarId or schedule.calendarId
        if pred_cal != succ_cal and (d.relationshipType == "SF" or d.lagDays < 0):
            raise ScheduleGraphError(
                "UNSUPPORTED_MIXED_CALENDAR_LAG",
                (
                    f"Mixed-calendar {d.relationshipType} dependency with lag={d.lagDays} between "
                    f"'{act_by_id[d.predecessorActivityId].code}' ({pred_cal}) and "
                    f"'{act_by_id[d.successorActivityId].code}' ({succ_cal}) is rejected as ambiguous."
                ),
            )

        valid_deps.append(d)
        adj[d.predecessorActivityId].append(d.successorActivityId)
        indegree[d.successorActivityId] += 1

    # Kahn topological sort
    q: deque[str] = deque(
        sorted(
            (aid for aid, deg in indegree.items() if deg == 0),
            key=lambda x: (act_by_id[x].sortOrder, act_by_id[x].code, x),
        )
    )
    topo_order: list[str] = []
    while q:
        u = q.popleft()
        topo_order.append(u)
        for v in sorted(adj.get(u, [])):
            indegree[v] -= 1
            if indegree[v] == 0:
                q.append(v)

    if len(topo_order) != len(indegree):
        cycle_path = _find_cycle_path(indegree.keys(), adj, act_by_id)
        raise ScheduleGraphError(
            "DEPENDENCY_CYCLE_DETECTED",
            f"Cyclic dependency detected: {' -> '.join(cycle_path)}",
            cycle_path=cycle_path,
        )

    # Disconnected non-summary notice when multiple leaves have no predecessors and >1 root
    has_pred = {d.successorActivityId for d in valid_deps}
    roots = [aid for aid in topo_order if aid not in has_pred]
    if len(roots) > 1 and len(topo_order) > 1:
        issues.append(
            ScheduleIssue(
                code="MULTIPLE_START_ACTIVITIES",
                severity="info",
                message=f"Schedule has {len(roots)} parallel start activities.",
                activityIds=roots,
            )
        )

    return (schedule.activities, valid_deps, topo_order, issues)


def _find_cycle_path(
    nodes: object,
    adj: dict[str, list[str]],
    act_by_id: dict[str, ScheduleActivity],
) -> list[str]:
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    stack: list[str] = []

    def dfs(u: str) -> list[str] | None:
        state[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            st = state.get(v, 0)
            if st == 1:
                idx = stack.index(v)
                cyc = stack[idx:] + [v]
                return [f"{act_by_id[x].code} ({x})" for x in cyc]
            if st == 0:
                found = dfs(v)
                if found is not None:
                    return found
        stack.pop()
        state[u] = 2
        return None

    for n in nodes:  # type: ignore[attr-defined]
        if state.get(n, 0) == 0:
            found = dfs(n)
            if found is not None:
                return found
    return ["cycle"]
