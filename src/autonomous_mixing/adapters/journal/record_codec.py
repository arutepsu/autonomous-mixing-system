"""Exact canonical JSON for core records (Increment 5, ADR-039).

Only the public frozen dataclasses and enums defined in ``autonomous_mixing.core.records`` can be encoded or
decoded: the registry is built from those modules, and nothing is ever imported by a name read from storage.
Decoding goes through each record's constructor, so every ``__post_init__`` invariant is re-checked on load.

Encoding: a record is ``{"$t": "<module>.<Class>", "f": {field: value}}``; an enum ``{"$e": "<module>.<Class>",
"v": value}``; a tuple is a JSON list; a frozenset ``{"$fs": [...]}`` sorted by each item's canonical text; a
timezone-aware datetime ``{"$dt": iso}`` (naive datetimes are refused); a float its shortest round-trip ``repr``
(``-0.0`` kept, non-finite refused); ``bool``, ``int``, ``str`` and ``None`` as themselves. Anything else is refused.
Callers that persist a record must also check ``decode(loads(dumps(encode(record)))) == record``.

Field sets are exact: a stored record must carry exactly its class's init fields. The single exception (ADR-061,
Proposed) is ``OMITTABLE_DEFAULT_FIELDS``, an explicit allowlist of ``(record tag, field)`` pairs whose field has a
declared default of ``None`` or ``()``. Such a field is omitted on encode when it holds exactly that default and
default-filled on decode when absent, so a record that later gains a trailing optional field keeps the byte-identical
form of every value that does not use it. Stored explicitly with its default, it is non-canonical and refused. Nothing
else may be missing, and there is no general "accept missing defaults" rule. The allowlist is validated at import.
"""

import dataclasses
import importlib
import json
import math
from datetime import datetime
from enum import Enum
from pathlib import Path

_RECORDS = "autonomous_mixing.core.records"
_RECORDS_DIR = Path(__file__).resolve().parents[2] / "core" / "records"


def _registry() -> dict[str, type]:
    """Every public dataclass and enum defined in a ``core.records`` module, keyed ``<module>.<Class>``."""
    found = {}
    for path in sorted(_RECORDS_DIR.glob("*.py")):
        if path.stem == "__init__":
            continue
        module = importlib.import_module(f"{_RECORDS}.{path.stem}")
        for name, value in vars(module).items():
            if name.startswith("_") or not isinstance(value, type) or value.__module__ != module.__name__:
                continue
            if dataclasses.is_dataclass(value) or issubclass(value, Enum):
                found[f"{path.stem}.{name}"] = value
    return found


_TYPES = _registry()
_NAMES = {value: key for key, value in _TYPES.items()}

# ADR-061: (record tag, field) pairs that may be omitted when equal to their declared default; every entry needs its
# own review. Bounded-EQ plan E2b adds the six trailing EQ fields, so every gain-only record keeps its stored bytes.
OMITTABLE_DEFAULT_FIELDS: frozenset[tuple[str, str]] = frozenset(
    {
        ("context.MusicalContext", "structured"),
        ("decision.DecisionResponse", "assessment"),
        ("feedback.DecisionFeedback", "assessment"),
        ("observation.Observation", "processing_control"),
        ("analysis.AnalysisRequest", "processing_controls"),
        ("project.ProjectState", "equalization"),
        ("admission.ActionAdmissionPolicy", "eq_permissions"),
        ("capabilities.RendererCapabilities", "bell_eq"),
        ("capabilities.ActionCapabilityView", "eq_actions"),
        ("mix.ProcessingSpec", "eq_rule"),
        ("rendering.RenderPlan", "target_eq"),
        # ADR-074 (Proposed), D1 step 1: two trailing ducking fields.
        ("project.ProjectState", "ducking"),
        ("mix.ProcessingSpec", "ducking_rule"),
        # ADR-074, D1 step 2: ducking permissions and capabilities.
        ("admission.ActionAdmissionPolicy", "ducking_permissions"),
        ("capabilities.RendererCapabilities", "ducking"),
        ("capabilities.ActionCapabilityView", "ducking_actions"),
        # ADR-074, D1 step 3: the target's ducking in the render plan.
        ("rendering.RenderPlan", "target_ducking"),
    }
)

_ALLOWED_DEFAULTS = (None, ())


def _omittable(types: dict[str, type], pairs) -> dict[str, dict[str, object]]:
    """Validate allowlist ``pairs`` against ``types``; return ``{tag: {field: declared default}}`` (``ValueError``)."""
    result: dict[str, dict[str, object]] = {}
    for pair in pairs:
        if not (isinstance(pair, tuple) and len(pair) == 2 and all(isinstance(p, str) for p in pair)):
            raise ValueError(f"allowlist entry {pair!r} is not a (record tag, field) pair")
        tag, name = pair
        cls = types.get(tag)
        if cls is None or not dataclasses.is_dataclass(cls):
            raise ValueError(f"allowlist entry {pair!r}: {tag!r} is not a registered record dataclass")
        fields = {f.name: f for f in dataclasses.fields(cls) if f.init}
        if name not in fields:
            raise ValueError(f"allowlist entry {pair!r}: {name!r} is not an init field of {tag}")
        declared = fields[name]
        if declared.default_factory is not dataclasses.MISSING:
            raise ValueError(f"allowlist entry {pair!r}: a default_factory is not an exact declared default")
        if declared.default is dataclasses.MISSING:
            raise ValueError(f"allowlist entry {pair!r}: the field has no declared default")
        if not _is_allowed_default(declared.default):
            raise ValueError(f"allowlist entry {pair!r}: the declared default must be None or ()")
        result.setdefault(tag, {})[name] = declared.default
    return result


def _is_allowed_default(value: object) -> bool:
    return value is None or (type(value) is tuple and value == ())


def _is_default(value: object, default: object) -> bool:
    """Exactly the declared default: ``None`` by identity, ``()`` as an empty built-in tuple (never by truthiness)."""
    return value is None if default is None else type(value) is tuple and value == ()


_OMITTABLE = _omittable(_TYPES, OMITTABLE_DEFAULT_FIELDS)


def encode(value: object) -> object:
    """The JSON-ready canonical form of ``value``; raises ``ValueError`` for anything that is not exactly encodable."""
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, Enum):
        name = _NAMES.get(type(value))
        if name is None:
            raise ValueError(f"enum {type(value).__name__} is not a core record type")
        return {"$e": name, "v": value.value}
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("a non-finite float is not exactly serializable")
        return value
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("a naive datetime is not exactly serializable")
        return {"$dt": value.isoformat()}
    if isinstance(value, tuple):
        return [encode(item) for item in value]
    if isinstance(value, frozenset):
        return {"$fs": sorted((encode(item) for item in value), key=dumps)}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        name = _NAMES.get(type(value))
        if name is None:
            raise ValueError(f"{type(value).__name__} is not a core record type")
        omittable = _OMITTABLE.get(name, {})
        return {
            "$t": name,
            "f": {
                f.name: encode(getattr(value, f.name))
                for f in dataclasses.fields(value)
                if not (f.name in omittable and _is_default(getattr(value, f.name), omittable[f.name]))
            },
        }
    raise ValueError(f"{type(value).__name__} is not exactly serializable")


def decode(data: object) -> object:
    """Rebuild a value from its canonical form through the record constructors; raises ``ValueError``.

    Too deeply nested data, also inside a text a constructor parses, is such an error: a damaged store is refused by
    its reader (which then releases it) and never escapes as an interpreter error (review fix 2026-12-01).
    """
    try:
        return _decode(data)
    except RecursionError as error:
        raise ValueError("the stored data is nested too deeply") from error


def _decode(data: object) -> object:
    if data is None or isinstance(data, (bool, str, int, float)):
        return data
    if isinstance(data, list):
        return tuple(_decode(item) for item in data)
    if not isinstance(data, dict):
        raise ValueError("not a canonical record form")
    keys = set(data)
    try:
        if keys == {"$dt"}:
            moment = datetime.fromisoformat(data["$dt"])
            if moment.tzinfo is None:
                raise ValueError("a stored datetime lost its offset")
            return moment
        if keys == {"$fs"}:
            return frozenset(_decode(item) for item in data["$fs"])
        if keys == {"$e", "v"}:
            cls = _TYPES.get(data["$e"])
            if cls is None or not issubclass(cls, Enum):
                raise ValueError(f"unknown enum tag {data['$e']!r}")
            return cls(data["v"])
        if keys == {"$t", "f"}:
            cls = _TYPES.get(data["$t"])
            if cls is None or not dataclasses.is_dataclass(cls) or not isinstance(data["f"], dict):
                raise ValueError(f"unknown record tag {data['$t']!r}")
            names = {f.name for f in dataclasses.fields(cls) if f.init}
            omittable = _OMITTABLE.get(data["$t"], {})
            stored = set(data["f"])
            if stored - names or names - stored - set(omittable):
                raise ValueError(f"stored fields of {data['$t']} differ from the record's")
            values = {name: _decode(value) for name, value in data["f"].items()}
            explicit = sorted(n for n in stored & set(omittable) if _is_default(values[n], omittable[n]))
            if explicit:
                raise ValueError(
                    f"non-canonical {data['$t']}: allowlisted default stored explicitly: {', '.join(explicit)}"
                )
            return cls(**values)  # absent allowlisted fields take their declared default
    except (TypeError, KeyError) as error:
        raise ValueError(f"invalid canonical record form: {error}") from error
    raise ValueError("not a canonical record form")


def dumps(data: object) -> str:
    """Canonical text: sorted keys, no whitespace, no NaN."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def loads(text: str) -> object:
    """The JSON value of ``text``; raises ``ValueError``, also for text nested too deeply to parse."""
    try:
        return json.loads(text)
    except RecursionError as error:
        raise ValueError("the stored text is nested too deeply") from error
