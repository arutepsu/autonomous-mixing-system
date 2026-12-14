"""Application-enforced public intake. A receipt is not OS isolation or proof of semantic innocence."""

import hashlib
import json
import re
from pathlib import Path

from autonomous_mixing.adapters.journal.record_codec import dumps, encode

_FIELDS = {
    "schema",
    "study_id",
    "files",
    "context_sha256",
    "policy_sha256",
    "criteria_origin",
    "public_source_ids",
    "controller_policy_sha256",
}
_PRIVATE = re.compile(
    r"(?i)(evaluator.only|ground.truth|injection[_ -](label|parameters)|reference[_ -](path|target)|private[/\\]|file://|[a-z]:[/\\])"
)
_LABEL = re.compile(r"(?i)(reference|inject|balanced|bass[_ -]?(up|down)|ground[_ -]?truth|private|seed)")
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")


def public_digest(value):
    return hashlib.sha256(dumps(encode(value)).encode()).hexdigest()


def _strings(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _strings(item)
    elif isinstance(value, (tuple, list)):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, str):
        yield value


def _neutral(value):
    if type(value) is not str or not _IDENTIFIER.fullmatch(value) or _LABEL.search(value):
        raise ValueError("public identifiers and filenames must be neutral")


def verify_public_bundle(request, roots, manifest_path, *, controller_policy=None):
    """Verify an already reviewed public projection, never read an evaluator registry or stage private files.

    Hash receipts bind approved notes/metadata; no algorithm can establish that arbitrary prose/numbers were not
    covertly informed by a reference. Private-root OS inaccessibility remains a separate readiness requirement.
    """
    path = Path(manifest_path).resolve(strict=True)
    raw = path.read_bytes()
    if len(raw) > 2 << 20:
        raise ValueError("public manifest exceeds intake bound")
    document = json.loads(raw)
    if type(document) is not dict or set(document) != _FIELDS or document["schema"] != "public-runtime@1":
        raise ValueError("public manifest field set/schema differs; evaluator fields are never copied")
    _neutral(document["study_id"])
    if document["criteria_origin"] not in ("public_producer_task", "development_calibration", "guard_only"):
        raise ValueError("reference-derived targets are not permitted in proposal-aligned evaluation")
    if document["criteria_origin"] == "guard_only" and request.configuration.criteria.targets:
        raise ValueError("guard-only provenance cannot disguise a target")
    if (document["context_sha256"], document["policy_sha256"]) != (
        public_digest(request.configuration.context),
        public_digest((request.policy, request.configuration.criteria)),
    ):
        raise ValueError("public context/policy/criteria receipt differs")
    policy_hash = (
        None
        if controller_policy is None
        else hashlib.sha256(
            json.dumps(controller_policy, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
    )
    if document["controller_policy_sha256"] != policy_hash:
        raise ValueError("controller policy metadata differs from its reviewed public receipt")
    if type(document["public_source_ids"]) is not list or any(
        type(x) is not str for x in document["public_source_ids"]
    ):
        raise ValueError("public assertion sources must be explicit")
    for source in document["public_source_ids"]:
        _neutral(source)
    context = request.configuration.context
    sources = [p.source.source_id for p in (*context.preferences, *context.track_roles)]
    if context.structured is not None:
        sources.extend(a.source_id for f in context.structured.facts for a in f.assertions)
    if not set(sources) <= set(document["public_source_ids"]):
        raise ValueError("context has an unreviewed/evaluator assertion source")
    public_values = [encode(context), encode(request.policy), encode(request.configuration.criteria), controller_policy]
    if any(_PRIVATE.search(text) for value in public_values for text in _strings(value)):
        raise ValueError("public notes/policy metadata contains a private path or evaluator marker")
    artifacts = {
        a.artifact_id.value: a
        for a in (
            *request.initial_state.audio.artifacts,
            *(g.input_artifact for g in request.initial_state.processing.track_gains),
        )
    }
    identifiers = [
        request.run_id.value,
        request.initial_state.project_id.value,
        context.context_id.value,
        request.initial_state.revision.value,
        *artifacts,
        *(t.track_id.value for t in request.initial_state.snapshot.tracks),
        *(a.revision.value for a in artifacts.values()),
    ]
    for identifier in identifiers:
        _neutral(identifier)
    for track in request.initial_state.snapshot.tracks:
        if _LABEL.search(track.name) or _PRIVATE.search(track.name):
            raise ValueError("track metadata contains an evaluator/condition label")
    for pair in request.policy.ducking_permissions:
        _neutral(pair.profile.profile_id)
    if context.structured is not None:
        for fact in context.structured.facts:
            _neutral(fact.fact_id)
            for assertion in fact.assertions:
                _neutral(assertion.assertion_id)
    files = document["files"]
    if type(files) is not list or any(
        type(row) is not dict or set(row) != {"artifact_id", "relative_path", "content_hash"} for row in files
    ):
        raise ValueError("public file allowlist differs")
    if len(files) != len(artifacts) or {row["artifact_id"] for row in files} != artifacts.keys():
        raise ValueError("public file allowlist must cover exactly current and fixed runtime inputs")
    output = Path(roots[request.output_root_key]).resolve()
    bindings = {b.artifact_id.value: b.root_key for b in request.root_bindings}
    if set(roots) != {*bindings.values(), request.output_root_key}:
        raise ValueError("unregistered audio roots are not permitted in a public runtime")
    used = set()
    for row in files:
        artifact = artifacts[row["artifact_id"]]
        _neutral(Path(row["relative_path"]).stem)
        if (
            Path(row["relative_path"]).name != row["relative_path"]
            or Path(row["relative_path"]).suffix.lower() != ".wav"
        ):
            raise ValueError("public input files must be neutral local WAV basenames")
        root = Path(roots[bindings[row["artifact_id"]]]).resolve(strict=True)
        if any(part.lower() in ("private", "evaluator", "references", "evaluation") for part in root.parts):
            raise ValueError("public inputs must be staged outside private/evaluator archive roots")
        if output == root or output.is_relative_to(root) or root.is_relative_to(output):
            raise ValueError("public input/output roots must be disjoint")
        if Path(artifact.location).is_absolute() or artifact.location != row["relative_path"]:
            raise ValueError("artifact path is not its reviewed neutral public filename")
        target = (root / row["relative_path"]).resolve(strict=True)
        if not target.is_relative_to(root) or target in used:
            raise ValueError("public input escapes its root or aliases another artifact")
        used.add(target)
        if (
            hashlib.sha256(target.read_bytes()).hexdigest() != row["content_hash"]
            or artifact.content_hash != row["content_hash"]
        ):
            raise ValueError("public file integrity differs")
    return {
        "manifest_path": str(path),
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "separation": "application_enforced",
        "private_root_os_inaccessibility": "not_verified",
    }
