"""Configured public-context rules; no implicit musical thresholds, inference service or I/O."""

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from enum import Enum

from autonomous_mixing.core.ports.decision import validate_decision_response
from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.context import ContextPreference
from autonomous_mixing.core.records.controller_assessment import (
    ActionBasis,
    AssessmentStatus,
    ControllerAssessment,
    ControllerAssessmentSet,
)
from autonomous_mixing.core.records.decision import (
    Abstain,
    AbstentionReason,
    ActionJustification,
    ControllerIdentity,
    Decision,
    DecisionResponse,
    NoChange,
    ProposeExploratoryAction,
    ProposeVerificationAction,
)
from autonomous_mixing.core.records.diagnosis import ProblemFamily
from autonomous_mixing.core.records.ducking import SetTrackDucking
from autonomous_mixing.core.records.equalization import SetTrackBellEq
from autonomous_mixing.core.records.feedback import ActionFeedback, ActionFeedbackDisposition
from autonomous_mixing.core.records.identifiers import ActionId, DecisionId, TrackId, VersionRef
from autonomous_mixing.core.records.invariants import require_instance, require_text, require_tuple_of
from autonomous_mixing.core.records.musical_context import ContextKind, ContextStatus
from autonomous_mixing.core.records.observation import AnalysisScope, FrequencyRange, MeasuredScalar, TimeRange
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.verification import (
    ComparisonOperator,
    ExploratoryFeedbackCriteria,
    ProblemFeedbackCriteria,
)

ENGINE = "public-context-rules@1"

SUPPORTED_METRICS = frozenset(
    {
        "audio.sample_rms_dbfs",
        "audio.sample_peak_dbfs",
        "spectral_range_level_db",
        "relative_band_level_db",
        "processing.control_gate_activation_fraction",
        "processing.target_gate_open_band_rms",
        "processing.target_gate_closed_band_rms",
        "processing.control_envelope_mean",
        "pair.current_control_activation_fraction",
        "pair.current_target_gate_open_band_rms",
        "pair.current_target_gate_closed_band_rms",
    }
)


@dataclass(frozen=True)
class ContextRule:
    """One exact public intent + scoped descriptive trigger + explicitly configured action.

    These are caller-supplied heuristic parameters, not validated musical norms. No default amount is supplied. Gain amounts are steps from the current gain;
    bell gains and ducking depths are absolute slot settings.
    Roles resolve from public declarations; technical IDs, filenames and reference material are never triggers.
    """

    rule_id: str
    intent_text: str
    observation_roles: tuple[str, ...]
    metric: VersionRef
    operator: ComparisonOperator
    threshold: MeasuredScalar
    operation: str
    target_role: str
    amount_db: float
    control_role: str | None = None
    centre_frequency_hz: float | None = None
    q: float | None = None
    time_range: TimeRange | None = None
    frequency_range: FrequencyRange | None = None
    intent_id: str | None = None
    priority_goal: str | None = None
    selected_tracks: tuple[TrackId, ...] = ()
    problem_family: ProblemFamily | None = None

    def __post_init__(self):
        require_tuple_of(self.selected_tracks, TrackId, "explicit layer candidates", nonempty=False, distinct=True)
        if self.intent_id is not None:
            require_text(self.intent_id, "structured intent ID")
        if self.priority_goal is not None and self.priority_goal not in ("lead", "support", "preserve"):
            raise ValueError("unsupported typed priority selector")
        if self.problem_family is not None:
            require_instance(self.problem_family, ProblemFamily, "configured hypothesis family")
        for field in ("rule_id", "intent_text", "target_role"):
            require_text(getattr(self, field), field)
        require_tuple_of(self.observation_roles, str, "observation roles", nonempty=True, distinct=True)
        require_instance(self.metric, VersionRef, "metric")
        require_instance(self.operator, ComparisonOperator, "comparison")
        require_instance(self.threshold, MeasuredScalar, "threshold")
        if self.metric.version != "1" or self.metric.name not in SUPPORTED_METRICS:
            raise ValueError("unsupported descriptive rule metric; experimental masking is not a qualified trigger")
        try:
            finite = type(self.amount_db) in (int, float) and math.isfinite(self.amount_db)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError("amount must be finite numeric dB")
        if self.operation not in ("gain", "bell", "ducking"):
            raise ValueError("unsupported rule operation")
        if self.operation == "bell":
            if self.control_role is not None:
                raise ValueError("a bell rule has no control role")
            for value in (self.centre_frequency_hz, self.q):
                if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                    raise ValueError("bell frequency and Q must be explicit positive finite values")
        elif self.centre_frequency_hz is not None or self.q is not None:
            raise ValueError("frequency and Q are configured only for a bell action")
        if self.operation == "ducking":
            require_text(self.control_role, "ducking control role")
            if self.control_role == self.target_role or self.amount_db < 0:
                raise ValueError("ducking needs distinct roles and a nonnegative absolute depth")
        elif self.control_role is not None:
            raise ValueError("only ducking has a control role")
        for value, kind in ((self.time_range, TimeRange), (self.frequency_range, FrequencyRange)):
            if value is not None:
                require_instance(value, kind, "rule scope")


@dataclass(frozen=True)
class ContextRulePolicy:
    policy_id: str
    version: str
    calibration_note: str
    rules: tuple[ContextRule, ...]

    def __post_init__(self):
        for field in ("policy_id", "version", "calibration_note"):
            require_text(getattr(self, field), field)
        require_tuple_of(self.rules, ContextRule, "rules", nonempty=True, distinct=True)
        if len({r.rule_id for r in self.rules}) != len(self.rules):
            raise ValueError("rule IDs must be unique")

    @property
    def structured(self):
        return any(
            r.intent_id is not None or r.priority_goal is not None or r.selected_tracks or r.problem_family is not None
            for r in self.rules
        )

    @property
    def document(self):
        doc = asdict(self)
        if not self.structured:
            for rule in doc["rules"]:
                for name in ("intent_id", "priority_goal", "selected_tracks", "problem_family"):
                    del rule[name]
        return json.loads(
            json.dumps(
                {**doc, "engine": "public-context-rules@3" if self.structured else ENGINE},
                default=lambda value: value.value if isinstance(value, Enum) else value,
                sort_keys=True,
                allow_nan=False,
            )
        )

    @property
    def identity(self):
        fingerprint = hashlib.sha256(
            json.dumps(self.document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
        return ControllerIdentity(
            "study.contextual_rules." + self.policy_id if self.structured else "baseline.public_context_rules",
            fingerprint,
        )

    @classmethod
    def from_document(cls, document):
        if type(document) is dict and document.get("engine") == "public-context-rules@2":
            raise ValueError("historical engine 2 requires its recorded source; it is not reinterpreted as engine 3")
        if (
            type(document) is not dict
            or set(document) != {"engine", "policy_id", "version", "calibration_note", "rules"}
            or document["engine"] not in (ENGINE, "public-context-rules@3")
            or type(document["rules"]) is not list
        ):
            raise ValueError("invalid context-rule policy document")
        rules = []
        for item in document["rules"]:
            legacy = set(ContextRule.__dataclass_fields__) - {
                "intent_id",
                "priority_goal",
                "selected_tracks",
                "problem_family",
            }
            if type(item) is not dict or set(item) not in (legacy, set(ContextRule.__dataclass_fields__)):
                raise ValueError("rule fields differ")
            try:
                values = dict(item)
                if "selected_tracks" in values:
                    if type(values["selected_tracks"]) is not list:
                        raise ValueError("selected tracks must be an array")
                    values["selected_tracks"] = tuple(TrackId(**v) for v in values["selected_tracks"])
                    if values["problem_family"] is not None:
                        values["problem_family"] = ProblemFamily(values["problem_family"])
                if type(values["observation_roles"]) is not list:
                    raise ValueError("observation roles must be an array")
                values["observation_roles"] = tuple(values["observation_roles"])
                values["metric"] = VersionRef(**values["metric"])
                values["operator"] = ComparisonOperator(values["operator"])
                values["threshold"] = MeasuredScalar(**values["threshold"])
                for field, kind in (("time_range", TimeRange), ("frequency_range", FrequencyRange)):
                    if values[field] is not None:
                        values[field] = kind(**values[field])
                rules.append(ContextRule(**values))
            except (TypeError, KeyError, OverflowError) as error:
                raise ValueError("invalid context-rule field") from error
        result = cls(document["policy_id"], document["version"], document["calibration_note"], tuple(rules))
        if result.document != document:
            raise ValueError("noncanonical policy or wrong engine identity")
        return result


class ContextRuleDecisionMaker:
    """Same DecisionMaker port as the model, with explicit missing-data and conflict behavior."""

    def __init__(self, policy, identities):
        require_instance(policy, ContextRulePolicy, "context-rule policy")
        if not callable(getattr(identities, "next_token", None)):
            raise ValueError("identity source required")
        self.policy, self.identities = policy, identities

    def decide(self, situation, objectives=()):
        if (
            objectives
            or situation.state.daw is not None
            or not isinstance(situation.criteria, (ExploratoryFeedbackCriteria, ProblemFeedbackCriteria))
        ):
            raise ValueError("context rules require offline descriptive feedback without objective approvals")
        if situation.controller != self.policy.identity:
            raise ValueError("controller identity does not bind this exact policy")

        findings = []

        def finish(outcome, evidence, reason):
            decision = Decision(
                DecisionId(self.identities.next_token()),
                situation.state.project_id,
                situation.state.revision,
                situation.context.context_id,
                situation.context.version,
                tuple(dict.fromkeys(evidence)),
                reason,
                self.policy.identity,
                outcome,
            )
            assessment = None
            if self.policy.structured:
                action = hasattr(outcome, "action")
                addressed = (
                    tuple(f.assessment_id for f in findings if f.status is AssessmentStatus.HYPOTHESIS)
                    if action
                    else ()
                )
                assessment = ControllerAssessmentSet(
                    situation.state.project_id,
                    situation.state.revision,
                    situation.context.context_id,
                    situation.context.version,
                    tuple(findings),
                    ActionBasis.HYPOTHESIS if addressed else ActionBasis.EXPLORATORY if action else ActionBasis.NONE,
                    addressed,
                    "Configured controller interpretations only; empty is not an all-clear.",
                )
            response = DecisionResponse(decision, assessment)
            validate_decision_response(situation, response)
            return Success(response)

        def abstain(reason, detail, evidence=()):
            questions = (
                ("Which configured public musical intent applies?",)
                if reason is AbstentionReason.MISSING_CONTEXT
                else ()
            )
            return finish(Abstain(reason, questions), evidence, detail)

        if any(
            isinstance(h.outcome, ActionFeedback) and h.outcome.disposition is not ActionFeedbackDisposition.ACCEPTED
            for h in situation.history.entries
        ):
            return abstain(
                AbstentionReason.NO_JUSTIFIED_ACTION,
                "A previous candidate was not accepted; this policy does not retry it.",
            )
        intents = {p.description for p in situation.context.preferences if isinstance(p, ContextPreference)}
        facts = () if situation.context.structured is None else situation.context.structured.facts
        resolved = {}
        context_refs = {}
        if self.policy.structured:
            if not facts:
                return abstain(
                    AbstentionReason.MISSING_CONTEXT, "Typed context required; producer notes are not guessed."
                )
            rules = []
            for rule in self.policy.rules:
                if rule.intent_id is None and rule.priority_goal is None:
                    return abstain(
                        AbstentionReason.MISSING_CONTEXT, "Each new rule needs an explicit typed prerequisite."
                    )
                try:
                    roles = self._roles(rule, situation)
                    refs = self._prerequisites(rule, situation, roles, facts)
                except ValueError as error:
                    return abstain(AbstentionReason.MISSING_CONTEXT, str(error))
                if refs is not None:
                    resolved[rule.rule_id] = roles
                    context_refs[rule.rule_id] = refs
                    rules.append(rule)
        else:
            rules = [r for r in self.policy.rules if r.intent_text in intents]
        if not rules:
            return abstain(AbstentionReason.MISSING_CONTEXT, "No configured rule matches the declared public intent.")
        evidence = []
        active = []
        for rule in rules:
            rule_scope = AnalysisScope(
                situation.scope.track_ids, rule.time_range or situation.scope.time_range, rule.frequency_range
            )
            try:
                roles = (
                    resolved[rule.rule_id]
                    if self.policy.structured
                    else {
                        name: situation.context.role_candidates(name, rule_scope)
                        for name in (
                            *rule.observation_roles,
                            rule.target_role,
                            *((rule.control_role,) if rule.control_role else ()),
                        )
                    }
                )
            except ValueError:
                return abstain(AbstentionReason.MISSING_CONTEXT, "Required role has conflicting/unknown declarations.")
            if rule.selected_tracks and not self.policy.structured:
                roles = {name: tuple(t for t in ids if t in rule.selected_tracks) for name, ids in roles.items()}
            if any(len(ids) != 1 for ids in roles.values()):
                return abstain(
                    AbstentionReason.MISSING_CONTEXT,
                    "Multiple eligible layers or absent role; explicit selection is required.",
                )
            observations = [
                o
                for o in situation.observations
                if o.metric == rule.metric
                and o.scope.track_ids == tuple(roles[name][0] for name in rule.observation_roles)
                and o.scope.time_range == (rule.time_range or situation.scope.time_range)
                and o.scope.frequency_range == rule.frequency_range
            ]
            if (
                len(observations) != 1
                or not isinstance(observations[0].result, MeasuredScalar)
                or observations[0].result.unit != rule.threshold.unit
            ):
                return abstain(
                    AbstentionReason.INSUFFICIENT_EVIDENCE,
                    "An exact scoped rule observation is unavailable or has the wrong unit.",
                    evidence,
                )
            obs = observations[0]
            evidence.append(obs.observation_id)
            a, b = obs.result.value, rule.threshold.value
            triggered = {
                ComparisonOperator.LT: a < b,
                ComparisonOperator.LE: a <= b,
                ComparisonOperator.GT: a > b,
                ComparisonOperator.GE: a >= b,
            }[rule.operator]
            assessment_scope = obs.scope
            refs = context_refs.get(rule.rule_id, ())
            if self.policy.structured and triggered:
                target = roles[rule.target_role][0]
                if target not in obs.scope.track_ids:
                    try:
                        links = tuple(
                            fact_id
                            for source in obs.scope.track_ids
                            for fact_id in self._relationship(source, target, rule, situation, facts)
                        )
                    except ValueError as error:
                        return abstain(AbstentionReason.MISSING_CONTEXT, str(error), evidence)
                    refs = tuple(dict.fromkeys((*refs, *links)))
                    # Broaden only for a proven explicit direct relationship, never to appease validation.
                    assessment_scope = AnalysisScope(
                        (*obs.scope.track_ids, target), obs.scope.time_range, obs.scope.frequency_range
                    )
            if self.policy.structured and rule.problem_family is not None:
                findings.append(
                    ControllerAssessment(
                        rule.rule_id,
                        rule.problem_family,
                        assessment_scope,
                        AssessmentStatus.HYPOTHESIS if triggered else AssessmentStatus.NO_HYPOTHESIS,
                        (obs.observation_id,),
                        refs,
                        (
                            "Explicit configured descriptive condition is active. Context justification: "
                            + ", ".join(refs)
                        )
                        if triggered
                        else "Configured condition is inactive; not an all-clear.",
                        self.policy.calibration_note,
                    )
                )
            if triggered:
                operation = self._operation(rule, roles, situation)
                if operation is None:
                    return abstain(
                        AbstentionReason.CONFLICTING_CONSTRAINTS,
                        "A triggered rule cannot act within the advertised permissions.",
                        evidence,
                    )
                active.append((rule, operation))
        if not active:
            return finish(
                NoChange("No configured context-rule trigger is active; this is not a whole-mix quality judgment."),
                evidence,
                "Current measurements do not activate the declared policy.",
            )
        operations = {operation for _, operation in active}
        if len(operations) != 1:
            return abstain(
                AbstentionReason.CONFLICTING_CONSTRAINTS,
                "Triggered public rules propose different actions; no hidden tie-break is used.",
                evidence,
            )
        operation = active[0][1]
        justification = ActionJustification(
            "Matched public intent, role and exact scoped measurement trigger.",
            "Configured heuristic; musical quality is not established by this decision.",
            ("The supplied public rule configuration is applicable to this development task.",),
            (
                self.policy.calibration_note,
                "Technical guards are measured after rendering; no perceptual optimum is claimed.",
            ),
        )
        action = Action(
            ActionId(self.identities.next_token()), situation.state.project_id, situation.state.revision, operation
        )
        outcome = ProposeExploratoryAction(
            action, "Apply the explicitly configured bounded rule operation.", justification
        )
        if isinstance(situation.criteria, ProblemFeedbackCriteria):
            target = operation.target_track_id if isinstance(operation, SetTrackDucking) else operation.track_id
            goals = tuple(t for t in situation.criteria.targets if target in t.selector.scope.track_ids)
            target_evidence = []
            for goal in goals:
                matches = [
                    o
                    for o in situation.observations
                    if o.metric == goal.selector.metric and o.scope == goal.selector.scope
                ]
                if len(matches) != 1 or not isinstance(matches[0].result, MeasuredScalar):
                    return abstain(
                        AbstentionReason.INSUFFICIENT_EVIDENCE,
                        "Required current verification target evidence unavailable.",
                        evidence,
                    )
                target_evidence.append(matches[0].observation_id)
            if not goals:
                return abstain(
                    AbstentionReason.NO_JUSTIFIED_ACTION,
                    "Configured operation addresses no declared verification target.",
                    evidence,
                )
            evidence.extend(target_evidence)
            outcome = ProposeVerificationAction(
                action,
                "Test the configured operation against public targets.",
                tuple(t.condition_id for t in goals),
                justification,
            )
        return finish(
            outcome,
            evidence,
            "Active configured rules: "
            + ", ".join(rule.rule_id for rule, _ in active)
            + ". Amounts are explicit policy parameters, not defaults or range midpoints.",
        )

    @staticmethod
    def _in_scope(fact, rule, situation):
        return (
            fact.scope.time_range is None or fact.scope.time_range == (rule.time_range or situation.scope.time_range)
        ) and (fact.scope.frequency_range is None or fact.scope.frequency_range == rule.frequency_range)

    @staticmethod
    def _roles(rule, situation):
        scope = AnalysisScope(
            situation.scope.track_ids, rule.time_range or situation.scope.time_range, rule.frequency_range
        )
        if not set(rule.selected_tracks) <= set(scope.track_ids):
            raise ValueError("Explicit selection names participants outside the run scope.")
        roles = {
            name: situation.context.role_candidates(name, scope)
            for name in (
                *rule.observation_roles,
                rule.target_role,
                *((rule.control_role,) if rule.control_role else ()),
            )
        }
        if rule.selected_tracks:
            roles = {name: tuple(t for t in ids if t in rule.selected_tracks) for name, ids in roles.items()}
        if any(len(ids) != 1 for ids in roles.values()):
            raise ValueError("Absent or ambiguous role participants; explicit selection is required.")
        return roles

    @classmethod
    def _relationship(cls, source, target, rule, situation, facts):
        """Use direct declared lead/support relative_to links only; no inferred or transitive graph."""
        ids, directions = [], set()
        for fact in facts:
            if fact.kind is not ContextKind.PRIORITY or not cls._in_scope(fact, rule, situation):
                continue
            subjects = set(fact.scope.track_ids)
            if fact.status is not ContextStatus.DECLARED:
                if subjects & {source, target}:
                    raise ValueError("Cross-track relationship is unknown or conflicting.")
                continue
            value = fact.assertions[0].value
            if value.goal not in ("lead", "support"):
                continue
            for left, right in ((source, target), (target, source)):
                if left in subjects and right in value.relative_to:
                    directions.add((left, right) if value.goal == "lead" else (right, left))
                    ids.append(fact.fact_id)
        if not ids or len(directions) != 1:
            raise ValueError("No unambiguous explicit direct relationship justifies the action target.")
        return tuple(dict.fromkeys(ids))

    @classmethod
    def _prerequisites(cls, rule, situation, roles, facts):
        target = roles[rule.target_role][0]
        participants = {t for ids in roles.values() for t in ids}
        refs = []
        for kind, expected in ((ContextKind.INTENT, rule.intent_id), (ContextKind.PRIORITY, rule.priority_goal)):
            if expected is None:
                continue
            matched = []
            for fact in facts:
                if fact.kind is not kind or not cls._in_scope(fact, rule, situation):
                    continue
                tracks = set(fact.scope.track_ids)
                if tracks and not tracks & participants:
                    continue
                if fact.status is not ContextStatus.DECLARED:
                    raise ValueError("Required structured context is unknown or conflicting.")
                value = fact.assertions[0].value
                if (value.intent_id if kind is ContextKind.INTENT else value.goal) != expected:
                    continue
                if kind is ContextKind.PRIORITY:
                    if target in tracks:
                        matched.append(fact.fact_id)
                elif not tracks or target in tracks:
                    matched.append(fact.fact_id)
                elif tracks <= participants:
                    links = tuple(
                        name
                        for source in fact.scope.track_ids
                        for name in cls._relationship(source, target, rule, situation, facts)
                    )
                    matched.extend((fact.fact_id, *links))
            if not matched:
                return None
            refs.extend(matched)
        return tuple(dict.fromkeys(refs))

    @staticmethod
    def _operation(rule, roles, situation):
        track = roles[rule.target_role][0]
        if track in situation.context.protected_track_ids:
            return None
        if rule.operation == "gain":
            gain = next((g.gain_db for g in situation.state.processing.track_gains if g.track_id == track), None)
            caps = next((a for a in situation.capabilities.gain_actions if a.track_id == track), None)
            if gain is None or caps is None:
                return None
            value = gain + rule.amount_db
            return (
                SetTrackGain(track, value)
                if math.isfinite(value) and caps.bounds.minimum_db <= value <= caps.bounds.maximum_db
                else None
            )
        if rule.operation == "bell":
            caps = next((a for a in situation.capabilities.eq_actions if a.track_id == track), None)
            if caps is None:
                return None
            bounds = caps.bounds
            if not (
                bounds.minimum_hz <= rule.centre_frequency_hz <= bounds.maximum_hz
                and bounds.minimum_db <= rule.amount_db <= bounds.maximum_db
                and bounds.minimum_q <= rule.q <= bounds.maximum_q
            ):
                return None
            return SetTrackBellEq(track, rule.centre_frequency_hz, rule.amount_db, rule.q)
        control = roles[rule.control_role][0]
        caps = next(
            (
                a
                for a in situation.capabilities.ducking_actions
                if (a.target_track_id, a.control_track_id) == (track, control)
            ),
            None,
        )
        return (
            SetTrackDucking(track, control, rule.amount_db)
            if caps and caps.bounds.minimum_db <= rule.amount_db <= caps.bounds.maximum_db
            else None
        )
