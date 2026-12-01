"""Coverage facts in the decision packet, version 4 (ADR-048, Proposed).

The facts come from the run's frozen diagnosis policy and from the DSP adapter's own band mapping. They describe what
the experimental masking rule looked at. They are not a diagnosis, a proposal basis or a candidate. Synthetic numerical
fixtures and labelled provider doubles only.
"""

import json
import re
from dataclasses import replace

import numpy as np
import pytest
from agent_runtime_support import Setup, harness_approval, provider_config
from test_claude_decision_maker import ABSTAIN

from autonomous_mixing.adapters.decision_agent.coverage import MaskingCoverageContext
from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, SYSTEM, build_claude_request
from autonomous_mixing.adapters.decision_agent.request import (
    PACKET_SCHEMA,
    SEMANTICS,
    PacketLimits,
    build_decision_packet,
    project_decision_input,
)
from autonomous_mixing.adapters.decision_agent.response import (
    RESPONSE_SCHEMA,
    ResponseLimits,
    parse_decision_response,
    response_schema_for,
)
from autonomous_mixing.adapters.dsp_analysis.bands import (
    BANDS,
    DIST10_LONG_BO_44100,
    DIST10_LONG_BU_44100,
    DIST10_LONG_W1_44100,
    DIST10_LONG_W2_44100,
    PARTITIONS,
    dist10_long_bands,
)
from autonomous_mixing.adapters.dsp_analysis.masking_preparation import dist10_long_band_fft_bins
from autonomous_mixing.adapters.dsp_analysis.partitions import LONG_BINS, dist10_long_partition_map
from autonomous_mixing.core.loop.objectives import objective_evidence_at
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceRejected, DecisionEvidenceVerified
from autonomous_mixing.core.records.decision_exchange import ExchangeFound
from autonomous_mixing.core.records.diagnosis import DiagnosisCoverageStatus, ProblemFamily
from autonomous_mixing.core.records.identifiers import DiagnosisCoverageId, VersionRef
from autonomous_mixing.core.records.masking_diagnosis import ExperimentalMaskingDiagnosisPolicy
from autonomous_mixing.core.records.objectives import ObjectiveApprovalSet
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run_report import RunReport, RunSuspended
from autonomous_mixing.core.records.termination import TerminationReason
from autonomous_mixing.drivers.agent_runtime import DawAgentRuntime
from autonomous_mixing.drivers.decision_evidence import ConfiguredDecisionEvidenceSource

LIMITS = PacketLimits(1 << 20)
FFT_SIZE = 2 * (LONG_BINS - 1)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """One genuine provider-bound fixture run up to its suspension, with its recorded decision evidence."""
    setup = Setup(tmp_path_factory.mktemp("coverage"), approvals=(harness_approval(),), gains=(0.0,))
    with setup.create() as runtime:
        result = runtime.start()
        policy = runtime.request.provider_binding.diagnosis_policy
        binding = runtime.request.provider_binding
    assert isinstance(result, RunSuspended), result
    payloads = [e.payload for e in result.trace.events]
    (proof,) = [p for p in payloads if isinstance(p, DecisionEvidenceVerified)]
    (approved,) = [p for p in payloads if isinstance(p, ObjectiveApprovalSet)]
    objectives = objective_evidence_at(payloads[: payloads.index(proof)], approved.approvals, proof.situation.state)
    return dict(setup=setup, policy=policy, binding=binding, proof=proof, situation=proof.situation,
                objectives=objectives, sent=setup.provider.calls[0])  # fmt: skip


def context(policy, **changes):
    fields = dict(policy=policy, bands=dist10_long_band_fft_bins(), fft_size=FFT_SIZE)
    return MaskingCoverageContext(**{**fields, **changes})


def packet(run, coverage=None, situation=None):
    built = build_decision_packet(situation or run["situation"], limits=LIMITS, objectives=run["objectives"],
                                  coverage=coverage or context(run["policy"]))  # fmt: skip
    return json.loads(built.payload)


def masking(document):
    (row,) = [c for c in document["diagnosis"]["coverage"] if c["family"] == "masking"]
    return row


def changed_coverage(situation, change):
    rows = tuple(change(r) if r.family is ProblemFamily.MASKING else r for r in situation.diagnosis.coverage)
    # core records refuse a candidate whose row changed, so the changed report holds no candidate
    return replace(situation, diagnosis=replace(situation.diagnosis, coverage=rows, candidates=()))


# --- the band mapping: one source, described exactly --------------------------------------------------------------------


def test_the_band_description_is_derived_from_the_model_mapping_and_reproduces_it():
    bands = dist10_long_band_fft_bins()
    assert len(bands) == BANDS
    partition = dist10_long_partition_map()
    rng = np.random.default_rng(3)
    energy = rng.random(LONG_BINS)  # arbitrary non-negative per-bin energies
    eb = np.bincount(partition, weights=energy, minlength=PARTITIONS)[None, :]
    mapped = dist10_long_bands(eb, eb).en[0]
    for band, ranges in enumerate(bands):
        described = sum(weight * energy[first : last + 1].sum() for first, last, weight in ranges)
        assert described == pytest.approx(mapped[band], rel=1e-12)  # the description is the actual mapping
        assert list(ranges) == sorted(ranges) and all(first <= last for first, last, _ in ranges)


def test_band_0_is_described_as_the_non_contiguous_range_the_model_uses():
    ranges = dist10_long_band_fft_bins()[0]
    assert ranges == ((0, 3, 1.0), (4, 4, 0.056), (465, 512, 1.0))
    assert dist10_long_band_fft_bins()[1][0] == (4, 4, 0.944)  # neighbouring bands share a weighted partition
    assert (DIST10_LONG_BU_44100[0], DIST10_LONG_BO_44100[0]) == (0, 4)
    assert (DIST10_LONG_W1_44100[0], DIST10_LONG_W2_44100[0]) == (1.0, 0.056)


# --- the assessment block ------------------------------------------------------------------------------------------------


def test_the_sent_packet_states_exactly_what_the_frozen_policy_covers(run):
    (job,) = run["policy"].jobs
    geometry, cells = job.support.geometry, job.support.cells
    row = masking(run["sent"])
    facts = row["assessment"]
    assert row == masking(packet(run))  # the runtime configured exactly this context
    tracks = {t["role"]["value"] if t["role"] else None: t["alias"] for t in run["sent"]["tracks"]}
    assert row["scope"]["tracks"] == [facts["direction"]["masker"], facts["direction"]["target"]]
    assert set(facts["direction"].values()) <= {t["alias"] for t in run["sent"]["tracks"]} and tracks
    assert [b["band"] for b in facts["configured_bands"]] == list(geometry.region.bands)
    assert [b["tested_cells"] for b in facts["configured_bands"]] == [
        sum(1 for _, b in cells if b == band) for band in geometry.region.bands
    ]
    assert facts["cells"] == {
        "tested": len(cells),
        "in_configured_bands": geometry.call_count * len(geometry.region.bands),
    }
    assert facts["windows"]["with_a_tested_cell"] == len({k for k, _ in cells})
    assert facts["windows"]["complete_in_scope"] == geometry.call_count


def test_a_configured_band_without_a_tested_cell_is_never_called_assessed(run):
    facts = masking(packet(run))["assessment"]
    assert "assessed_bands" not in facts
    (job,) = run["policy"].jobs
    untested = set(job.support.geometry.region.bands) - {b for _, b in job.support.cells}
    assert untested == {b["band"] for b in facts["configured_bands"] if b["tested_cells"] == 0}
    glossary = packet(run)["semantics"]["diagnosis_coverage"]
    assert "a configured band with zero tested_cells was not assessed" in glossary
    assert "frozen on the run's initial state" in glossary


def test_every_model_band_is_either_configured_or_excluded_with_a_reason(run):
    facts = masking(packet(run))["assessment"]
    assessed = {b["band"] for b in facts["configured_bands"]}
    excluded = {b["band"]: b["reason"] for b in facts["not_assessed_bands"]}
    assert assessed | set(excluded) == set(range(BANDS)) and not assessed & set(excluded)
    assert excluded[0] == "not_supported_by_method"
    assert {r for b, r in excluded.items() if b} <= {"outside_configured_region"}
    described = {b["band"]: b["fft_bins"] for b in (*facts["configured_bands"], *facts["not_assessed_bands"])}
    assert described == {i: [list(r) for r in ranges] for i, ranges in enumerate(dist10_long_band_fft_bins())}
    assert facts["frequency_mapping"] == {"fft_size": FFT_SIZE, "sample_rate_hz": 44100,
                                          "bin_spacing_hz": 44100 / FFT_SIZE}  # fmt: skip


def test_no_physical_frequency_range_is_claimed_for_a_model_band(run):
    document = packet(run)
    text = json.dumps(masking(document)["assessment"])
    assert not re.search(r"\d+\s*(?:-|–|to)\s*\d+\s*Hz", text) and '_hz": [' not in text
    glossary = document["semantics"]["diagnosis_coverage"]
    for phrase in ("not contiguous", "not a precise physical frequency range", "weight", "spreading"):
        assert phrase in glossary, phrase
    assert "0-190" not in json.dumps(document) and "190 Hz" not in json.dumps(document)


def test_the_rule_minimums_are_the_frozen_policys_and_labelled_uncalibrated(run):
    screen = run["policy"].screening
    rule = masking(packet(run))["assessment"]["rule"]
    assert rule == {
        "calibration": "uncalibrated",
        "candidate_requires_all": {
            "minimum_tested_cells": screen.minimum_cells,
            "minimum_robust_fraction": screen.minimum_robust_fraction,
            "minimum_consecutive_windows": screen.minimum_consecutive_calls,
        },
        "cell_screens": {
            "energy_above_noise_db": screen.energy_above_noise_db,
            "quiet_elevation_db": screen.quiet_elevation_db,
            "margin_deadband_db": screen.margin_deadband_db,
        },
    }


def test_other_families_carry_no_assessment(run):
    rows = packet(run)["diagnosis"]["coverage"]
    assert {r["family"]: r["assessment"] for r in rows if r["family"] != "masking"} == {
        "frequency_buildup": None,
        "phase_interaction": None,
    }


def test_an_incomplete_row_keeps_its_status_and_the_same_facts(run):
    incomplete = changed_coverage(run["situation"], lambda r: replace(r, status=DiagnosisCoverageStatus.INCOMPLETE))
    row = masking(packet(run, situation=incomplete))
    assert row["status"] == "incomplete" and row["assessment"] == masking(packet(run))["assessment"]


# --- coverage is not diagnosis ------------------------------------------------------------------------------------------


def test_the_glossary_and_prompt_keep_coverage_apart_from_diagnosis(run):
    glossary = packet(run)["semantics"]["diagnosis_coverage"]
    for phrase in ("only the listed tested cells", "not assessed", "not a detected fault", "uncalibrated",
                   "close to a minimum is not partial evidence", "not a proposal basis"):  # fmt: skip
        assert phrase in glossary, phrase
    assert "not assessed" in SYSTEM and "not a detected fault" in SYSTEM and "proposal basis" in SYSTEM
    everything = json.dumps(SEMANTICS) + SYSTEM
    for forbidden in ("near miss", "nearly", "almost", "suspicious", "likely fault"):
        assert forbidden not in everything, forbidden


def test_options_candidates_and_the_response_schema_are_unchanged_by_coverage(run):
    """The same situation with and without the rule's facts: only the coverage row may differ."""
    same = changed_coverage(run["situation"], lambda r: r)
    first = build_decision_packet(same, limits=LIMITS, objectives=run["objectives"], coverage=context(run["policy"]))
    silent = changed_coverage(run["situation"], lambda r: replace(r, method=VersionRef("labelled", "1")))
    second = build_decision_packet(silent, limits=LIMITS, objectives=run["objectives"])
    one, two = json.loads(first.payload), json.loads(second.payload)
    assert one["decision_options"] == two["decision_options"] and one["actions"] == two["actions"]
    assert one["diagnosis"]["problem_candidates"] == two["diagnosis"]["problem_candidates"]
    assert response_schema_for(first) == response_schema_for(second)
    assert masking(two)["assessment"] is None
    assert (PACKET_SCHEMA.version, PROMPT.version, RESPONSE_SCHEMA.version) == ("6", "7", "4")


def test_coverage_never_adds_an_alias_that_can_be_cited(run):
    same = changed_coverage(run["situation"], lambda r: r)
    with_facts = project_decision_input(same, run["objectives"], context(run["policy"]))[1]
    silent = changed_coverage(run["situation"], lambda r: replace(r, method=VersionRef("labelled", "1")))
    without = project_decision_input(silent, run["objectives"])[1]
    assert with_facts.aliases == without.aliases


def test_no_identifier_path_hash_or_free_text_leaks(run):
    facts = json.dumps(masking(packet(run))["assessment"])
    (job,) = run["policy"].jobs
    for secret in (job.support.digest, job.support.policy_digest, job.support.geometry.digest,
                   job.support.geometry.masker_sha256, job.support.geometry.region.name,
                   job.support.geometry.alignment.statement, str(job.support.geometry.masker_artifact_id),
                   str(run["setup"].root)):  # fmt: skip
        assert secret and secret not in facts


# --- required policy: refuse before any provider call -------------------------------------------------------------------


def test_a_missing_required_policy_is_refused(run):
    with pytest.raises(ValueError, match="coverage"):
        build_decision_packet(run["situation"], limits=LIMITS, objectives=run["objectives"])


@pytest.mark.parametrize(
    "change",
    [
        lambda r: replace(r, method=VersionRef(r.method.name, r.method.version + "x")),  # another prepared plan
        lambda r: replace(r, method=VersionRef("other.method", "1")),  # not the configured rule
        lambda r: replace(r, scope=replace(r.scope, track_ids=tuple(reversed(r.scope.track_ids)))),  # other direction
    ],
)
def test_a_mismatched_policy_is_refused(run, change):
    changed = changed_coverage(run["situation"], change)
    with pytest.raises(ValueError, match="coverage"):
        build_decision_packet(changed, limits=LIMITS, objectives=run["objectives"], coverage=context(run["policy"]))


def test_a_missing_or_additional_row_for_a_policy_job_is_refused(run):
    situation = run["situation"]
    rows = situation.diagnosis.coverage
    (row,) = [r for r in rows if r.family is ProblemFamily.MASKING]
    others = tuple(r for r in rows if r is not row)
    # an identical second row is already refused by the core report; one under another method must be refused here
    twice = (*rows, replace(row, coverage_id=DiagnosisCoverageId("again"), method=VersionRef("other", "1")))
    for changed_rows in (others, twice):
        diagnosis = replace(situation.diagnosis, coverage=changed_rows, candidates=())
        with pytest.raises(ValueError, match="coverage"):
            build_decision_packet(replace(situation, diagnosis=diagnosis), limits=LIMITS,
                                  objectives=run["objectives"], coverage=context(run["policy"]))  # fmt: skip


@pytest.mark.parametrize(
    "fields",
    [
        dict(policy=None),
        dict(bands=()),
        dict(bands=dist10_long_band_fft_bins()[:-1]),
        dict(bands=(((3, 2, 1.0),), *dist10_long_band_fft_bins()[1:])),
        dict(bands=(((0, 513, 1.0),), *dist10_long_band_fft_bins()[1:])),
        dict(bands=(((0, 3, 0.0),), *dist10_long_band_fft_bins()[1:])),
        dict(fft_size=0),
    ],
)
def test_an_invalid_coverage_context_cannot_be_built(run, fields):
    with pytest.raises(ValueError):
        context(**{"policy": run["policy"], **fields})


def mutated_diagnosis(runtime, change):
    real = runtime.diagnosis.diagnose

    def diagnose(request):
        result = real(request)
        rows = tuple(change(r) if r.family is ProblemFamily.MASKING else r for r in result.value.coverage)
        return Success(replace(result.value, coverage=rows, candidates=()))

    runtime.diagnosis.diagnose = diagnose


def test_a_run_with_a_mismatched_row_stops_before_any_provider_call_or_write(tmp_path):
    setup = Setup(tmp_path)
    with setup.create() as runtime:
        mutated_diagnosis(runtime, lambda r: replace(r, method=VersionRef("p1.experimental.diagnosis", "other")))
        report = runtime.start()
    assert isinstance(report, RunReport), report
    assert report.final_run.termination_reason is TerminationReason.RUNTIME_CONTRACT_FAILED
    assert setup.provider.calls == []
    assert setup.world is None or not [m for m in setup.world.sent if m["type"] == "set_gain_db"]


# --- provenance ----------------------------------------------------------------------------------------------------------


class Audit:
    """The recorded exchange only, read back for verification."""

    def __init__(self, record):
        self.record = record

    def read(self, call):
        return ExchangeFound(self.record)


def verify(run, coverage):
    source = ConfiguredDecisionEvidenceSource(binding=run["binding"], config=provider_config(),
                                              audit=Audit(run["proof"].exchange), coverage=coverage)  # fmt: skip
    result = run["proof"].result
    return source.verify(run["situation"], result if hasattr(result, "code") else Success(result), run["objectives"])


def fewer_cells(policy):
    """Another frozen support: the same policy with one screened cell fewer (so its identities are consistent)."""
    (job,) = policy.jobs
    plan = policy.measurement_plan
    smaller = replace(job.support, cells=job.support.cells[:-1])
    prepared = replace(plan.prepared, experimental_supports=(smaller,))
    return ExperimentalMaskingDiagnosisPolicy(policy.method, replace(plan, prepared=prepared),
                                              (replace(job, support=smaller),))  # fmt: skip


def test_the_recorded_request_reproduces_only_under_the_frozen_policy(run):
    assert verify(run, context(run["policy"])) == run["proof"]
    assert isinstance(verify(run, None), DecisionEvidenceRejected)


def test_another_policy_is_refused_at_construction(run):
    other = fewer_cells(run["policy"])
    assert other != run["policy"]
    with pytest.raises(ValueError, match="coverage"):
        verify(run, context(other))


def test_a_different_band_description_does_not_reproduce_the_recorded_request(run):
    bands = dist10_long_band_fft_bins()
    changed = (((0, 4, 1.0),), *bands[1:])  # band 0 misdescribed as one contiguous low range
    assert isinstance(verify(run, context(run["policy"], bands=changed)), DecisionEvidenceRejected)


def test_the_parser_requires_the_same_coverage(run):
    request = run["proof"].exchange.request
    response = run["proof"].exchange.response
    common = dict(request=request, situation=run["situation"], identities=run["setup"].identities,
                  limits=ResponseLimits(1 << 20), objectives=run["objectives"])  # fmt: skip
    assert isinstance(parse_decision_response(response, coverage=context(run["policy"]), **common), Success)
    for wrong in (context(fewer_cells(run["policy"])), None):
        with pytest.raises(ValueError):
            parse_decision_response(response, coverage=wrong, **common)


def test_the_request_is_deterministic(run):
    recorded = run["proof"].exchange.request
    rebuilt = build_claude_request(run["situation"], config=provider_config(), exchange_id=recorded.exchange_id,
                                   requested_at=recorded.requested_at, objectives=run["objectives"],
                                   coverage=context(run["policy"]))  # fmt: skip
    assert rebuilt == recorded


def test_a_restarted_run_rebuilds_the_identical_request(tmp_path):
    setup = Setup(tmp_path, gains=(0.0,))
    with setup.create() as runtime:
        assert isinstance(runtime.start(), RunSuspended)
    calls = len(setup.provider.calls)
    reopened = DawAgentRuntime.reopen(
        config=setup.config, run_id=setup.request_id, provider_config=provider_config(), api_key="unit-test-only",
        clock=setup.clock, identities=setup.identities, provider_transport_factory=lambda *a: setup.provider,
        fl_transport_factory=setup.fl_factory,
    )  # fmt: skip
    with reopened as runtime:  # reopen verifies every recorded exchange by rebuilding it
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert isinstance(report, RunReport) and len(setup.provider.calls) == calls


def test_abstention_is_still_accepted(tmp_path):
    setup = Setup(tmp_path, gains=())  # the labelled provider abstains on its first call
    with setup.create() as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is TerminationReason.INSUFFICIENT_EVIDENCE and ABSTAIN
    assert masking(setup.provider.calls[0])["assessment"] is not None
