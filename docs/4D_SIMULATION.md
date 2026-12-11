# 4D BIM Construction Simulation (`simulation.py`)

Implemented in [simulation.py](file:///C:/Sagar/Personal%20Project%202/BuildMind/packages/scheduling/buildmind_scheduling/simulation.py), [Simulation4DPage.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/pages/Simulation4DPage.tsx), and [Viewer3DCanvas.tsx](file:///C:/Sagar/Personal%20Project%202/BuildMind/apps/web/src/viewer3d/Viewer3DCanvas.tsx).

## Simulation Modes & Element Roles
- **Three Modes**: `baseline` (against latest saved `schedule_versions` baseline), `current` (against active CPM schedule), and `actual` (strictly driven by `progress_records`).
- **No Wall-Clock Guessing**: In `actual` mode without site progress records, elements render in `no_actual_data` state with an explicit UI notice — never guessed from today's date.
- **Role Distinction**: Only `primary_construction` and `finish` activities alter 3D element built status (`future`, `in_progress`, `completed`, `delayed`, `no_actual_data`). `inspection`, `procurement`, and `non_geometric` activities display in the side schedule tracker without falsely marking slabs or walls built.
- **Mesh Reuse**: Three.js geometries remain cached per canonical `geometry3d.revision`; timeline scrubbing updates material colors/opacity (`resolveSimMaterial`) in place without rebuilding `BufferGeometry`.
