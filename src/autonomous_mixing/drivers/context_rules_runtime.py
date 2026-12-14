"""Configured-rule composition using the same offline coordinator and file components as the model.

No provider, API credential, musical preset, replay/resume or separate processing pipeline is constructed.
Policy inspection replays stored deterministic decisions; it does not reanalyse audio or qualify musical quality.
"""

import json
from pathlib import Path

from autonomous_mixing.adapters.baselines.context_rules import ContextRuleDecisionMaker, ContextRulePolicy
from autonomous_mixing.adapters.decision_agent.equalization import MixedInterfaceContext, ProblemInterfaceContext
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal
from autonomous_mixing.core.loop.coordinator import run
from autonomous_mixing.core.ports.run_journal import validate_run_journal_snapshot
from autonomous_mixing.core.records.acceptance import AcceptedReference
from autonomous_mixing.core.records.decision import DecisionResponse
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run_trace import DispatchIntent, OperationKind, OperationObserved
from autonomous_mixing.drivers.offline_descriptive import DescriptiveDiagnosis
from autonomous_mixing.drivers.offline_runtime import _settings, _validate, build_offline_components
from autonomous_mixing.drivers.public_runtime import verify_public_bundle


def run_context_rules(*, request, roots, directory, policy, limits, clock, identities, public_bundle=None):
    if not isinstance(policy, ContextRulePolicy):
        raise ValueError("explicit context-rule policy required; no musical default is installed")
    if request.provider_binding is not None or request.configuration.controller != policy.identity:
        raise ValueError("request must bind this exact policy and no provider")
    settings = _settings(roots, limits, 2 << 20)
    if public_bundle is not None:
        settings.update(
            schema=2,
            public_bundle=verify_public_bundle(request, roots, public_bundle, controller_policy=policy.document),
        )
    context, _ = _validate(request, settings, controller_policy=policy.document)
    if not isinstance(context, (MixedInterfaceContext, ProblemInterfaceContext)):
        raise ValueError("musical rule comparison requires the shared mixed-tool request")
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    with (directory / "request.json").open("x", encoding="utf-8") as stream:
        stream.write(dumps(encode(request)))
    with (directory / "policy.json").open("x", encoding="utf-8") as stream:
        json.dump(policy.document, stream, sort_keys=True, allow_nan=False)
    with (directory / "settings.json").open("x", encoding="utf-8") as stream:
        json.dump(settings, stream, sort_keys=True, allow_nan=False)
    journal = SqliteRunJournal.create(
        directory / "run.sqlite", request.run_id, AcceptedReference(request.initial_state, 0)
    )
    try:
        analyzer, renderer, inspector = build_offline_components(
            request, roots, limits, clock=clock, identities=identities
        )
        report = run(
            request,
            analyzer=analyzer,
            diagnosis_source=DescriptiveDiagnosis(identities),
            decision_maker=ContextRuleDecisionMaker(policy, identities),
            renderer=renderer,
            integrity_inspector=inspector,
            journal=journal,
            clock=clock,
            identities=identities,
        )
        with (directory / "report.json").open("x", encoding="utf-8") as stream:
            stream.write(dumps(encode(report)))
        return report
    finally:
        journal.close()


class _RecordedIdentities:
    def __init__(self, decision):
        action = getattr(decision.outcome, "action", None)
        self.values = iter(([] if action is None else [action.action_id.value]) + [decision.decision_id.value])

    def next_token(self):
        return next(self.values)


def inspect_context_rules(directory):
    """Read-only policy/trace inspection. Never resumes; recorded audio is not freshly verified here."""
    directory = Path(directory)
    request = decode(loads((directory / "request.json").read_text(encoding="utf-8")))
    policy = ContextRulePolicy.from_document(json.loads((directory / "policy.json").read_text(encoding="utf-8")))
    settings = json.loads((directory / "settings.json").read_text(encoding="utf-8"))
    if request.provider_binding is not None or request.configuration.controller != policy.identity:
        raise ValueError("stored request/policy binding differs")
    _validate(request, settings, controller_policy=policy.document)
    journal = SqliteRunJournal.open_read_only(directory / "run.sqlite", run_id=request.run_id)
    try:
        found = journal.snapshot()
        if not isinstance(found, Success):
            raise ValueError("stored rule trace is unavailable")
        snapshot = found.value
        validate_run_journal_snapshot(request.run_id, AcceptedReference(request.initial_state, 0), snapshot)
        requests = [e.payload for e in snapshot.events if type(e.payload) is type(request)]
        if requests != [request]:
            raise ValueError("stored trace request differs")
        intents = {}
        observed = set()
        for event in snapshot.events:
            payload = event.payload
            if isinstance(payload, DispatchIntent) and payload.operation is OperationKind.DECIDE:
                intents[event.event_id] = payload
            elif isinstance(payload, OperationObserved) and payload.operation is OperationKind.DECIDE:
                if (
                    payload.intent_id not in intents
                    or payload.intent_id in observed
                    or not isinstance(payload.outcome, DecisionResponse)
                ):
                    raise ValueError("invalid stored rule decision boundary")
                observed.add(payload.intent_id)
                decision = payload.outcome.decision
                expected = ContextRuleDecisionMaker(policy, _RecordedIdentities(decision)).decide(
                    intents[payload.intent_id].request
                )
                if not isinstance(expected, Success) or expected.value != payload.outcome:
                    raise ValueError("stored rule decision does not reproduce under its frozen policy")
        if set(intents) != observed:
            raise ValueError("interrupted rule decision; automatic resume is not supported")
        return snapshot
    finally:
        journal.close()
