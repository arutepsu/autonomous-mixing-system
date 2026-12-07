"""Decision packet @8: partial completion report projection (ADR-060, Proposed; P2 group C).

The base Situation comes from one genuine feedback fixture run (synthetic numerical audio, labelled provider and FL
doubles). Partial observations are added as labelled structural fixtures with the run's own support observation's
scope, sources, specification and analyzer; nothing here measures. Scripted values demonstrate projection only.
"""

import hashlib
import json
from dataclasses import replace

import pytest
from agent_runtime_support import UTC, Setup, provider_config
from test_claude_decision_maker import NO_CHANGE
from test_exploratory_core import first_situation
from test_feedback_runtime import feedback
from test_hypothesis_runtime import scripted

from autonomous_mixing.adapters.decision_agent.coverage import HypothesisCoverageContext, MaskingCoverageContext
from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, build_claude_request
from autonomous_mixing.adapters.decision_agent.request import SEMANTICS, PacketLimits, build_decision_packet
from autonomous_mixing.adapters.decision_agent.response import RESPONSE_SCHEMA, response_schema_for
from autonomous_mixing.adapters.dsp_analysis.masking_preparation import dist10_long_band_fft_bins
from autonomous_mixing.adapters.dsp_analysis.partitions import LONG_BINS
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
from autonomous_mixing.core.records.identifiers import ObservationId, VersionRef
from autonomous_mixing.core.records.masking_diagnosis import ExperimentalMaskingHypothesisPolicy
from autonomous_mixing.core.records.masking_measurement import P1_PARTIAL_COMPLETION_REPORT, P1_PARTIAL_METRICS
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable
from autonomous_mixing.core.records.verification import ExploratoryCriteria, ExploratoryFeedbackCriteria

LIMITS = PacketLimits(1 << 22)
SUPPORT = VersionRef("p1.experimental.support_cells", "1")
VALID, UNKNOWN, KNOWN, MAXIMUM, LOWER, UPPER = (m for m, _ in P1_PARTIAL_METRICS)
UNITS = dict(P1_PARTIAL_METRICS)
NO_SUPPORT = "experimental fixed support has no cells: the completion fraction is undefined"
USE = (
    "Supplemental descriptive report. It does not diagnose a fault or grant permission, but may inform exploratory "
    "judgement under the existing controls."
)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    setup = feedback(Setup(tmp_path_factory.mktemp("partial-packet")))
    scripted(setup, NO_CHANGE)
    with setup.create() as runtime:
        result = runtime.start()
        policy = runtime.request.provider_binding.diagnosis_policy
    (proof,) = [e.payload for e in result.trace.events if isinstance(e.payload, DecisionEvidenceVerified)]
    assert isinstance(proof.situation.criteria, ExploratoryFeedbackCriteria)
    return dict(policy=policy, situation=proof.situation)


def context(policy, report=P1_PARTIAL_COMPLETION_REPORT):
    kind = (
        HypothesisCoverageContext if isinstance(policy, ExperimentalMaskingHypothesisPolicy) else MaskingCoverageContext
    )
    return kind(policy, dist10_long_band_fft_bins(), 2 * (LONG_BINS - 1), partial_report=report)


def support_of(situation):
    (support,) = [o for o in situation.observations if o.metric == SUPPORT]
    return support


def counts(n, v, k):
    u = n - v
    values = {VALID: v, UNKNOWN: u, KNOWN: k, MAXIMUM: k + u}
    result = {m: MeasuredScalar(float(x), "cells") for m, x in values.items()}
    if n:
        result[LOWER] = MeasuredScalar(k / n, "fraction")
        result[UPPER] = MeasuredScalar((k + u) / n, "fraction")
    else:
        result[LOWER] = result[UPPER] = Unavailable(NO_SUPPORT)
    return result


def with_partial(situation, results, *, support=None):
    base = support_of(situation)
    observations = tuple(o for o in situation.observations if support is None or o is not base)
    if support is not None:
        observations += (replace(base, result=support),)
    extra = tuple(
        replace(base, observation_id=ObservationId(f"partial-{index}"), metric=metric, result=results[metric])
        for index, metric in enumerate(results)
    )
    return replace(situation, observations=observations + extra)


def frozen_n(run):
    (job,) = run["policy"].jobs
    return job.support.cell_count


def payload(situation, coverage):
    return json.loads(build_decision_packet(situation, limits=LIMITS, coverage=coverage).payload)


# --- C11/C16 controls ---------------------------------------------------------------------------------------------------


def test_shared_semantics_and_legacy_request_pins_are_unchanged():
    assert hashlib.sha256(json.dumps(SEMANTICS, sort_keys=True).encode()).hexdigest() == (
        "10933c5f7c4d27ff9f9f9c95c52da55d5039fd49a84853e2ca800939cae594c7"
    )
    ordinary = build_claude_request(first_situation(), config=provider_config(), exchange_id="compatibility",
                                    requested_at=UTC)  # fmt: skip
    assert ordinary.request_sha256 == "86afc325078a6dd73e59acc7275db50a865e8753328110c94f0be872224d3fee"
    s = first_situation()
    s = replace(s, criteria=ExploratoryFeedbackCriteria(**vars(s.criteria)))
    q = build_claude_request(s, config=provider_config(), exchange_id="compatibility", requested_at=UTC)
    assert (q.packet.schema.version, q.request_sha256) == (
        "7",
        "fcc759c81c6ecd901f1a934b9ac74667fc6229ae1fd5019828878af9492a341c",
    )
    assert (PROMPT.version, RESPONSE_SCHEMA.version) == ("7", "4")


def test_without_the_option_a_feedback_packet_stays_version_seven(run):
    document = payload(run["situation"], context(run["policy"], report=None))
    assert document["schema"][1] == "7" and "partial_completion_report" not in document


# --- C12/C13: projection ------------------------------------------------------------------------------------------------


def test_packet_eight_reports_copied_values_with_exact_current_aliases(run):
    n = frozen_n(run)
    situation = with_partial(run["situation"], counts(n, n - 1, 0))
    built = build_decision_packet(situation, limits=LIMITS, coverage=context(run["policy"]))
    document = json.loads(built.payload)
    assert built.schema.version == "8" and document["schema"] == ["autonomous_mixing.decision_packet", "8"]
    assert "exploratory_feedback" in document
    report = document["partial_completion_report"]
    assert report["method"] == [P1_PARTIAL_COMPLETION_REPORT.name, P1_PARTIAL_COMPLETION_REPORT.version]
    assert report["meaning"]["use"] == USE
    assert "balance" in report["meaning"]["not_a_target"] and "correction size" in report["meaning"]["not_a_target"]
    (direction,) = report["directions"]
    current = {o["alias"]: o for o in document["observations"] if o["current"]}
    enum = set(json.dumps(response_schema_for(built)).split('"'))
    values = {
        "frozen_cells": n,
        "valid_cells": n - 1,
        "unknown_cells": 1,
        "known_robust_cells": 0,
        "maximum_possible_robust_cells": 1,
        "robust_fraction_lower": 0.0,
        "robust_fraction_upper": 1 / n,
    }
    for key, value in values.items():
        entry = direction[key]
        assert entry["value"] == value and entry["evidence"] in current and entry["evidence"] in enum
        assert current[entry["evidence"]]["result"]["value"] == value
    assert direction["classification"] == "partial"
    # the diagnosis section is the same projection as without the report
    without = payload(run["situation"], context(run["policy"], report=None))
    assert document["diagnosis"] == without["diagnosis"]


@pytest.mark.parametrize(
    "valid,known,label", [("n", "half", "complete"), ("n-1", "zero", "partial"), ("zero", "zero", "uninformative")]
)
def test_classification_labels_do_not_change_diagnosis_coverage(run, valid, known, label):
    n = frozen_n(run)
    v = {"n": n, "n-1": n - 1, "zero": 0}[valid]
    k = {"half": v // 2, "zero": 0}[known]
    document = payload(with_partial(run["situation"], counts(n, v, k)), context(run["policy"]))
    (direction,) = document["partial_completion_report"]["directions"]
    assert direction["classification"] == label
    assert document["diagnosis"] == payload(run["situation"], context(run["policy"], report=None))["diagnosis"]


def test_empty_frozen_support_is_labelled_no_support_with_unavailable_fractions(run):
    policy = run["policy"]
    (job,) = policy.jobs
    empty = replace(job.support, cells=())
    plan = policy.measurement_plan
    prepared = replace(plan.prepared, experimental_supports=(empty,))
    zero = replace(policy, measurement_plan=replace(plan, prepared=prepared), jobs=(replace(job, support=empty),))
    situation = with_partial(run["situation"], counts(0, 0, 0), support=MeasuredScalar(0.0, "cells"))
    (direction,) = payload(situation, context(zero))["partial_completion_report"]["directions"]
    assert direction["classification"] == "no_support"
    assert (
        direction["robust_fraction_lower"]["unavailable"] is True and "value" not in direction["robust_fraction_lower"]
    )


# --- C14: consistency refusals before any provider call ------------------------------------------------------------------


def _bad(run, change):
    n = frozen_n(run)
    results = counts(n, n - 1, 0)
    return change(n, results)


def _drop(n, results):
    results.pop(KNOWN)
    return results


def _set(metric, value, unit=None):
    def change(n, results):
        unit_ = unit or UNITS[metric]
        results[metric] = value if isinstance(value, Unavailable) else MeasuredScalar(value(n), unit_)
        return results

    return change


INCONSISTENT = [
    ("missing metric", _drop),
    ("v + u differs from N", _set(VALID, lambda n: float(n))),
    ("k above v", _set(KNOWN, lambda n: float(n))),
    ("maximum not k + u", _set(MAXIMUM, lambda n: 0.0)),
    ("lower fraction not k / N", _set(LOWER, lambda n: 0.5 / n)),
    ("upper fraction not (k + u) / N", _set(UPPER, lambda n: 0.0)),
    ("unavailable count", _set(UNKNOWN, Unavailable("labelled fixture"))),
    ("fraction unavailable with support", _set(LOWER, Unavailable(NO_SUPPORT))),
    ("wrong unit", _set(VALID, lambda n: float(n - 1), unit="fraction")),
]


@pytest.mark.parametrize("label,change", INCONSISTENT)
def test_inconsistent_partial_observations_are_refused(run, label, change):
    situation = with_partial(run["situation"], _bad(run, change))
    with pytest.raises(ValueError, match="partial"):
        build_decision_packet(situation, limits=LIMITS, coverage=context(run["policy"]))


def test_fractional_and_negative_counts_are_refused(run):
    n = frozen_n(run)
    fractional = counts(n, n - 1, 0)
    fractional[VALID] = MeasuredScalar(n - 1.5, "cells")
    fractional[UNKNOWN] = MeasuredScalar(1.5, "cells")
    fractional[MAXIMUM] = MeasuredScalar(1.5, "cells")
    fractional[UPPER] = MeasuredScalar(1.5 / n, "fraction")
    negative = counts(n, n - 1, 0)
    negative[KNOWN] = MeasuredScalar(-1.0, "cells")
    negative[MAXIMUM] = MeasuredScalar(0.0, "cells")
    negative[LOWER] = MeasuredScalar(-1.0 / n, "fraction")
    negative[UPPER] = MeasuredScalar(0.0, "fraction")
    for results in (fractional, negative):
        with pytest.raises(ValueError, match="nonnegative integer"):
            build_decision_packet(
                with_partial(run["situation"], results), limits=LIMITS, coverage=context(run["policy"])
            )


def test_frozen_count_mismatch_duplicate_and_foreign_scope_are_refused(run):
    n = frozen_n(run)
    mismatch = with_partial(run["situation"], counts(n + 1, n, 0), support=MeasuredScalar(float(n + 1), "cells"))
    with pytest.raises(ValueError, match="frozen"):
        build_decision_packet(mismatch, limits=LIMITS, coverage=context(run["policy"]))
    good = with_partial(run["situation"], counts(n, n, 0))
    (first,) = [o for o in good.observations if o.metric == VALID]
    duplicate = replace(good, observations=good.observations + (replace(first, observation_id=ObservationId("dup")),))
    with pytest.raises(ValueError, match="exactly one"):
        build_decision_packet(duplicate, limits=LIMITS, coverage=context(run["policy"]))
    other_spec = replace(first, analysis_spec=VersionRef("other.spec", "1"))
    foreign = replace(good, observations=tuple(other_spec if o is first else o for o in good.observations))
    with pytest.raises(ValueError, match="partial"):
        build_decision_packet(foreign, limits=LIMITS, coverage=context(run["policy"]))


def test_partial_observations_without_the_option_are_refused(run):
    n = frozen_n(run)
    situation = with_partial(run["situation"], counts(n, n, 0))
    with pytest.raises(ValueError, match="partial"):
        build_decision_packet(situation, limits=LIMITS, coverage=context(run["policy"], report=None))


def test_the_option_requires_feedback_criteria(run):
    n = frozen_n(run)
    situation = with_partial(run["situation"], counts(n, n, 0))
    ordinary = replace(situation, criteria=ExploratoryCriteria(**vars(situation.criteria)))
    with pytest.raises(ValueError, match="feedback"):
        build_decision_packet(ordinary, limits=LIMITS, coverage=context(run["policy"]))


def test_an_invalid_report_identity_cannot_configure_a_context(run):
    with pytest.raises(ValueError):
        context(run["policy"], report=VersionRef("p1.experimental.partial_completion", "2"))
