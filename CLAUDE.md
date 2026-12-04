# Working rules for this repository

- The architecture authority is `docs/architecture/src/` (Rev 3.0). Machine contracts in `contracts/` are the implementation authority. A conflict between them is a discrepancy to record, not to resolve silently.
- Status words matter: nothing is APPROVED unless the owner approved it. Record new decisions in `docs/architecture/registers/register_data.py` and as `docs/adr/DR-nnn.md`.
- Never invent manufacturer data or standard clause values. Test data are labelled FIXTURE.
- UNKNOWN is never defaulted; out-of-validity results are reported, never extrapolated silently.
- Each module (`src/peep/<module>`) owns its tables; other modules use its ports, never its tables.
- `pytest -q` must pass before every commit; the worksheets in `worksheets/` are golden vectors.
- Commit messages: imperative, reference the increment and IDs (e.g. `S1: entity registry (DR-010)`).
