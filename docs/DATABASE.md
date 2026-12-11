# Database Architecture

- **Engine**: PostgreSQL 16.16 (`buildmind-postgres` Docker container on `127.0.0.1:5434`, database `buildmind`, driver `psycopg` v3).
- **Migrations**: Alembic (`alembic.ini` -> `apps/api/migrations`):
  - `20261210_0001`: Phase 0 canonical project & command audit tables (`5` tables).
  - `20261211_0002`: Phase 3 estimation, rate catalog, quantity & export tables (`+7` tables).
  - `20261211_0003`: Phase 4 scheduling, calendars, productivity, immutable baselines, append-only progress, element/BOQ links & cash-flow runs (`+8` tables -> `21` total relations including `alembic_version`, verified via `\dt`).
- **Phase 4 Tables**:
  - `construction_calendars`: Seeded & user-versioned working calendars (concurrent-safe `ON CONFLICT DO NOTHING` seeding).
  - `productivity_records`: Seeded demonstration & user-verified output rates.
  - `planning_schedules`: Mutable working schedule header + canonical `schedule_json`, linked to `projects.id` and source revisions.
  - `schedule_versions`: Immutable saved baselines & snapshots (`uq_schedule_versions_sched_ver`), preserving `schedule_json` and `cpm_result_json`.
  - `schedule_calculation_runs`: Cached CPM outputs keyed by `(schedule_id, schedule_revision)`.
  - `progress_records`: Append-only timestamped actual site progress & cost logs.
  - `activity_element_links`: SHA-256 keyed relational projection of `(schedule_id, activity_id)` to BIM `element_id` & `boq_item_id` (`allocated_paise`).
  - `cashflow_runs`: Cached cash-flow, S-curve & EVM computation snapshots.

