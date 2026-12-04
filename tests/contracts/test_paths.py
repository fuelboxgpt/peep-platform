"""Canonical path grammar (AIB §5.3): parser, schema pattern, and corpus."""

import json

import pytest

from peep.shared.paths import PATH_PATTERN, ElementClass, PathSyntaxError, is_valid, parse

from .conftest import SCHEMAS

VALID = [
    ("sys", ElementClass.OBJECT),
    ("sys/inverter[1]/leg[A]/S_hi", ElementClass.OBJECT),
    ("sys/inverter[1]:DC_IN", ElementClass.PORT),
    ("sys/inverter[1]:GATE_HI[A]", ElementClass.PORT),
    ("sys/inverter[1]/leg[A]/S_hi.CTRL_REF", ElementClass.TERMINAL),
    ("sys/inverter[1].AC[B]", ElementClass.TERMINAL),
    ("sys/inverter[1]#MID[A]", ElementClass.NET),
    ("sys#DC1_P", ElementClass.NET),
    ("sys/battery[2]/string[1,4]", ElementClass.OBJECT),
    ('sys/x["a/b.c"]', ElementClass.OBJECT),
    ('sys/x["q\\"x"]:P', ElementClass.PORT),
]
INVALID = [
    "", "inverter[1]", "Sys/inverter[1]", "sys/", "sys//leg", "sys/1leg", "sys/inv erter",
    "sys/inverter[1]:DC_IN#P", "sys/inverter[]", "sys/inverter[1", "sys/inverter[1]:",
    "sys/inverter[1]/leg[A]/S_hi.CTRL.REF", "sys/" + "a" * 65, 'sys/x["unterminated]',
    "sys/inverter[1]/../leg", "sys/ünicode",
]


@pytest.mark.parametrize("text,cls", VALID)
def test_valid_paths_parse_and_round_trip(text, cls):
    p = parse(text)
    assert p.element_class is cls
    assert p.render() == text


@pytest.mark.parametrize("text", INVALID)
def test_invalid_paths_raise_path_syntax(text):
    with pytest.raises(PathSyntaxError) as exc:
        parse(text)
    assert exc.value.code == "PATH_SYNTAX"
    assert not is_valid(text)


def test_structure_of_parsed_path():
    p = parse("sys/inverter[1]/leg[A]/S_hi.CTRL_REF")
    assert [s.name for s in p.objects] == ["inverter", "leg", "S_hi"]
    assert p.objects[1].indices == ("A",)
    assert p.element.name == "CTRL_REF"
    assert p.object_path == "sys/inverter[1]/leg[A]/S_hi"
    assert parse("sys/battery[2]/string[1,4]").objects[1].indices == ("1", "4")


def test_nfc_normalisation_before_validation():
    # a quoted index may hold non-ASCII; NFC and NFD forms compare equal after parsing
    nfd, nfc = 'sys/x["é"]', 'sys/x["é"]'
    assert parse(nfd).render() == parse(nfc).render() == nfc


def test_schema_pattern_is_the_parser_pattern():
    schema = json.loads((SCHEMAS / "common" / "path.schema.json").read_text(encoding="utf-8"))
    assert schema["pattern"] == PATH_PATTERN
