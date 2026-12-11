"""C2a stored owner tag OfflineObjectiveAgentBinding, its closed-set recognition and pre-edit compatibility pins."""

import dataclasses
import json

import pytest
from masking_diagnosis_support import experimental_policy
from offline_objective_support import legacy_pin_values
from test_claude_config import config
from test_daw_coordinator import SESSION
from test_run_recording_contracts import RUN_REQUEST

from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, provider_identity
from autonomous_mixing.adapters.decision_agent.response import RESPONSE_SCHEMA
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.records.decision_exchange import canonical_json
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.objective_calculation import OBJECTIVE_GAIN_ALGORITHM
from autonomous_mixing.core.records.provider_run import (
    RUN_BINDINGS,
    DawAgentBinding,
    DawHypothesisAgentBinding,
    OfflineAgentBinding,
    OfflineObjectiveAgentBinding,
    ProviderRunBinding,
)

# Raw SHA-256 of canonical codec / outgoing request bytes, captured from 1263a40 before any C2a production edit
# (offline_objective_support.legacy_pin_values, reproduced twice). Fixed IDs/timestamps; no normalisation.
PRE_EDIT_PINS = {
    "base_binding": "cc664b342e6b4ad245313719b1ab0f05250c5325562f0f7f335a5905a17afea6",
    "daw_binding": "f693248326f5d9f3476ffbe638e86365bad38c73c2e7504b3ed977c56342d47c",
    "hypothesis_binding": "8ba3eef2d26ae9d28b421bdc07bc93eed546cf17e617db5f8600054314385dba",
    "daw_hypothesis_binding": "6a2f2c01b74c3d6144ec93eefdcb5551f671d68400378d91e7306bfe01dbba1c",
    "offline_eq_binding": "953a65cd71aba3bf97e748ca213a589467717bf9f052862f42c129c7751a4424",
    "run_request_plain": "0dc155e34ae45ed28f0b336e1159ab7323542725af192ff194085d885d4bfb26",
    "run_request_offline_eq": "03d6fb459d81bd0805b7f6651cad54929311a850af0f55963f33219dc5d331cf",
    "gain_request_record": "60c0ab681181e7410d2b362a716b7f5f24e8e7a30e805cf5e0af8644c1da612c",
    "gain_request_body": "5d717eaa0826b5bde65a62e0782ebd031b237ad71018a872995befa0817c580c",
    "gain_request_packet": "593f833dfb70e3d06e99f4453a43aac0e6df5be18ccbe5da8fc9bb8b259bf25d",
    "gain_request_identity": "6|7|4",
    "eq_request_record": "a8faf0dd6903f555fcbdc18dd6dd49b63ab55fbf064e11fb0e8fb0b3e76296d8",
    "eq_request_body": "4ea0cca33244adbcab6fd2c0e61af869d0eba8ddc540fe7ecab3d04531eb08cc",
    "eq_request_packet": "ca91a03b1ce312da2074426edbb7fb02e10b50141a398a31bfed420b7b9a5f8a",
    "eq_request_identity": "9|9|5",
}

SETTINGS = canonical_json({"schema": 1, "roots": {"inputs": "in"}})
TAG = "provider_run.OfflineObjectiveAgentBinding"


def binding(**changes):
    fields = dict(provider=provider_identity(config()), prompt=PROMPT, response_schema=RESPONSE_SCHEMA,
                  diagnosis_policy=None, runtime_settings=SETTINGS, objective_calculator=None)  # fmt: skip
    fields.update(changes)
    return OfflineObjectiveAgentBinding(**fields)


def test_existing_record_and_request_bytes_equal_their_pre_edit_pins():
    assert legacy_pin_values() == PRE_EDIT_PINS


def test_new_tag_has_exact_required_fields_in_inherited_order_and_is_frozen():
    fields = dataclasses.fields(OfflineObjectiveAgentBinding)
    assert [f.name for f in fields] == [
        "provider", "prompt", "response_schema", "diagnosis_policy", "runtime_settings", "objective_calculator"
    ]  # fmt: skip
    assert all(f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING for f in fields)
    assert OfflineObjectiveAgentBinding.__mro__[1] is ProviderRunBinding
    with pytest.raises(dataclasses.FrozenInstanceError):
        binding().objective_calculator = OBJECTIVE_GAIN_ALGORITHM  # type: ignore[misc]


def test_existing_binding_shapes_are_unchanged():
    assert [f.name for f in dataclasses.fields(OfflineAgentBinding)] == [
        "provider", "prompt", "response_schema", "diagnosis_policy", "runtime_settings"
    ]  # fmt: skip
    assert [f.name for f in dataclasses.fields(DawAgentBinding)] == [
        "provider", "prompt", "response_schema", "diagnosis_policy", "runtime_settings"
    ]  # fmt: skip
    assert RUN_BINDINGS == (
        ProviderRunBinding, DawAgentBinding, DawHypothesisAgentBinding, OfflineAgentBinding,
        OfflineObjectiveAgentBinding,
    )  # fmt: skip


def test_canonical_round_trip_uses_one_new_tag_with_explicit_null_selection():
    value = binding()
    text = dumps(encode(value))
    document = json.loads(text)
    assert document["$t"] == TAG
    assert document["f"]["objective_calculator"] is None and document["f"]["diagnosis_policy"] is None
    assert decode(loads(text)) == value


@pytest.mark.parametrize("field", ["objective_calculator", "runtime_settings", "diagnosis_policy"])
def test_missing_stored_fields_refuse(field):
    document = json.loads(dumps(encode(binding())))
    del document["f"][field]
    with pytest.raises(ValueError):
        decode(loads(json.dumps(document)))


def test_an_extra_stored_field_refuses():
    document = json.loads(dumps(encode(binding())))
    document["f"]["mode"] = "objective"
    with pytest.raises(ValueError):
        decode(loads(json.dumps(document)))


@pytest.mark.parametrize(
    "selection",
    [
        OBJECTIVE_GAIN_ALGORITHM,  # the C1 algorithm itself: C2b, not C2a
        VersionRef("objective.linear_rms_gain", "2"),
        VersionRef("objective.unknown", "1"),
        "objective.linear_rms_gain@1",
        True,
        False,
        0,
        [],
        {},
    ],
)
def test_c2a_refuses_every_non_null_calculator_selection(selection):
    with pytest.raises(ValueError, match="calculator"):
        binding(objective_calculator=selection)


def test_a_stored_non_null_selection_refuses_on_decode():
    document = json.loads(dumps(encode(binding())))
    document["f"]["objective_calculator"] = json.loads(dumps(encode(OBJECTIVE_GAIN_ALGORITHM)))
    with pytest.raises(ValueError, match="calculator"):
        decode(loads(json.dumps(document)))


@pytest.mark.parametrize(
    "changes",
    [
        dict(diagnosis_policy=experimental_policy()),
        dict(runtime_settings='{"schema": 1}'),  # not canonical
        dict(runtime_settings=canonical_json({"schema": 1, "api_key": "x"})),
        dict(runtime_settings=canonical_json({"schema": 1, "nested": {"provider_secret": "x"}})),
        dict(runtime_settings=None),
        dict(provider=None),
        dict(prompt="7"),
        dict(response_schema=None),
    ],
)
def test_malformed_owner_fields_refuse(changes):
    with pytest.raises(ValueError):
        binding(**changes)


def test_run_request_accepts_only_the_exact_owner_type_and_refuses_its_daw_session():
    assert (
        RUN_REQUEST.__class__(**{**_fields(RUN_REQUEST), "provider_binding": binding()}).provider_binding == binding()
    )
    with pytest.raises(ValueError, match="offline objective"):
        RUN_REQUEST.__class__(**{**_fields(RUN_REQUEST), "provider_binding": binding(), "daw_session": SESSION})

    @dataclasses.dataclass(frozen=True)
    class Derived(OfflineObjectiveAgentBinding):
        pass

    derived = Derived(**_fields(binding()))
    with pytest.raises(ValueError, match="unsupported provider binding type"):
        RUN_REQUEST.__class__(**{**_fields(RUN_REQUEST), "provider_binding": derived})


def _fields(record):
    return {f.name: getattr(record, f.name) for f in dataclasses.fields(record)}
