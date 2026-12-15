"""The migration chain has exactly one head (PR-S3IMP-005): parallel branches that each add a migration on the same
parent would otherwise pass alone and fail on ``main`` with "Multiple head revisions are present"."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[2]


def test_the_migration_chain_has_exactly_one_head():
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["0028"]          # PH-05-CONTRACT: 0026 → 0027 → 0028 revise 0025 (S3-ST)
    chain = [r.revision for r in script.walk_revisions()]
    assert chain[:9] == ["0028", "0027", "0026", "0025", "0024", "0023", "0020", "0016", "0014"]
