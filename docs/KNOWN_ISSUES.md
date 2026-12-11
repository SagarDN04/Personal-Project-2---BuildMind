# Known Issues and Phase 4 Limitations

1. **Demonstration Rates & Productivity**: Default Kolhapur cost rates (`cat-kolhapur-demo`) and seeded productivity records (`productivity_records`) are explicitly labelled `demonstration` for workflow and math testing only — not official Maharashtra PWD CSR/DSR schedules or live market/contractor benchmarks.
2. **Non-Resource-Leveled CPM**: Resource demand and daily crew over-allocation conflicts are calculated and surfaced (`resourceLeveled = false`), but automatic resource-constrained leveling and AI/OR-Tools schedule optimization belong to Phase 6.
3. **Mixed-Calendar Generalized Lags**: Cross-calendar `FS` (lag >= 0), `SS`, and `FF` transitions map deterministically through calendar dates, while negative lags or `SF` links across differing calendars are rejected explicitly (`UNSUPPORTED_MIXED_CALENDAR_LAG`) to avoid ambiguous interpretations.
4. **Conceptual BIM & Allowances Disclaimer**: Columns, beams, slabs, stairs, unmodelled template activities (site prep, excavation, foundation, MEP), and payment cash-flow terms do not replace engineered structural calculations, bar-bending schedules, or contractual financial advice.
5. **AI / RAG / Compliance / Auth**: Groq LLM integration, Qdrant RAG, DCR code checking (Phases 5–6), and JWT authentication / multi-user RBAC (Phase 7) are intentionally excluded from Phase 4.
