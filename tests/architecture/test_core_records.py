"""Architecture tests for ``autonomous_mixing.core.records`` (ADR-027; migration plan section 6).

Guarantee-ledger rows covered here: G1 for the records package (it imports only the standard library
and itself), the acyclic records module graph of the migration plan (section 3), G9 (every public
record is defined exactly once, in its listed module) and G11 (core records are frozen dataclasses
with immutable field types and no arrays; no dataclass is defined in ``core`` outside ``core.records``).
G4 for ``core``: importing the records loads only the standard library and ``core`` modules.
"""

import ast
import dataclasses
import importlib
import re
import subprocess
import sys
import typing
from pathlib import Path

import pytest
from import_resolver import module_files, resolve_imports

PKG = "autonomous_mixing"
CORE = f"{PKG}.core"
RECORDS = f"{CORE}.records"
SRC = Path(__file__).resolve().parents[2] / "src"
CORE_DIR = SRC / PKG / "core"
RECORDS_DIR = CORE_DIR / "records"

# Migration plan, section 3: each records module may import only the records modules listed for it.
ALLOWED_RECORD_IMPORTS = {
    "objective_calculation": {"identifiers", "invariants", "observation", "verification"},  # C1, 2026-12-10
    # C2b (2026-12-11): the stored calculator selection is checked against the C1 algorithm identity.
    "provider_run": {"decision_exchange", "identifiers", "invariants", "masking_diagnosis", "objective_calculation"},
    "decision_evidence": {"decision", "decision_exchange", "invariants", "results"},
    "masking_diagnosis": {"identifiers", "invariants", "masking_measurement", "verification_evidence"},
    "daw_binding": {"identifiers", "invariants"},  # coordinator-integration Increment 1 (ADR-035)
    "daw": {"identifiers", "invariants", "actions", "daw_binding"},
    "daw_control": {"identifiers", "invariants", "daw", "daw_binding", "admission"},  # DAW control contract, 2026-11-18
    "daw_recovery": {"identifiers", "invariants", "daw_binding", "daw_control", "budgets"},  # recovery plan, 2026-11-18
    "daw_rollback": {"actions", "identifiers", "invariants", "project"},  # coordinator Increment 4 (ADR-038)
    "daw_plugin": {"identifiers", "invariants", "daw_control"},  # P1 single plugin slot state (ADR-072), 2026-12-11
    "run_restart": {  # Increment 5 (ADR-039)
        "acceptance",
        "daw_binding",
        "daw_export",
        "daw_recovery",
        "identifiers",
        "invariants",
        "termination",
    },
    "daw_export": {  # export handoff plan, 2026-11-18 (revision 3)
        "identifiers",
        "invariants",
        "artifacts",
        "project",
        "rendering",
        "daw_binding",
        "daw_control",
        "daw_recovery",
    },
    "daw_correction": {  # coordinator-integration Increment 1 (ADR-035); integrity and artifacts: Increment 3
        "actions",  # E2c: explicit refusal of EQ on the DAW path
        "acceptance",
        "admission",
        "artifacts",
        "integrity",
        "daw_binding",
        "daw_control",
        "daw_export",
        "decision",
        "feedback",
        "identifiers",
        "invariants",
        "project",
        "rendering",
        "verification_evidence",
    },
    "coordinator_progress": {
        "equalization",  # E2c: verify the complete target operation
        "ducking",  # D1 step 3, ADR-074: verify the target's ducking slot
        "daw_correction",  # ADR-035: the DAW correction plan
        "verification_evidence",
        "identifiers",
        "invariants",
        "diagnosis",
        "project",
        "acceptance",
        "integrity",
        "actions",
        "rendering",
        "admission",
        "verification_assessment",
        "feedback",
        "verification",
        "budgets",
        "decision",
        "termination",
        "run_trace",
        "coordinator_runtime",
        "objectives",  # ADR-046: the run's approved objectives
    },
    # ADR-046 (2026-11-26): producer-approved objectives and their recorded assessment evidence
    "objectives": {
        "context",
        "identifiers",
        "invariants",
        "observation",
        "project",
        "verification",
        "verification_assessment",
    },
    "identifiers": {"invariants"},
    "invariants": set(),
    "artifacts": {"identifiers", "invariants"},
    "project": {"identifiers", "invariants", "artifacts", "daw_binding", "equalization", "ducking"},
    "equalization": {"identifiers", "invariants"},  # bounded-EQ plan E2b
    "ducking": {"identifiers", "invariants"},  # D1 step 1, ADR-074 (Proposed)
    "mix": {"identifiers", "invariants"},
    "context": {"identifiers", "invariants", "project"},
    "observation": {"identifiers", "invariants", "artifacts", "project"},
    "actions": {"identifiers", "invariants", "artifacts", "project", "daw_binding", "equalization", "ducking"},
    "budgets": {"identifiers", "invariants"},
    "results": {"identifiers", "invariants"},
    # R3 decision packet and exchange audit, 2026-11-22.
    "decision_exchange": {"decision", "identifiers", "invariants", "results"},
    "decision": {
        "identifiers",
        "invariants",
        "actions",
        "budgets",
        "context",
        "observation",
        "project",
        # Increment 2D: the enriched Situation input uses these lower-level owners.
        "capabilities",
        "diagnosis",
        "feedback",
        "verification",
    },
    # Analysis-jobs plan, 2026-11-10: explicit jobs (verification_evidence) and current-artifact roots (integrity).
    "analysis": {"identifiers", "integrity", "invariants", "observation", "project", "verification_evidence"},
    "diagnosis": {"identifiers", "invariants", "observation", "project"},
    # P1 R1 handoff, 2026-11-20: preparation and measurement-plan records (geometric support only).
    "masking_measurement": {
        "identifiers",
        "integrity",
        "invariants",
        "observation",
        "project",
        "verification_evidence",
    },
    "capabilities": {"identifiers", "invariants", "observation", "equalization", "ducking"},
    "feedback": {
        "identifiers",
        "invariants",
        "actions",
        "observation",
        "verification",
        "results",
        "budgets",
        "project",
    },
    "verification": {"identifiers", "invariants", "observation", "project"},
    # Verification-evidence plan, 2026-11-06.
    "verification_evidence": {"artifacts", "identifiers", "invariants", "observation", "project", "verification"},
    # Verification-verdict plan, 2026-11-06.
    "verification_assessment": {"identifiers", "invariants", "verification", "verification_evidence"},
    "verification_routing": set(),  # verification-routing plan, 2026-11-06 (standard library only)
    # Acceptance-contract plan, 2026-11-09.
    "acceptance": {"actions", "identifiers", "invariants", "project", "verification", "verification_assessment"},
    "integrity": {"artifacts", "identifiers", "invariants", "project"},  # state-integrity plan, 2026-11-09
    "reconciliation": {"acceptance", "invariants"},  # acceptance-reconciliation plan, 2026-11-09
    # Coordinator-runtime-contracts plan, 2026-11-09 (no reverse edges into this module).
    "coordinator_runtime": {
        "provider_run",
        "daw_correction",  # ADR-035: the optional DAW session
        "actions",
        "admission",
        "artifacts",
        "capabilities",
        "identifiers",
        "integrity",
        "invariants",
        "mix",
        "observation",
        "project",
        "rendering",
        "run",
        "verification_assessment",
        # Analysis-jobs plan, 2026-11-10: the initial AnalysisRequest built from the required analysis_definitions.
        "analysis",
        "verification_evidence",
    },
    "rendering": {
        "identifiers",
        "invariants",
        "actions",
        "artifacts",
        "ducking",  # D1 step 3, ADR-074
        "equalization",
        "mix",
        "observation",
        "project",
    },
    "admission": {
        "identifiers",
        "invariants",
        "actions",
        "decision",
        "ducking",
        "equalization",
        "mix",
        "observation",
        "rendering",
    },
    "decision_gate": {"decision", "identifiers", "invariants"},  # decision-gate plan, 2026-11-06
    "run": {
        "termination",
        "identifiers",
        "invariants",
        "actions",
        "budgets",
        "context",
        "decision",
        "observation",
        "project",
        "verification",
    },
    "termination": set(),
    "run_trace": {
        "decision_evidence",
        "daw_control",  # ADR-035: DAW-path operation records
        "daw_correction",
        "daw_export",
        "daw_recovery",
        "daw_rollback",  # Increment 4 (ADR-038): the standalone DAW rollback record
        "run_restart",  # Increment 5 (ADR-039): restart classification and the run-start check records
        "acceptance",
        "actions",
        "admission",
        "analysis",
        "budgets",
        "coordinator_runtime",
        "decision",
        "decision_gate",
        "diagnosis",
        "feedback",
        "identifiers",
        "integrity",
        "invariants",
        "reconciliation",
        "rendering",
        "results",
        "run",
        "termination",
        "verification",
        "verification_assessment",
        "objectives",  # ADR-046: ObjectiveApprovalSet
    },
    "run_report": {
        "acceptance",
        "coordinator_runtime",
        "daw_correction",
        "invariants",
        "run",
        "run_trace",
        "termination",
    },
}

# G9: the complete public inventory, owner module -> public names (type aliases included).
# Approved WP1-WP3, 2026-12-14: concrete typed context/assessment dependencies.
ALLOWED_RECORD_IMPORTS.update(
    {
        "musical_context": {"identifiers", "invariants", "observation"},
        "controller_assessment": {"diagnosis", "identifiers", "invariants", "observation"},
    }
)
for _owner, _dependency in (
    ("analysis", "ducking"),
    ("context", "musical_context"),
    ("coordinator_runtime", "verification"),  # problem mode explicitly refuses native DAW ownership
    ("decision", "controller_assessment"),
    ("feedback", "controller_assessment"),
    ("observation", "ducking"),
    ("ducking", "artifacts"),
):
    ALLOWED_RECORD_IMPORTS[_owner].add(_dependency)

INVENTORY = {
    "objective_calculation": (
        "OBJECTIVE_GAIN_ALGORITHM",
        "ObjectiveGainStatus",
        "ObjectiveGainReason",
        "ProjectedConditionStatus",
        "ObjectiveGainInputs",
        "ProjectedObjectiveCondition",
        "ObjectiveGainProjection",
        "ObjectiveGainCalculation",
    ),  # C1: additive read-only calculation reports, 2026-12-10
    "provider_run": (
        "ProviderRunBinding",
        "DawAgentBinding",
        "HypothesisProviderRunBinding",
        "DawHypothesisAgentBinding",
        "OfflineAgentBinding",  # E2f (2026-12-07): explicit descriptive-only offline owner.
        "OfflineObjectiveAgentBinding",  # C2a (2026-12-10): descriptive-only offline gain-objective owner.
        "RUN_BINDINGS",
    ),
    "decision_evidence": ("DecisionEvidenceVerified", "DecisionEvidenceRejected"),
    "masking_diagnosis": (
        "READINESS_METRICS",
        "MaskingDiagnosisJob",
        "MaskingDiagnosisPolicy",
        # Experimental fixed-support diagnosis (handoff 2026-11-23).
        "EXPERIMENTAL_DIAGNOSIS_METRICS",
        "EXPERIMENTAL_DIAGNOSIS_METHOD_NAME",
        "EXPERIMENTAL_DIAGNOSIS_METHOD_VERSION",
        "experimental_diagnosis_method",
        "ExperimentalMaskingDiagnosisJob",
        "ExperimentalMaskingDiagnosisPolicy",
        "EXPERIMENTAL_HYPOTHESIS_METHOD_NAME",
        "EXPERIMENTAL_HYPOTHESIS_METHOD_VERSION",
        "experimental_hypothesis_method",
        "ExperimentalMaskingHypothesisPolicy",
        "measurement_policy_of",
    ),
    "daw_binding": ("DawFaderReading", "DawTrackBinding"),  # moved from daw (ADR-035)
    "daw": ("DawTrackState", "DawGainResolution"),
    "daw_control": (  # DAW control contract, 2026-11-18
        "DawBuild",
        "DawRange",
        "DawControlProfile",
        "DawTwoWayControlProfile",  # ADR-055: explicit two-way capability
        "DawInspectRequest",
        "DawInspection",
        "DawGateCode",
        "DawApplyRejected",
        "daw_state_rejection",
        "daw_cut_rejection",
        "daw_change_rejection",  # review fix 2026-11-18: one rule for the gate and advertised endpoints
        "DawApplyRequest",
        "DawApplyPermitted",
        "DawNoWrite",
        "DawGateResult",
        "DawRefusalCode",
        "DawUncertainReason",
        "DawWriteRefused",
        "DawWriteConfirmed",
        "DawWriteOffTarget",
        "DawWriteUncertain",
        "DawApplyOutcome",
    ),
    "daw_plugin": (  # P1 single plugin slot state (ADR-072), 2026-12-11
        "PluginSlotState",
        "DawPluginSlotProfile",
        "DawPluginInspectRequest",
        "DawPluginInspection",
        "DawPluginApplyRequest",
        "DawPluginRestoreRequest",
        "DawPluginRefusalCode",
        "DawPluginUncertainReason",
        "DawPluginWriteRefused",
        "DawPluginWriteConfirmed",
        "DawPluginWriteOffTarget",
        "DawPluginWriteUncertain",
        "DawPluginApplyOutcome",
    ),
    "daw_export": (  # export handoff plan, 2026-11-18 (revision 3)
        "DAW_EXPORT_REQUEST_FILE",
        "daw_file_name_key",
        "daw_export_file_name_problem",
        "DawStateBasis",
        "DawStateAnchor",
        "DawContinuitySnapshot",
        "DawImportRejectionCode",
        "daw_continuity_rejection",
        "DawDependencyStatus",
        "RoutingUnknownError",
        "DawRoutingDeclaration",
        "DawControlledRoutingDeclaration",  # ADR-047
        "daw_control_tracks",
        "daw_required_outputs",
        "daw_identical_control_tracks",
        "DawExportFormat",
        "DawExportTimeline",
        "DawExportOutput",
        "DawExportRequest",
        "daw_export_artifact",
        "DawFileIdentity",
        "DawExportAwaiting",
        "DawExportPreparationCode",
        "DawExportPreparationFailure",
        "DawExportedFile",
        "DawExportManifest",
        "DawImportRequest",
        "DawImportedFileEvidence",
        "DawFilesVerified",
        "DawAlignmentStatus",
        "DawImportVerified",
        "DawImportRejected",
        "daw_export_coverage_problem",  # shared with DawCorrectionPlan (ADR-035)
    ),
    "daw_correction": (
        "daw_apply_export_problem",  # review fix 2026-11-19
        "DawSessionConfig",
        "DawCorrectionPlan",
        "DawStateQuery",
        "DawCorrectionSuspended",
        "DawPlanReady",  # coordinator Increment 2 (ADR-036)
        "DawContinuationStarted",  # coordinator Increment 3 (ADR-037)
        "DawContinuationDisposition",
        "DawContinuationFinished",
        "DawContinuationRefusalCode",
        "DawContinuationRefused",
    ),
    "daw_recovery": (  # recovery and reconciliation plan, 2026-11-18
        "DawCommandKind",
        "DawTargetBasis",
        "DawRestoreTarget",
        "DawRecoveryAuthorization",
        "DawRestoreRequest",
        "DawRestoreGateCode",
        "DawRestorePermitted",
        "DawRestoreNoWrite",
        "DawRestoreRejected",
        "DawRestoreGateResult",
        "DawRestoreConfirmed",
        "DawRestoreMismatch",
        "DawRestoreRefused",
        "DawRestoreUncertain",
        "DawRestoreOutcome",
        "DawUnresolvedCommand",
        "DawRecoveryCharge",
        "DawControlState",
        "DawReconcileFinding",
        "classify_reconciliation",
        "DawReconcileRequest",
        "DawReconciliation",
        "DawResolutionKind",
        "DawResolutionRefusalCode",
        "DawResolutionAuthorization",
        "DawResolutionRequest",
        "DawResolutionRecorded",
        "DawResolutionRefused",
        "DawResolutionOutcome",
        # coordinator Increment 4 (ADR-038): the recovery lineage, recovery snapshots and recovery decisions
        "DawRootStatus",
        "DawLedgerKind",
        "DawLedgerEntry",
        "DawLineageRestoration",
        "DawRecoveryLineage",
        "DawRecoverySnapshot",
        "DawLineageQuery",
        "DawRecoveryEntry",
        "DawRecoveryPlan",
        "DawRecoveryDecision",
        "daw_recovery_plan_for",
    ),
    "daw_rollback": ("DawRollbackRecord",),  # coordinator Increment 4 (ADR-038)
    "coordinator_progress": ("RuntimeProgress", "PreparedCorrection", "AssessedCorrection", "Stop"),
    "identifiers": (
        "ProjectId",
        "TrackId",
        "ArtifactId",
        "ObservationId",
        "ContextId",
        "ActionId",
        "DecisionId",
        "DecisionCallId",
        "CriteriaId",
        "ConditionId",
        "VerificationResultId",
        "RunId",
        "RunEventId",
        "AttemptId",
        "ExecutionId",
        "CheckpointId",
        "ProblemCandidateId",
        "DiagnosisCoverageId",
        "AcceptanceId",
        "Revision",
        "VersionRef",
    ),
    "invariants": (
        "require_text",
        "require_finite",
        "require_finite_result",
        "require_count",
        "require_utc",
        "require_instance",
        "require_tuple_of",
    ),
    "artifacts": ("ArtifactKind", "AudioArtifact"),
    "project": (
        "Track",
        "ProjectSnapshot",
        "ArtifactCheckpoint",
        "TrackGainState",
        "ProjectProcessingState",
        "DawTrackParameter",  # ADR-034 Option A, ADR-035
        "DawParameterState",
        "ProjectState",
    ),
    "mix": (
        "SummingPolicy",
        "MixRecipe",
        "NumericalPrecision",
        "GainRule",
        "SummationOrder",
        "LevelPolicy",
        "OutputContainer",
        "SampleEncoding",
        "ProcessingSpec",
        "EqRule",  # bounded-EQ plan E2b
        "DuckingRule",  # D1 step 1, ADR-074
    ),
    "equalization": (  # bounded-EQ plan E2b
        "SetTrackBellEq",
        "BellEqSetting",
        "TrackEqState",
        "ProjectEqState",
        "BellEqBounds",
        "TrackEqPermission",
        "AvailableTrackEq",
    ),
    "ducking": (  # D1 step 1, ADR-074 (Proposed)
        "DuckingDetector",
        "DuckingProfile",
        "SetTrackDucking",
        "DuckingSetting",
        "TrackDuckingState",
        "ProjectDuckingState",
        "DuckingDepthBounds",
        "TrackDuckingPermission",
        "AvailableTrackDucking",
    ),
    "context": ("AssertionSource", "TrackRole", "ContextPreference", "MusicalContext"),
    "observation": (
        "TimeRange",
        "FrequencyRange",
        "AnalysisScope",
        "AnalysisSpec",
        "RenderSpec",
        "MeasuredScalar",
        "Unavailable",
        "Observation",
        "validate_observation_sources",
    ),
    "actions": (
        "Action",
        "SetTrackGain",
        "ExecutionStatus",
        "ExecutionIssue",
        "ExecutionReceipt",
        "validate_receipt_against_checkpoint",
        "derive_candidate_checkpoint",
        "RollbackStatus",
        "RollbackScope",  # ADR-035: fader restoration versus complete project rollback
        "DawRollbackEvidenceKind",
        "DawRollbackFaderEvidence",
        "daw_rollback_evidence_problem",
        "RollbackReceipt",
        "validate_rollback_references",
    ),
    "budgets": (
        "BudgetLimits",
        "BudgetUsage",
        "BudgetOperation",
        "BudgetBlockReason",
        "BudgetGrant",
        "BudgetBlock",
        "BudgetAssessment",
    ),
    "results": ("Success", "PortFailureCode", "PortFailure", "PortResult"),
    "decision_exchange": (
        "sha256_text",
        "canonical_json",
        "DecisionCallKey",
        "call_key_of",
        "AliasKind",
        "AliasBinding",
        "alias_fingerprint",
        "WithheldDetail",
        "DecisionPacketBinding",
        "DecisionPacket",
        "ProviderRequestIdentity",
        "DecisionExchangeRequest",
        "ResponseEnvelope",
        "RecordedDecisionResponse",
        "ExchangeCompletion",
        "CompletedDecisionExchange",
        "ExchangeStatus",
        "DecisionExchangeRecord",
        "AuditRecorded",
        "AuditRefusal",
        "AuditNotRecorded",
        "AuditRecordUnknown",
        "AuditWriteResult",
        "ExchangeFound",
        "ExchangeAbsent",
        "ExchangeReadUnavailable",
        "ExchangeReadResult",
    ),
    "decision": (
        "ControllerIdentity",
        "ActionJustification",  # increment 2E
        "ProposeAction",
        "ProposeObjectiveAction",  # ADR-046
        "ProposeExploratoryAction",  # ADR-052
        "ProposeVerificationAction",  # 2026-12-14: explicit public-task proposal, no diagnosis implied
        "ACTION_PROPOSALS",  # ADR-046
        "NoChange",  # increment 2E
        "AbstentionReason",
        "Abstain",
        "Decision",
        "Situation",
        "DecisionResponse",
    ),
    "decision_gate": (
        "InvalidResponse",
        "KeepState",
        "RequestContext",
        "DeclineAction",
        "EvidenceBlocked",
        "ObjectiveGateCode",  # ADR-046
        "ObjectiveNotEstablished",  # ADR-046
        "ExploratoryBlocked",  # ADR-052
        "ReadyForAdmission",
        "DecisionGateResult",
    ),
    "objectives": (  # ADR-046
        "ObjectiveDirection",
        "ApprovedObjective",
        "validate_objective_approvals",
        "ObjectiveEvidence",
        "ObjectiveEvidenceContradiction",
        "ObjectiveApprovalSet",
    ),
    "analysis": (
        "AnalysisEvidenceReference",
        "AnalysisRequest",
        "AnalysisResponse",
        "deduplicate_analysis_definitions",  # analysis-jobs plan
        "require_analysis_scope_within",  # moved from ports.analysis (was private _require_scope_within)
    ),
    "capabilities": ("GainBounds", "RendererCapabilities", "AvailableTrackGain", "ActionCapabilityView"),
    "feedback": (
        "ActionFeedbackDisposition",
        "FeedbackStage",
        "ObservationFeedback",
        "ActionFeedback",
        "NoChangeFeedback",
        "AbstentionFeedback",
        "ContextRequestFeedback",
        "InvalidResponseFeedback",
        "PortFailureFeedback",
        "NotDispatchedFeedback",
        "FeedbackOutcome",
        "DecisionFeedback",
        "DecisionHistory",
        "validate_decision_history",
    ),
    "masking_measurement": (
        "P1_PROFILE",
        "P1_EXACT_DUAL_MONO_PROFILE",
        "P1_FLOAT64_PROFILE",
        "P1_EXPERIMENTAL_METHOD",
        # Partial completion reporting (ADR-059, Proposed, 2026-12-07): report identity and supplemental catalogue.
        "P1_PARTIAL_COMPLETION_REPORT",
        "P1_PARTIAL_METRICS",
        "ExperimentalMaskingPolicy",
        "ExperimentalSupport",
        "P1_SAMPLE_RATE_HZ",
        "P1_CHANNEL_COUNT",
        "P1_MODEL_BANDS",
        "P1_REGION_BANDS",
        "CALL_HOP_SAMPLES",
        "WINDOW_LEAD_SAMPLES",
        "WINDOW_TAIL_SAMPLES",
        "FIRST_ELIGIBLE_CALL",
        "QualificationStatus",
        "SupportKind",
        "interval_samples",
        "complete_window_calls",
        "MaskingPair",
        "AlignmentProvenance",
        "BandRegion",
        "MaskingPreparationJob",
        "MaskingPreparationRequest",
        "support_digest",
        "PreparedSupport",
        "PreparationTiming",
        "MaskingPreparedPlan",
        "PREPARED_DIGEST_MARKER",
        "bound_specification",
        "MaskingMeasurementPlan",
    ),
    "diagnosis": (
        "ProblemFamily",
        "UncertaintyRepresentation",
        "DiagnosisCoverageStatus",
        "DiagnosticEvidence",
        "DiagnosisCoverage",
        "ProblemCandidate",
        "DiagnosisReport",
        "validate_diagnosis_references",
    ),
    "verification": (
        "MetricSelector",
        "ComparisonOperator",
        "ImprovementDirection",
        "BaselineReference",
        "TargetCondition",
        "ImprovementCondition",
        "AbsoluteGuard",
        "DeltaGuard",
        "AcceptanceCriteria",
        "ExploratoryCriteria",
        "ExploratoryFeedbackCriteria",
        "ProblemFeedbackCriteria",  # 2026-12-14: required targets, improvements and guards
        "TargetProgressBinding",  # ADR-076 v2: frozen per-target obligations
        "BoundProblemFeedbackCriteria",
        "AssessmentMode",
        "CheckStatus",
        "Verdict",
        "TargetStatus",
        "CheckResult",
        "VerificationResult",
    ),
    "verification_evidence": (
        "SourceRequirement",
        "MeasurementDefinition",
        "StateEvidence",
        "EvidenceUnavailableCode",
        "MatchedEvidence",
        "EvidenceUnavailable",
        "EvidenceMatch",
    ),
    "verification_assessment": (
        "ConditionMeasurement",
        "VerificationAssessment",
        "validate_condition_measurements",
        "TargetedVerificationAssessment",
    ),
    "verification_routing": ("VerificationRoute",),
    "acceptance": (
        "AcceptedReference",
        "AcceptanceEvent",
        "AcceptanceCommitted",
        "AcceptanceNotCommitted",
        "AcceptanceCommitUnknown",
        "AcceptanceCommitResult",
        "AcceptanceQuery",
        "AcceptanceFound",
        "AcceptanceAbsent",
        "AcceptanceAuthorityUnknown",
        "AcceptanceQueryResult",
    ),
    "integrity": (
        "ArtifactRootBinding",
        "StateIntegrityRequest",
        "IntegrityStatus",
        "ArtifactIntegrityResult",
        "StateIntegrityReport",
    ),
    "reconciliation": ("ReconciliationOutcome", "ReconciliationResult"),
    "coordinator_runtime": (
        "DecisionRetryPolicy",
        "ClockReading",
        "DiagnosisRequest",
        "RunRenderRequest",
        "RenderPreparationFailure",
        "RunRenderOutcome",
        "RunRequest",
    ),
    "rendering": (
        "ExecutionWorkspace",
        "CandidateIdentity",
        "RenderDucking",  # D1 step 3, ADR-074
        "RenderPlan",
        "RenderEvidence",
        "RenderedCandidate",
        "RenderFailure",
        "RenderOutcome",
    ),
    "admission": (
        "TrackGainPermission",
        "ActionAdmissionPolicy",
        "ActionAdmissionRequest",
        "AdmissionRejectionCode",
        "AdmittedAction",
        "RejectedAction",
        "AdmissionResult",
        "StemBinding",
        "ExecutionRequest",
        "PreflightCode",
        "PreflightRejected",
        "MetadataReady",
        "PreflightResult",
    ),
    "run": (
        "RunConfiguration",
        "RunState",
        "RunOutcome",
        "VERIFIED_OUTCOMES",
        "FinalProjectState",
        "RunRecord",
        "AttemptDisposition",
        "CorrectionAttempt",
    ),
    "termination": ("TerminationReason",),
    "run_trace": (
        "OperationKind",
        "StageRequest",
        "DispatchIntent",
        "DispatchSkipped",
        "InvalidPortResponse",
        "OperationOutcome",
        "OperationObserved",
        "TerminalSnapshot",
        "RunTracePayload",
        "RunTraceEvent",
        "RunJournalSnapshot",
        "TraceAppended",
        "TraceNotAppended",
        "TraceAppendUnknown",
        "TraceAppendResult",
        "StoreDurability",  # Increment 5 (ADR-039)
    ),
    "run_report": ("RunReport", "RunSuspended"),
    "run_restart": (  # Increment 5 (ADR-039): restart classification and the DAW facts it is decided from
        "RunInterruptionCode",
        "RunInterrupted",
        "DawRestartFacts",
        "DawLatestAnchorQuery",
        "DawLatestState",
        "DawStartRefused",
        "OperatorOperation",  # Increment 6 (ADR-040)
        "OperatorRecoveryOption",
        "OperatorRecoveryView",
        "OperatorRecoveryAuthorization",
    ),
}

MUTABLE_TYPES = {"list", "dict", "set", "bytearray", "List", "Dict", "Set", "MutableMapping", "MutableSequence"}
ARRAY_PREFIXES = ("numpy", "np.", "ndarray")


# Explicit public record inventory for the approved increment.
INVENTORY["musical_context"] = (
    "GenreFamily",
    "ContextStatus",
    "ContextKind",
    "ContextScope",
    "GenreStyle",
    "ProjectTempo",
    "SectionLabel",
    "MusicalRole",
    "MusicalPriority",
    "ProducerIntent",
    "ConstraintLink",
    "MusicalAssertion",
    "ContextFact",
    "StructuredMusicalContext",
)
INVENTORY["controller_assessment"] = (
    "AssessmentStatus",
    "ActionBasis",
    "ControllerAssessment",
    "ControllerAssessmentSet",
)
INVENTORY["ducking"] = (*INVENTORY["ducking"], "ProcessingControlEvidence")


def _top_level_definitions(path: Path) -> set[str]:
    names = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


RECORD_FILES = {name: path for name, path in module_files(SRC, RECORDS_DIR).items() if name != RECORDS}
KNOWN = frozenset(module_files(SRC, SRC / PKG))


def records_violations(source: str, module: str) -> list[str]:
    """Import violations of one records module: only the standard library and its planned siblings."""
    short = module.rsplit(".", 1)[1]
    violations = []
    for target in resolve_imports(source, module, False, KNOWN):
        if target is None:
            violations.append("relative import escapes the package")
        elif target.split(".")[0] in sys.stdlib_module_names:
            continue
        elif not target.startswith(RECORDS + "."):
            violations.append(f"outside the records modules: {target}")
        elif target.rsplit(".", 1)[1] not in ALLOWED_RECORD_IMPORTS[short]:
            violations.append(f"not a planned records dependency: {target}")
    return violations


def test_the_records_modules_are_exactly_the_planned_ones():
    assert {name.rsplit(".", 1)[1] for name in RECORD_FILES} == set(ALLOWED_RECORD_IMPORTS) == set(INVENTORY)


def test_records_import_only_the_standard_library_and_their_planned_records_modules():
    for name, path in RECORD_FILES.items():
        assert records_violations(path.read_text(encoding="utf-8"), name) == [], name


DECISION = f"{RECORDS}.decision"


@pytest.mark.parametrize(
    "source",
    [
        # Package-form imports must resolve to the child module (Codex review of M2).
        "from autonomous_mixing.core.records import run",
        "from . import run",
        "from autonomous_mixing.core import records",
        "from autonomous_mixing.core.records import Decision",
        "from .. import ports",
        "from ..loop import transitions",
        "import autonomous_mixing.core.records.run",
        "import numpy",
    ],
)
def test_records_checker_rejects_forbidden_imports(source):
    assert records_violations(source, DECISION), source


@pytest.mark.parametrize(
    "source",
    [
        "from . import budgets",
        "from .budgets import BudgetLimits",
        "from autonomous_mixing.core.records.project import ProjectState",
        "from autonomous_mixing.core.records import observation, context",
        "from dataclasses import dataclass",
    ],
)
def test_records_checker_allows_planned_imports(source):
    assert records_violations(source, DECISION) == [], source


def test_the_records_package_initializer_contains_only_a_docstring():
    # ADR-027 step M4: no convenience re-exports, so every record has one canonical owner module (G6).
    body = ast.parse((RECORDS_DIR / "__init__.py").read_text(encoding="utf-8")).body
    assert len(body) == 1 and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
    assert isinstance(body[0].value.value, str)


# Public top-level names in records modules that are not records: the type variable of ``Success``.
NOT_RECORDS = {"T"}


def _records():
    """(name, object) for every inventoried record, read from its owning module."""
    for short, names in INVENTORY.items():
        module = importlib.import_module(f"{RECORDS}.{short}")
        for name in names:
            yield name, getattr(module, name)


def test_the_planned_records_graph_is_acyclic():
    state: dict[str, str] = {}

    def visit(node: str, path: list[str]) -> None:
        state[node] = "active"
        for nxt in sorted(ALLOWED_RECORD_IMPORTS[node]):
            assert state.get(nxt) != "active", f"cycle: {path + [nxt]}"
            if nxt not in state:
                visit(nxt, path + [nxt])
        state[node] = "done"

    for start in sorted(ALLOWED_RECORD_IMPORTS):
        if start not in state:
            visit(start, [start])


def test_every_public_record_is_defined_exactly_once_in_its_listed_module():
    listed = [name for names in INVENTORY.values() for name in names]
    assert len(listed) == len(set(listed))
    definitions = {short: _top_level_definitions(RECORDS_DIR / f"{short}.py") for short in INVENTORY}
    for short, names in INVENTORY.items():
        # Completeness: every public definition of the module is inventoried, so G11 sees every record.
        public = {name for name in definitions[short] if not name.startswith("_")} - NOT_RECORDS
        assert public == set(names), short
        for name in names:
            owners = [other for other, defined in definitions.items() if name in defined]
            assert owners == [short], f"{name} defined in {owners}"


# Inherited exception to G11 (Codex review of M1): ``Success[T]`` is a generic container whose payload
# type is unconstrained, so a frozen ``Success`` can still hold a mutable payload. Its constructor is not
# changed during the move; port responses wrapped in it are records and checked here themselves.
UNCONSTRAINED_PAYLOAD_FIELDS = {("Success", "value")}


def _annotation_text(annotation: object) -> str:
    return annotation if isinstance(annotation, str) else repr(annotation)


def test_core_records_are_frozen_dataclasses_with_immutable_field_types():
    checked = 0
    for name, obj in _records():
        if not (isinstance(obj, type) and dataclasses.is_dataclass(obj)):
            continue
        checked += 1
        assert obj.__dataclass_params__.frozen, f"{name} must be frozen"
        hints = typing.get_type_hints(obj)
        for field in dataclasses.fields(obj):
            text = _annotation_text(hints.get(field.name, field.type))
            origin = typing.get_origin(hints.get(field.name))
            assert origin not in (list, dict, set), f"{name}.{field.name}: {text}"
            tokens = {token.rsplit(".", 1)[-1] for token in re.findall(r"[A-Za-z_][\w.]*", text)}
            assert not tokens & MUTABLE_TYPES, f"{name}.{field.name}: {text}"
            assert not any(prefix in text for prefix in ARRAY_PREFIXES), f"{name}.{field.name}: {text}"
    assert checked > 50, "the probe must see the record classes"


def _is_unconstrained(hint: object) -> bool:
    """True if ``hint`` or any type argument nested in it is a TypeVar, ``Any`` or ``object``."""
    if isinstance(hint, typing.TypeVar) or hint is typing.Any or hint is object:
        return True
    return any(_is_unconstrained(argument) for argument in typing.get_args(hint))


def unconstrained_fields(cls: type) -> set[str]:
    hints = typing.get_type_hints(cls)
    return {field.name for field in dataclasses.fields(cls) if _is_unconstrained(hints.get(field.name, field.type))}


def test_only_the_documented_record_fields_have_an_unconstrained_payload_type():
    found = set()
    for name, obj in _records():
        if isinstance(obj, type) and dataclasses.is_dataclass(obj):
            found |= {(name, field) for field in unconstrained_fields(obj)}
    assert found == UNCONSTRAINED_PAYLOAD_FIELDS


_T = typing.TypeVar("_T")


@pytest.mark.parametrize(
    "annotation",
    [
        typing.Any,
        object,
        _T,
        tuple[typing.Any, ...],  # nested cases missed before the Codex review of M2
        tuple[object, ...],
        tuple[_T, ...],
        frozenset[object],
        typing.Any | None,
        tuple[tuple[int, typing.Any], ...],
    ],
    ids=repr,
)
def test_unconstrained_check_finds_direct_and_nested_payloads(annotation):
    probe = dataclasses.make_dataclass("Probe", [("payload", annotation)], frozen=True)
    assert unconstrained_fields(probe) == {"payload"}


@pytest.mark.parametrize(
    "annotation", [int, str | None, tuple[int, ...], frozenset[str], tuple[tuple[int, str], ...]], ids=repr
)
def test_unconstrained_check_accepts_concrete_types(annotation):
    probe = dataclasses.make_dataclass("Probe", [("payload", annotation)], frozen=True)
    assert unconstrained_fields(probe) == set()


def test_no_dataclass_is_defined_in_core_outside_the_records_package():
    for name, path in module_files(SRC, CORE_DIR).items():
        if name == RECORDS or name.startswith(RECORDS + "."):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        decorated = [
            node.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef) and any("dataclass" in ast.unparse(d) for d in node.decorator_list)
        ]
        assert decorated == [], f"{name} defines dataclasses {decorated}"


def test_importing_the_records_loads_only_the_standard_library_and_core_modules():
    script = (
        "import sys\nbefore = set(sys.modules)\n"
        f"import {RECORDS}\n"
        "print(chr(10).join(sorted(set(sys.modules) - before)))\n"
    )
    loaded = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True).stdout.split()
    assert loaded, "the probe must observe newly loaded modules"
    for name in loaded:
        ok = name.split(".")[0] in sys.stdlib_module_names or name in (PKG, CORE) or name.startswith(RECORDS)
        assert ok, name
