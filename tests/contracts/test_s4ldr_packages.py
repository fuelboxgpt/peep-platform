"""S4-LDR (OI-155; DR-084, PROPOSED): known bug type KB-4 of ``tasks/S4-LDR/TASK_BRIEF.md`` — a package file, the
2.14.0 build script or a migration is touched to "help" the loader fix. No database.

The fix is a core change of ``src/peep/knowledge/loader.py`` only (AC-5): published package files are never edited
(C MOD-04), no migration is added (S_roadmap §S4 "DB changes: None structural"). The byte values below were recorded on
``28a630b`` (merge of PR #44), the base of the task; ``HASHES.json`` is not a package and is left out (later tasks add
rows to it). The commit check reads the S4-LDR commits from git and is skipped only where the history is not present
(the CI checkout is two commits deep) — S4LDR-N-01.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"

PACKAGE_FILES = {
    "methods.ac@1.0.0.json": "5a3b7aa4a4b8c2d21240e95de96deeefc2f60473be02de6b6684608f6a913332",
    "methods.dclink@1.0.0.json": "b880ddaf2483cf6b6d5f124b418d2619c6900387e2b7c9058bb7e7ff71757c62",
    "methods.efficiency@1.0.0.json": "c3cd670038c95921261f23f196f23981ba1f4296d0cfd1cb123921820b754d2b",
    "methods.losses@1.0.0.json": "58186bb82c7077875d46cbd4df8a9bfb38687111938ab6ba1d1c31c6c8339adf",
    "methods.losses@1.1.0.json": "4e9374169e1ae247bc87651eedad614548185d5f6a82b7eb660d91c7f7f92a8e",
    "methods.magnetics@1.0.0.json": "0486d375e013ab6409995c44a900a591e8b2b5a3d16b0137df1dacb21656314c",
    "methods.magnetics@1.1.0.json": "a16f87c078e04c6ba589e34a37a13ebada02410b0ab6d60468b3fe5a54656118",
    "methods.modindex@1.0.0.json": "ae3a5789d67f8a356351c5f6c69d11b43ffec1910e8983e6156fe2bf586394c8",
    "methods.modulation@1.0.0.json": "4fd54a8f7512f168269482b736d9ee74f140f50e4c378d99987fec76278ceaf1",
    "methods.rectifier@1.0.0.json": "8795db1e2fbbbceac4e72cc7d76a5381bcb4c8fcd081c5c2773e4a8a17dd57fc",
    "methods.thermal@1.0.0.json": "db22e28cb270732ed7d9c7c0aabe47e782f3d89119bba65002001b1e36212cd6",
    "params.core@1.0.0.json": "0195dfe187662147a31b85132d658e11231a5ecf3d972a286d7ef9222ee495ae",
    "params.core@1.1.0.json": "55e2e7da9c7317878d3787c5ceae1e5121cf6de952f267c7d5937399e89fcd22",
    "params.core@1.2.0.json": "c8abe64486426d4109525415e3ffecd00567e89b3ceca0f0f099cab63c891b7f",
    "params.core@1.3.0.json": "ae71ab0ccf550db28412feae80787100f166687377a180ae457dd82894ecf46f",
    "params.core@1.4.0.json": "a16640a33e5235faa5cf689a21b55b19914f03e322f4564697ae4a90ff6e1644",
    "params.core@1.5.0.json": "5eb4918e04b09bdaf6cd212379e708a78d92e0b540a32395b6b8661bf0dfbe9b",
    "params.core@1.6.0.json": "6eb79473430d8535c23bd958a5a9f67b704663ee96ae7951044b5ddf8de0257e",
    "params.magnetics@1.0.0.json": "48eecee84d1a210eca82ea4c8a18e945849737e855fafb27958fecf871232235",
    "sys.roots@1.0.0.json": "eda8c8222d519a72886bc09941034783cb01ce8c8ac5d8c498e6bcf43660c4a3",
    "topo.cells@1.4.0.json": "40bfd1b711853a702e5fc5f53556f79c23942d00cde45ee237bea9dcdf685ba1",
    "topo.dclinks@1.0.0.json": "75910179d5d8beb885b8570357ecd9f1d9712841165211c474b3b4128ea081ec",
    "topo.dclinks@1.1.0.json": "e10ad7a1c570c1c13662a4441f70b04e347c52f7e6f7ae03eb516d62645e61c9",
    "topo.inverters@2.10.0.json": "41f99accb4440f900b756396ceed448528e0417840638cdfa00849643b155ac4",
    "topo.inverters@2.11.0.json": "07db4ca14a71a2ceb1056d82dba2f0153f58342bc436857c9dc778327b7d82c0",
    "topo.inverters@2.12.0.json": "ac9a3cc24761eafc7c4794bae117a4f68d4ee8e26dad1a7013bb469d46bc2846",
    "topo.inverters@2.13.0.json": "986325230e4c68cf51bc821f41b1c71873cd07366c5066ae2525de7b8ed5dbc4",
    "topo.inverters@2.14.0.json": "3aa762cf149fd411ddfdaa121baf56fd1bf75eb4622946087925bf2f054cca97",
    "topo.inverters@2.3.0.json": "9cb2dd13fe23733f5058d23f44635d4ae8992fe25ef23550ed54e829323decc9",
    "topo.inverters@2.4.0.json": "5d13f4204eccaa125ace18484efa04105bccb0a8f6be5088b5184b191b037dac",
    "topo.inverters@2.5.0.json": "34ff5190efe47908474f67b70cf3f95a62a3b625c6cf1ffa1bf4e9e29dde9fa5",
    "topo.inverters@2.6.0.json": "ce90a945f5a3e2dcb2bcfa1fe8e694870d202c33c82aed40b63d5c8bc77aefe1",
    "topo.inverters@2.7.0.json": "d2781c9fde91358f94b307ebaffcd43b1e5bcb327d1aa03afc9c4edea856a392",
    "vocab.porttypes@1.1.0.json": "2952a00d50e3b3cc3d3650c34b97b49635561b74e9775d225b051bec80c55486",
}
MIGRATION_FILES = {
    "migrations/sql/0001_platform_ws_wp2_baseline.sql": "d0cec2901c902ef9593e25ae0bb2d6ada430cb67efa7465f56d699cf3a5633e5",
    "migrations/sql/0002_wp4a_knowledge.sql": "f96a5038147af2017c2a6c1b49581c2dfcd742012b91c6d6c2d74245362d19bc",
    "migrations/sql/0003_wp4a_structure.sql": "25be8fc289dad11639e074209bb1b3405792055619c3a3e6d383967f27d64460",
    "migrations/sql/0004_wp3_parameters.sql": "ab613d195911fc4bab65b220f3ed25694b90c1e8f472e0d54df2c9f5adfe9574",
    "migrations/sql/0005_wp2_revision_lifecycle.sql": "6a3385612c1fd5422d5e368d25fdde7d5e8bf17fa84cc5e11b3e9d47cc4f9bfe",
    "migrations/sql/0006_s1_rework.sql": "61111a3d6ef88c7e6e0e242ca693fb7f19058284001bb8e7e68b779e9e943181",
    "migrations/sql/0007_module_ports.sql": "0ae3295ecace93d518bb51a340d536f44dda9318f8934a4f682f631b15ecb5cf",
    "migrations/sql/0008_wp5_revision_grant.sql": "826b4e83b97bb69b1c10338b32a38ff868b90ae30aa1f2ba1d02d665aea67616",
    "migrations/sql/0009_wp2_revision_version.sql": "1eb081218cfb48a84f3054bb798ff208607f08a755a79dcee54262b75af883e3",
    "migrations/sql/0010_wp5_methods.sql": "ef893aa9b8054b569877cb386225aab94999f464aede172cf6f5a93f6a040e9b",
    "migrations/sql/0011_req_allocations.sql": "a886d8fdcfedf39e06ca7db246a77003676b923c9f1112e5bc89f2007442494e",
    "migrations/sql/0012_runs_evidence.sql": "f50a0bf5c76f3a95937d2c9506459948be99efda3acfcee53371f66f020be9ba",
    "migrations/sql/0013_runtime_pins_replay.sql": "6ebe9aa89b5e4f568fe57fce6a26443e7503bdc50f544346fa37a64884480139",
    "migrations/sql/0014_s2_stage_review.sql": "4196f16c45096fda01c73b06463d3f2ab6805de1bf0659cb967f325daa465301",
    "migrations/sql/0016_s3_components.sql": "c38f9221ec52bd589237c5312c32557986f6787c80572e40aa5d7a4202e52440",
    "migrations/sql/0020_impact_engine.sql": "61f3693804bff520b119e71dcdbbf825db2a86c49d212fd2c1af1e64138a8060",
    "migrations/sql/0023_envelope_generation.sql": "3ec036e0e3d4281e2c13cf8048d43d35927cdd70b6d9048d3c1962fce418c5f9",
    "migrations/sql/0024_s3_selection.sql": "e852d98d2fc156b14733783a64501b0983cfbe857e95a0fda41ac48c6126e1c0",
    "migrations/sql/0025_s3st_approval_time.sql": "03fd8489c02865d3eab19e914bc60746565061bc7c19843bcf3e93461155fec5",
    "migrations/versions/0001_baseline.py": "183610d700e1e6c34cb0bb38e9450db5019a99db9042a32c89c38539c9ef3451",
    "migrations/versions/0002_wp4a_knowledge.py": "6ee28b745f81f4b3ab435b53ff9441ae866e67bf638c704cd6f8282fef432dc4",
    "migrations/versions/0003_wp4a_structure.py": "dbf021c1e2f4687915f6d518d9553ff11efaf6d27ee644b8b9e788eb35fd4161",
    "migrations/versions/0004_wp3_parameters.py": "3c67105232d4256859e5c08221bf329ca85b7a8db4832b9a06fceebc9e4bb997",
    "migrations/versions/0005_wp2_revision_lifecycle.py": "7524442a4f5b2c679f0af1e8aab8f0e5ac7ea1ebab39a3a1d6563ad50d0b22df",
    "migrations/versions/0006_s1_rework.py": "a56375e99bb014f637389d8edd03f14f8cc9f473a450fadd0fa83751b149c915",
    "migrations/versions/0007_module_ports.py": "07966309d15b16cf53ebd833ba5f22df0ff5cb433b19f0223ad3ae16e5abe815",
    "migrations/versions/0008_wp5_revision_grant.py": "54ff12eb59c38572a1a40dd7bbfac9c7250356d458a8c8fd43e524b89efa324d",
    "migrations/versions/0009_wp2_revision_version.py": "29ea53f65313c97f58484f3f9f66c2e10293ee47e9554b9cdd4f9c7edcf2eea0",
    "migrations/versions/0010_wp5_methods.py": "5e650fa64cf618c6faddabc312123484ac417e1dcf48c02d10896bbc0c51237f",
    "migrations/versions/0011_req_allocations.py": "29eb38cea67ecacc38cc4be4f9555d8e264db6c0b32320424a8c48b6aaa691d0",
    "migrations/versions/0012_runs_evidence.py": "21b2940d36c7f3f28456e161eaf85467808a1fe86a97fa30fef055b7153acda9",
    "migrations/versions/0013_runtime_pins_replay.py": "38a12b8c641344ebf171ff8dff64b6390aed956f32e8c5bcbd2319f95e18763c",
    "migrations/versions/0014_s2_stage_review.py": "1087a58e55e330a6b957a83856f39bc2a715602470596282e18435b653872162",
    "migrations/versions/0016_s3_components.py": "39bd94f0df53545859fd34ff9f042951efbdb1f5225233d07a03f9b5bc84b1b2",
    "migrations/versions/0020_impact_engine.py": "24558bf47c9b7c8db3c1553e232af201a5fad145549e653f351560cef96e99b3",
    "migrations/versions/0023_envelope_generation.py": "782d35d179ee053a970796b1871e3f2ccd582e3b158d299e03a50600cb75a7eb",
    "migrations/versions/0024_s3_selection.py": "dd0117e0411e1d35304e4f5e4f240868405345f51de3cc7ccd98e54317e074d4",
    "migrations/versions/0025_s3st_approval_time.py": "515a63e12f6996cdf6ac90dd0f0927043beac3cbbfef08301e8227f4b6f62a37",
}
S4LOUT_BUILDER = "ecf89888d59fbbc665b66b6f752aecb5446f1e788b1e35f69b7785e930b12811"
ALLOWED_SRC = {"src/peep/knowledge/loader.py"}
FORBIDDEN_PREFIXES = ("packages/", "tools/packages/", "migrations/", "contracts/")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_no_package_file_changes_and_core_change_is_the_loader_only():
    """KB-4 / AC-5: every package file and migration of 28a630b has the same bytes; the S4-LOUT builder is untouched."""
    for name, sha in PACKAGE_FILES.items():
        assert _sha(FIX / name) == sha, name
    for name, sha in MIGRATION_FILES.items():
        assert _sha(ROOT / name) == sha, name
    assert _sha(ROOT / "tools" / "packages" / "build_s4lout_packages.py") == S4LOUT_BUILDER


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_s4ldr_commits_touch_only_the_loader_under_src():
    """KB-4 / AC-5: the files changed by the task's own commits (subject ``S4-LDR: …``): under ``src/`` only the loader,
    nothing under ``packages/``, ``tools/packages/``, ``migrations/`` or ``contracts/``."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-LDR:", "HEAD").split()   # any git error fails (PR-S4LDR-002)
    if shallow:
        # a shallow checkout (CI: two commits deep) may cut the task's history; a boundary commit has no parent here,
        # so its diff would be the whole tree. Skip only when the S4-LDR commits are absent or cut.
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-LDR history")
    if not commits:
        pytest.fail("full history but no commit with subject 'S4-LDR:' found")
    changed = set()
    for c in commits:
        changed |= set(_git("diff-tree", "--no-commit-id", "--name-only", "-r", c).split())
    assert {p for p in changed if p.startswith("src/")} <= ALLOWED_SRC, sorted(changed)
    assert not [p for p in changed if p.startswith(FORBIDDEN_PREFIXES)], sorted(changed)
