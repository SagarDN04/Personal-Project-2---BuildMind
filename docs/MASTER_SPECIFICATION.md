# BuildMind — Master Development Specification V3.0 (Reference Summary)

Authoritative engineering guidelines for BuildMind:
1. **Single Source of Truth**: Canonical versioned JSON `ProjectModel` (`schemaVersion`, `revision`, `projectId`, `createdAt`, `updatedAt`, region/units/currency, levels, materials, walls, openings, rooms, and future structural/drafting collections).
2. **Centralized Command Bus**: Server-resolved actor identity, typed payload validation, optimistic revision lock (`expectedRevision`), duplicate command idempotency (`commandId`), candidate execution, geometry validation, atomic commit, revision increment, and persistent Undo/Redo.
3. **Deterministic Engineering Engines**: Geometry (`packages/geometry` + Shapely), quantities, costing, scheduling, and statutory compliance are strictly deterministic; LLMs never act as calculators.
4. **Human-in-the-Loop AI**: Proposals are simulated, validated, previewed, and committed only on explicit approval matching `baseRevision` and `proposalHash`.
5. **Stack**: React + TypeScript + Vite + Zustand + Zod; Python 3.11 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic + PostgreSQL 16 (`psycopg` v3) + Shapely; Groq API (Phase 5+, inactive in Phases 0–4).
