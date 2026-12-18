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
    assert script.get_heads() == ["0042"]          # S6-SCH: 0042 revises 0041, which revises 0039 (S6-BOM: 0038, 0039; S6-INTEG 0032)
    chain = [r.revision for r in script.walk_revisions()]
    assert chain[:17] == ["0042", "0041", "0039", "0038", "0032", "0031", "0030", "0029", "0028", "0027", "0026", "0025",
                          "0024", "0023", "0020", "0016", "0014"]
