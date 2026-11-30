"""Opt-in provisional interaction hypotheses; labelled scalar fixtures, not perceptual validation.

No provider, MIDI or DAW action. The old 25% rule stays unchanged. The new rule is explicitly a broad
persistence-based screening prototype: hypotheses on unchanged material are expected and are not fault findings.
"""

import itertools
from dataclasses import fields, replace

import pytest
from masking_diagnosis_support import (
    CURRENT_SCREEN,
    calls,
    experimental_plan,
    experimental_policy,
    experimental_request,
    hundred_cells,
    support,
)
from masking_support import Tokens

from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.diagnosis.masking import (
    diagnose_experimental_masking,
    diagnose_experimental_masking_hypotheses,
)
from autonomous_mixing.core.ports.coordinator_runtime import validate_diagnosis_response
from autonomous_mixing.core.records.diagnosis import DiagnosisCoverageStatus, ProblemFamily, UncertaintyRepresentation
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.masking_diagnosis import (
    EXPERIMENTAL_DIAGNOSIS_METRICS,
    ExperimentalMaskingHypothesisPolicy,
    experimental_hypothesis_method,
)
from autonomous_mixing.core.records.masking_measurement import bound_specification
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable
from autonomous_mixing.drivers.diagnosis_runtime import ConfiguredDiagnosisSource

MISS = (100, 0, 0.0)
WEAK = (100, 4, calls(4))  # 4%, deliberately far from 25%; not a fitted near-cutoff band


def hypothesis_policy(source=None):
    source = source or experimental_policy()
    return ExperimentalMaskingHypothesisPolicy(experimental_hypothesis_method(source), source)


def result(values=WEAK, *, source=None, **kwargs):
    source = source or experimental_policy()
    policy = hypothesis_policy(source)
    request = experimental_request(source, (values, MISS), **kwargs)
    report = diagnose_experimental_masking_hypotheses(request, policy=policy, identities=Tokens())
    validate_diagnosis_response(request, report)
    return policy, request, report


def test_explicit_policy_is_immutable_versioned_and_bound_without_new_thresholds():
    source = experimental_policy()
    policy = hypothesis_policy(source)
    assert [f.name for f in fields(policy)] == ["method", "source_policy"]
    assert policy.source_policy is source
    assert policy.method == bound_specification(
        "p1.experimental.interaction_hypothesis", "1", source.measurement_plan.prepared_digest
    )
    assert policy.method == experimental_hypothesis_method(source) and policy.method != source.method
    assert decode(loads(dumps(encode(policy)))) == policy
    for method, wrapped in ((policy.method, None), (None, source)):
        with pytest.raises(ValueError):
            ExperimentalMaskingHypothesisPolicy(method, wrapped)


def test_the_serialized_policy_itself_names_the_hypothesis_method():
    policy = hypothesis_policy()
    assert encode(policy)["f"]["method"]["f"] == {"name": policy.method.name, "version": policy.method.version}


@pytest.mark.parametrize(
    "method",
    [
        VersionRef("p1.experimental.interaction_hypothesis", "1"),  # unbound
        bound_specification("p1.experimental.interaction_hypothesis", "2", "e" * 64),  # another rule version
        bound_specification("p1.experimental.interaction_hypothesis", "1", "f" * 64),  # another prepared plan
        bound_specification("p1.experimental.diagnosis", "1", "e" * 64),  # the screened rule
    ],
)
def test_a_wrong_method_is_refused_at_construction_and_when_a_stored_policy_is_decoded(method):
    policy = hypothesis_policy()
    with pytest.raises(ValueError, match="method"):
        replace(policy, method=method)
    stored = loads(dumps(encode(policy)))
    stored["f"]["method"] = encode(method)
    with pytest.raises(ValueError, match="hypothesis method"):
        decode(stored)


def test_a_stored_policy_without_its_own_method_is_refused():
    """The form written by the v001 comparison, before the method was stored; it is never completed by assumption."""
    stored = loads(dumps(encode(hypothesis_policy())))
    stored["f"].pop("method", None)
    with pytest.raises(ValueError, match="fields"):
        decode(stored)


def test_a_stored_policy_is_not_reinterpreted_by_a_later_rule_version(monkeypatch):
    stored = loads(dumps(encode(hypothesis_policy())))
    monkeypatch.setattr(
        "autonomous_mixing.core.records.masking_diagnosis.experimental_hypothesis_method",
        lambda source: bound_specification(
            "p1.experimental.interaction_hypothesis", "2", source.measurement_plan.prepared_digest
        ),
    )
    with pytest.raises(ValueError, match="hypothesis method"):
        decode(stored)


def test_another_prepared_plan_means_another_hypothesis_method_identity():
    first = experimental_policy()
    second = experimental_policy(experimental_plan(digest="a" * 64))
    assert hypothesis_policy(first).method != hypothesis_policy(second).method


def test_source_policy_serialization_and_original_default_result_do_not_change():
    source = experimental_policy()
    before = dumps(encode(source))
    request = experimental_request(source, (WEAK, MISS))
    old = diagnose_experimental_masking(request, policy=source, identities=Tokens())
    _, _, prototype = result(source=source)
    assert old.candidates == () and len(prototype.candidates) == 1
    assert dumps(encode(source)) == before
    assert ConfiguredDiagnosisSource(policy=source, identities=Tokens()).diagnose(request).value == old


@pytest.mark.parametrize("robust", [4, 10, 24, 25, 26, 100])
def test_persistence_can_raise_a_hypothesis_on_either_side_of_the_original_fraction_cutoff(robust):
    policy, request, report = result((100, robust, calls(4)))
    (candidate,) = report.candidates
    assert candidate.method == policy.method and candidate.evidence_ids == tuple(
        o.observation_id for o in request.observations[:3]
    )
    assert candidate.family is ProblemFamily.MASKING
    assert candidate.evidence.representation is UncertaintyRepresentation.UNCALIBRATED
    assert (
        candidate.evidence.insufficient_evidence is False
    )  # engineering support for a hypothesis, not scientific sufficiency
    text = " ".join((candidate.evidence.strength, candidate.evidence.uncertainty, *candidate.evidence.limitations))
    for phrase in (
        "provisional",
        "not a fault diagnosis",
        "not assessed",
        "no automatic correction",
        "track attribution",
        "gain direction",
        "perceptual improvement",
        "no perceptual validation",
        "not proven audible masking",
        "uncalibrated",
        "0.25",
    ):
        assert phrase in text
    assert "cutoff_met=" + str(robust >= 25).lower() in text
    assert all(
        c.status is DiagnosisCoverageStatus.UNAVAILABLE
        for c in report.coverage
        if c.family is not ProblemFamily.MASKING
    )


@pytest.mark.parametrize("values", [(100, 0, 0.0), (100, 3, calls(3)), (100, 90, calls(3))])
def test_no_persistent_run_means_no_hypothesis_even_with_large_fraction(values):
    _, _, report = result(values)
    assert report.candidates == () and report.coverage[0].status is DiagnosisCoverageStatus.ASSESSED


def test_small_support_stays_incomplete():
    cells = hundred_cells(support())[:99]
    source = experimental_policy(experimental_plan(cells=cells))
    _, _, report = result((99, 99, calls(9)), source=source)
    assert report.candidates == () and report.coverage[0].status is DiagnosisCoverageStatus.INCOMPLETE


@pytest.mark.parametrize(
    "values",
    [
        (100.5, 4, calls(4)),
        (99, 4, calls(4)),
        (100, 4.5, calls(4)),
        (100, 101, calls(4)),
        (100, 3, calls(4)),
        (100, 4, 1e308),
        (100, 4, calls(4) + 1e-9),
    ],
)
def test_inconsistent_scalars_stay_incomplete(values):
    _, _, report = result(values)
    assert report.candidates == () and report.coverage[0].status is DiagnosisCoverageStatus.INCOMPLETE


@pytest.mark.parametrize("position", range(3))
def test_unavailable_is_not_repaired_or_replaced_by_zero(position):
    values = list(WEAK)
    values[position] = Unavailable("unavailable fixture")
    _, _, report = result(tuple(values))
    assert report.candidates == () and report.coverage[0].status is DiagnosisCoverageStatus.INCOMPLETE


@pytest.mark.parametrize(
    "change",
    [
        {"analysis_spec": VersionRef("wrong", "1")},
        {"analyzer": VersionRef("wrong", "1")},
        {"result": MeasuredScalar(4.0, "wrong-unit")},
    ],
)
def test_measurement_identity_checks_are_shared_with_the_existing_rule(change):
    robust = EXPERIMENTAL_DIAGNOSIS_METRICS[1][0]
    _, _, report = result(overrides={(0, robust.name): change})
    assert report.candidates == () and report.coverage[0].status is DiagnosisCoverageStatus.INCOMPLETE


def test_observation_definition_order_does_not_change_the_result():
    source = experimental_policy()
    request = experimental_request(source, (WEAK, MISS))
    expected = diagnose_experimental_masking_hypotheses(request, policy=hypothesis_policy(source), identities=Tokens())
    for order in itertools.permutations(range(3)):
        jobs = tuple(replace(job, measurements=tuple(job.measurements[i] for i in order)) for job in source.jobs)
        changed = replace(source, jobs=jobs)
        actual = diagnose_experimental_masking_hypotheses(
            request, policy=hypothesis_policy(changed), identities=Tokens()
        )
        assert actual == expected


def test_configured_source_requires_explicit_opt_in_and_still_rejects_reused_ids():
    policy, request, expected = result()
    source = ConfiguredDiagnosisSource(policy=policy, identities=Tokens())
    assert source.diagnose(request).value == expected

    class Repeating:
        def __init__(self):
            self.i = 0

        def next_token(self):
            self.i += 1
            return f"reused-{self.i % 5}"

    repeated = ConfiguredDiagnosisSource(policy=policy, identities=Repeating())
    assert repeated.diagnose(request).value.candidates
    with pytest.raises(ValueError, match="reused"):
        repeated.diagnose(request)


def test_offline_policy_is_not_silently_accepted_by_the_production_provider_binding():
    from test_r5a_decision_evidence import binding

    from autonomous_mixing.core.records.provider_run import ProviderRunBinding

    old = binding()
    policy = hypothesis_policy()
    with pytest.raises(ValueError, match="diagnosis policy"):
        ProviderRunBinding(old.provider, old.prompt, old.response_schema, policy)


def test_offline_hypothesis_report_cannot_be_silently_projected_into_a_provider_packet():
    from autonomous_mixing.adapters.decision_agent.coverage import matched_jobs

    _, _, report = result()
    with pytest.raises(ValueError, match="offline hypothesis"):
        matched_jobs(report, None)


# --- coverage wording -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "values,phrase",
    [
        (WEAK, "provisional hypothesis reported"),
        (MISS, "no provisional hypothesis under this prototype rule"),
        ((100, 3, calls(4)), "no provisional hypothesis, not an all-clear"),
    ],
)
def test_prototype_coverage_rows_stand_alone_as_a_provisional_hypothesis_screen(values, phrase):
    _, _, report = result(values)
    text = report.coverage[0].explanation
    assert text.startswith("P1 offline hypothesis prototype ") and phrase in text
    for required in ("not a fault diagnosis", "not proven audible masking", "all-clear"):
        assert required in text
    assert "candidate reported" not in text and "P1 experimental ASSESSED" not in text


# --- the default rule's historical wording, pinned literally ----------------------------------------------------------

RUN_4 = "longest same-band robust run 4 calls = 0.052244897959183675 s (minimum 4 calls = 0.052244897959183675 s)"


def _first_label(source):
    fixed, digest = source.jobs[0].support, "e" * 64
    return (f"ta -> tb; region={fixed.geometry.region.name}; experimental support={fixed.digest}; "
            f"method=p1.experimental.diagnosis@1+prepared.sha256.{digest}; prepared={digest}; "
            f"screening policy={CURRENT_SCREEN.digest}")  # fmt: skip


def _default(values):
    source = experimental_policy()
    request = experimental_request(source, (values, MISS))
    return source, diagnose_experimental_masking(request, policy=source, identities=Tokens())


def test_the_default_hit_report_text_is_pinned():
    source, report = _default((100, 25, calls(4)))
    label = _first_label(source)
    counts = f"robust exceedance 25/100 = 0.25 (minimum 0.25); {RUN_4}"
    assert report.coverage[0].explanation == (
        f"P1 experimental ASSESSED ({label}): {counts}; candidate reported; "
        "the rule ran, this is not scientific validation or an all-clear."
    )
    (candidate,) = report.candidates
    evidence = candidate.evidence
    assert evidence.strength == f"experimental dist10 exceedance hypothesis: {counts}"
    assert evidence.uncertainty == (
        "uncalibrated experimental screening values; no confidence probability or severity is inferred from the counts"
    )
    assert evidence.limitations == (
        f"identities: {label}",
        "uncalibrated thresholds; no perceptual validation: a model-threshold exceedance, not proven audible masking",
        "relies on declared alignment of the ordered sources, not sample-level authentication",
        "energy screens use a theoretical PCM_16 rounding noise reference, not measured noise",
        "duration counts overlapping dist10 analysis windows on the 576/44100 s call grid, not listening time",
        "no automatic correction implication: no gain change or improvement is specified",
    )


def test_the_default_miss_report_text_is_pinned():
    source, report = _default((100, 24, calls(4)))
    assert report.candidates == ()
    assert report.coverage[0].explanation == (
        f"P1 experimental ASSESSED ({_first_label(source)}): robust exceedance 24/100 = 0.24 (minimum 0.25); {RUN_4}; "
        "no candidate under this experimental rule; the rule ran, this is not scientific validation or an all-clear."
    )


def test_the_default_incomplete_and_unavailable_report_text_is_pinned():
    source, report = _default((100, 3, calls(4)))
    assert report.candidates == ()
    assert report.coverage[0].explanation == (
        f"P1 experimental INCOMPLETE ({_first_label(source)}): run of 4 calls exceeds the robust count 3; "
        "no candidate, not an all-clear."
    )
    assert [c.explanation for c in report.coverage[-2:]] == [
        "P2 frequency buildup: no supported diagnosis method configured; not an all-clear.",
        "P3 phase interaction: no supported diagnosis method configured; not an all-clear.",
    ]


# --- public request-construction barriers (labelled transport doubles; no provider or MIDI) -----------------------------


@pytest.fixture(scope="module")
def recorded_run(tmp_path_factory):
    """A provider-bound fixture run's Situation, and the same Situation holding the prototype's report instead."""
    from agent_runtime_support import Setup

    from autonomous_mixing.core.records.coordinator_runtime import DiagnosisRequest
    from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
    from autonomous_mixing.core.records.run_report import RunSuspended

    setup = Setup(tmp_path_factory.mktemp("hypothesis-barrier"), gains=(0.0,))
    with setup.create() as runtime:
        outcome = runtime.start()
        policy = runtime.request.provider_binding.diagnosis_policy
    assert isinstance(outcome, RunSuspended), outcome
    (proof,) = [e.payload for e in outcome.trace.events if isinstance(e.payload, DecisionEvidenceVerified)]
    situation = proof.situation
    report = diagnose_experimental_masking_hypotheses(
        DiagnosisRequest(situation.state, situation.scope, situation.observations),
        policy=hypothesis_policy(policy),
        identities=setup.identities,
    )
    assert report.candidates, "the barrier must be exercised with an emitted hypothesis"
    return dict(policy=policy, proof=proof, screened=situation, hypothesis=replace(situation, diagnosis=report))


def _coverage(run):
    from autonomous_mixing.adapters.decision_agent.coverage import MaskingCoverageContext
    from autonomous_mixing.adapters.dsp_analysis.masking_preparation import dist10_long_band_fft_bins
    from autonomous_mixing.adapters.dsp_analysis.partitions import LONG_BINS

    return MaskingCoverageContext(run["policy"], dist10_long_band_fft_bins(), 2 * (LONG_BINS - 1))


def _claude_request(situation, coverage):
    from agent_runtime_support import UTC, provider_config

    from autonomous_mixing.adapters.decision_agent.prompt import build_claude_request

    return build_claude_request(
        situation, config=provider_config(), exchange_id="exchange", requested_at=UTC, coverage=coverage
    )


def _packet(situation, coverage):
    from autonomous_mixing.adapters.decision_agent.request import PacketLimits, build_decision_packet

    return build_decision_packet(situation, limits=PacketLimits(1 << 20), coverage=coverage)


def _projection(situation, coverage):
    from autonomous_mixing.adapters.decision_agent.request import project_decision_input

    return project_decision_input(situation, coverage=coverage)


@pytest.mark.parametrize("build", [_claude_request, _packet, _projection])
@pytest.mark.parametrize("configured", [True, False])
@pytest.mark.parametrize("emitted", [True, False])
def test_every_public_request_builder_refuses_a_hypothesis_report(recorded_run, build, configured, emitted):
    """The method of the coverage rows is refused, with or without a candidate or a coverage context."""
    assert build(recorded_run["screened"], _coverage(recorded_run))  # control: this Situation is projectable
    situation = recorded_run["hypothesis"]
    if not emitted:
        situation = replace(situation, diagnosis=replace(situation.diagnosis, candidates=()))
    with pytest.raises(ValueError, match="offline hypothesis"):
        build(situation, _coverage(recorded_run) if configured else None)


def test_the_claude_decision_maker_refuses_before_any_audit_record_or_transport_call(recorded_run, tmp_path):
    from agent_runtime_support import provider_config
    from decision_support import Clock
    from test_claude_decision_maker import Transport

    from autonomous_mixing.adapters.decision_agent.claude import ClaudeDecisionMaker
    from autonomous_mixing.adapters.journal.decision_exchange import SqliteDecisionExchangeStore
    from autonomous_mixing.core.records.decision_exchange import ExchangeAbsent, call_key_of

    situation, transport = recorded_run["hypothesis"], Transport()
    store = SqliteDecisionExchangeStore.create(tmp_path / "x.sqlite", situation.run_id, max_record_bytes=1 << 20)
    try:
        maker = ClaudeDecisionMaker(
            config=provider_config(),
            transport=transport,
            audit=store,
            identities=Tokens(),
            clock=Clock(),
            coverage=_coverage(recorded_run),
        )
        with pytest.raises(ValueError, match="offline hypothesis"):
            maker.decide(situation)
        assert transport.calls == [] and isinstance(store.read(call_key_of(situation)), ExchangeAbsent)
    finally:
        store.close()


def test_a_recorded_response_cannot_be_parsed_against_a_hypothesis_situation(recorded_run):
    from autonomous_mixing.adapters.decision_agent.response import ResponseLimits, parse_decision_response

    exchange = recorded_run["proof"].exchange
    with pytest.raises(ValueError, match="offline hypothesis"):
        parse_decision_response(
            exchange.response,
            request=exchange.request,
            situation=recorded_run["hypothesis"],
            identities=Tokens(),
            limits=ResponseLimits(1 << 20),
            coverage=_coverage(recorded_run),
        )


def test_a_provider_bound_run_stops_on_a_hypothesis_source_before_any_provider_call_or_write(tmp_path):
    from agent_runtime_support import Setup

    from autonomous_mixing.core.records.run_report import RunReport
    from autonomous_mixing.core.records.termination import TerminationReason

    setup = Setup(tmp_path)
    with setup.create() as runtime:
        runtime.diagnosis = ConfiguredDiagnosisSource(
            policy=hypothesis_policy(runtime.request.provider_binding.diagnosis_policy), identities=setup.identities
        )
        report = runtime.start()
    assert isinstance(report, RunReport), report
    assert report.final_run.termination_reason is TerminationReason.RUNTIME_CONTRACT_FAILED
    assert "frozen experimental policy" in report.final_run.termination_explanation
    assert setup.provider.calls == []
    assert setup.world is None or not [m for m in setup.world.sent if m["type"] == "set_gain_db"]


def test_the_decision_gate_does_not_block_a_hypothesis_in_custom_wiring(recorded_run):
    """Records the known ADR-049 boundary, not a wanted permission: the gate does not know the method, so wiring that
    bypasses the provider binding could admit a proposal on a hypothesis. Change the ADR if this changes."""
    from autonomous_mixing.core.admission.decision_gate import assess_decision
    from autonomous_mixing.core.records.decision import DecisionResponse
    from autonomous_mixing.core.records.decision_gate import ReadyForAdmission

    situation, decision = recorded_run["hypothesis"], recorded_run["proof"].result.decision
    (candidate,) = situation.diagnosis.candidates
    proposal = replace(decision, outcome=replace(decision.outcome, candidate_ids=(candidate.candidate_id,)))
    assert isinstance(assess_decision(situation, DecisionResponse(proposal)), ReadyForAdmission)
