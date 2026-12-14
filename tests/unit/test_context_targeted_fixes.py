"""F01-F03: metadata-only regressions; no musical policy or reference data."""

from dataclasses import replace

import pytest
from decision_support import O2, T1, T2, T3, UTC, Tokens, context, situation

from autonomous_mixing.adapters.baselines.context_rules import ContextRule, ContextRuleDecisionMaker, ContextRulePolicy
from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.core.ports.decision import validate_decision_response
from autonomous_mixing.core.records.context import AssertionSource, TrackRole
from autonomous_mixing.core.records.controller_assessment import ActionBasis
from autonomous_mixing.core.records.decision import Abstain, ProposeExploratoryAction
from autonomous_mixing.core.records.diagnosis import ProblemFamily
from autonomous_mixing.core.records.identifiers import TrackId, VersionRef
from autonomous_mixing.core.records.musical_context import (
    ContextFact,
    ContextKind,
    ContextScope,
    ContextStatus,
    GenreFamily,
    GenreStyle,
    MusicalAssertion,
    MusicalPriority,
    MusicalRole,
    ProducerIntent,
    ProjectTempo,
    StructuredMusicalContext,
)
from autonomous_mixing.core.records.observation import MeasuredScalar
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.verification import ComparisonOperator, ExploratoryFeedbackCriteria


def fact(key, kind, value, tracks=(), **scope):
    return ContextFact(
        key,
        kind,
        ContextStatus.DECLARED,
        ContextScope(tracks, **scope),
        (MusicalAssertion(key + "-assertion", value, "fixture-producer", UTC),),
    )


def intent(tracks=()):
    return fact("intent", ContextKind.INTENT, ProducerIntent("goal", "Fixture intent, not a musical norm."), tracks)


def relationship(status=ContextStatus.DECLARED, tracks=(T1,), relative=(T2,)):
    f = fact("relation", ContextKind.PRIORITY, MusicalPriority("lead", relative), tracks)
    if status is ContextStatus.UNKNOWN:
        return replace(f, status=status, assertions=())
    if status is ContextStatus.CONFLICTING:
        return replace(
            f,
            status=status,
            assertions=(
                *f.assertions,
                MusicalAssertion("conflict", MusicalPriority("support", relative), "other", UTC),
            ),
        )
    return f


def configured(*, target="Bass", family=ProblemFamily.MASKING, selected=()):
    return ContextRule(
        "rule1",
        "Non-trigger note",
        ("Kick",),
        VersionRef("audio.sample_rms_dbfs", "1"),
        ComparisonOperator.GT,
        MeasuredScalar(-100, "dBFS"),
        "gain",
        target,
        -1.0,
        intent_id="goal",
        selected_tracks=selected,
        problem_family=family,
    )


def decision(rule=None, *, goal_tracks=(), relation=None, roles=None, more_rules=()):
    rule = rule or configured()
    facts = [
        fact("kick", ContextKind.ROLE, MusicalRole("Kick"), (T1,)),
        fact("bass", ContextKind.ROLE, MusicalRole("Bass"), (T2,)),
        intent(goal_tracks),
    ]
    if roles is not None:
        facts = list(roles) + [intent(goal_tracks)]
    if relation is not None:
        facts.append(relation)
    c = replace(context(protected=frozenset()), track_roles=(), structured=StructuredMusicalContext(tuple(facts)))
    policy = ContextRulePolicy("fix-fixture", "1", "Uncalibrated test parameters.", (rule, *more_rules))
    s = situation(entries=())
    criteria = ExploratoryFeedbackCriteria(s.criteria.criteria_id, s.criteria.version, (), (), s.criteria.guards)
    obs = replace(O2, metric=rule.metric, result=MeasuredScalar(-14, "dBFS"))
    s = replace(
        s,
        context=c,
        controller=policy.identity,
        criteria=criteria,
        observations=tuple(obs if o.observation_id == O2.observation_id else o for o in s.observations),
    )
    result = ContextRuleDecisionMaker(policy, Tokens("fix")).decide(s)
    assert isinstance(result, Success)
    validate_decision_response(s, result.value)
    return s, result.value


@pytest.mark.parametrize("tracks,allowed", [((), True), ((T1,), True), ((T2,), False), ((T3,), False)])
def test_f01_global_matching_and_unrelated_intent_scopes(tracks, allowed):
    _, result = decision(configured(target="Kick", family=None), goal_tracks=tracks)
    assert isinstance(result.decision.outcome, ProposeExploratoryAction if allowed else Abstain)


def test_f01_scoped_intent_can_act_across_explicit_relationship():
    _, result = decision(goal_tracks=(T1,), relation=relationship())
    assert isinstance(result.decision.outcome, ProposeExploratoryAction)
    assessment = result.assessment.entries[0]
    assert set(assessment.context_fact_ids) >= {"intent", "relation"}
    assert set(assessment.scope.track_ids) == {T1, T2}
    assert "relation" in assessment.interpretation


@pytest.mark.parametrize("status", [None, ContextStatus.UNKNOWN, ContextStatus.CONFLICTING])
def test_f01_f03_missing_or_unresolved_relationship_abstains(status):
    rel = None if status is None else relationship(status)
    _, result = decision(goal_tracks=(T1,), relation=rel)
    assert isinstance(result.decision.outcome, Abstain)
    assert result.assessment.addressed_assessment_ids == ()


def test_f01_ambiguous_role_is_not_selected_by_order():
    roles = (
        fact("kick", ContextKind.ROLE, MusicalRole("Kick"), (T1,)),
        fact("bass", ContextKind.ROLE, MusicalRole("Bass"), (T2, T3)),
    )
    _, result = decision(roles=roles, relation=relationship())
    assert isinstance(result.decision.outcome, Abstain)


@pytest.mark.parametrize(
    "value,kind",
    [
        (GenreStyle(GenreFamily.HOUSE_TECHNO), ContextKind.GENRE),
        (ProjectTempo(123), ContextKind.TEMPO),
        (ProducerIntent("goal", "Fixture"), ContextKind.INTENT),
    ],
)
def test_f02_optional_nonrole_metadata_preserves_legacy_roles(value, kind):
    old = context()
    c = replace(old, structured=StructuredMusicalContext((fact("extra", kind, value),)))
    before = encode(c)
    assert c.role_candidates("kick") == (T1,)
    assert c.role_candidates("pad") == (T2,)
    assert c.track_roles == old.track_roles
    assert encode(c) == before and decode(before) == c


def test_f02_repeated_legacy_roles_and_additional_typed_layers_keep_all_candidates():
    source = AssertionSource("legacy", UTC)
    ids = tuple(TrackId(f"layer-{i}") for i in range(12))
    old = replace(context(), track_roles=tuple(TrackRole(t, "Bass", source) for t in ids))
    typed = fact("more", ContextKind.ROLE, MusicalRole("Bass"), (T3,))
    c = replace(old, structured=StructuredMusicalContext((typed,)))
    assert set(c.role_candidates("Bass")) == {*ids, T3}
    assert c.track_roles == old.track_roles


@pytest.mark.parametrize("status", [ContextStatus.UNKNOWN, ContextStatus.CONFLICTING])
def test_f02_explicit_unresolved_role_never_falls_back_to_legacy(status):
    f = fact("role", ContextKind.ROLE, MusicalRole("kick"), (T1,))
    assertions = (
        ()
        if status is ContextStatus.UNKNOWN
        else (*f.assertions, MusicalAssertion("other", MusicalRole("pad"), "other-source", UTC))
    )
    c = replace(context(), structured=StructuredMusicalContext((replace(f, status=status, assertions=assertions),)))
    with pytest.raises(ValueError):
        c.role_candidates("kick")


def test_f02_contradictory_simultaneous_declarations_are_not_a_replacement():
    c = replace(
        context(), structured=StructuredMusicalContext((fact("role", ContextKind.ROLE, MusicalRole("Bass"), (T1,)),))
    )
    with pytest.raises(ValueError, match="conflict"):
        c.role_candidates("Bass")


def test_f02_explicit_replacement_uses_new_context_version_and_keeps_old_record():
    old = context()
    before = encode(old)
    c = replace(
        old,
        version="2",
        track_roles=tuple(r for r in old.track_roles if r.track_id != T1),
        structured=StructuredMusicalContext((fact("replacement", ContextKind.ROLE, MusicalRole("Bass"), (T1,)),)),
    )
    assert c.role_candidates("Bass") == (T1,)
    assert c.role_candidates("kick") == ()
    assert c.role_candidates("pad") == (T2,)
    assert encode(old) == before and decode(encode(c)) == c


def test_f02_unrelated_time_and_track_scopes_do_not_suppress_legacy():
    s = situation(entries=()).scope
    from autonomous_mixing.core.records.observation import TimeRange

    outside = fact("other-section", ContextKind.ROLE, MusicalRole("Bass"), (T1,), time_range=TimeRange(10, 20))
    unknown = replace(
        fact("other-track", ContextKind.ROLE, MusicalRole("kick"), (T3,)), status=ContextStatus.UNKNOWN, assertions=()
    )
    c = replace(context(), structured=StructuredMusicalContext((outside, unknown)))
    assert c.role_candidates("kick", replace(s, track_ids=(T1,))) == (T1,)


def test_f03_same_measurement_and_action_track_needs_no_invented_relationship():
    _, result = decision(configured(target="Kick"))
    assert isinstance(result.decision.outcome, ProposeExploratoryAction)
    assert result.assessment.entries[0].scope.track_ids == (T1,)


def test_f03_unrelated_target_abstains_instead_of_internal_validation_error():
    _, result = decision()
    assert isinstance(result.decision.outcome, Abstain)


def test_f03_relation_does_not_authorize_an_unmentioned_target():
    _, result = decision(relation=relationship(relative=(T3,)))
    assert isinstance(result.decision.outcome, Abstain)


def test_f03_multiple_related_assessments_retain_individual_links():
    second = replace(configured(), rule_id="rule2", problem_family=ProblemFamily.FREQUENCY_BUILDUP)
    s, result = decision(relation=relationship(), more_rules=(second,))
    assert isinstance(result.decision.outcome, ProposeExploratoryAction)
    assert result.assessment.action_basis is ActionBasis.HYPOTHESIS
    assert result.assessment.addressed_assessment_ids == ("rule1", "rule2")
    assert all(set(a.scope.track_ids) == {T1, T2} for a in result.assessment.entries)
    validate_decision_response(s, result)
    bad = replace(result.assessment.entries[0], scope=replace(s.scope, track_ids=(T1,)))
    with pytest.raises(ValueError, match="action target"):
        validate_decision_response(
            s, replace(result, assessment=replace(result.assessment, entries=(bad, result.assessment.entries[1])))
        )


@pytest.mark.parametrize("goal,tracks,relative", [("lead", (T1,), (T2,)), ("support", (T2,), (T1,))])
def test_f01_f03_equivalent_explicit_relationship_directions(goal, tracks, relative):
    rel = fact("relation", ContextKind.PRIORITY, MusicalPriority(goal, relative), tracks)
    _, result = decision(goal_tracks=(T1,), relation=rel)
    assert isinstance(result.decision.outcome, ProposeExploratoryAction)


@pytest.mark.parametrize("kind", ["opposed", "time", "frequency", "transitive"])
def test_f01_f03_relationship_must_be_direct_unambiguous_and_in_scope(kind):
    from autonomous_mixing.core.records.observation import FrequencyRange, TimeRange

    rel = relationship()
    extras = []
    if kind == "time":
        rel = replace(rel, scope=replace(rel.scope, time_range=TimeRange(10, 20)))
    elif kind == "frequency":
        rel = replace(rel, scope=replace(rel.scope, frequency_range=FrequencyRange(100, 200)))
    elif kind == "opposed":
        extras.append(fact("opposed", ContextKind.PRIORITY, MusicalPriority("lead", (T1,)), (T2,)))
    else:
        rel = relationship(relative=(T3,))
        extras.append(fact("second-link", ContextKind.PRIORITY, MusicalPriority("lead", (T2,)), (T3,)))
    # Use the same public request, replacing just the declared relation set. No source audio exists here.
    s, _ = decision(configured(target="Kick", family=None))
    c = replace(s.context, structured=StructuredMusicalContext((*s.context.structured.facts, rel, *extras)))
    r = configured()
    policy = ContextRulePolicy("fix-fixture", "1", "Uncalibrated fixture.", (r,))
    s = replace(s, context=c, controller=policy.identity)
    result = ContextRuleDecisionMaker(policy, Tokens("fix")).decide(s)
    assert isinstance(result.value.decision.outcome, Abstain)


@pytest.mark.parametrize("blocked", ["protected", "bounds"])
def test_f03_explicit_relationship_never_grants_action_authority(blocked):
    s, _ = decision(relation=relationship())
    if blocked == "protected":
        s = replace(s, context=replace(s.context, protected_track_ids=frozenset({T2})))
        r = configured()
    else:
        r = replace(configured(), amount_db=-100)
    policy = ContextRulePolicy("fix-fixture", "1", "Uncalibrated fixture.", (r,))
    s = replace(s, controller=policy.identity)
    result = ContextRuleDecisionMaker(policy, Tokens("fix")).decide(s)
    assert isinstance(result.value.decision.outcome, Abstain)


def test_f02_duplicate_matching_declarations_keep_legacy_provenance():
    old = context()
    typed = fact("same", ContextKind.ROLE, MusicalRole("kick"), (T1,))
    c = replace(old, structured=StructuredMusicalContext((typed,)))
    assert c.role_candidates("kick") == (T1,)
    assert c.role_candidates("pad") == (T2,)
    assert c.track_roles == old.track_roles
    assert c.structured.facts == (typed,)


def test_related_scoped_rule_executes_persists_and_inspects_on_shared_runtime(tmp_path):
    import hashlib

    from test_context_rule_controller import policy, rule
    from test_contextual_increment import setup
    from test_file_audio_analyzer import Clock, Tokens
    from test_file_band_spectrum_analyzer import LIMIT

    from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
    from autonomous_mixing.drivers.context_rules_runtime import inspect_context_rules, run_context_rules

    files, request = setup(tmp_path)
    c = request.configuration.context
    facts = tuple(
        replace(f, scope=replace(f.scope, track_ids=(request.policy.ducking_permissions[0].control_track_id,)))
        if f.kind is ContextKind.INTENT
        else f
        for f in c.structured.facts
    )
    c = replace(c, structured=StructuredMusicalContext(facts))
    configured = policy(replace(rule(), intent_id="retain-anchor", problem_family=ProblemFamily.MASKING))
    config = replace(
        request.configuration,
        context=c,
        controller=configured.identity,
        budget_limits=replace(
            request.configuration.budget_limits,
            max_decision_calls=1,
            max_attempts=1,
            max_render_calls=1,
            max_recovery_operations=1,
        ),
    )
    request = replace(request, configuration=config)
    directory = tmp_path / "scoped-rules"
    report = run_context_rules(
        request=request,
        roots=files.roots,
        directory=directory,
        policy=configured,
        limits=ProcessingLimits(LIMIT, LIMIT),
        clock=Clock(),
        identities=Tokens(),
    )
    assert report.authoritative.sequence == 1, report.final_run
    entries = [e.payload for e in report.trace.events if type(e.payload).__name__ == "DecisionFeedback"]
    assert set(entries[0].assessment.entries[0].context_fact_ids) >= {"goal", "priority"}
    pins = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()}
    assert inspect_context_rules(directory).accepted == report.authoritative
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()} == pins


def test_corrected_policy_has_new_engine_identity_and_refuses_historical_engine2():
    p = ContextRulePolicy("fix-fixture", "1", "Fixture.", (configured(),))
    assert p.document["engine"] == "public-context-rules@3"
    historical = {**p.document, "engine": "public-context-rules@2"}
    with pytest.raises(ValueError, match="engine"):
        ContextRulePolicy.from_document(historical)


def test_legacy_policy_document_and_fingerprint_are_byte_stable():
    import hashlib
    import json

    from test_context_rule_controller import policy, rule

    p = policy(rule())
    expected = json.loads(LEGACY_POLICY_JSON)
    assert p.document == expected
    assert (
        p.identity.version
        == hashlib.sha256(json.dumps(expected, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    )


LEGACY_POLICY_JSON = '{"calibration_note":"Unvalidated numerical unit fixtures, not a musical study preset.","engine":"public-context-rules@1","policy_id":"unit-fixture","rules":[{"amount_db":2.25,"centre_frequency_hz":null,"control_role":"Kick","frequency_range":null,"intent_text":"Preserve the Kick\'s role as the low-end anchor. Treat the Bass as supporting it.","metric":{"name":"pair.current_control_activation_fraction","version":"1"},"observation_roles":["Bass","Kick"],"operation":"ducking","operator":"gt","q":null,"rule_id":"fixture","target_role":"Bass","threshold":{"unit":"ratio","value":-0.1},"time_range":null}],"version":"1"}'
