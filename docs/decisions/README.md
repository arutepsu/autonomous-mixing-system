# Architectural decision records

One file per decision, named `NNNN-short-title.md`. Accepted ADRs are not edited; a change is a new ADR that supersedes the old one, and both are noted in this index ([ADR-003](0003-documentation-governance.md), [ADR-007](0007-docs-folder-structure.md)). File paths mentioned inside an ADR refer to the repository layout at the time it was written.

| ADR | Title | Date | Status |
| --- | --- | --- | --- |
| [001](0001-offline-python-workflow.md) | Offline Python WAV workflow, Claude for action selection, modular monolith | 2026-10-14 | Accepted |
| [002](0002-uv-dependency-management.md) | uv dependency management | 2026-10-14 | Accepted |
| [003](0003-documentation-governance.md) | Documentation governance | 2026-10-14 | Accepted; storage of ADRs refined by ADR-007 |
| [004](0004-single-agent-deterministic-orchestration.md) | Single-agent, deterministic orchestration | 2026-10-14 | Accepted |
| [005](0005-system-oriented-naming.md) | System-oriented naming | 2026-10-15 | Accepted |
| [006](0006-research-first-development-policy.md) | Research-first development policy | 2026-10-15 | Accepted; point 6 clarified by ADR-008 |
| [007](0007-docs-folder-structure.md) | Documentation folder structure and one file per ADR | 2026-10-15 | Accepted |
| [008](0008-controlled-defect-injection.md) | Controlled defect injection into real stems | 2026-10-15 | Accepted; recording location refined by ADR-010 |
| [009](0009-agent-team-implementation-baseline.md) | Development agent team follows the offline Python/WAV baseline | 2026-10-15 | Accepted; hidden-reference item closed by ADR-010; FL Studio scheduling clause superseded in part by ADR-034 (Proposed) |
| [010](0010-hidden-reference-boundary.md) | Hidden-reference boundary between runtime and research evaluation | 2026-10-15 | Accepted |
| [011](0011-domain-foundation-boundary.md) | Dependency-free domain records for projects, context and observations | 2026-10-19 | Proposed |
| [012](0012-typed-action-proposals-and-decisions.md) | Typed action proposals and single-outcome decisions | 2026-10-19 | Proposed |
| [013](0013-validation-criteria-and-result-records.md) | Validation criteria and result records without an evaluator | 2026-10-19 | Proposed |
| [014](0014-run-lifecycle-and-budget-records.md) | Run lifecycle and budget records without a state machine | 2026-10-19 | Proposed |
| [015](0015-correction-attempt-and-artifact-checkpoint-records.md) | Correction-attempt and artifact-checkpoint records | 2026-10-19 | Proposed |
| [016](0016-application-observation-and-decision-contracts.md) | Application observation and decision contracts | 2026-10-20 | Proposed |
| [017](0017-domain-component-packages.md) | Domain organized into component packages with enforced dependencies | 2026-10-20 | Proposed; superseded by ADR-027 |
| [018](0018-explicit-gain-action-admission-policy.md) | Explicit gain-action admission policy | 2026-10-20 | Proposed |
| [019](0019-fixed-input-gain-and-composite-project-state.md) | Fixed-input gain semantics and composite project state | 2026-10-21 | Proposed |
| [020](0020-execution-contracts-and-metadata-preflight.md) | Offline execution contracts and deterministic metadata preflight | 2026-10-21 | Proposed |
| [021](0021-processing-spec.md) | Explicit processing specification carried through execution contracts | 2026-10-21 | Proposed |
| [022](0022-application-component-packages-and-infrastructure-boundaries.md) | Application component packages and enforced application/infrastructure import boundaries | 2026-10-22 | Proposed; superseded by ADR-027 |
| [023](0023-explicit-root-artifact-location-resolution.md) | Explicit-root, read-only artifact-location resolution with a separate provenance record | 2026-11-02 | Proposed |
| [024](0024-fresh-output-workspace-allocation.md) | Fresh output workspace allocation in a separate infrastructure component | 2026-11-02 | Proposed |
| [025](0025-exclusive-wav-output.md) | Exclusive WAV/DOUBLE output in a separate infrastructure component, with read-only workspace revalidation | 2026-11-03 | Proposed |
| [026](0026-gain-mix-processor-adapter.md) | Gain/full-mix processor adapter bound to a pre-allocated workspace | 2026-11-03 | Accepted |
| [027](0027-hexagonal-control-loop-architecture.md) | Hexagonal architecture around a MAPE-K control loop, with immutable records | 2026-11-03 | Accepted; supersedes ADR-017 and ADR-022 |
| [028](0028-shared-read-only-audio-access.md) | Shared read-only audio access component with exact client edges | 2026-11-10 | Proposed; one client edge added by ADR-029 and one by ADR-033 |
| [029](0029-dist10-wav-input-boundary.md) | dist10 WAV input boundary as a client of the shared audio reader | 2026-11-17 | Proposed |
| [030](0030-daw-parameter-control-boundary.md) | DAW parameter-control boundary beside the offline renderer | 2026-11-18 | Proposed |
| [031](0031-fl-studio-control-journal.md) | FL Studio runtime dispatch journal and local replay | 2026-11-18 | Proposed; extended by ADR-032 |
| [032](0032-daw-exact-recovery-and-reconciliation.md) | DAW exact-target recovery, explicit reconciliation and the shared command ledger | 2026-11-18 | Proposed; port extended by ADR-033 |
| [033](0033-daw-export-handoff-and-verified-import.md) | DAW pending-export handoff and verified audio import | 2026-11-18 | Proposed |
| [034](0034-bounded-operator-assisted-fl-studio-integration.md) | Bounded, operator-assisted FL Studio runtime integration (D15) | 2026-11-18 | Proposed; supersedes in part ADR-009 |
| [035](0035-coordinator-daw-execution-path.md) | Coordinator DAW execution path: contracts (Increment 1) | 2026-11-19 | Proposed |
| [036](0036-coordinator-daw-write-path-to-suspension.md) | Coordinator DAW write path up to the export suspension (Increment 2) | 2026-11-19 | Proposed |
| [037](0037-coordinator-daw-continuation.md) | Coordinator DAW continuation: import, verification and acceptance (Increment 3) | 2026-11-19 | Proposed |
| [038](0038-coordinator-daw-recovery-routing.md) | Coordinator DAW recovery routing (Increment 4) | 2026-11-19 | Proposed |
| [039](0039-durable-run-journal-and-restart.md) | Durable run and acceptance journals, restart and orphan detection (Increment 5) | 2026-11-20 | Proposed |
| [040](0040-operator-cli-for-the-daw-path.md) | Operator CLI for the DAW path: start, continue, status and authorized recovery (Increment 6) | 2026-11-20 | Proposed |

| [041](0041-provider-run-evidence-gate.md) | Provider-run evidence gate and durable P1 associations (R5A) | 2026-11-23 | Proposed |

| [042](0042-programmatic-daw-agent-composition.md) | Owned programmatic DAW agent composition (R5B) | 2026-11-24 | Proposed |
| [043](0043-validated-daw-agent-run-configuration.md) | Validated run configuration for the DAW agent runtime (R5C C1) | 2026-11-24 | Proposed |
| [044](0044-explicit-calibrated-daw-profile-selection.md) | Explicit selection between two calibrated DAW profiles (HT01) | 2026-11-26 | Proposed; extends ADR-030/032/043 |
| [045](0045-decision-interface-v2-and-diagnosis-required-proposals.md) | Decision interface v2 and diagnosis-required proposals (policy A) | 2026-11-26 | Proposed |
| [046](0046-objective-driven-proposals.md) | Objective-driven proposals from producer-approved measured objectives (interface v3) | 2026-11-27 | Proposed; extends ADR-045 |
| [047](0047-control-stems-in-daw-exports.md) | Control stems in DAW exports: re-exported unchanged-track checks | 2026-11-30 | Proposed; extends ADR-033/035 to 037 |
| [048](0048-diagnosis-coverage-facts-in-the-decision-packet.md) | Diagnosis coverage facts in the decision packet (interface v4) | 2026-11-30 | Proposed; extends ADR-045/046 |

| [049](0049-offline-experimental-interaction-hypotheses.md) | Offline experimental interaction hypotheses | 2026-11-30 | Proposed; opt-in offline prototype; custom-wiring gap closed by ADR-050 |

| [050](0050-informational-hypotheses-in-the-decision-interface.md) | Informational hypotheses in the decision interface (Increment A) | 2026-11-30 | Proposed; runtime activation pending |
| [051](0051-owned-hypothesis-runtime-composition.md) | Owned hypothesis runtime composition (Increment B1) | 2026-12-01 | Proposed; extends ADR-041/042/046/048 to 050; no CLI selection |
| [052](0052-exploratory-proposals-and-technical-retention.md) | Exploratory proposals and technical retention (E1) | 2026-12-01 | Proposed; revises ADR-046/049/050/051 for explicitly exploratory runs |
| [053](0053-checked-reasoning-instructions.md) | Checked reasoning instructions (prompt v7) | 2026-12-01 | Proposed; instruction text only |
| [054](0054-midi-transport-startup-settle-time.md) | MIDI transport startup settle time | 2026-12-02 | Proposed; empirical mitigation of lost replies |
| [055](0055-ht02-two-way-calibrated-profile.md) | HT02 two-way calibrated DAW profile | 2026-12-02 | Proposed; extends ADR-044 to three profiles, one two-way |
| [056](0056-ht02-v2-calibrated-profile.md) | HT02 v002 two-way calibrated DAW profile | 2026-12-03 | Proposed; a fourth literal profile and conversion for the wider HT02 v002 scope |

| [057](0057-exploratory-feedback-rounds.md) | Optional exploratory feedback rounds | 2026-12-04 | Proposed; F1 core opt-in, activation deferred to F2 |

| [058](0058-feedback-run-configuration-and-packet.md) | Feedback run configuration and decision packet | 2026-12-04 | Proposed; schema 5 and feedback-only packet 7, ordinary packet 6 preserved |

| [059](0059-partial-masking-completion-report.md) | Partial masking completion report (P1 measurements and evidence) | 2026-12-07 | Proposed; six supplemental metrics over the original N, evidence schema 5 per group, legacy bytes and diagnosis preserved |
| [060](0060-partial-masking-reporting-activation.md) | Partial masking reporting activation (P2: run file, stored selection and packet 8) | 2026-12-07 | Proposed; run-file schema 6, selection frozen in stored definitions, packet 8 section, legacy and diagnosis preserved |
| [061](0061-narrow-record-codec-default-omission.md) | Narrow record-codec default omission for allowlisted trailing fields | 2026-12-07 | Proposed; bounded-EQ E2a mechanism; E2b addendum lists the six trailing EQ fields; gain-only encodings byte-identical, no store schema bump |

| [062](0062-offline-single-slot-bell-eq.md) | Offline single-slot bell EQ execution | 2026-12-07 | Proposed; E2c, exact slot replacement, gain/EQ preservation, native and pre-E2d provider refusals |

## Template

```markdown
# ADR-NNN — title (YYYY-MM-DD)
- Decision:
- Source:
- Rationale:
- Consequences:
- Supersedes: (optional)
```

- [ADR-063: Bounded single-slot EQ agent interface](0063-bounded-eq-agent-interface.md) — Proposed; E2d; 2026-12-08 addendum: EQ prompt 9 stopping clarification.

- [ADR-064: Verified-file descriptive band-spectrum observations](0064-file-band-spectrum-observations.md) — Proposed; E2e.

- [ADR-065: Owned audited offline gain/EQ runtime](0065-owned-offline-eq-runtime.md) — Proposed; E2f.

- [ADR-066: Read-only objective gain calculator](0066-read-only-objective-gain-calculator.md) - Proposed; C1 pure library, no runtime/provider activation.

- [ADR-067: Owned audited offline gain-objective runtime](0067-owned-offline-objective-runtime.md) - Proposed; C2a, calculator selection null only, no C2b.

| [ADR-075](0075-context-and-shared-tool-selection.md) | Public musical context, shared gain/EQ/ducking choice and configured deterministic decision adapter | Proposed |

| [ADR-076](0076-problem-specific-verification.md) | Explicit public-task verification in the shared offline feedback loop (current bound packet 16) | Accepted |
