"""C2a test support: synthetic temporary WAVs, a gain-objective request, approvals and a scripted transport.

Labelled engineering fixture only: deterministic numerical sines in pytest temporary folders, never study audio or
evaluation data. The transport is a non-network script; its replies are labelled as scripted, not model output.
The pin builders below import only code that existed before C2a, so their literal hashes are pre-edit evidence.
"""

import hashlib
import json
import math
from dataclasses import replace
from datetime import datetime, timezone

import numpy as np
import soundfile as sf
from test_claude_config import config
from test_claude_decision_maker import received
from test_file_audio_analyzer import ALIGNMENT, SPEC, T1, T2, Clock, Tokens
from test_file_audio_analyzer import job as level_job
from test_file_band_spectrum_analyzer import FULL, LIMIT, RATE, Files
from test_file_run_renderer import PROCESSING, RECIPE
from test_run_recording_contracts import _configuration, _run_request

from autonomous_mixing.adapters.dsp_analysis.file_analyzer import SAMPLE_PEAK_DBFS, SAMPLE_RMS_DBFS
from autonomous_mixing.adapters.journal.record_codec import dumps, encode
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.core.records.admission import ActionAdmissionPolicy, StemBinding, TrackGainPermission
from autonomous_mixing.core.records.budgets import BudgetLimits
from autonomous_mixing.core.records.context import AssertionSource
from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId, VersionRef
from autonomous_mixing.core.records.integrity import ArtifactRootBinding
from autonomous_mixing.core.records.objectives import ApprovedObjective, ObjectiveDirection
from autonomous_mixing.core.records.observation import AnalysisScope, AnalysisSpec, MeasuredScalar, RenderSpec
from autonomous_mixing.core.records.verification import (
    AbsoluteGuard,
    AcceptanceCriteria,
    ComparisonOperator,
    ImprovementCondition,
    ImprovementDirection,
    TargetCondition,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement

SECRET = "unit-secret-only-c2a"
DECLARED = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)  # before the test clock's first reading (2026-11-11)
TARGET_ID, IMPROVE_ID, PEAK_ID, FLOOR_ID = (ConditionId(x) for x in ("target", "improve", "peak", "floor"))


def initial_rms_db(files) -> float:
    """The synthetic t1 stem's full-window sample RMS, computed independently of the analyzer for thresholds."""
    samples, _ = sf.read(files.dirs["inputs"] / "s1.wav", dtype="float64", always_2d=True)
    return 20.0 * math.log10(math.sqrt(float(np.mean(np.square(samples)))))


def setup(tmp_path, *, target_offset=-3.0, floor_offset=None, minimum_delta=0.5, budget=None):
    """Two synthetic stems (t2 silent) and their mix; one approved t1 RMS ``<=`` target relative to the input level.

    ``target_offset`` places the target below (unmet) or above (initially met) the measured input level. An optional
    t1 RMS ``>=`` floor guard models an overshoot limit. Thresholds are synthetic margins, not musical defaults.
    """
    f = Files(tmp_path)
    initial = initial_rms_db(f)
    rms = level_job(SAMPLE_RMS_DBFS, f.s1, FULL)
    peak = level_job(SAMPLE_PEAK_DBFS, f.mix, FULL)
    target = TargetCondition(
        TARGET_ID, rms.selector, ComparisonOperator.LE, MeasuredScalar(initial + target_offset, "dBFS")
    )
    guards = [AbsoluteGuard(PEAK_ID, peak.selector, ComparisonOperator.LE, MeasuredScalar(-1.0, "dBFS"))]
    measurements = [
        ConditionMeasurement(TARGET_ID, rms),
        ConditionMeasurement(IMPROVE_ID, rms),
        ConditionMeasurement(PEAK_ID, peak),
    ]
    if floor_offset is not None:
        guards.append(
            AbsoluteGuard(FLOOR_ID, rms.selector, ComparisonOperator.GE, MeasuredScalar(initial + floor_offset, "dBFS"))
        )
        measurements.append(ConditionMeasurement(FLOOR_ID, rms))
    criteria = AcceptanceCriteria(
        CriteriaId("objective"),
        "1",
        (target,),
        (
            ImprovementCondition(
                IMPROVE_ID, rms.selector, ImprovementDirection.LOWER, MeasuredScalar(minimum_delta, "dBFS")
            ),
        ),
        tuple(guards),
    )
    definitions = (rms, peak)
    configuration = _configuration(
        scope=AnalysisScope((T1, T2), FULL),
        analysis_spec=AnalysisSpec(SPEC, tuple(dict.fromkeys(d.selector.metric for d in definitions))),
        render_spec=RenderSpec(f.s1.render_spec, RATE, 2),
        criteria=criteria,
        budget_limits=budget or BudgetLimits(3, 2, 2, 2, 600.0),
    )
    request = _run_request(
        initial_state=f.state,
        configuration=configuration,
        policy=ActionAdmissionPolicy(
            VersionRef("policy", "1"), f.state.project_id, (TrackGainPermission(T1, -6.0, 6.0),)
        ),
        processing_spec=PROCESSING,
        recipe=RECIPE,
        stem_bindings=(StemBinding(T1, f.s1.artifact_id), StemBinding(T2, f.s2.artifact_id)),
        mix_artifact_id=f.mix.artifact_id,
        measurements=tuple(measurements),
        analysis_definitions=definitions,
        alignment=ALIGNMENT,
        root_bindings=tuple(
            ArtifactRootBinding(a.artifact_id, f.keys[a.artifact_id.value]) for a in f.state.audio.artifacts
        ),
        output_root_key="outputs",
    )
    return f, request, approval_of(target)


def approval_of(target, **overrides):
    fields = dict(
        condition_id=target.condition_id,
        track_id=T1,
        direction=ObjectiveDirection.LOWER
        if target.operator in (ComparisonOperator.LE, ComparisonOperator.LT)
        else ObjectiveDirection.HIGHER,
        metric=target.selector.metric,
        scope=target.selector.scope,
        operator=target.operator,
        threshold=target.threshold,
        statement="Synthetic approved engineering RMS objective for t1 (test fixture).",
        declared_by=AssertionSource("producer", DECLARED),
    )
    fields.update(overrides)
    return ApprovedObjective(**fields)


class ScriptedTransport:
    """Non-network scripted replies. A float proposes that absolute t1 gain for the approved objective."""

    def __init__(self, choices):
        self.config = config()
        self.choices = list(choices)
        self.calls = []
        self.closed = 0

    def send(self, body, **kw):
        self.calls.append(body)
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        choice = self.choices.pop(0)
        current = [o["alias"] for o in packet["observations"] if o["current"] and "value" in o["result"]]
        if choice == "invalid":
            return received("invalid-json")
        if choice == "no_change":
            return received(json.dumps(dict(type="no_change", rationale="scripted", evidence_refs=current[:1],
                                            explanation="scripted keep")))  # fmt: skip
        if choice == "abstain":
            return received(json.dumps(dict(type="abstain", rationale="scripted", evidence_refs=current[:1],
                                            reason="insufficient_evidence", requested_context=[])))  # fmt: skip
        (entry,) = packet["approved_objectives"]
        track = entry["track"]
        if choice == "wrong_track":
            track = next(t["alias"] for t in packet["tracks"] if t["alias"] != entry["track"])
        reply = dict(
            type="propose_objective_action",
            action=dict(
                operation="set_track_gain", track=track, gain_db=float(choice if choice != "wrong_track" else -1.0)
            ),
            addressed_objective=entry["objective"],
            evidence_refs=entry["evidence_refs"],
            expected_effect="scripted",
            rationale="scripted",
            justification=dict(reasoning="scripted", uncertainty="scripted", assumptions=[], limitations=[]),
        )
        return received(json.dumps(reply))

    def close(self):
        self.closed += 1


def create_kwargs(tmp, request, files, transport, approvals, **overrides):
    fields = dict(
        request=request,
        roots=files.roots,
        directory=tmp / "run",
        provider_config=transport.config,
        api_key=SECRET,
        limits=ProcessingLimits(LIMIT, LIMIT),
        max_audit_record_bytes=2 << 20,
        clock=Clock(),
        identities=Tokens(prefix="objective"),
        objective_approvals=approvals,
        provider_transport_factory=lambda cfg, key: transport,
    )
    fields.update(overrides)
    return fields


# --- pre-edit compatibility pins (raw canonical codec bytes and outgoing request bytes) --------------------------


def _sha(text) -> str:
    return hashlib.sha256(text.encode("utf-8") if isinstance(text, str) else text).hexdigest()


def legacy_pin_values() -> dict:
    """Raw SHA-256 of existing record/request bytes built from fixed fixtures (no normalisation)."""
    from masking_diagnosis_support import experimental_policy
    from test_eq_interface import built, inputs
    from test_file_audio_analyzer import UTC
    from test_hypothesis_runtime import hypothesis_policy
    from test_objective_proposals import evidence_for, objective_situation
    from test_run_recording_contracts import RUN_REQUEST

    from autonomous_mixing.adapters.decision_agent.prompt import (
        EQ_PROMPT,
        PROMPT,
        build_claude_request,
        provider_identity,
    )
    from autonomous_mixing.adapters.decision_agent.response import EQ_RESPONSE_SCHEMA, RESPONSE_SCHEMA
    from autonomous_mixing.core.records.decision_exchange import canonical_json
    from autonomous_mixing.core.records.provider_run import (
        DawAgentBinding,
        DawHypothesisAgentBinding,
        HypothesisProviderRunBinding,
        OfflineAgentBinding,
        ProviderRunBinding,
    )

    identity = provider_identity(config())
    policy = experimental_policy()
    settings = canonical_json({"schema": 1, "roots": {"inputs": "in"}})
    base = ProviderRunBinding(identity, PROMPT, RESPONSE_SCHEMA, policy)
    hypothesis = HypothesisProviderRunBinding(identity, PROMPT, RESPONSE_SCHEMA, hypothesis_policy(), "0" * 64)
    offline = OfflineAgentBinding(identity, EQ_PROMPT, EQ_RESPONSE_SCHEMA, None, settings)
    values = {
        "base_binding": base,
        "daw_binding": DawAgentBinding(identity, PROMPT, RESPONSE_SCHEMA, policy, settings),
        "hypothesis_binding": hypothesis,
        "daw_hypothesis_binding": DawHypothesisAgentBinding(
            identity, PROMPT, RESPONSE_SCHEMA, hypothesis_policy(), "0" * 64, settings
        ),
        "offline_eq_binding": offline,
        "run_request_plain": RUN_REQUEST,
        # Fixed fixture only: freshly written synthetic WAVs carry a libsndfile PEAK-chunk write time in their hash.
        "run_request_offline_eq": replace(RUN_REQUEST, provider_binding=offline),
    }
    pins = {name: _sha(dumps(encode(value))) for name, value in values.items()}
    s = objective_situation(entries=())  # as test_objective_interface.unmet(): no foreign history
    gain = build_claude_request(s, config=config(), exchange_id="c2a-pin-gain", requested_at=UTC,
                                objectives=(evidence_for(s),))  # fmt: skip
    _, es, context = inputs()
    eq = built(es, context)
    for name, req in (("gain_request", gain), ("eq_request", eq)):
        pins[f"{name}_record"] = _sha(dumps(encode(req)))
        pins[f"{name}_body"] = _sha(req.request_text)
        pins[f"{name}_packet"] = _sha(req.packet.payload)
        pins[f"{name}_identity"] = "|".join(
            (req.packet.schema.version, req.prompt.version, req.response_schema.version)
        )
    return pins
