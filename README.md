# PEEP — Power Electronics Engineering Platform

PEEP holds the engineering model of a power-electronics product (topology, parameters per operating point, components), runs the design calculations, and tracks what every result depends on. When something changes, PEEP shows what has gone stale across analysis, BOM, schematic, firmware and verification.

**Status:** pre-alpha. Architecture is defined in Rev 3.0 (draft for review). Implementation starts with increment S1.

## Repository layout

| Path | Content |
|---|---|
| `docs/architecture/src/` | Architecture and Detailed Design Master Rev 3.0, markdown source (Parts A–T, appendices) |
| `docs/architecture/diagrams/`, `img/` | Diagram sources (Mermaid, Graphviz, matplotlib) and renders |
| `docs/architecture/registers/` | Single source for ADR, open decisions, risks, RTM, reconciliation (`register_data.py`) + CSV |
| `docs/architecture/build/` | Build of the Word/PDF master (pandoc + LibreOffice) |
| `docs/adr/` | Architecture decision records |
| `worksheets/` | Executable reference calculations (golden vectors) |
| `src/peep/` | Application code, one package per module (MOD-01…MOD-17) |
| `tests/` | Tests; `tests/golden/` keeps the worksheets green |
| `migrations/` | Database migrations (Alembic, forward-only) |
| `contracts/` | OpenAPI and JSON schemas |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                        # golden-vector checks
python tools/install/new_env.py --user "$USER"   # once: .env and secrets/ (git-ignored)
docker compose up -d db          # PostgreSQL for S1 work
```

Local stack with the API on Windows (Docker Desktop): `docs/install/WINDOWS_DOCKER_DESKTOP.md`.

## Plan (one-month prototype)

| Week | Scope |
|---|---|
| 1 | Revisions and freeze, entity registry, 2L inverter topology, parameters per operating point, API |
| 2 | Calculation engine (G-01…G-15), constraint checks, replay, basic web UI |
| 3 | Impact engine, component selection, BOM, KiCad netlist/BOM export |
| 4 | MCU pin allocation and firmware config, NPC topology, hardening, demo |

The prototype is not a validated engineering tool: component data in tests are FIXTURES, and models are not yet calibrated against hardware (see `docs/architecture/src/T_governance.md`, T.8).
