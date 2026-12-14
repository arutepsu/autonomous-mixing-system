"""Full-mix recipes and processing specifications."""

from dataclasses import dataclass
from enum import Enum

from autonomous_mixing.core.records.identifiers import TrackId, VersionRef
from autonomous_mixing.core.records.invariants import require_instance, require_tuple_of


class SummingPolicy(Enum):
    """Sample-wise addition of current stems, without automatic normalization, limiting or clipping."""

    SAMPLE_SUM = "sample_sum"


@dataclass(frozen=True)
class MixRecipe:
    """Ordered, unique logical contributors; summation order follows ``track_ids``. No defaults are implied."""

    reference: VersionRef
    track_ids: tuple[TrackId, ...]
    summing_policy: SummingPolicy

    def __post_init__(self) -> None:
        require_instance(self.reference, VersionRef, "MixRecipe.reference")
        require_tuple_of(self.track_ids, TrackId, "MixRecipe.track_ids", nonempty=True, distinct=True)
        require_instance(self.summing_policy, SummingPolicy, "MixRecipe.summing_policy")


class NumericalPrecision(Enum):
    FLOAT64 = "float64"  # all calculations in IEEE-754 double precision


class GainRule(Enum):
    DB_AMPLITUDE = "db_amplitude"  # multiplier 10 ** (gain_db / 20) applied to the fixed-input samples


class SummationOrder(Enum):
    """Evaluation order of the mix sum; ``SummingPolicy`` names the combination operation itself."""

    RECIPE_SEQUENTIAL = "recipe_sequential"  # zero accumulator, then add each stem in recipe order


class LevelPolicy(Enum):
    PRESERVE = "preserve"  # no clipping, normalization, limiting or automatic level correction


class OutputContainer(Enum):
    WAV = "wav"


class SampleEncoding(Enum):
    """Encoded sample format; a later file adapter maps it to its library's actual subtype."""

    FLOAT64 = "float64"  # 64-bit floating-point samples; no integer PCM conversion or dither


class EqRule(Enum):
    """How a track's single bell slot is rendered (bounded-EQ plan §2.4-§2.5)."""

    # W3C Audio EQ Cookbook peakingEQ, one causal SOS section per channel, zero initial state at clip start,
    # output truncated to the input length (tail discarded), applied to the fixed input before absolute gain.
    RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN = "rbj_peaking_sos_zero_state_truncated_before_gain"


class DuckingRule(Enum):
    """How a target track's single ducking slot is rendered (ADR-074, Proposed; D1 step 1 declares it only)."""

    # Detector trailing-rms-gate-one-pole@1 on the control track's fixed input drives a weight w in [0, 1] that mixes
    # the target with a fixed Cookbook bell cut of itself: out = x + w * (cut(x) - x). Applied after the target's
    # static bell and before its absolute gain; exact endpoints at w = 0 and w = 1 (dynamic-EQ plan §10).
    CONTROL_GATE_BELL_MIX_AFTER_EQ_BEFORE_GAIN = "control_gate_bell_mix_after_eq_before_gain"


@dataclass(frozen=True)
class ProcessingSpec:
    """Complete, explicitly versioned processing configuration.

    The original seven fields are required, with no defaults. ``eq_rule`` (bounded-EQ plan E2b, ADR-061 allowlist) is
    a trailing optional field: ``None`` declares no EQ rendering rule, and a spec without one can never render EQ.
    """

    reference: VersionRef
    precision: NumericalPrecision
    gain_rule: GainRule
    summation_order: SummationOrder
    level_policy: LevelPolicy
    output_container: OutputContainer
    sample_encoding: SampleEncoding
    eq_rule: EqRule | None = None
    # ADR-074 (Proposed): trailing optional, allowlisted in the record codec; None declares no ducking rendering rule.
    ducking_rule: DuckingRule | None = None

    def __post_init__(self) -> None:
        require_instance(self.reference, VersionRef, "ProcessingSpec.reference")
        require_instance(self.precision, NumericalPrecision, "ProcessingSpec.precision")
        require_instance(self.gain_rule, GainRule, "ProcessingSpec.gain_rule")
        require_instance(self.summation_order, SummationOrder, "ProcessingSpec.summation_order")
        require_instance(self.level_policy, LevelPolicy, "ProcessingSpec.level_policy")
        require_instance(self.output_container, OutputContainer, "ProcessingSpec.output_container")
        require_instance(self.sample_encoding, SampleEncoding, "ProcessingSpec.sample_encoding")
        if self.eq_rule is not None:
            require_instance(self.eq_rule, EqRule, "ProcessingSpec.eq_rule")
        if self.ducking_rule is not None:
            require_instance(self.ducking_rule, DuckingRule, "ProcessingSpec.ducking_rule")
