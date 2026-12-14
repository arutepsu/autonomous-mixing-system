"""Core records and port checks for one native plugin slot state (P1 increment 2); no adapter, no FL values."""

import dataclasses

import pytest

from autonomous_mixing.core.ports.daw_plugin import (
    validate_daw_plugin_inspection,
    validate_daw_plugin_outcome,
)
from autonomous_mixing.core.records.daw_control import DawBuild
from autonomous_mixing.core.records.daw_plugin import (
    DawPluginApplyRequest,
    DawPluginInspection,
    DawPluginInspectRequest,
    DawPluginRefusalCode,
    DawPluginRestoreRequest,
    DawPluginSlotProfile,
    DawPluginUncertainReason,
    DawPluginWriteConfirmed,
    DawPluginWriteOffTarget,
    DawPluginWriteRefused,
    DawPluginWriteUncertain,
    PluginSlotState,
)
from autonomous_mixing.core.records.identifiers import ExecutionId, VersionRef
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, Success

ACTIVE, MUTED = PluginSlotState.ACTIVE, PluginSlotState.MUTED
BUILD = DawBuild("Producer Edition v26.1.7 [build 5654]", 45)


def profile(**change):
    fields = dict(
        reference=VersionRef("ht05-peak-slot-profile", "1"),
        build=BUILD,
        project_title="HT05-plugin-inspection-v001",
        insert_index=1,
        insert_name="Kick",
        slot_index=1,
        plugin_name="Fruity peak controller",
        parameter_count=10,
        event_name="Fruity Peak Controller (Kick) - Mute / solo",
    )
    return DawPluginSlotProfile(**{**fields, **change})


def inspection(state=MUTED, prof=None, **change):
    prof = prof or profile()
    fields = dict(
        request=DawPluginInspectRequest(prof),
        build=BUILD,
        project_title=prof.project_title,
        insert_index=1,
        insert_name="Kick",
        plugin_name=prof.plugin_name,
        state=state,
    )
    return DawPluginInspection(**{**fields, **change})


def apply_request(target=ACTIVE, insp=None, cid="peak_set_00001"):
    insp = insp or inspection()
    return DawPluginApplyRequest(ExecutionId("exec-1"), cid, insp.request.profile, insp, target)


def restore_request(target=MUTED, insp=None, cid="peak_restore_001", restores="peak_set_00001"):
    insp = insp or inspection(ACTIVE)
    return DawPluginRestoreRequest(ExecutionId("exec-1"), cid, restores, insp.request.profile, insp, target)


# --- profile and inspection ---------------------------------------------------------------------------------------------


def test_profile_is_frozen_and_carries_no_raw_values():
    prof = profile()
    with pytest.raises(dataclasses.FrozenInstanceError):
        prof.slot_index = 2
    assert {f.name for f in dataclasses.fields(prof)} == {
        "reference", "build", "project_title", "insert_index", "insert_name", "slot_index", "plugin_name",
        "parameter_count", "event_name",
    }  # fmt: skip
    assert {s.value for s in PluginSlotState} == {"active", "muted"}


@pytest.mark.parametrize(
    "change",
    [
        dict(reference="x"),
        dict(build=None),
        dict(project_title=""),
        dict(insert_index=0),
        dict(insert_index=True),
        dict(insert_name=""),
        dict(slot_index=-1),
        dict(slot_index=True),
        dict(slot_index=1.0),
        dict(plugin_name=""),
        dict(parameter_count=0),
        dict(event_name=""),
    ],
)
def test_invalid_profiles_cannot_be_constructed(change):
    with pytest.raises(ValueError):
        profile(**change)


def test_inspection_state_only_with_matching_identity():
    assert inspection().matches_profile
    assert inspection(state=None).state is None  # unknown raw value with matching identity
    mismatch = inspection(state=None, insert_name="Bass")
    assert not mismatch.matches_profile
    for change in (dict(insert_name="Bass"), dict(project_title="Other"), dict(plugin_name="Fruity limiter"),
                   dict(plugin_name=None), dict(build=DawBuild("Producer Edition v26.1.8", 45))):  # fmt: skip
        with pytest.raises(ValueError):
            inspection(**change)
        assert not inspection(state=None, **change).matches_profile
    with pytest.raises(ValueError):
        inspection(state="muted")


# --- requests ---------------------------------------------------------------------------------------------------------


def test_apply_request_expects_the_inspected_state_and_changes_it():
    req = apply_request()
    assert req.expected_start is MUTED and req.target is ACTIVE
    with pytest.raises(ValueError, match="differ"):
        apply_request(target=MUTED)
    with pytest.raises(ValueError):
        apply_request(insp=inspection(state=None))
    with pytest.raises(ValueError):
        apply_request(cid="bad id!")
    with pytest.raises(ValueError):
        apply_request(target="active")
    other = profile(reference=VersionRef("other", "1"))
    with pytest.raises(ValueError, match="profile"):
        DawPluginApplyRequest(ExecutionId("exec-1"), "peak_set_00001", other, inspection(), ACTIVE)


def test_restore_request_names_another_command():
    req = restore_request()
    assert req.restores == "peak_set_00001" and req.expected_start is ACTIVE and req.target is MUTED
    with pytest.raises(ValueError):
        restore_request(restores="peak_restore_001")
    with pytest.raises(ValueError):
        restore_request(restores="bad id!")
    with pytest.raises(ValueError):
        restore_request(target=ACTIVE)


# --- outcomes ---------------------------------------------------------------------------------------------------------


def test_outcome_records_validate_themselves():
    DawPluginWriteConfirmed("peak_set_00001", MUTED, ACTIVE, False)
    DawPluginWriteOffTarget("peak_set_00001", MUTED, MUTED, False)
    DawPluginWriteRefused("peak_set_00001", DawPluginRefusalCode.DRIFT, "drift", ACTIVE)
    DawPluginWriteUncertain("peak_set_00001", DawPluginUncertainReason.READBACK_UNKNOWN, MUTED, None, "unknown")
    for bad in (
        lambda: DawPluginWriteConfirmed("peak_set_00001", MUTED, MUTED, False),
        lambda: DawPluginWriteOffTarget("peak_set_00001", MUTED, ACTIVE, False),
        lambda: DawPluginWriteConfirmed("peak_set_00001", MUTED, ACTIVE, 0),
        lambda: DawPluginWriteConfirmed("x", MUTED, ACTIVE, False),
        lambda: DawPluginWriteRefused("peak_set_00001", "drift", "drift", None),
        lambda: DawPluginWriteRefused("peak_set_00001", DawPluginRefusalCode.DRIFT, "", None),
        lambda: DawPluginWriteUncertain("peak_set_00001", DawPluginUncertainReason.TIMEOUT, "muted", None, "x"),
    ):
        with pytest.raises(ValueError):
            bad()


@pytest.mark.parametrize("make", [apply_request, restore_request])
def test_port_outcome_validation(make):
    req = make()
    start, target = req.expected_start, req.target
    validate_daw_plugin_outcome(req, DawPluginWriteConfirmed(req.command_id, start, target, False))
    validate_daw_plugin_outcome(req, DawPluginWriteOffTarget(req.command_id, start, start, True))
    validate_daw_plugin_outcome(req, DawPluginWriteRefused(req.command_id, DawPluginRefusalCode.DRIFT, "x", target))
    validate_daw_plugin_outcome(
        req, DawPluginWriteUncertain(req.command_id, DawPluginUncertainReason.TIMEOUT, None, None, "x")
    )
    with pytest.raises(ValueError, match="another request"):
        validate_daw_plugin_outcome(req, DawPluginWriteConfirmed("peak_other_0001", start, target, False))
    with pytest.raises(ValueError, match="start"):
        validate_daw_plugin_outcome(req, DawPluginWriteConfirmed(req.command_id, target, start, False))
    with pytest.raises(ValueError):
        validate_daw_plugin_outcome(req, "applied")


def test_port_inspection_validation():
    insp = inspection()
    request = insp.request
    validate_daw_plugin_inspection(request, Success(insp))
    validate_daw_plugin_inspection(request, PortFailure(PortFailureCode.UNAVAILABLE, "x", False))
    with pytest.raises(ValueError):
        validate_daw_plugin_inspection(request, Success("x"))
    other = DawPluginInspectRequest(profile(slot_index=2))
    with pytest.raises(ValueError, match="another request"):
        validate_daw_plugin_inspection(other, Success(insp))


def test_fader_contract_is_untouched():
    from autonomous_mixing.core.ports import daw

    assert not hasattr(daw, "DawPluginController")
