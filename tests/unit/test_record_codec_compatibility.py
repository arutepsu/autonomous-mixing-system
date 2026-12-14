"""Narrow record-codec compatibility mechanism (bounded-EQ plan E2a; ADR-061, Proposed).

Only explicitly allowlisted ``(record tag, field)`` pairs may be omitted on encode when they hold their declared
default (``None`` or ``()``) and default-filled on decode when absent. Every other field keeps the exact-field-set
rule. The mechanism is exercised with test-local records registered only for a test (via ``monkeypatch``); the
production allowlist is empty in E2a, so no production record changes.

The byte pins were captured with the unmodified codec at commit 9275b8a before any edit (SHA-256 of
``dumps(encode(record))``).
"""

import hashlib
from dataclasses import dataclass, field

import pytest
from test_run_recording_contracts import (
    CAPABILITIES,
    CRITERIA,
    INITIAL,
    POLICY,
    PROCESSING,
    RECIPE,
    RUN_REQUEST,
    STATE,
)

from autonomous_mixing.adapters.journal import record_codec
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.identifiers import ActionId, TrackId

# --- pre-edit byte pins ------------------------------------------------------------------------------------

PRE_EDIT_PINS = {
    "STATE": "215e0837b7a9c1a72876b6c0130c08890e7e22c9190f0bf4dc9d299b19435a98",
    "POLICY": "1d421546713e88d95a9cf7c619e38c23562ddfaac2c8a8f804d7ceb6b4ee8642",
    "CAPABILITIES": "52f007747f5766b658ae5bd2f584f9da07c74ac8fa64bb7057366c53e536204a",
    "PROCESSING": "88e46c9c8b3945625c18286781857a54aab3394b417ba513e7757cf3f07a6bd5",
    "RECIPE": "afdec87d62f1719f2bae9a20a5674ff08ce70916137744124e5d87d425217bb8",
    "CRITERIA": "229bf4710850e2964fc0becf1f457d26decea940ed874429bc9a7bccf01f6180",
    "RUN_REQUEST": "0dc155e34ae45ed28f0b336e1159ab7323542725af192ff194085d885d4bfb26",
    "INITIAL": "467ca90a1beb9eee50a9c18389641d1d3cfe3cbbf67b82912c623cb6173dc29b",
    "ACTION": "5262d3de5a335797cccd0a1b041ba80294d92a9b8edade248aaa2f0728063926",
}
GAIN_ONLY_RECORDS = {
    "STATE": STATE,
    "POLICY": POLICY,
    "CAPABILITIES": CAPABILITIES,
    "PROCESSING": PROCESSING,
    "RECIPE": RECIPE,
    "CRITERIA": CRITERIA,
    "RUN_REQUEST": RUN_REQUEST,
    "INITIAL": INITIAL,
    "ACTION": Action(ActionId("a1"), STATE.project_id, STATE.revision, SetTrackGain(TrackId("t1"), -1.5)),
}


@pytest.mark.parametrize("name", sorted(PRE_EDIT_PINS))
def test_existing_gain_only_records_encode_byte_for_byte_unchanged(name):
    text = dumps(encode(GAIN_ONLY_RECORDS[name]))
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == PRE_EDIT_PINS[name]
    back = decode(loads(text))
    assert back == GAIN_ONLY_RECORDS[name] and dumps(encode(back)) == text


def test_production_allowlist_holds_only_reviewed_eq_entries():
    # E2a shipped an empty allowlist; E2b's exact six entries are pinned in test_equalization_records.py and the two
    # D1 ducking entries (ADR-074) in test_ducking_records.py.
    assert all(
        field
        in {
            "equalization",
            "eq_permissions",
            "bell_eq",
            "eq_actions",
            "eq_rule",
            "target_eq",
            "ducking",
            "ducking_rule",
            "ducking_permissions",
            "ducking_actions",
            "target_ducking",
            # Approved WP0-WP5 optional fields, exact tag/field set pinned separately.
            "structured",
            "assessment",
            "processing_control",
            "processing_controls",
        }
        for _, field in record_codec.OMITTABLE_DEFAULT_FIELDS
    )


# --- test-local records ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Extended:
    """A record that gained trailing optional fields; only ``extra`` and ``note`` are allowlisted."""

    a: int
    b: str
    extra: tuple = ()
    note: str | None = None
    other: str | None = None  # has a default but is NOT allowlisted: must stay present


@dataclass(frozen=True)
class Unrelated:
    """Same field name as an allowlisted one, but no allowlist entry of its own."""

    note: str | None = None


@dataclass(frozen=True)
class BadDefaults:
    required: int
    number: float = 0.0
    factory: tuple = field(default_factory=tuple)


TAG, UNRELATED, BAD = "testlocal.Extended", "testlocal.Unrelated", "testlocal.BadDefaults"
ALLOWED = frozenset({(TAG, "extra"), (TAG, "note")})


@pytest.fixture
def local_codec(monkeypatch):
    for tag, cls in ((TAG, Extended), (UNRELATED, Unrelated), (BAD, BadDefaults)):
        monkeypatch.setitem(record_codec._TYPES, tag, cls)
        monkeypatch.setitem(record_codec._NAMES, cls, tag)
    monkeypatch.setattr(record_codec, "_OMITTABLE", record_codec._omittable(record_codec._TYPES, ALLOWED))


def _stored(**fields) -> dict:
    return {"$t": TAG, "f": fields}


def test_allowlisted_defaults_are_omitted_and_other_fields_kept(local_codec):
    assert encode(Extended(1, "x")) == {"$t": TAG, "f": {"a": 1, "b": "x", "other": None}}


def test_absent_allowlisted_fields_receive_their_declared_default(local_codec):
    assert decode(_stored(a=1, b="x", other=None)) == Extended(1, "x", (), None, None)
    assert decode(_stored(a=1, b="x", other=None, note="n")) == Extended(1, "x", (), "n", None)


@pytest.mark.parametrize(
    "record", [Extended(1, "x", (1, 2)), Extended(1, "x", note="n"), Extended(1, "x", ("e",), "", "o")]
)
def test_non_default_values_are_encoded_and_round_trip(local_codec, record):
    text = dumps(encode(record))
    stored = loads(text)["f"]
    if record.extra != ():
        assert "extra" in stored
    if record.note is not None:
        assert "note" in stored
    assert decode(loads(text)) == record and dumps(encode(decode(loads(text)))) == text


def test_falsy_non_default_values_are_not_mistaken_for_the_default(local_codec):
    # "" is not None and is encoded; an empty tuple default is matched by type and value, not truthiness.
    assert "note" in encode(Extended(1, "x", note=""))["f"]


@pytest.mark.parametrize(
    "fields",
    [
        {"b": "x", "other": None},  # missing original required field
        {"a": 1, "other": None},
        {"a": 1, "b": "x"},  # a defaulted field that is not allowlisted is still required
        {"a": 1, "b": "x", "other": None, "unknown": 1},  # unknown field
    ],
)
def test_exact_field_set_rule_holds_for_everything_not_allowlisted(local_codec, fields):
    with pytest.raises(ValueError, match="stored fields"):
        decode(_stored(**fields))


@pytest.mark.parametrize("fields", [{"extra": []}, {"note": None}, {"extra": [], "note": None}])
def test_an_explicitly_stored_default_is_non_canonical_and_refused(local_codec, fields):
    with pytest.raises(ValueError, match="non-canonical"):
        decode(_stored(a=1, b="x", other=None, **fields))


def test_omission_is_per_record_tag_not_per_field_name(local_codec):
    assert encode(Unrelated()) == {"$t": UNRELATED, "f": {"note": None}}
    with pytest.raises(ValueError, match="stored fields"):
        decode({"$t": UNRELATED, "f": {}})


@pytest.mark.parametrize(
    ("pairs", "message"),
    [
        ({("testlocal.Missing", "x")}, "not a registered record"),
        ({(TAG, "nope")}, "not an init field"),
        ({(BAD, "required")}, "no declared default"),
        ({(BAD, "number")}, "None or"),
        ({(BAD, "factory")}, "default_factory"),
        ({("termination.TerminationReason", "value")}, "not a registered record"),
        ({(TAG,)}, "pair"),
    ],
)
def test_allowlist_entries_are_validated(local_codec, pairs, message):
    with pytest.raises(ValueError, match=message):
        record_codec._omittable(record_codec._TYPES, frozenset(pairs))


# --- malformed stored data keeps clear errors ----------------------------------------------------------------


@pytest.mark.parametrize(
    "data",
    [
        {"$t": TAG, "f": [1, "x"]},
        {"$t": TAG},
        {"f": {"a": 1}},
        {"$t": TAG, "f": {"a": 1, "b": "x", "other": None}, "extra": 1},
        {"$t": 5, "f": {}},
        "not a record but a string is a value",
    ],
)
def test_malformed_stored_forms_raise_value_error(local_codec, data):
    if isinstance(data, str):
        assert decode(data) == data
        return
    with pytest.raises(ValueError):
        decode(data)


def test_constructor_validation_still_runs_after_default_filling(monkeypatch):
    @dataclass(frozen=True)
    class Checked:
        value: int
        extra: tuple = ()

        def __post_init__(self) -> None:
            if self.value < 0:
                raise ValueError("value must be nonnegative")

    tag = "testlocal.Checked"
    monkeypatch.setitem(record_codec._TYPES, tag, Checked)
    monkeypatch.setitem(record_codec._NAMES, Checked, tag)
    monkeypatch.setattr(record_codec, "_OMITTABLE", record_codec._omittable(record_codec._TYPES, {(tag, "extra")}))
    assert decode({"$t": tag, "f": {"value": 1}}) == Checked(1)
    with pytest.raises(ValueError, match="nonnegative"):
        decode({"$t": tag, "f": {"value": -1}})
