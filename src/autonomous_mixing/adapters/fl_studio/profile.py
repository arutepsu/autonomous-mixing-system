"""The tested FL builds/inserts and their versioned conversions; no broader capability is inferred.

Exactly four calibrated profiles exist, each declared literally here and selected by name (plan 2026-11-26; HT02 S2
plan 2026-12-02, ADR-055; HT02 v2 W2, ADR-056). There is no configurable profile and no registry: a profile is
supported only if it equals one of these declarations. Only the two HT02 profiles are two-way
(``DawTwoWayControlProfile``); each has its own title and conversion.
"""

from dataclasses import replace

from autonomous_mixing.adapters.fl_studio import protocol
from autonomous_mixing.core.records.daw_control import (
    DawApplyRequest,
    DawBuild,
    DawControlProfile,
    DawRange,
    DawTwoWayControlProfile,
)
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.invariants import require_instance

EXISTING_PROFILE = "bass-bridge-test-v1"
HT01_PROFILE = "ht01-live-calibration-v001"
HT02_PROFILE = "ht02-live-calibration-v001"
HT02_V2_PROFILE = "ht02-live-calibration-v002"
PROFILE_NAMES = (EXISTING_PROFILE, HT01_PROFILE, HT02_PROFILE, HT02_V2_PROFILE)


def calibrated_profile(*, reference: VersionRef) -> DawControlProfile:
    """Declare only the scope accepted by the recorded calibration, with full-precision endpoints."""
    return DawControlProfile(
        reference,
        DawBuild("Producer Edition v26.1.7 [build 5654]", 45),
        "Thesis Bass Bridge Test",
        2,
        "Bass",
        VersionRef("fl-mixer-h125", "v1"),
        DawRange(0.62, 0.86),
        DawRange(protocol.h_db(0.62), protocol.h_db(0.86)),
        0.1,
        3.0,
        0.001,
        0.05,
        0.05,
        0.001,
    )


def ht01_calibrated_profile(*, reference: VersionRef) -> DawControlProfile:
    """The HT01 scope accepted by run ht01_live_20261126_01: exact bounds; the staging points 0.76/0.94 grant nothing.

    Cut limits and tolerances equal the existing profile's; only the scope, conversion and ranges differ.
    """
    low, high = protocol.HT01_CONVERSION_RANGE
    return DawControlProfile(
        reference,
        DawBuild(protocol.HT01_BUILD, protocol.HT01_API),
        protocol.HT01_TITLE,
        protocol.HT01_INSERT["index"],
        protocol.HT01_INSERT["name"],
        VersionRef("fl-mixer-h125-ht01", "v1"),
        DawRange(low, high),
        DawRange(protocol.h_db(low), protocol.h_db(high)),
        0.1,
        3.0,
        0.001,
        0.05,
        0.05,
        0.001,
    )


def ht02_calibrated_profile(*, reference: VersionRef) -> DawTwoWayControlProfile:
    """The HT02 scope accepted by run ht02cal20261202a (owner range approval, S2 plan): exact bounds, cuts and boosts.

    Cut and boost magnitudes 0.1 to 3 dB, the 0.1 dB minimum being the verification limit of ADR-055; tolerances as
    HT01. The staging points 0.78 and 1.00 and the calibration start grant nothing.
    """
    low, high = protocol.HT02_CONVERSION_RANGE
    magnitude_low, magnitude_high = protocol.DB_CHANGE_MAGNITUDE
    return DawTwoWayControlProfile(
        reference,
        DawBuild(protocol.HT02_BUILD, protocol.HT02_API),
        protocol.HT02_TITLE,
        protocol.HT02_INSERT["index"],
        protocol.HT02_INSERT["name"],
        VersionRef("fl-mixer-h125-ht02", "v1"),
        DawRange(low, high),
        DawRange(protocol.h_db(low), protocol.h_db(high)),
        magnitude_low,
        magnitude_high,
        0.001,
        0.05,
        0.05,
        0.001,
        magnitude_low,
        magnitude_high,
    )


def ht02_v2_calibrated_profile(*, reference: VersionRef) -> DawTwoWayControlProfile:
    """The HT02 v002 scope accepted by run ht02v2cal20261203a (owner range approval, W2): exact bounds [0.58, 0.995].

    Limits and tolerances equal the HT02 v1 profile's; only the title, conversion and ranges differ. The staging points
    0.56 and 1.00 and the calibration start grant nothing.
    """
    low, high = protocol.HT02_V2_CONVERSION_RANGE
    magnitude_low, magnitude_high = protocol.DB_CHANGE_MAGNITUDE
    return DawTwoWayControlProfile(
        reference,
        DawBuild(protocol.HT02_BUILD, protocol.HT02_API),
        protocol.HT02_V2_TITLE,
        protocol.HT02_INSERT["index"],
        protocol.HT02_INSERT["name"],
        VersionRef("fl-mixer-h125-ht02", "v2"),
        DawRange(low, high),
        DawRange(protocol.h_db(low), protocol.h_db(high)),
        magnitude_low,
        magnitude_high,
        0.001,
        0.05,
        0.05,
        0.001,
        magnitude_low,
        magnitude_high,
    )


def supported_profile(name: str, *, reference: VersionRef) -> DawControlProfile:
    """The calibrated profile with exactly this name; anything else is refused."""
    if name == EXISTING_PROFILE:
        return calibrated_profile(reference=reference)
    if name == HT01_PROFILE:
        return ht01_calibrated_profile(reference=reference)
    if name == HT02_PROFILE:
        return ht02_calibrated_profile(reference=reference)
    if name == HT02_V2_PROFILE:
        return ht02_v2_calibrated_profile(reference=reference)
    raise ValueError(f"unsupported DAW profile {name!r}; supported: {', '.join(PROFILE_NAMES)}")


def is_supported_profile(profile: DawControlProfile) -> bool:
    """True only for an unaltered declaration of one of the four profiles (its reference is a label only)."""
    require_instance(profile, DawControlProfile, "profile")
    return profile in (calibrated_profile(reference=profile.reference), ht01_calibrated_profile(
        reference=profile.reference), ht02_calibrated_profile(reference=profile.reference),
        ht02_v2_calibrated_profile(reference=profile.reference))  # fmt: skip


def same_calibrated_scope(a: DawControlProfile, b: DawControlProfile) -> bool:
    """Whether two profiles declare the same scope, conversion, ranges, limits and tolerances (labels aside)."""
    require_instance(a, DawControlProfile, "profile")
    require_instance(b, DawControlProfile, "profile")
    return replace(a, reference=b.reference) == b


def make_apply_command(request: DawApplyRequest) -> dict:
    """Recompute the actual wire target; caller profile declarations never widen runtime support."""
    require_instance(request, DawApplyRequest, "request")
    if not is_supported_profile(request.profile):
        raise ValueError("request profile is not a supported calibrated profile")
    expected = request.resolution.observed_fader
    return protocol.set_gain_db_command(
        request.command_id,
        request.profile.project_title,
        request.profile.insert_index,
        request.profile.insert_name,
        expected.normalized,
        expected.db,
        request.requested_change_db,
    )
