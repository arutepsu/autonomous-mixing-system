"""Frozen provider/experimental-policy configuration for an explicitly audited run."""

import json
from dataclasses import dataclass

from autonomous_mixing.core.records.decision_exchange import ProviderRequestIdentity, canonical_json
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.masking_diagnosis import (
    ExperimentalMaskingDiagnosisPolicy,
    ExperimentalMaskingHypothesisPolicy,
)


def _require_runtime_settings(settings: str) -> None:
    """Canonical JSON object text without credential keys, for every owned runtime binding."""
    if not isinstance(settings, str):
        raise ValueError("runtime settings must be canonical JSON text")
    try:
        value = json.loads(settings)
        if not isinstance(value, dict) or canonical_json(value) != settings:
            raise ValueError("runtime settings must be a canonical JSON object")
    except (ValueError, TypeError) as error:
        raise ValueError("invalid runtime settings") from error
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            for key, child in item.items():
                lower = key.lower()
                if lower in {
                    "api_key",
                    "apikey",
                    "authorization",
                    "credentials",
                    "password",
                    "secret",
                    "access_token",
                } or lower.endswith(("_api_key", "_secret", "_password")):
                    raise ValueError("credentials must not be stored in runtime settings")
                pending.append(child)
        elif isinstance(item, list):
            pending.extend(item)


@dataclass(frozen=True)
class ProviderRunBinding:
    """No credential, threshold copy, path, SDK type or evaluation input is stored."""

    provider: ProviderRequestIdentity
    prompt: VersionRef
    response_schema: VersionRef
    diagnosis_policy: ExperimentalMaskingDiagnosisPolicy

    def __post_init__(self) -> None:
        require_instance(self.provider, ProviderRequestIdentity, "provider")
        require_instance(self.prompt, VersionRef, "prompt")
        require_instance(self.response_schema, VersionRef, "response schema")
        require_instance(self.diagnosis_policy, ExperimentalMaskingDiagnosisPolicy, "diagnosis policy")


@dataclass(frozen=True)
class DawAgentBinding(ProviderRunBinding):
    """Additional local-only composition settings, without changing the existing provider record shape.

    Paths and resource settings stay in this run binding, never the public Situation. Existing schema2 records
    remain decodable; this additive subtype has its own explicit codec tag. Credentials are supplied separately.
    """

    runtime_settings: str

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_runtime_settings(self.runtime_settings)


@dataclass(frozen=True)
class HypothesisProviderRunBinding(ProviderRunBinding):
    """Explicit informational-hypothesis interface binding (ADR-050) without runtime settings; no runtime composes it.

    ``RunRequest`` refuses it; only ``DawHypothesisAgentBinding`` is composed (ADR-051). ``mapping_sha256`` pins the model's band mapping, which the
    policy does not hold; the decision evidence source checks it against its coverage context.
    """

    diagnosis_policy: ExperimentalMaskingHypothesisPolicy
    mapping_sha256: str

    def __post_init__(self) -> None:
        require_instance(self.provider, ProviderRequestIdentity, "provider")
        require_instance(self.prompt, VersionRef, "prompt")
        require_instance(self.response_schema, VersionRef, "response schema")
        require_instance(self.diagnosis_policy, ExperimentalMaskingHypothesisPolicy, "hypothesis diagnosis policy")
        digest = self.mapping_sha256
        if not isinstance(digest, str) or len(digest) != 64 or not set(digest) <= set("0123456789abcdef"):
            raise ValueError("mapping_sha256 must be a lowercase SHA-256 hex digest")


@dataclass(frozen=True)
class DawHypothesisAgentBinding(HypothesisProviderRunBinding):
    """The owned DAW runtime binding for informational hypotheses (ADR-051), with the same local settings rules.

    The type alone identifies the mode. ``diagnosis_policy.method`` is the outer rule whose rows a report must carry;
    the measurement plan and jobs belong to its source policy (``measurement_policy_of``).
    """

    runtime_settings: str

    def __post_init__(self) -> None:
        super().__post_init__()
        _require_runtime_settings(self.runtime_settings)


@dataclass(frozen=True)
class OfflineAgentBinding(ProviderRunBinding):
    """Owned descriptive-only offline composition. No fault-diagnosis policy is asserted.

    This additive stored tag keeps earlier provider records unchanged. Explicit null policy distinguishes the
    absence of a diagnosis method from a masking policy that could not run. Runtime settings contain no credential.
    """

    diagnosis_policy: None
    runtime_settings: str

    def __post_init__(self) -> None:
        require_instance(self.provider, ProviderRequestIdentity, "provider")
        require_instance(self.prompt, VersionRef, "prompt")
        require_instance(self.response_schema, VersionRef, "response schema")
        if self.diagnosis_policy is not None:
            raise ValueError("offline descriptive binding must not assert a fault-diagnosis policy")
        _require_runtime_settings(self.runtime_settings)


@dataclass(frozen=True)
class OfflineObjectiveAgentBinding(ProviderRunBinding):
    """Owned descriptive-only offline gain-objective composition (C2a, ADR-067 Proposed).

    A separate additive tag: it never broadens ``OfflineAgentBinding``. ``objective_calculator`` is a required field
    that names the selected read-only calculation algorithm; in C2a only explicit ``None`` (disabled) is valid, so no
    selected-but-unimplemented state can be stored. Runtime settings contain no credential.
    """

    diagnosis_policy: None
    runtime_settings: str
    objective_calculator: VersionRef | None

    def __post_init__(self) -> None:
        require_instance(self.provider, ProviderRequestIdentity, "provider")
        require_instance(self.prompt, VersionRef, "prompt")
        require_instance(self.response_schema, VersionRef, "response schema")
        if self.diagnosis_policy is not None:
            raise ValueError("offline objective binding must not assert a fault-diagnosis policy")
        _require_runtime_settings(self.runtime_settings)
        if self.objective_calculator is not None:
            raise ValueError("C2a supports only a disabled objective calculator (explicit None)")


# The closed set a run may use, by exact type; a subclass or the generic hypothesis binding is not one of them.
RUN_BINDINGS = (
    ProviderRunBinding,
    DawAgentBinding,
    DawHypothesisAgentBinding,
    OfflineAgentBinding,
    OfflineObjectiveAgentBinding,
)
