"""DAW parameter coordinates; no fixed-input audio processing or execution authority.

``DawFaderReading`` and ``DawTrackBinding`` live in ``core.records.daw_binding`` (Increment 1 of the
coordinator-integration plan), so ``ProjectState`` can hold DAW parameter state without an import cycle.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.daw_binding import DawFaderReading, DawTrackBinding
from autonomous_mixing.core.records.identifiers import Revision
from autonomous_mixing.core.records.invariants import (
    require_finite,
    require_finite_result,
    require_instance,
)


@dataclass(frozen=True)
class DawTrackState:
    """Selected parameter state; confirmed readings may differ from ideal targets."""

    binding: DawTrackBinding
    revision: Revision
    selected_gain_db: float
    confirmed_fader: DawFaderReading

    def __post_init__(self) -> None:
        require_instance(self.binding, DawTrackBinding, "DawTrackState.binding")
        require_instance(self.revision, Revision, "DawTrackState.revision")
        require_finite(self.selected_gain_db, "DawTrackState.selected_gain_db")
        require_instance(self.confirmed_fader, DawFaderReading, "DawTrackState.confirmed_fader")


@dataclass(frozen=True)
class DawGainResolution:
    """Checked absolute parameter mapping; no permission, dispatch or candidate-ready claim."""

    action: Action
    state: DawTrackState
    observed_fader: DawFaderReading
    target_fader_db: float
    delta_db: float

    def __post_init__(self) -> None:
        require_instance(self.action, Action, "DawGainResolution.action")
        if not isinstance(self.action.operation, SetTrackGain):
            raise ValueError("DawGainResolution supports gain only")
        require_instance(self.state, DawTrackState, "DawGainResolution.state")
        require_instance(self.observed_fader, DawFaderReading, "DawGainResolution.observed_fader")
        binding = self.state.binding
        if self.action.project_id != binding.project_id:
            raise ValueError("DawGainResolution action project differs from binding")
        if self.action.operation.track_id != binding.track_id:
            raise ValueError("DawGainResolution action track differs from binding")
        if self.action.expected_revision != self.state.revision:
            raise ValueError("DawGainResolution action revision differs from state")
        require_finite(self.target_fader_db, "DawGainResolution.target_fader_db")
        require_finite(self.delta_db, "DawGainResolution.delta_db")
        # Large integer results can overflow while the shared helper checks finiteness.
        try:
            target = require_finite_result(
                lambda: binding.baseline_fader.db + (self.action.operation.value_db - binding.baseline_gain_db),
                "DawGainResolution mapped target",
            )
            delta = require_finite_result(lambda: target - self.observed_fader.db, "DawGainResolution mapped delta")
        except OverflowError:
            raise ValueError("DAW mapped coordinates must be finite and representable as floats") from None
        if self.target_fader_db != target:
            raise ValueError("DawGainResolution.target_fader_db differs from baseline mapping")
        if self.delta_db != delta:
            raise ValueError("DawGainResolution.delta_db differs from observed-to-target mapping")
