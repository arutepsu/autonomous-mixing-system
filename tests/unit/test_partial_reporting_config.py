"""Run-file schema 6: explicit partial masking reporting selection (ADR-060, Proposed; P2 group A).

Synthetic numerical fixtures, simulated FL and provider doubles only. Nothing here measures or decides.
"""

import json

import pytest
from agent_runtime_support import Setup
from test_daw_cli_start import DB, NORMALIZED, RUN, make_env, start
from test_exploratory_interface import exploratory
from test_feedback_runtime import data, feedback

from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config

SELECTION = "partial_completion_v1"


def schema6(setup, mode="screened", **changes):
    return {**data(setup, mode), "schema": 6, "masking_reporting": SELECTION, **changes}


def load(tmp_path, document, setup):
    path = tmp_path / "run.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return load_run_config(path, setup.config)


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_schema6_selects_partial_reporting_with_feedback_criteria(tmp_path, mode):
    setup = feedback(Setup(tmp_path))
    loaded = load(tmp_path, schema6(setup, mode), setup)
    assert loaded.masking_reporting == SELECTION and loaded.diagnosis_mode == mode


@pytest.mark.parametrize(
    "change,reason",
    [
        (lambda d: {k: v for k, v in d.items() if k != "masking_reporting"}, "masking_reporting"),
        (lambda d: {**d, "masking_reporting": "partial_completion_v2"}, "masking_reporting"),
        (lambda d: {**d, "masking_reporting": True}, "masking_reporting"),
        (lambda d: {**d, "masking_reporting": [SELECTION]}, "masking_reporting"),
        (lambda d: {**d, "objective_approvals": []}, "objective_approvals"),
        (lambda d: {k: v for k, v in d.items() if k != "diagnosis_mode"}, "diagnosis_mode"),
    ],
)
def test_invalid_schema6_is_refused_before_any_external_construction(tmp_path, monkeypatch, change, reason, capsys):
    setup = feedback(Setup(tmp_path))
    env = make_env(tmp_path, monkeypatch, setup=setup, data=change(schema6(setup)))
    assert start(env, accept=(NORMALIZED, DB)) == 2
    assert reason in capsys.readouterr().err
    assert env.constructed == [] and env.world.opened == 0 and setup.provider.calls == []
    assert not setup.config.store_path(RUN).exists()


def test_schema6_requires_exact_feedback_criteria(tmp_path):
    setup = exploratory(Setup(tmp_path))
    with pytest.raises(ConfigError, match="run.criteria"):
        load(tmp_path, schema6(setup), setup)


@pytest.mark.parametrize("schema", [1, 2, 3, 4, 5])
def test_older_schemas_refuse_the_selection_by_name(tmp_path, schema):
    setup = feedback(Setup(tmp_path))
    document = {**data(setup), "schema": schema, "masking_reporting": SELECTION}
    if schema in (1, 2):
        document.pop("diagnosis_mode")
    if schema in (2, 3):
        document["objective_approvals"] = []
    with pytest.raises(ConfigError, match="masking_reporting: not allowed in schema .*requires schema 6"):
        load(tmp_path, document, setup)


def test_schema5_keeps_its_meaning_without_a_selection(tmp_path):
    setup = feedback(Setup(tmp_path))
    loaded = load(tmp_path, data(setup), setup)
    assert loaded.masking_reporting is None
