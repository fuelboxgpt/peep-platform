"""S4-DCDC (DR-083, PROPOSED): the FIXTURE boost and buck converters dcdc/boost and dcdc/buck 1.0.0 as design stages
(owner answers 1b 2a–8a of 2026-12-14 20:13 IST). The G-06 methods through an API run on each stage: the boost gives
TV-G06-001 (SRC), the buck its FIXTURE vector; the CCM refusals reach the run as MODEL_NOT_APPLICABLE. No rule (Q5 a).
"""

from __future__ import annotations

import uuid

import pytest

from .api_support import Stack
from .test_s2meth_api import plan, resolve
from .test_s2runb_api import declare_thermal_nc, param, results, run, v
from .test_s4topo_api import root, stage

pytestmark = pytest.mark.db
ENV = "ENV-DCDC"
CFG = {"reverse_path_impl": "CO_PACKED_DIODE"}                       # the half-bridge switches carry their diode
PATHS = {"boost": "sys/boost[1]", "buck": "sys/buck[1]"}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def values(kind, *, v_lo=480.0, v_hi=750.0, ripple=0.3, point="OP1"):
    path, op = PATHS[kind], f"{ENV}/{point}"
    return [param(path, f"dcdc.{kind}.v_lo", "DESIGN_WIDE", v(v_lo, "V")),
            param(path, f"dcdc.{kind}.v_hi", "DESIGN_WIDE", v(v_hi, "V")),
            param(path, f"dcdc.{kind}.p", op, v(104.2e3, "W")),
            param(path, f"dcdc.{kind}.f_sw", "DESIGN_WIDE", v(20e3, "Hz")),
            param(path, f"dcdc.{kind}.ripple_frac", "DESIGN_WIDE", v(ripple, ""))]


def converter(s, kind, vals=None):
    rev = root(s)
    body = stage(s, rev, PATHS[kind], f"dcdc/{kind}@1.0.0", CFG)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": ENV, "variables": {}, "named_points": {"OP1": {}}})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": vals if vals is not None else values(kind)})
    key = f"{PATHS[kind]}::DCDC_CCM"
    plan(s, rev, key)
    r = resolve(s, rev, key)
    assert r.status_code == 200, r.text
    return rev, body, key


def outputs(s, rev, key):
    res = results(s, run(s, rev)["id"])
    return {o["output"]: o for o in res["method_outputs"] if o["binding_key"] == key}


@pytest.mark.parametrize("kind", ["boost", "buck"])
def test_each_converter_instantiates_with_a_clean_structure(stack, kind):
    s = stack
    rev, body, _ = converter(s, kind)
    assert body["outcome"] == "INSTANTIATED", body
    assert body["counts"]["design_objects"] == 5          # the stage, the cell, its two switches and the inductor
    declare_thermal_nc(s, rev, [f"{PATHS[kind]}/cell/{x}.TH_CASE" for x in ("S_hi", "S_lo")])   # no thermal network
    found = s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"]
    assert [f for f in found if f["severity"] in ("ERROR", "BLOCKER")] == [], found


def test_the_boost_gives_tv_g06_001_through_a_run(stack):
    """480 V → 750 V, 104.2 kW, 20 kHz, r 0.3: D 0.36, L 132.67 µH, Î 249.65 A, I_L,rms 217.9 A (G-06 example)."""
    s = stack
    rev, _, key = converter(s, "boost")
    out = outputs(s, rev, key)
    assert out["d"]["method"] == "dcdc.boost_ccm@1.0.0" and out["d"]["status"] == "OK"
    assert out["d"]["value"] == pytest.approx(0.36, abs=1e-12)
    assert out["l"]["value"] == pytest.approx(1.326679463e-4, rel=1e-9) and out["l"]["unit"] == "H"
    assert out["i_pk"]["value"] == pytest.approx(249.645833, rel=1e-8)
    assert out["i_l_rms"]["value"] == pytest.approx(217.895875, rel=1e-8)


def test_the_buck_gives_its_fixture_vector_through_a_run(stack):
    """750 V → 480 V on the buck: the input is the high side, so D = 480/750 = 0.64 (FIXTURE equations, Q1 b)."""
    s = stack
    rev, _, key = converter(s, "buck")
    out = outputs(s, rev, key)
    assert out["d"]["method"] == "dcdc.buck_ccm@1.0.0" and out["d"]["status"] == "OK"
    assert out["d"]["value"] == pytest.approx(0.64, abs=1e-12)
    assert out["i_out"]["value"] == pytest.approx(104.2e3 / 480, rel=1e-12)
    assert out["l"]["value"] == pytest.approx(1.326679463e-4, rel=1e-9)


@pytest.mark.parametrize("kind,kw", [("boost", {"v_hi": 480.0}), ("boost", {"ripple": 2.0}),
                                     ("buck", {"v_lo": 750.0}), ("buck", {"ripple": 3.0})])
def test_the_ccm_refusals_reach_the_run(stack, kind, kw):
    """Q4 (a): the wrong direction and r ≥ 2 are MODEL_NOT_APPLICABLE for every output, never a number."""
    s = stack
    rev, _, key = converter(s, kind, values(kind, **kw))
    out = outputs(s, rev, key)
    assert out and all(o["status"] == "MODEL_NOT_APPLICABLE" for o in out.values())
