"""E2d audit/replay with a scripted non-network transport and real SQLite stores."""

import json

import pytest
from decision_support import Clock, Tokens
from masking_diagnosis_support import experimental_policy
from test_claude_config import config
from test_claude_decision_maker import Transport, received
from test_eq_interface import built, inputs, proposal

from autonomous_mixing.adapters.decision_agent.claude import ClaudeDecisionMaker
from autonomous_mixing.adapters.decision_agent.equalization import eq_interface_of
from autonomous_mixing.adapters.decision_agent.prompt import interface_versions, provider_identity
from autonomous_mixing.adapters.journal.decision_exchange import SqliteDecisionExchangeStore
from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
from autonomous_mixing.core.records.decision_exchange import call_key_of
from autonomous_mixing.core.records.provider_run import ProviderRunBinding
from autonomous_mixing.core.records.results import PortFailure, Success
from autonomous_mixing.drivers.decision_evidence import ConfiguredDecisionEvidenceSource


def maker(store, context, transport):
    return ClaudeDecisionMaker(
        config=transport.config,
        transport=transport,
        audit=store,
        clock=Clock(),
        identities=Tokens("eq-maker"),
        eq_context=context,
    )


def test_eq_exchange_survives_reopen_and_replays_without_a_second_send(tmp_path):
    r, s, context = inputs()
    payload = proposal(built(s, context).packet)
    t = Transport(received(json.dumps(payload)))
    path = tmp_path / "eq-audit.sqlite"
    store = SqliteDecisionExchangeStore.create(path, s.run_id, max_record_bytes=1 << 22)
    result = maker(store, context, t).decide(s)
    assert isinstance(result, Success), result
    record = store.read(call_key_of(s)).record
    assert (
        record.request.packet.schema.version,
        record.request.prompt.version,
        record.request.response_schema.version,
    ) == ("9", "8", "5")
    store.close()
    reopened = SqliteDecisionExchangeStore.open(path, run_id=s.run_id, max_record_bytes=1 << 22)
    try:
        again = maker(reopened, eq_interface_of(decode(encode(r))), t).decide(s)
        assert again == result and len(t.calls) == 1
        with pytest.raises(ValueError):
            maker(reopened, None, t).decide(s)
        assert len(t.calls) == 1
    finally:
        reopened.close()


def test_pending_eq_exchange_is_not_resent(tmp_path):
    _, s, context = inputs()
    req = built(s, context)
    t = Transport()
    path = tmp_path / "pending.sqlite"
    store = SqliteDecisionExchangeStore.create(path, s.run_id, max_record_bytes=1 << 22)
    store.begin(req)
    store.close()
    store = SqliteDecisionExchangeStore.open(path, run_id=s.run_id, max_record_bytes=1 << 22)
    try:
        result = maker(store, context, t).decide(s)
        assert isinstance(result, PortFailure) and not t.calls
    finally:
        store.close()


def test_eq_provenance_rebuilds_the_exact_frozen_request(tmp_path):
    _, s, context = inputs()
    t = Transport(received(json.dumps(proposal(built(s, context).packet))))
    store = SqliteDecisionExchangeStore.create(tmp_path / "proof.sqlite", s.run_id, max_record_bytes=1 << 22)
    try:
        result = maker(store, context, t).decide(s)
        prompt, schema = interface_versions(context)
        binding = ProviderRunBinding(provider_identity(config()), prompt, schema, experimental_policy())
        source = ConfiguredDecisionEvidenceSource(binding=binding, config=config(), audit=store, eq_context=context)
        assert isinstance(source.verify(s, result), DecisionEvidenceVerified)
        with pytest.raises(ValueError):
            ConfiguredDecisionEvidenceSource(binding=binding, config=config(), audit=store)
    finally:
        store.close()
