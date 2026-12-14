# Problem-specific verification implementation

14 December 2026. Owner-authorized engineering increment after formal acceptance of WP0-WP5. Scientific P1 Domain and P2/P3 Case Binding work is not activated here. See ADR-076.

## Integration contract

The typed library entry points remain `OfflineAgentRuntime.create(...).start()` and `run_context_rules(...)`. Construct a public task using `ProblemFeedbackCriteria(criteria_id, version, targets, improvements, guards)`. Supply every condition's exact measurement definition through the existing `measurements` and `analysis_definitions`. Include the existing EQ processing declaration; optional fixed-control ducking still requires its one explicit pair/profile and processing-control definitions. Permissions and capabilities remain separate. This does not require that EQ or ducking actually be offered: action lists can be empty.

No numerical example in these docs is a musical preset. Criteria require a separately justified development contract; the runtime does not fill a missing target, threshold, scope or guard. The normal public-bundle intake is reused, including context/policy/criteria hashes and provenance declarations. Final evaluation must use that boundary and its independently reviewed material; no reference input or injection manifest is a verifier input.

The new provider mode is recovered from the stored criteria type. Packet 15 / `claude_problem_prompt@1` / `decision_problem_response@1` expose the existing actions and explicit targets. Proposals use `verification_targets` aliases; the parsed `ProposeVerificationAction.target_ids` refer to target conditions, not guards, improvements or problem-candidate aliases. The shared gate checks current evidence and the action scope; deterministic admission and measured verification remain responsible for authority and outcomes. The controller still chooses the interpretation, operation and amount.

## Verification and lifecycle

The existing target/improvement/guard calculations and routing are unchanged. Initial satisfied targets stop with zero provider sends. Retained partial improvement can produce another decision with fresh observations/history. Reached targets stop. Rejected candidates restore the last accepted state and stop; unavailable required evidence is inconclusive rather than success. Existing one-shot/reopen behavior stays: reopening inspects stored evidence and never resumes or resends. No-op uses the ordinary no-change termination reason in this mode; the feedback records the precise unchanged operation.

The report view `verification_report_of(request, snapshot)` can be used with either controller's trace/snapshot. Provider-owned instances also expose `.verification_report`. It reproduces recorded scalar checks without DSP, provider or private-data access and refuses inconsistent recorded criteria/results. Read rows alongside the final run and complete trace: an early failure before an attempt can have no candidate-assessment row.

| Dimension | Report meaning |
|---|---|
| `execution_status` | Candidate ready, failed/uncertain/not started from recorded execution feedback, or no initial execution requested |
| `retained` | A recorded accepted attempt; not simply a passing guard |
| `target_status` | Existing satisfied/unmet/unknown/not-configured state |
| `improvement_status` | Every declared minimum delta, kept separate from target status |
| `preservation_status` | Configured guards only; no unmeasured quality claim |
| `residual_evidence` | Aggregate of declared target checks, not a newly inferred fault diagnosis |
| `checks` | Each condition's status and actual observation references |

An accepted result can have `target_status=satisfied` and `improvement_status=fail`: this is the existing verifier rule, not a hidden change. A candidate that reaches targets but fails a guard is rejected. Missing required evidence cannot be replaced with zero, a new denominator or an assertion of success.

## Boundaries

No DSP algorithm, core verification formula, codec allowlist, old provider identity or historical artifact changed. New records have distinct tags; exact inventories and the proposal union are extended explicitly. Gain/EQ/fixed-profile ducking are offline; new problem-mode native DAW runs are refused. P1/partial reporting is not newly composed into this route, and P2/P3 scientific cases/tools remain unapproved by this engineering change. Application-level intake is not OS isolation or proof against covert reference-informed criteria.

The physical accepted-baseline recovery copy and all before/after hashes, exact focused commands and original failure traces are outside the repository in `outputs/problem-specific-verification-v001`. No commit or new full suite is performed.


## Final engineering verification â€” 2026-12-14T14:39:25.877316+00:00

Accepted baseline recovery: all 1,011 saved files are physically present under the external accepted-baseline directory and rehash to the formal integration inventory. No study or held-out material was used. This increment is uncommitted and awaits independent review.

New regression module: 32 cases. The initial import failed before the new proposal record existed. Subsequent scenario tests found and fixed a missing new-mode ducking-history flag and incomplete reporting of failed/uncertain execution feedback. Two earlier fixture errors (invalid-response wrapper parsing and a target already satisfied initially) were corrected as test-construction faults. The final report/request-binding regression failed with DID NOT RAISE before its fix and passes afterwards. The view now requires the actual recorded RunRequest, not merely equal criteria.

Broad affected selection: 1,969 passed in 167.03 s, unchanged source/test/device pins during the run. After the final narrow report/request binding change, the final affected/runtime/inspection/serialization/architecture selection gave **492 passed in 116.38s (0:01:56)**, exit 0, unchanged tree. Only offline_runtime.py and the new test module differ between these two selections. No new full-suite result is claimed; the accepted 10,182/5 baseline belongs to the preserved earlier source.

Tests cover actual synthetic gain, bell and fixed-control ducking renders; target attainment versus failed minimum delta; partial improvement and iteration; rejected candidate restoration including last accepted intermediate state; missing current evidence; invalid target aliases/guard aliases/duplicates/uncited evidence/old response variants; no-op; no-change/abstention; budgets; corrupted inputs; failed/uncertain execution; stored-check inconsistency; both controllers and inspection-only reopening without resend. Fixture numbers are not musical thresholds.

The existing verifier calculation/routing modules and all DSP/rendering algorithms are byte-identical to the accepted baseline. Codec source/omission allowlist, historical byte pins and the three previously accepted test-contract corrections are unchanged. Exact inventories and Decision outcome unions have only the explicit new record additions. Lint on src/tests/device, formatting of owned Python files and whitespace checks pass. No unrelated source, thesis chapter, device or scientific-case file was changed.

Remaining boundaries: no qualified P1 domain, new stereo/multi-masker method, autonomous narrow-resonance estimator, P3 action, native FL problem mode, calibrated criterion or perceptual validation is established. Problem criteria are explicit public tasks; their scientific justification and use of the public intake for final evaluation remain required. Summary consistency is not database authenticity or waveform reanalysis. No installation, paid call, FL/MIDI, private evaluator access, commit or push.


## Targeted review corrections — 14 December 2026

F01: the new bound criteria/assessment tags freeze exact target-to-progress/protection associations and preserve selected target IDs through assessment, acceptance, storage and report reconstruction. The numerical checker is reused; only the explicitly versioned problem-mode verdict composition changes. Each selected target must progress sufficiently or become newly satisfied. All guards remain mandatory. Multiple targets require explicit protection references; their configured values, not inferred musical tolerances, determine protection. Packet/prompt/response identities are now 16 / claude_problem_prompt@2 / decision_problem_response@2. Legacy stored records and global verification retain their meanings; current execution refuses an unbound legacy problem interface.

F02: reports validate exact frozen measurement definitions, recorded analysis and state bindings, previous/initial/candidate membership, proposal target selection, full validation records, uniqueness, candidate derivation and acceptance-chain retention. Legitimate inconclusive feedback-only closure is linked to its actual render and execution; failed executions without assessments remain supported.

F03: metadata regressions cover selected progress, new satisfaction below minimum delta, stagnation/regression despite unrelated improvement, multiple selected targets, explicit non-selected protection, unavailable evidence and invalid bindings. Provider-free synthetic runs cover simultaneous ATTEMPT/INITIAL guards, two accepted small steps, cumulative rejection of the third step, restoration of the accepted intermediate state and identical reopened reports. Cross-record tests cover state swaps, measurement changes, duplicate records, inconsistent validation/acceptance and changed selection.

Recovery: a create-only physical copy of 918 source/test/device/document files (excluding bytecode caches) and hashes was saved before edits in outputs/problem-verification-corrections-v001/before. The earlier accepted 1,011-file baseline remains separate and unchanged. Original-source reproduction confirms that unrelated progress was accepted and all three cross-wired state reports were previously accepted. Initial report tests had a fixture-construction error when changing a state shared by before/initial; they were corrected to use a second iteration with distinct baseline revisions before establishing the actual DID-NOT-RAISE failures.

The first integration selection found one genuine compatibility gap in the new report checks: an inconclusive path has feedback without a CorrectionAttempt. The implementation was corrected, retaining the existing test expectation. The final focused selection passed 794 tests in 92.29 seconds, exit 0; all 453 Python source/test/device hashes were unchanged. A disjoint historical coordinator/exploratory/admission/replay compatibility selection is recorded separately. No full-suite result is claimed for this correction package. ADR-076 remains Proposed for independent review.


### Final correction-package checks

The disjoint historical coordinator/exploratory/admission/replay compatibility selection passed **1,205 tests in 67.07 seconds**, exit 0. Together the two disjoint selections cover 1,999 tests; neither is a full suite. Both runs retained identical hashes across all 453 Python files under src/tests/device. Commands and full outputs are retained verbatim in final-command.json/final-focused.txt and compatibility-command.json/compatibility.txt. Ruff check and format-check passed for all 13 affected Python files; git diff --check passed (Git emitted existing line-ending normalization warnings). The codec and its omission allowlist are byte-identical to the pre-correction snapshot.

There are 28 added regression cases (17 metadata/contract, 10 report binding, one real synthetic cumulative run). The existing 32 problem-mode cases now explicitly select the new bound contract; their numerical expectations remain unchanged. A dedicated legacy control retains the old global semantics, while existing historical byte/serialization and exploratory tests pass in the compatibility selections. New associations are represented by distinct record tags; no historical stored field/default or pin was relaxed.

Ready for independent targeted review, not self-approved ADR acceptance. No automatic full-suite run or commit.


## Project Owner acceptance - 14 December 2026

**Accepted engineering baseline increment.** The final independent targeted review closed F01, F02 and F03; the Project Owner formally accepted ADR-076 with its documented non-blocking limitations. Earlier Proposed/review-pending status statements above are historical checkpoints superseded by this acceptance. Current execution uses the bound packet-16 / claude_problem_prompt@2 / decision_problem_response@2 contract. The original packet-15 contract remains historical and is not silently reinterpreted.

Accepted evidence: 794 focused tests passed; 1,205 disjoint historical compatibility tests passed; 28 additional regression cases; 453 current Python hashes, 918 pre-edit recovery hashes and 940 receipt hashes independently verified. Historical codec and omission allowlist are preserved. No new test or full-suite run accompanied documentation closure.

Recovery: the accepted Python implementation is physically copied in outputs/adr-076-accepted-20261214-v001/accepted-source, with accepted-source-hashes.json. The prior correction receipts (including their pre-edit recovery snapshot) are copied unchanged in verification-evidence. Current acceptance documents and inventories are preserved alongside them. This is a local recoverable checkpoint, not a commit or an off-machine backup.

Preservation guarantees cover configured guards only. Historical problem-mode replay needs preserved source. Reporting establishes scalar/cross-record consistency rather than database authenticity, waveform reanalysis or perceptual success. Scientific criteria, autonomous discovery and native DAW problem-mode execution remain separate; no P1/P2/P3 scientific qualification is claimed. The engineering package is closed.
