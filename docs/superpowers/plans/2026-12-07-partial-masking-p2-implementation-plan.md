# Partial masking reporting — P2 implementation plan (draft for Codex review)

Date: 7 December 2026. Status: draft plan, reviewed 7 December 2026: D1–D6 approved; B7 timing, integer-count validation and reporting wording amended after review. It changes no code and authorizes no provider call, MIDI, rendering, installation, dataset preparation, private-reference access or commit.

Baseline: d18e36d plus the reviewed, uncommitted P1 implementation (ADR-059, Proposed, including the two verifier error-handling fixes) plus other contributors' uncommitted work. Keep P1 as it is. Leave thesis chapters 05–08, existing experiment files and the other uncommitted documents untouched.

Inputs: `2026-12-07-partial-masking-feedback-implementation-brief.md` (P2 section), checked against the current drivers and decision-agent code.

## 1. What the code does today (facts P2 relies on)

**Run file (`drivers/daw_runtime.py`)**
- `RUN_SCHEMAS = (1, 2, 3, 4, 5)`.
- `load_run_config` validates the envelope keys per schema: 4 and 5 take `diagnosis_mode`, and schema 5 requires the exact type `ExploratoryFeedbackCriteria`.
- Run-file `definitions` must use the level analyzer. P1 metrics are never declared in the run file; `DawAgentRuntime.create` derives them.
- `DawRunConfig.request_factory(...)` returns `factory(plan, diagnostics)`. That calls `_request`, which appends the supplied definitions to `AnalysisSpec.metric_ids` and `RunRequest.analysis_definitions` only, never to conditions.

**Create (`drivers/agent_runtime.py`)**
- `create` builds one `ExperimentalMaskingDiagnosisJob` per prepared job, using exactly `EXPERIMENTAL_DIAGNOSIS_METRICS`.
- It passes `diagnostics` to the factory and checks that every diagnosis definition is present in the request. No other check limits which P1 definitions a request may carry. `_preflight` checks only that analyzers are P1 or level.

**Reopen**
- `reopen` takes the stored `RunRequest` from the journal's first event.
- It rebuilds the binding, settings and provider identity from that request and refuses any drift.
- It never reads the run file. `daw continue` already follows the stored request.

**Measurement and diagnosis**
- `core/loop/observation.py` measures every `analysis_definitions` entry for each state.
- `AnalysisRouter` sends the P1 definitions to the masking analyzer in one request, so P1 already writes schema-5 evidence for those groups.
- Diagnosis binds only its three metrics. Extra observations do not change its report (pinned in P1).

**Coverage context**
- `_coverage(policy)` builds one `MaskingCoverageContext` or `HypothesisCoverageContext` per run.
- That one context goes to `ClaudeDecisionMaker`, the parser's `_require_binding` and `ConfiguredDecisionEvidenceSource`, which re-projects stored packets on reopen and requires byte equality.
- `mapping_sha256(context)` hashes only `bands` and `fft_size`.

**Packet (`decision_agent/request.py`)**
- `project_decision_input` puts every `situation.observations` entry into `observations`, with run-scoped `obs-` aliases.
- `response_schema_for` restricts `evidence_refs` to exactly those current aliases. Any new current observation is therefore already projected and citable, with no response change.
- The packet version is chosen as: `@7` iff the criteria are `ExploratoryFeedbackCriteria`, else `@6`. The `SEMANTICS` module constant is embedded in every packet. Adding text to it would change the bytes of every `@6` and `@7` packet.
- `SEMANTICS["diagnosis_coverage"]` already says "a value close to a minimum is not partial evidence".
- Pins exist: the ordinary request SHA-256 (ADR-058) and the `@7` request hash in `tests/unit/test_feedback_runtime.py`.

**History**
- `core/loop/feedback.py` keeps only cited observations as historical observations. A cited partial observation can appear in history as a `hob-` alias, labelled non-current, as any cited observation already does.

## 2. Scope of P2

Make P1's six supplemental observations available to an owned DAW run that explicitly selects them, and describe them truthfully in a new packet version.

Out of scope:
- Prompt text (stays `@7`), the response schema (`@4`), parser rules and response options.
- Diagnosis records and rules, admission, budgets, guards, verification and recovery.
- Device, protocol and profile code; calibration; thresholds.
- Live calls; any new step size or coverage cutoff.

## 3. Design

### 3.1 Run-file selection (schema 6)

- Add `RUN_SCHEMAS = (1, 2, 3, 4, 5, 6)`.
- Schema-6 keys are `_TOP + ("diagnosis_mode", "masking_reporting")`.
- `masking_reporting` must be the exact string `"partial_completion_v1"`. There is no default, no list and no other value.
- Schema 6 requires the exact type `ExploratoryFeedbackCriteria` (the schema-5 rule) and refuses `objective_approvals`.
- Schemas 1–5 refuse `masking_reporting` with an explicit message naming schema 6, checked before the generic envelope check so the message is specific.
- `DawRunConfig` gains one driver-local field, `masking_reporting: str | None = None`.
- No tool-configuration, profile, journal or CLI option changes.

### 3.2 Supplemental definitions at create

- Add `DawAgentRuntime.create(..., masking_reporting: str | None = None)`.
  - Anything other than `None` or `"partial_completion_v1"` is a `ValueError` raised before preparation, so no directory is created.
  - Incompatible criteria (anything but `ExploratoryFeedbackCriteria`) are known only after the request factory has run, which is after preparation created its folders. They are refused there with a `ValueError`, before any provider or MIDI transport is constructed. Normal preparation artifacts are kept as for any other refusal after preparation; no cleanup step or factory redesign is added (review correction, 7 December 2026).
  - `daw_commands.start` passes `run.masking_reporting`.
- Add one driver helper, `_partial_definitions(job: ExperimentalMaskingDiagnosisJob)`. It derives six definitions from the job's first diagnosis definition with `dataclasses.replace`: same scope, specification, P1 analyzer, alignment and ordered sources. Only the metric and unit change, taken from `P1_PARTIAL_METRICS`.
- With the option set, `create` passes `diagnostics + supplemental` to the existing factory. The factory signature and `daw_runtime._request` stay the same; only the docstring wording changes from "diagnosis jobs" to "analysis jobs". The existing create check is extended so every supplemental definition must also appear in the request.
- Each `ExperimentalMaskingDiagnosisJob` keeps its three definitions. The policy, method, binding and runtime settings are byte-identical to a run without reporting (pinned).

### 3.3 Freezing and recovering the selection

The stored `RunRequest.analysis_definitions` is the only record of the selection. There is no binding field, runtime-settings key or registry.

Add one driver function, `partial_reporting_of(request, policy) -> VersionRef | None`:
- It collects every P1 definition whose metric is in `P1_PARTIAL_METRICS`.
- No such definition → `None` (legacy).
- Exactly the six expected definitions for every job of the frozen policy (`source_policy` for hypothesis runs), and no other partial definition → `P1_PARTIAL_COMPLETION_REPORT`.
- Anything else (a subset, a wrong unit, specification, alignment or sources, a scope from another pair, an extra direction) → `RuntimeRefusal("stored supplemental partial-masking definitions are incomplete or mismatched")`. At create, the same function runs on the newly built request and its result must equal the selection, otherwise `ValueError`.

`create` and `reopen` both call it. The result goes into the coverage context (3.4) before any provider or MIDI transport is constructed. Reopen never reads the run file, so deleting or changing the file after creation has no effect.

### 3.4 Coverage-context option

- `MaskingCoverageContext` gains `partial_report: VersionRef | None = None`. `__post_init__` accepts only `None` or `P1_PARTIAL_COMPLETION_REPORT`. `HypothesisCoverageContext` inherits it.
- `_coverage(policy, partial_report)` passes it through.
- `mapping_sha256` is unchanged and still covers only `bands` and `fft_size`, so the hypothesis binding's mapping digest keeps its meaning.
- `ConfiguredDecisionEvidenceSource` needs no change. A wrong option at reopen makes the re-projected stored packets differ in bytes, and that is already refused.

### 3.5 Packet @8

- **Version choice** (one helper used by both `project_decision_input` and `build_decision_packet`): `@8` iff `coverage is not None and coverage.partial_report is not None`. Otherwise the current `@7`/`@6` rule applies unchanged.
- Because 3.6 allows reporting only with `ExploratoryFeedbackCriteria`, `@8` is exactly the `@7` payload plus one `partial_completion_report` section. It keeps `exploratory_feedback`.
- No `SEMANTICS` change. All new meaning text sits inside the `@8` section, so `@6` and `@7` bytes cannot change.

Section, built by a pure function in `decision_agent/coverage.py` from the context's policy jobs and the Situation's current observations:

```json
"partial_completion_report": {
  "method": ["p1.experimental.partial_completion", "1"],
  "meaning": {
    "denominator": "...frozen tested cells N of the run's initial state; never a new or current-valid denominator",
    "unknown": "...cells outside the current measurement domain; unknown is neither safe nor zero",
    "range": "...every binary completion of the unknown cells lies in [known_robust, maximum_possible]; not confidence, probability or audibility",
    "relation_to_diagnosis": "...a separate supplemental measurement; diagnosis coverage, candidates and the legacy aggregate are unchanged and may remain unavailable; the rule's minimum fraction is not applied to this range",
    "use": "Supplemental descriptive report. It does not diagnose a fault or grant permission, but may inform exploratory judgement under the existing controls.",
    "not_a_target": "...neither a decrease nor availability establishes a desired balance, direction or correction size"
  },
  "directions": [
    {
      "direction": {"masker": "trk-…", "target": "trk-…"},
      "scope": { "...": "_scope(...)" },
      "classification": "complete | partial | uninformative | no_support",
      "frozen_cells": {"value": N, "evidence": "obs-…"},
      "valid_cells": {"value": v, "evidence": "obs-…"},
      "unknown_cells": {"value": u, "evidence": "obs-…"},
      "known_robust_cells": {"value": k, "evidence": "obs-…"},
      "maximum_possible_robust_cells": {"value": k+u, "evidence": "obs-…"},
      "robust_fraction_lower": {"value": k/N, "evidence": "obs-…"} or {"unavailable": true, "evidence": "obs-…"},
      "robust_fraction_upper": {"... same as lower": "..."}
    }
  ]
}
```

- Directions are sorted by `(masker alias, target alias, scope)`. Each `evidence` value is the exact current-observation alias that the same packet lists in `observations`. N comes from the existing `p1.experimental.support_cells@1` observation.
- Classification:
  - `no_support` when N = 0;
  - `uninformative` when v = 0 and N > 0;
  - `complete` when u = 0;
  - otherwise `partial`.
  - These are labels only. They do not change `DiagnosisCoverage.status`.
- Consistency checks raise `ValueError` while the packet is built, so before any provider call:
  - exactly one current observation per (metric, scope) for all seven metrics of every job;
  - analyzer P1 and the specification equal to the policy plan's;
  - values are `MeasuredScalar` with the declared units, apart from fractions that are `Unavailable` only when N = 0;
  - every count (N, v, u, k, maximum) is a nonnegative integer value; a fractional or negative count is refused. The equations below alone would admit fractional counts (review correction, 7 December 2026);
  - N equals the job's frozen `cell_count`;
  - `v + u = N`, `0 ≤ k ≤ v` and `maximum = k + u`;
  - fractions equal `k/N` and `(k+u)/N` exactly, as computed by the analyzer.

  The packet copies the recorded values and never recomputes them from text. No reason strings are sent; unavailable reasons stay withheld as they are today.
- The reverse case is also refused: partial-metric current observations without the context option are a `ValueError` (decision D4).

### 3.6 Combinations

- **Diagnosis modes:** screened and hypothesis runs both support reporting; the context option works for either.
- **Criteria:** the library keyword with criteria other than `ExploratoryFeedbackCriteria` is refused in `create` with a `ValueError` (decision D2). Schema 6 can only express feedback runs, so the run file and the library agree.

### 3.7 Operator output

- `daw start` and `daw status` show `"masking_reporting": "partial_completion_v1"` and a one-line meaning ("Supplemental descriptive report. It does not diagnose a fault or grant permission, but may inform exploratory judgement under the existing controls."), and the packet section keeps the warning that the range establishes no desired balance, direction or correction size. The value is derived from the stored request by `partial_reporting_of`, never from the run file.
- Status keeps its existing unverified-evidence classification and exit codes.

## 4. Files

| File | Change |
| --- | --- |
| `drivers/daw_runtime.py` | Schema 6, `masking_reporting` validation and refusal in schemas 1–5, `DawRunConfig.masking_reporting`, factory docstring wording |
| `drivers/agent_runtime.py` | `create` keyword and validation, `_partial_definitions`, `partial_reporting_of`, `_coverage(policy, partial_report)` at create and reopen |
| `drivers/daw_commands.py` | Pass the selection through; one status/start label derived from the stored request |
| `adapters/decision_agent/coverage.py` | Context option field and the pure `partial_completion_report` section builder with its consistency checks |
| `adapters/decision_agent/request.py` | Version helper (`@8`), section insertion, module docstring |
| `tests/architecture/test_adapters.py` | `decision_agent.coverage` edge gains `masking_measurement` and `observation` records (dated comment) |
| `tests/unit/test_partial_reporting_config.py` (new) | Run-file schema cases |
| `tests/unit/test_partial_reporting_packet.py` (new) | Packet `@8` and parser cases on synthetic Situations |
| `tests/unit/test_partial_reporting_runtime.py` (new) | Owned-runtime cases with labelled FL/provider doubles and synthetic exports |
| `docs/decisions/0060-partial-masking-run-selection-and-packet.md` (Proposed), index, research log (append), brief outcome section (append) | Docs |

Expected **unchanged** (each confirmed by tests, not edited):
- `drivers/decision_evidence.py`;
- `decision_agent/response.py`, `claude.py`, `prompt.py`;
- all `core` packages;
- P1 adapters.

The brief lists `decision_evidence.py` and `response.py`. A code change there is needed only if a test shows the re-projection does not already bind the option (3.4).

## 5. Tests first (each with the failure it should expose before implementation)

### A. Configuration (`test_partial_reporting_config.py`)
1. A schema-6 run file with `masking_reporting: "partial_completion_v1"`, `diagnosis_mode` and `ExploratoryFeedbackCriteria` loads, and `run.masking_reporting` is set. Before: `ConfigError` "schema: must be one of (1, …, 5)".
2. Schema 6 refuses:
   - a missing key;
   - another value (`"partial_completion_v2"`, `true`, a list);
   - `ExploratoryCriteria` or ordinary criteria;
   - `objective_approvals`;
   - a missing `diagnosis_mode`.

   Each is a `ConfigError` naming the key path, raised before any FL or provider factory is called (the factories are spies that fail the test).
3. Schemas 1–5 with `masking_reporting` are refused with the explicit "requires schema 6" message. Before: only the generic envelope message, so the test fails on the message.
4. Control, passing now: existing schema 1–5 fixtures load exactly as before. `DawRunConfig.masking_reporting is None`.

### B. Assembly and reopen (`test_partial_reporting_runtime.py`, doubles only)
5. Create with the selection:
   - `request.analysis_definitions` = the pre-P2 definitions + six per prepared job, in job order;
   - every policy job still has exactly the three `EXPERIMENTAL_DIAGNOSIS_METRICS`;
   - binding type, `runtime_settings` bytes, `mapping_sha256` and the policy are equal to a create without the selection.

   Before: `TypeError` for the unknown keyword.
6. Control: a create without the keyword gives a request whose record encoding equals a pin captured on the pre-P2 tree (screened and hypothesis modes, schemas 4 and 5).
7. An invalid keyword value is a `ValueError` and no runtime directory exists afterwards. The keyword with `ExploratoryCriteria` is a `ValueError` raised before any provider or MIDI transport is constructed (spy factories); preparation artifacts may remain, as for other refusals after preparation.
8. `partial_reporting_of` on crafted requests (pure, no stores):
   - none → `None`;
   - complete → the report identity;
   - five of six, a wrong unit, a wrong specification, a cross-pair scope, an extra direction or duplicates → `RuntimeRefusal`.
9. Reopen after the run file is deleted, and again after it is rewritten as schema 5: the coverage option is restored, the stored packets re-project and verify, and `continue` proceeds.
10. Reopen of a reporting run with a tampered schema-5 evidence file is refused by `verify_run` before any provider or MIDI transport is constructed (spies).

### C. Packet (`test_partial_reporting_packet.py`, synthetic Situations from existing packet support helpers)
11. Controls, passing now: the existing ordinary `@6` request hash and the feedback `@7` request hash are unchanged; `SEMANTICS` bytes are unchanged (pin its SHA-256 before edits).
12. A context with the option and a feedback Situation carrying all seven metrics per job:
    - schema `@8`;
    - `exploratory_feedback` present;
    - one section direction per job with values copied from the observations;
    - every `evidence` alias is in `observations` and in the response-schema evidence enum.

    Before: the context has no `partial_report` field.
13. Classification labels `complete`, `partial`, `uninformative` and `no_support` (fractions `{"unavailable": true}`). The coverage status and `assessment` are byte-identical to the same Situation without the section.
14. The builder raises `ValueError`, and no packet is produced, for:
    - a missing metric;
    - a duplicate observation;
    - a cross-pair or other-interval scope;
    - a wrong specification or analyzer;
    - N ≠ frozen `cell_count`;
    - v + u ≠ N;
    - k > v;
    - fractions not equal to k/N or (k+u)/N;
    - an `Unavailable` count;
    - a fractional count (for example v = 2.5 with u adjusted so v + u = N);
    - a negative count;
    - partial observations present without the option (D4).
15. Parser: a response citing a partial alias parses with the same context. Parsing the same packet with a context lacking the option fails the existing binding check ("packet schema label differs" or a payload mismatch).
16. Prompt `@7` and response schema `@4` identities, and the provider-side schema document for a `@7` packet, are unchanged.

### D. Runtime behavior with synthetic exports (`test_partial_reporting_runtime.py`)
17. Schema-6 run, screened and hypothesis modes:
    - the initial packet is `@8` and `complete`;
    - after a scripted exploratory cut whose synthetic export drops part of the masker below the energy screen, the next packet shows `partial` with u > 0 while the legacy robust/run observations are `Unavailable`;
    - aliases are fresh for the new revision, and no previous-revision observation appears in the section.
18. Scripted `no_change`, `abstain` and an unchanged-gain no-op end the run exactly as in a feedback run without reporting (same terminal codes). A guard rejection still recovers and stops without another provider call.
19. Diagnosis reports and `decision_options` are identical between a reporting run and the same scripted run without reporting, at every decision call.
20. Close, reopen and continue cycle: fresh observations after the second export, the evidence replay passes, and the audit and packet hashes re-project.

Scripted decisions demonstrate contract behavior only. No test asserts that a model must cut, boost or reach any amount.

**Deliberate faults after green** (each reverted, with file hashes checked):
- (a) choosing the version without the option, i.e. by observation presence only → C12/C14 fail;
- (b) N taken from the valid count → C14 fails;
- (c) reopen deriving the selection from the run file → B9 fails;
- (d) `SEMANTICS` text added → C11 fails;
- (e) a subset of definitions accepted silently → B8 fails.

## 6. Implementation order

1. **Baseline.**
   - `git status --short` snapshot.
   - The focused suites must be green: P1 set; `test_feedback_runtime`, `test_daw_run_config`, `test_decision_packet`, `test_decision_response_parser`, `test_agent_runtime`, `test_hypothesis_runtime`, `test_daw_cli_*`, `test_r5a_decision_evidence`; `tests/architecture`.
   - Capture pins on the unmodified tree: the `SEMANTICS` SHA-256, the create-request encodings from B6, and the existing `@6`/`@7` hashes, which are already pinned.
2. **Tests.** Write A–D and record failing-first output; controls A4, B6, C11 and C16 must pass.
3. **Packet layer.** `coverage.py` option and section builder, then `request.py` version helper and section. C goes green.
4. **Driver runtime.** `agent_runtime.py`: `_partial_definitions`, `partial_reporting_of`, the create keyword, the coverage option at create and reopen. B goes green.
5. **Run file and CLI.** `daw_runtime.py` schema 6; `daw_commands.py` pass-through and label. A and D go green.
6. **Faults and quality.** Deliberate faults, focused re-run, architecture, `ruff check` and `ruff format --check` on the changed files, `git diff --check`.
7. **Docs.** ADR-060 (Proposed; extends ADR-059, P2 scope), index line, research-log append, brief outcome section.
8. **One clean isolated full suite**, run in the background with the log and the start/end source hashes kept under a new study evaluation folder (`evaluation/partial-masking-p2-review-v001`). Named failures are kept; no rerun-until-green. Leave everything uncommitted.

Commands:

```powershell
uv run --no-sync pytest -q tests/unit/test_partial_reporting_config.py tests/unit/test_partial_reporting_packet.py tests/unit/test_partial_reporting_runtime.py tests/unit/test_partial_masking.py tests/unit/test_partial_masking_analysis.py tests/unit/test_feedback_runtime.py tests/unit/test_daw_run_config.py tests/unit/test_decision_packet.py tests/unit/test_decision_response_parser.py tests/unit/test_agent_runtime.py tests/unit/test_hypothesis_runtime.py tests/unit/test_r5a_decision_evidence.py tests/architecture
```

```powershell
uv run --no-sync ruff check <changed files>
```

```powershell
uv run --no-sync ruff format --check <changed files>
```

```powershell
uv run --no-sync pytest -q -p no:cacheprovider
```

The full suite is run once, at the end.

## 7. Challenges to the brief and decisions for Codex (recommendation first)

**Brief details that do not fit the code as written:**
1. **"Expected files" include `decision_evidence.py` and `response.py`.** Re-projection with the same context already binds the option and the `@8` label (`_require_binding` compares the schema label and the payload bytes). I expect no edit there; tests B10 and C15 prove it. An edit is added only if a test shows a gap.
2. **"Dynamic evidence aliases include the new observations."** This is already true for any current observation, through `observations` and `response_schema_for`. P2 adds no alias kind and no alias logic.
3. **Packet meaning text cannot go into `SEMANTICS`,** which is embedded in every `@6`/`@7` packet. It sits only in the `@8` section.
4. **Naming.** The section is called `partial_completion_report`, not "partial evidence", so the existing coverage sentence "a value close to a minimum is not partial evidence" stays true and unambiguous.
5. **"Unavailable provenance" label.** A provenance, geometry or source failure is an analysis failure that does not produce a Situation, so no packet can show it. Only `no_support` (N = 0) is reachable. A runtime test confirms the analysis-failure path ends the run without a packet; if it does not, I report back before adding a label.
6. **Factory parameter name.** "Diagnosis definitions" are not the only thing passed to the existing factory after P2. The signature is kept, and only the docstring wording changes, to avoid a parallel factory.

**Decisions:**
- **D1, where the selection is frozen.** Only in the stored `analysis_definitions`, recovered by `partial_reporting_of` at create and reopen. Alternatives (a binding subtype, a runtime-settings key) store the same fact twice. Recommendation: definitions only.
- **D2, reporting with criteria other than feedback.** Refuse it in `create` for P2, so `@8` has one meaning: `@7` plus the section. Widening it later is additive, with its own packet decision. The brief's "both diagnosis modes" requirement is met, because diagnosis mode is independent of criteria.
- **D3, packet version source.** The context option, not observation presence, so a missing observation is an error instead of a silent `@7`.
- **D4, partial observations without the option.** Refuse while building the packet, so partial values never reach a provider without their stated meaning. This is a projection-consistency check, not an action restriction.
- **D5, operator label.** Add the one `masking_reporting` line to start/status, derived from the stored request. Alternative: none (smaller, but the operator cannot see the mode).
- **D6, ADR.** A new ADR-060 (Proposed) for the run-file schema, the selection rule and packet `@8`, rather than amending Proposed ADR-059.

**Limits to keep visible:**
- Packet size grows by six observations per direction plus the section. `max_request_bytes` stays as configured. An oversize packet is refused (`DecisionPacketTooLarge`), never truncated; no limit is changed.
- The `propose_exploratory_action` availability rule ("an available current observation") may now be met through partial observations. Level observations already meet it in owned runs, so no behavior change is expected; D-case 19 pins this.
- The partial range is not a balance detector, confidence or perceptual bound. HT02 remains a frozen negative development case. No study run, provider call or relabelled replay is part of P2.
