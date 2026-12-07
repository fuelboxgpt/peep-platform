"""WP4A change sheet regressions that need no database (task CL-04b; docs/decisions/CS-001_WP4A_Change_Sheet.md).

The docstring of every test starts with its change-sheet row ID (checked by test_wp4a_change_sheet_index.py).
"""

import copy
import json
import math
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from peep.knowledge.loader import load_file, schema_errors

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "contracts" / "fixtures" / "examples" / "constraint_definition" / "valid"
CELLS = load_file(ROOT / "packages" / "fixtures" / "topo.cells@1.4.0.json")
CONSTRAINT = "https://peep.local/contracts/schemas/domain/constraint_definition.schema.json"


def _constraint_validator(registry):
    return Draft202012Validator({"$ref": CONSTRAINT}, registry=registry, format_checker=FormatChecker())


def _with_text_applicability(pkg):
    bad = copy.deepcopy(pkg)
    for t in bad["object_types"]:
        for s in t.get("slots", []):
            if "applicability" in s:
                s["applicability"] = "reverse_path_impl == DISCRETE"           # WP4A §17.1 DSL text, not an AST
                return bad
    raise AssertionError("fixture has no applicability rule")


# ------------------------------------------------------------------ W-05 (D4A-10 → OD-01a)
def test_w05_constraint_and_applicability_as_wp4a_dsl_text_are_refused(registry):
    """W-05: WP4A D4A-10 DSL text is not a valid constraint or applicability; only the neutral JSON AST is (OD-01a)."""
    c = json.loads((EX / "tc03.json").read_text())
    c["lhs"] = "self.v_block_rated * stage.derating.k_v"
    assert not _constraint_validator(registry).is_valid(c)
    assert schema_errors(_with_text_applicability(CELLS))


def test_w05_the_neutral_ast_forms_are_accepted(registry):
    """W-05: the AST forms of the same constraint and applicability validate."""
    assert _constraint_validator(registry).is_valid(json.loads((EX / "tc03.json").read_text()))
    assert schema_errors(CELLS) == []


# ------------------------------------------------------------------ W-07 (RC-028, RC-031)
# 0.612 has no other use; 0.707 is flagged only near a modulation context, so a 1/√2 used for another purpose is not
# (limit stated in CS-001: other roundings such as 0.6124 are not detected).
ROUNDED_SPWM = re.compile(r"(?<![\d.])0\.612(?!\d)")
ROUNDED_SVPWM = re.compile(r"(?is)(k_mod|SV?PWM).{0,80}(?<![\d.])0\.707(?!\d)|(?<![\d.])0\.707(?!\d).{0,80}(k_mod|SV?PWM)")


def rounded_k_mod(text: str) -> bool:
    return bool(ROUNDED_SPWM.search(text) or ROUNDED_SVPWM.search(text))


def test_w07_no_package_or_contract_file_uses_the_rounded_k_mod_constants():
    """W-07: WP4A TC-05 'k_mod = 0.612 / 0.707' must not reappear in packages, contract fixtures or method code."""
    files = [*(ROOT / "packages").rglob("*.json"), *(ROOT / "contracts").rglob("*.json"),
             *(ROOT / "src").rglob("*.py"), *(ROOT / "worksheets").rglob("*.py")]
    hits = [str(f.relative_to(ROOT)) for f in files if rounded_k_mod(f.read_text(encoding="utf-8"))]
    assert not hits, hits
    # the scan itself: flags the WP4A forms, not an unrelated 1/√2 factor
    assert rounded_k_mod('"expr": "k_mod(stage.modulation)", "k": 0.707')
    assert rounded_k_mod("(k_mod = 0.612 SPWM, 0.707 SVPWM / SPWM_3H)")
    assert not rounded_k_mod('"rms_factor": 0.707, "note": "sine peak to RMS"')


def test_w07_the_reference_method_uses_the_exact_coefficients():
    """W-07: V_LL,rms = k·V_dc with k = √3/(2√2) (SPWM) and 1/√2 (SVPWM): 415 V needs 677.69 V and 586.90 V."""
    sys.path.insert(0, str(ROOT / "worksheets"))
    try:
        import peep_methods as pm
    finally:
        sys.path.remove(str(ROOT / "worksheets"))
    assert math.isclose(415 / pm.vdc_min_2l(415, "SPWM"), math.sqrt(3) / (2 * math.sqrt(2)), rel_tol=1e-12)
    assert math.isclose(415 / pm.vdc_min_2l(415, "SVPWM"), 1 / math.sqrt(2), rel_tol=1e-12)
    assert round(pm.vdc_min_2l(415, "SPWM"), 2) == 677.69 and round(pm.vdc_min_2l(415, "SVPWM"), 2) == 586.90


# ------------------------------------------------------------------ C-03 (AP-08)
def test_c03_one_evaluator_no_expression_code_outside_the_analysis_module():
    """C-03: expressions are evaluated only by peep.analysis (AP-08); no eval/exec and no second evaluator elsewhere."""
    offenders = []
    for f in (ROOT / "src" / "peep").rglob("*.py"):
        text = f.read_text(encoding="utf-8")
        if re.search(r"(?<![\w.])(eval|exec)\(", text):
            offenders.append(str(f.relative_to(ROOT)))
        if "analysis" not in f.parts and re.search(r"^class \w*Evaluator\b", text, re.MULTILINE):
            offenders.append(str(f.relative_to(ROOT)))
    assert not offenders, offenders


def test_c03_structure_uses_the_shared_evaluator():
    """C-03: WP4A instantiation evaluates applicability through the shared evaluator v0 (I-6), not its own code."""
    text = (ROOT / "src" / "peep" / "design_model" / "structure.py").read_text(encoding="utf-8")
    assert "from peep.analysis.evaluator_v0 import" in text
