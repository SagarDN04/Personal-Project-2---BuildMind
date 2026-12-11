# Interactive Gantt Chart & CPM Network Workspace

Implemented in [InteractiveGanttAndNetwork.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/components/InteractiveGanttAndNetwork.tsx) and [GanttWorkspacePage.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/pages/GanttWorkspacePage.tsx).

## Capabilities
- **Dual-Pane Gantt**: Synchronized left spreadsheet table (Code, Activity/WBS, inline editable working duration, ES/EF dates, Predecessors, Total Float, Allocated Cost INR) and custom zero-license SVG timeline (`Day | Week | Month` scales, critical crimson bars, delayed amber highlights, Milestone diamonds, baseline ghost bars, FS/SS/FF/SF orthogonal dependency paths, physical progress overlays).
- **WBS Collapse & Filtering**: Collapsible WBS group chips, text search, and Critical-Path-Only filter.
- **CPM Network Diagram**: Topological rank-spaced SVG node-link graph showing `Code (Dur)`, `ES / EF`, `LS / LF / TF`, and highlighted driving critical paths.
- **Schedule Commands & Constraints**: Clicking any activity opens its inspector to configure `ASAP | SNET | FNLT | MSO | MFO` constraints, save immutable baselines, and compare drift against saved baselines.
