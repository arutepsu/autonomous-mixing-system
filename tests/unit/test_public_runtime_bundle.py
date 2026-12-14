"""Public intake attacks on synthetic fixture material; no held-out files are opened."""

import hashlib
import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from test_contextual_increment import Transport, setup
from test_file_audio_analyzer import Clock, Tokens
from test_file_band_spectrum_analyzer import LIMIT

from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime
from autonomous_mixing.drivers.public_runtime import public_digest, verify_public_bundle


def public_setup(path):
    files, request = setup(path)
    context = request.configuration.context
    context = replace(
        context,
        preferences=tuple(
            replace(p, source=replace(p.source, source_id="public_producer")) for p in context.preferences
        ),
    )
    state = request.initial_state
    state = replace(
        state,
        snapshot=replace(
            state.snapshot, tracks=tuple(replace(t, name=f"Track {i}") for i, t in enumerate(state.snapshot.tracks))
        ),
    )
    permissions = tuple(
        replace(p, profile=replace(p.profile, profile_id="profile1")) for p in request.policy.ducking_permissions
    )
    request = replace(
        request,
        initial_state=state,
        configuration=replace(request.configuration, context=context),
        policy=replace(request.policy, ducking_permissions=permissions),
    )
    public = path / "public-inputs"
    public.mkdir()
    artifacts = {
        a.artifact_id.value: a
        for a in (*state.audio.artifacts, *(g.input_artifact for g in state.processing.track_gains))
    }
    roots = dict(files.roots)
    bindings = {b.artifact_id.value: b.root_key for b in request.root_bindings}
    names = {}
    manifest_files = []
    for i, (key, a) in enumerate(artifacts.items()):
        names[key] = f"file-{i + 1:04d}.wav"
        shutil.copyfile(Path(roots[bindings[key]]) / a.location, public / names[key])
        manifest_files.append(dict(artifact_id=key, relative_path=names[key], content_hash=a.content_hash))

    def paths(value):
        if isinstance(value, dict):
            if value.get("$t") == "artifacts.AudioArtifact":
                value["f"]["location"] = names[value["f"]["artifact_id"]["f"]["value"]]
            return {k: paths(v) for k, v in value.items()}
        if isinstance(value, list):
            return [paths(v) for v in value]
        return value

    request = decode(paths(encode(request)))
    request = replace(request, root_bindings=tuple(replace(b, root_key="inputs") for b in request.root_bindings))
    roots["inputs"] = str(public)
    manifest = dict(
        schema="public-runtime@1",
        study_id="study1",
        files=manifest_files,
        context_sha256=public_digest(request.configuration.context),
        policy_sha256=public_digest((request.policy, request.configuration.criteria)),
        criteria_origin="guard_only",
        public_source_ids=["public_producer"],
        controller_policy_sha256=None,
    )
    target = public / "manifest.json"
    target.write_text(json.dumps(manifest))
    return request, roots, manifest, target


def test_public_bundle_runs_same_runtime_and_reopens_with_frozen_receipt(tmp_path):
    request, roots, manifest, path = public_setup(tmp_path)
    receipt = verify_public_bundle(request, roots, path)
    assert receipt["separation"] == "application_enforced"
    assert receipt["private_root_os_inaccessibility"] == "not_verified"
    transport = Transport(["duck", "keep"])
    with OfflineAgentRuntime.create(
        request=request,
        roots=roots,
        directory=tmp_path / "run",
        provider_config=transport.config,
        api_key="fixture-only",
        limits=ProcessingLimits(LIMIT, LIMIT),
        max_audit_record_bytes=2 << 20,
        clock=Clock(),
        identities=Tokens(),
        provider_transport_factory=lambda *args: transport,
        public_bundle=path,
    ) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 1, report.final_run
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.snapshot.accepted == report.authoritative
    path.write_text(json.dumps({**manifest, "study_id": "changed"}))
    with pytest.raises(ValueError, match="receipt changed"):
        OfflineAgentRuntime.reopen(tmp_path / "run")


@pytest.mark.parametrize(
    "attack",
    [
        "extra_reference_field",
        "reference_target",
        "injection_label",
        "filename",
        "extra_root",
        "integrity",
        "context_note",
        "context_receipt",
        "policy_metadata",
    ],
)
def test_evaluator_leaks_fail_closed_on_fake_material(tmp_path, attack):
    request, roots, manifest, path = public_setup(tmp_path)
    policy = None
    if attack == "extra_reference_field":
        manifest["reference_path"] = "EVALUATOR_ONLY_REFERENCE.wav"
    elif attack == "reference_target":
        manifest["criteria_origin"] = "per_case_reference"
    elif attack == "injection_label":
        manifest["files"][0]["injection_parameters"] = {"gain": 3}
    elif attack == "filename":
        manifest["files"][0]["relative_path"] = "reference_bass_up.wav"
    elif attack == "extra_root":
        roots["evaluator"] = str(tmp_path / "never-opened")
    elif attack == "integrity":
        (path.parent / manifest["files"][0]["relative_path"]).write_bytes(b"corrupt")
    elif attack in ("context_note", "context_receipt"):
        ctx = request.configuration.context
        notes = (
            replace(ctx.preferences[0], description="EVALUATOR_ONLY injection_label: bass_up"),
            *ctx.preferences[1:],
        )
        ctx = replace(ctx, preferences=notes)
        request = replace(request, configuration=replace(request.configuration, context=ctx))
        if attack == "context_note":
            manifest["context_sha256"] = public_digest(ctx)  # Consistent malicious receipt still fails marker screen.
    else:
        policy = {"calibration_note": "EVALUATOR_ONLY injection_parameters"}
        manifest["controller_policy_sha256"] = hashlib.sha256(
            json.dumps(policy, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        verify_public_bundle(request, roots, path, controller_policy=policy)
