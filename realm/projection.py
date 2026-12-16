"""A bounded, deterministic JSON selector.

A third party holding the same bytes must get the same answer, so this is a pure
function of the input: no clock, no network, no environment. Every outcome is named —
`found`, `missing`, `null`, `invalid_path`, `invalid_json`, `oversized`, `too_deep` —
because a selector that raises, or that answers a default, teaches a caller to guess.

The path language is deliberately small: `$` is the root, `.name` reads an object member,
`[n]` reads an array element. No wildcards, no slices, no filters, no functions. A generous
selector is one nobody else can reimplement, and the point of this one is that they can.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import namedtuple

MAX_BYTES = 64 * 1024
MAX_DEPTH = 32
MAX_SEGMENTS = 16

OUTCOMES = ("found", "missing", "null", "invalid_path", "invalid_json", "oversized", "too_deep")
EXIT_CODES = {"found": 0, "missing": 1, "null": 1, "invalid_path": 2, "invalid_json": 2,
              "oversized": 2, "too_deep": 2}

MEMBER = re.compile(r"\.([A-Za-z_][A-Za-z0-9_]*)")
INDEX = re.compile(r"\[([0-9]+)\]")

Selection = namedtuple("Selection", "outcome path value digest canonical")


class PathTooDeep(ValueError):
    """A path beyond the segment limit: a bound, not a syntax error."""


def digest_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            + "\n").encode()


def parse_path(path: str) -> list:
    """Segments as ('member', name) or ('index', n). Raises ValueError with the reason."""
    if not isinstance(path, str) or not path.strip():
        raise ValueError("a path is required, for example: $.observations[0].value")
    text = path.strip()
    if text.startswith("$"):
        text = text[1:]
    segments = []
    position = 0
    while position < len(text):
        member = MEMBER.match(text[position:])
        index = INDEX.match(text[position:])
        if member:
            segments.append(("member", member.group(1)))
            position += member.end()
        elif index:
            segments.append(("index", int(index.group(1))))
            position += index.end()
        else:
            raise ValueError(f"unsupported path syntax at {text[position:]!r}: this selector "
                             "reads members and indices only, never wildcards, slices or calls")
        if len(segments) > MAX_SEGMENTS:
            raise PathTooDeep(f"path has more than {MAX_SEGMENTS} segments")
    return segments


def select(raw: bytes, path: str) -> Selection:
    text = path if isinstance(path, str) else str(path)
    if len(raw) > MAX_BYTES:
        return Selection("oversized", text, None, digest_bytes(raw), None)
    try:
        document = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        return Selection("invalid_json", text, None, digest_bytes(raw),
                         f"{error.__class__.__name__}: {error}".encode())
    if _depth(document) > MAX_DEPTH:
        return Selection("too_deep", text, None, digest_bytes(raw), None)
    try:
        segments = parse_path(text)
    except ValueError as error:
        outcome = "too_deep" if isinstance(error, PathTooDeep) else "invalid_path"
        return Selection(outcome, text, None, digest_bytes(raw), str(error).encode())

    current = document
    for kind, key in segments:
        if kind == "member":
            if not isinstance(current, dict) or key not in current:
                return Selection("missing", text, None, digest_bytes(raw), None)
            current = current[key]
        else:
            if not isinstance(current, list) or key >= len(current):
                return Selection("missing", text, None, digest_bytes(raw), None)
            current = current[key]

    if current is None:
        return Selection("null", text, None, digest_bytes(raw), None)
    return Selection("found", text, current, digest_bytes(raw), canonical(current))


def projection(raw: bytes, path: str) -> dict:
    """The record a caller prints or stores: outcome, digest, and the canonical value."""
    selection = select(raw, path)
    record = {
        "outcome": selection.outcome,
        "path": selection.path,
        "input_digest": selection.digest,
    }
    if selection.outcome == "found":
        record["value"] = selection.value
        record["value_canonical"] = selection.canonical.decode().rstrip("\n")
        record["value_digest"] = digest_bytes(selection.canonical)
    elif selection.outcome in ("invalid_path", "invalid_json", "too_deep") and selection.canonical:
        record["reason"] = selection.canonical.decode().rstrip("\n")
    record["note"] = ("a reproducible projection proves what these bytes say, not that they "
                      "are true")
    return record


def _depth(value, current: int = 1) -> int:
    if isinstance(value, dict) and value:
        return max(_depth(item, current + 1) for item in value.values())
    if isinstance(value, list) and value:
        return max(_depth(item, current + 1) for item in value)
    return current
