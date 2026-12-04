"""Canonical element paths (AIB Rev 1.1 §5.3, approved via Rev 3.0 F.7).

Grammar (ABNF, AIB §5.3)::

    element-path = object-path [ port-ref / terminal-ref / net-ref ]
    object-path  = "sys" *( "/" segment )
    segment      = slot-name [ "[" index-list "]" ]
    slot-name    = ALPHA *( ALPHA / DIGIT / "_" )          ; ASCII, max 64
    index-list   = index-value *( "," index-value )
    index-value  = 1*( ALPHA / DIGIT / "_" / "-" ) / quoted
    port-ref     = ":" name [ "[" index-list "]" ]
    terminal-ref = "." name [ "[" index-list "]" ]
    net-ref      = "#" name [ "[" index-list "]" ]

NEW (not fixed by AIB): port, terminal and net names follow the slot-name rule, and a
quoted index value may contain any character except an unescaped quote or backslash.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum

_NAME = r"[A-Za-z][A-Za-z0-9_]{0,63}"
_QUOTED = r'"(?:\\["\\/\[\],:.#]|[^"\\])*"'
_INDEX_VALUE = rf"(?:[A-Za-z0-9_-]+|{_QUOTED})"
_INDEX_LIST = rf"\[{_INDEX_VALUE}(?:,{_INDEX_VALUE})*\]"
_SEGMENT = rf"{_NAME}(?:{_INDEX_LIST})?"

#: The same expression is used by ``contracts/schemas/common/path.schema.json``.
PATH_PATTERN = rf"^sys(?:/{_SEGMENT})*(?:[:.#]{_SEGMENT})?$"
_PATH_RE = re.compile(PATH_PATTERN)
_SEGMENT_RE = re.compile(rf"(?P<name>{_NAME})(?:\[(?P<idx>{_INDEX_VALUE}(?:,{_INDEX_VALUE})*)\])?")
_INDEX_RE = re.compile(_INDEX_VALUE)


class PathSyntaxError(ValueError):
    """Raised for an invalid path; maps to error code PATH_SYNTAX."""

    code = "PATH_SYNTAX"


class ElementClass(str, Enum):
    OBJECT = "OBJECT"
    PORT = "PORT"
    TERMINAL = "TERMINAL"
    NET = "NET"


_SIGIL = {":": ElementClass.PORT, ".": ElementClass.TERMINAL, "#": ElementClass.NET}


@dataclass(frozen=True)
class Segment:
    name: str
    indices: tuple[str, ...] = ()

    def render(self) -> str:
        return self.name + (f"[{','.join(self.indices)}]" if self.indices else "")


@dataclass(frozen=True)
class ElementPath:
    objects: tuple[Segment, ...]          # segments after the root "sys"
    element_class: ElementClass
    element: Segment | None = None        # the port, terminal or net reference

    def render(self) -> str:
        text = "sys" + "".join("/" + s.render() for s in self.objects)
        if self.element is not None:
            sigil = {v: k for k, v in _SIGIL.items()}[self.element_class]
            text += sigil + self.element.render()
        return text

    @property
    def object_path(self) -> str:
        return "sys" + "".join("/" + s.render() for s in self.objects)


def _segment(text: str) -> Segment:
    m = _SEGMENT_RE.fullmatch(text)
    if m is None:  # pragma: no cover - guarded by the full-path regex
        raise PathSyntaxError(text)
    idx = tuple(i.group(0) for i in _INDEX_RE.finditer(m.group("idx"))) if m.group("idx") else ()
    return Segment(m.group("name"), idx)


def _split_outside_quotes(text: str, seps: str) -> list[tuple[str, str]]:
    """Split ``text`` at separator characters that are outside quotes and brackets."""
    parts: list[tuple[str, str]] = []
    buf, lead, depth, quoted, esc = "", "", 0, False, False
    for ch in text:
        if quoted:
            buf += ch
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                quoted = False
            continue
        if ch == '"':
            quoted = True
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        elif ch in seps and depth == 0:
            parts.append((lead, buf))
            buf, lead = "", ch
            continue
        buf += ch
    parts.append((lead, buf))
    return parts


def parse(text: str) -> ElementPath:
    """Parse and validate a canonical path. Input is NFC-normalised first (AIB §5.3 rule 3)."""
    text = unicodedata.normalize("NFC", text)
    if not _PATH_RE.fullmatch(text):
        raise PathSyntaxError(f"PATH_SYNTAX: {text!r}")
    parts = _split_outside_quotes(text, "/:.#")
    objects = tuple(_segment(body) for lead, body in parts[1:] if lead == "/")
    tail = [(lead, body) for lead, body in parts[1:] if lead != "/"]
    if not tail:
        return ElementPath(objects, ElementClass.OBJECT)
    lead, body = tail[0]
    return ElementPath(objects, _SIGIL[lead], _segment(body))


def is_valid(text: str) -> bool:
    try:
        parse(text)
    except PathSyntaxError:
        return False
    return True
