# Research log
## 2026-10-14
- Repository starter created.
- M0 descriptive analysis only; masking metric pending literature and calibration.

## 2026-10-14 — repository preparation
- Named project `autonomous-mixing-agent`; Python import package remains `mixing_agent`.
- Adopted uv conventions and prepared structured documentation for Claude collaboration.
- Existing analyzer behavior remains unchanged; uv lock resolution and tests on a freshly synced uv environment still need local verification.

## 2026-10-14 — environment and M0 workflow verification
- Follows up the open item from the previous entry: `uv lock` resolved 31 packages (including the optional `agent` extra, which is locked but not installed by default); `uv sync --group dev` installed 14 packages on CPython 3.11.17; `uv lock --check` and `uv sync --locked` pass. uv 0.13.1 was run from a temporary virtual environment because uv is not yet installed on the development machine's PATH.
- Test suite before changes: 5 passed. After adding loader and CLI tests: 17 passed. `ruff check .` clean with the project-pinned rule set.
- Synthetic stems regenerated with `scripts/generate_test_audio.py`; the CLI report is identical to the previously stored `results/analysis.json` (same SHA-256 input hashes and feature values), so the synthetic generator and analysis are deterministic on this machine.
- Observed values on synthetic stems (descriptive only, no perceptual meaning): kick RMS −18.66 dBFS / peak −3.33 dBFS; bass RMS −19.25 dBFS / peak −14.90 dBFS; temporal coactivity fraction 0.164.
- Invalid-input checks previously surfaced as Python tracebacks (missing file reported only as "System error"). The CLI now reports validation errors as one-line messages with exit code 2; mismatch messages include the offending sample rates / frame counts. Analysis results are unchanged.
- The project directory is not yet a Git repository; no commit has been made.

## 2026-10-15 — naming migration to `autonomous-mixing-system`
- Supersedes the naming note of the 2026-10-14 "repository preparation" entry; see ADR-005. Import package renamed `mixing_agent` → `autonomous_mixing`, CLI `mixing-agent` → `autonomous-mixing`, distribution `autonomous-mixing-agent` → `autonomous-mixing-system`. Module contents unchanged apart from the CLI program name.
- Verification (uv 0.13.1, again from a temporary virtual environment; CPython 3.11.17): `uv sync --group dev` replaced the editable install; `uv lock --check` passes (lockfile changed only in the project name); 17 tests pass; `ruff check .` clean; `mixing_agent` is no longer importable; the `autonomous-mixing` entry point resolves to `autonomous_mixing.cli:main`.
- Regenerated synthetic stems and the CLI report are byte-identical to those from before the migration (same SHA-256), so analysis behavior is unchanged.
- GitHub repository renamed to `arutepsu/autonomous-mixing-system` and `origin` updated; `git ls-remote origin` succeeds. The local working directory is renamed separately by the owner.

## 2026-10-15 — research-first development policy; migration re-validation
- Owner policy correction recorded as ADR-006. Correction to the previous entry: regenerating the synthetic stems and re-running the CLI on them was a demo run, not a required validation step; it is not repeated here.
- The project `.venv` was stale after the working-directory rename: the editable install still pointed to `...\autonomous-mixing-agent\src` and console-script trampolines failed ("uv trampoline failed to canonicalize script path"), so imports and `pytest` failed. Fixed with `uv sync --group dev --locked --reinstall` (uv 0.13.1 from a temporary virtual environment; uv is still not on PATH).
- Validation after re-sync (CPython 3.11.17): `uv lock --check` passes (lockfile diff vs. last commit: project name only); all `autonomous_mixing` modules import; `mixing_agent` is not importable; distribution `autonomous-mixing-system` 0.1.0 registers `autonomous-mixing = autonomous_mixing.cli:main`; `autonomous-mixing --help` exits 0; 17 tests pass; `ruff check .` clean.
- Demo-asset review (nothing deleted): `scripts/generate_test_audio.py` (tracked) is not used by any test, as the tests synthesize their own signals; `data/synthetic/kick.wav`, `data/synthetic/bass.wav` and `results/analysis.json` are untracked, gitignored outputs of earlier demo runs. Disposition pending owner approval (see `architecture.md` open questions).
- Known ADR-006 deviations in M0 code, retained unchanged: kick/bass-named inputs (CLI, `analyze_pair`, report keys) and hardcoded 30–200 Hz band and 10 % activity threshold.

## 2026-10-15 — documentation restructured into topic folders
- Implemented ADR-007: `docs/` now has `decisions/` (one file per ADR plus index), `architecture/overview.md`, `research/` and `project/`. Files were moved with `git mv`; ADR-001 to ADR-006 were copied verbatim from `decisions.md` (heading level only). Paths in earlier entries of this log refer to the previous flat layout.
- Links in `README.md`, `CLAUDE.md` and the living documents were updated; all relative Markdown links were checked to resolve. No code or behavior changed.

## 2026-10-15 — Requirements Specification v1.0
- Researcher approved the consolidated Requirements Specification v1.0 (`docs/project/requirements.md`), replacing the unapproved v1 draft. Requirements are stated technology-neutrally; no architectural alternative (state representation, class structure, orchestration framework) was decided.
- Main changes: multitrack project input (FR-01); compatibility and alignment required, with the resampling/alignment policy left open (FR-02, D3); uncertainty representable without assuming calibrated confidence (FR-05, D11); action types and bounds deferred (FR-08, D5); per-family depth for P1–P3 (FR-13); new comparison, evaluation, provenance and safety requirements (FR-15 to FR-18, QR-07, QR-08, SR-01 to SR-09, OP-01 to OP-05). SR-01 requires each comparison to name its independent variables and document confounders; equal action budgets alone are not treated as sufficient.
- Corrected the overstated M0 status (WAVEX/RF64 were marked "tested" without a test). Under the v1.0 wording the M0 exit criteria are not met (multitrack input, full configuration recording and numeric feature tests are missing).
- Thesis title corrected to "Autonomous Detection and Correction of Mixing Problems Using an AI Agent" in `README.md` and `project-scope.md`.
- Scope clarified: P1, P2 and P3 remain planned research targets; P1 end-to-end is the contingency minimum, not a decision to abandon P2/P3 (`project-scope.md`, roadmap priority 3).
- ADR-008 clarifies ADR-006 point 6: controlled defect injection into real stems is permitted; artificially generated music is not evaluation data.
- Documentation only; no code, tests or audio changed.

## 2026-10-15 — development agent team aligned with the offline WAV baseline
- Added five development-assistant role definitions (mixing-coordinator, mixing-engineer, mixing-dsp, mixing-evaluator, thesis-supporter) for Claude Code (`.claude/agents/`) and Codex (`.codex/agents/`), plus `agent-team/PROJECT_BRIEF.md` and `agent-team/README.md`. They are assistants for thesis development, not part of the runtime system (ADR-004 unaffected).
- The prepared configuration followed the Source of Truth document v0.1, which proposes an FL Studio prototype with an early FL Studio feasibility milestone and conflicts with ADR-001, `requirements.md` (FR-14 withdrawn) and `project-scope.md`. Owner resolved this on 2026-10-15; recorded as ADR-009: the offline Python/WAV workflow is the implementation baseline, and FL Studio integration is deferred and optional. ADR-001 and the reference documents are unchanged.
- Remaining differences between the document and the repository stay open and are listed in `agent-team/PROJECT_BRIEF.md`: hypotheses (context sensitivity, abstention), comparison design versus B0–B3 (D7), context-priority cases, P2/P3 depth, a hidden-reference requirement not yet stated in `requirements.md`, and milestone numbering.
- Verification: structural checks of all ten definitions passed (required fields; matching Claude/Codex text). Runtime discovery by either client has not been confirmed. Configuration only; no code, tests or audio changed.

## 2026-10-15 — hidden-reference boundary documented; brief references restored
- Recorded the hidden-reference boundary as ADR-010 and requirement SR-10 (requirements v1.1) at the owner's instruction. Original reference audio and defect-injection ground truth are unavailable to every controller, its decision inputs and runtime validation; they are stored separately and joined with run records only after execution. The ordinary action history remains runtime information.
- Correction to the earlier requirements wording: FR-18 had propagated defect-injection parameters into run records; it now keeps them out and links them only by identifiers. FR-12, the system-context inputs/outputs, `dataset-plan.md` (leakage prevention), `architecture/overview.md` (target pipeline), `agent-team/PROJECT_BRIEF.md` and the mixing-evaluator role (Claude and Codex) were aligned. ADR-008 is refined, not edited (index status updated); the hidden-reference item ADR-009 listed as open is closed.
- `agent-team/PROJECT_BRIEF.md`: the three reference-document paths, which had been removed, were restored after verifying the files exist at their original locations; no repository copies exist.
- Documentation and configuration only; no code, tests or audio changed. Other Source of Truth conflicts remain open.

## 2026-10-19 — domain foundation records (replacement Task 1)
- Added `autonomous_mixing.domain` (values, project, context, observation): immutable, standard-library-only records with construction-time invariants, following the owner-approved mixing-core design and its repository adaptation (replacement Task 1). Proposed as ADR-011. Groundwork for FR-01/02, FR-03/04, FR-11, FR-12, QR-03/08 only; no requirement status changed. M0 code, CLI, report schema and existing tests unchanged; the new types are not integrated into M0.
- Test-first: `tests/unit/test_domain_foundation.py` failed at collection before implementation (module absent). The first green run exposed two faulty test helpers that substituted defaults for empty/`None` inputs; after fixing them, 98 tests passed. A manual mutation check (disabling the bool/non-finite rejection, and separately the scope-coverage check) made the focused tests fail; the files were restored byte-identically.
- Verification (CPython 3.11.17, pytest 9.1.1, ruff 0.17.0): baseline before changes was 17 passed, `ruff check .` clean, `--help` exit 0, `uv lock --check` passes; after changes, 115 passed, `ruff check .` clean, scoped `ruff format --check` clean, `--help` exit 0, `import autonomous_mixing.domain` succeeds.
- Tooling note: uv is still not on PATH; uv 0.13.1 (matching `.venv/pyvenv.cfg`) was run from a temporary virtual environment outside the repository, with `uv run --locked`. No dependency changes.

## 2026-10-20 — domain foundation milestone (Tasks 1–2D) and provenance correction
- Completed the dependency-free domain layer `autonomous_mixing.domain` in reviewed steps: project, context and observation records (Task 1, ADR-011); typed action proposals and single-outcome decisions (2A, ADR-012); validation criteria and result records (2B, ADR-013); run configuration, lifecycle and budget records (2C, ADR-014); correction attempts, artifact checkpoints and execution/rollback receipts (2D, ADR-015). All ADRs remain Proposed. Owner-requested corrections during review: dependency-boundary checker resolves relative imports (Task 1); ATTEMPT acceptance requires passing guards and either SATISFIED targets or UNMET targets with passing improvements (2B); run-scope band must not exceed render Nyquist (2C); embedded attempt validation must be ATTEMPT mode (2D).
- Milestone review findings: (1) checkpoints required every member artifact's production revision to equal the checkpoint revision, so a later state could not retain unchanged artifacts without retagging provenance; (2) integers beyond the float range raised OverflowError instead of ValueError, including in derived artifact end times and Nyquist values; (3) a candidate artifact could reuse a checkpoint artifact ID.
- Corrections (owner-approved 2026-10-20): provenance (`AudioArtifact.revision`) is separated from state membership (`ArtifactCheckpoint`); `ExecutionReceipt` carries explicit `superseded_artifact_ids`; `derive_candidate_checkpoint` builds candidate membership without accepting it; candidate IDs must not reuse before-state IDs; `validate_observation_sources` requires an explicit checkpoint and identical recorded metadata; overflow becomes ValueError at construction. Replacement is never inferred; dependency invalidation of derived artifacts is future execution-planning work. ADR-011 and ADR-015 amended before acceptance.
- Verification: see the milestone commit; tests use metadata fixtures and synthetic numbers only. No audio was generated or processed, and no requirement status changed. M0 code, CLI, dependencies and source audio unchanged.

## 2026-10-20 — Task 3A committed; domain reorganized into component packages
- Task 3A (application observation and decision contracts, ADR-016) committed as `66f5fba` after re-verification (716 tests passing).
- Structural refactor following the owner-approved design and migration plan, proposed as ADR-017: the flat domain modules became eight component packages (`shared`, `project`, `context`, `observation`, `action`, `decision`, `validation`, `run`) with explicit interfaces and an acyclic dependency matrix. `ArtifactCheckpoint` moved from the former `execution` module to `project`; receipts, rollback and candidate derivation to `action`. Definitions were copied verbatim from the original sources; the root exports and the `values`/`execution` modules remain compatibility re-exports of the same objects.
- Evidence of behavior preservation: a before/after dump of all 76 root exports and 83 public objects (dataclass fields, defaults, bases, methods, enum members and values, function signatures) is identical apart from module paths; identity tests confirm legacy, root and component imports name the same objects. Test-only architecture checks enforce the matrix, public-interface access and compatibility exceptions; injected violations were detected.
- No behavior, requirement status, dependency, M0 code or audio changed. Refactor left uncommitted for review.

## 2026-10-21 — fixed-input gain semantics and composite project state (ADR-019)
- Implemented the owner-approved processing-state specification and migration plan, proposed as ADR-019. `SetTrackGain` now means absolute additional gain relative to an explicitly fixed runtime input stem, never a delta on the latest output; a missing gain state never means 0 dB. New `domain.project` records `TrackGainState`, `ProjectProcessingState` and `ProjectState` pair settings with snapshot and audio membership; `domain.action.derive_candidate_project_state` assembles candidate states purely.
- Intentional contract changes: `CorrectionAttempt` uses `before_state` plus a `candidate_state` required exactly for CANDIDATE_READY execution (also when PENDING); `RollbackReceipt` records `restored_state`, and VERIFIED requires exact equality with the saved before state including its snapshot timestamp; analysis and decision requests carry one `state` instead of separate snapshot and checkpoint fields. Admission decisions and provenance checks are unchanged.
- Evidence is structural: gain sequences 0 → -3 → -3 → -6 → 0 are metadata transitions with distinct fixture outputs, not audio tests. No audio was generated, rendered or read, and no requirement status changed. M0 code, CLI, dependencies and source audio unchanged. Left uncommitted for review.

## 2026-10-21 — offline execution contracts and metadata preflight (ADR-020)
- Implemented the first stage of the owner-approved offline execution design and plan, proposed as ADR-020: a versioned `MixRecipe` (`SummingPolicy.SAMPLE_SUM`, ordered logical contributors) in `domain.project`; execution request records (`StemBinding`, `ExecutionWorkspace`, `CandidateIdentity`, `ExecutionRequest`); a pure `preflight_execution` returning `MetadataReady` with a `ProcessingPlan` or a typed `PreflightRejected`; the `AudioProcessor` Protocol; and structural checks of processor outputs and evidence.
- Preflight reruns admission and then checks workspace, candidate identity, full-recipe bindings, the selected full mix, explicit target gain state, compatible metadata and undeclared target-dependent outputs, in that order. The plan separates the fixed target input from already-rendered current stems, so non-target gains are never applied twice.
- Evidence is structural only: metadata fixtures and in-memory processor doubles. No DSP, file I/O, hashing, workspace allocation, locks, execution service or new dependency was added; `MetadataReady` proves no file integrity, alignment, current authorization or workspace safety. No requirement status changed. Left uncommitted for review.

## 2026-10-21 — pre-DSP audit corrections F1 and F5
- A read-only architecture review of `7313ffc` found that a correction record could claim a target gain change while the receipt replaced only the mix, leaving the old target stem as current audio. It still derived an ACCEPTED, reference-valid attempt (F1). It also found that a candidate state could reuse an earlier or production revision label (F5). Further findings F2 (acceptance evidence not tied to the candidate state), F3 (missing reproducibility settings), F4 (incomplete overwrite protection) and F6 (naming) remain open; the architecture overview records their owners.
- F1 correction: `validate_gain_execution` (action component) requires a gain receipt to supersede exactly the current artifacts that depend on the target, replaced one-for-one by kind and contributor set. Composite derivation and attempt reference validation both run it, so manually assembled candidates cannot bypass it. F5 correction: `ProjectState.known_revisions` and `ArtifactCheckpoint.known_revisions` support local revision-collision checks in preflight, derivation and attempt construction.
- Evidence: promoted audit reproductions plus regressions, and mutation checks of every new rule. Two initially undetected mutations (multiplicity, and baseline-only revision reuse at attempt construction) led to additional regressions. Metadata consistency only; no audio was processed. No fixture needed changing. Left uncommitted for review.

## 2026-10-21 — explicit processing specification (ADR-021)
- Implemented the owner-approved ProcessingSpec design, proposed as ADR-021. `domain.project.ProcessingSpec` records FLOAT64 calculation, the `10 ** (gain_db / 20)` gain rule on fixed inputs, recipe-sequential summation from a zero accumulator, level preservation (no clipping, normalization, limiting or automatic level correction) and 64-bit float WAV output. Every field is required, with no defaults.
- `ExecutionRequest`, `ProcessingPlan` and `ArtifactProcessingEvidence` gained a required `processing_spec`. Preflight carries the request's specification unchanged, and `validate_processed_candidate` requires each output's evidence to record a specification equal to the plan's as a complete value. Existing preflight outcomes and precedence are unchanged.
- This narrows audit finding F3 without closing it. Specification equality establishes recorded configuration consistency only: evidence is an adapter claim, and environment and code-version provenance and the adapter's subtype mapping are still required. No processing, audio or file operation was added. Left uncommitted for review.

## 2026-10-22 — in-memory gain and summation kernels (infrastructure.audio)
- Implemented `autonomous_mixing.infrastructure.audio` with `apply_absolute_gain` and `sum_stems`, the numerical rules of ADR-021's `ProcessingSpec` (FLOAT64, DB_AMPLITUDE, RECIPE_SEQUENTIAL, PRESERVE) on in-memory float64 `(frames, channels)` arrays. Gain uses `10 ** (gain_db / 20)` on the fixed input, requires a finite, strictly positive factor (subnormal allowed) and does not compound across calls. Summation adds each stem to a new zero accumulator in tuple order and checks finiteness after every addition, without reordering, compensation, normalization, clipping or limiting. Inputs are validated strictly (exact `np.ndarray`, native-endian float64, 1–2 channels, at least one frame, finite), never cast or mutated; outputs are newly allocated; the caller's NumPy error settings are restored. `gain_db` must be an exact built-in `int` or `float`.
- Evidence (independent review): 126 test cases in `tests/unit/test_audio_dsp.py` and the full suite of 1,218 tests passed; ruff lint and scoped formatting passed. The tests use synthetic numerical arrays; no perceptual or research-performance result follows from them, and no cross-platform bitwise identity is claimed.
- Limits: no WAV processing adapter, execution service or connected correction pipeline exists. Array immutability does not establish source-file protection. Audit findings F2 (acceptance evidence tied to the candidate state) and F4 (overwrite protection, workspace confinement) remain open; F3 is narrowed further but not closed (subtype mapping, actual evidence and environment provenance outstanding). Contributes to FR-08, FR-17, QR-01 and QR-02; no requirement status changed.
- Open: scalar normalization at the future adapter boundary is unresolved, because the domain's `require_finite` accepts `np.float64` and other `int`/`float` subclasses while the kernel accepts only exact built-in `int`/`float`. No test yet enforces the infrastructure package's own import boundary. Left uncommitted for review.

## 2026-10-22 — read-only WAV artifact verifier (infrastructure.audio.verification)
- Implemented `verify_wav_artifact(artifact, *, max_file_bytes, max_decoded_bytes) -> VerifiedAudio`. It checks one existing file against its `AudioArtifact` metadata.
  - It accepts only absolute local paths: relative, URI and UNC/network/device forms are rejected lexically.
  - It checks that the pathname and the opened handle are regular files, opens the file once and captures at most `max_file_bytes + 1` bytes in chunks of at most 1 MiB. The chunk size is an I/O buffer size, not a scientific threshold.
  - It compares the payload's SHA-256 with `content_hash` before decoding, then decodes the same captured bytes without reopening the path.
  - The container must be libsndfile WAV/WAVEX/RF64, detected from content rather than the file extension. Declared sample rate, channel count and frame count must match. The decoded-storage limit (frames × channels × 8 bytes) is checked before decoding.
  - It returns finite native float64 `(frames, channels)` samples, initially read-only, plus the detected container and subtype and the verified hash.
  - Expected failures raise `ArtifactVerificationError` (a `ValueError` subclass) with a `VerificationFailureCode`.
- Evidence (independent review): 87 test cases in `tests/unit/test_audio_verification.py` and 1,305 full-suite tests passed with no skips; ruff lint and scoped formatting passed. Tested on Windows with soundfile 0.14.0 (pinned in `uv.lock`) and libsndfile 1.2.2 (per the implementation report). The POSIX `IsADirectoryError` branch and real permission failures were not exercised on a real filesystem; permission failure was exercised only via a test double.
- Limits:
  - Only the captured payload's identity is established, not that the pathname is unchanged afterwards. A future processor must consume the verified samples or reverify what it reads.
  - There is no directory confinement, alias/symlink/reparse-point protection or race-free capture, and no guarantee on total process or decoder memory.
  - The read-only flag guards against accidental mutation only; it is not a security boundary.
  - No workspace allocator, WAV writer, processing adapter or connected execution pipeline exists. F2 and F4 remain open, and F3 is not closed.
  - No perceptual or research-performance result is established.
  - Contributes to QR-01, QR-02, QR-03, FR-02 and FR-17; no requirement status changed.
- Open: existing records use relative locations such as `outputs/{id}.wav`, which the verifier rejects. Their explicit resolution is unresolved and recorded under the overview's open questions. Left uncommitted for review.

## 2026-10-22 — application component packages and application/infrastructure import boundaries (ADR-022)
- Structural refactor only, implementing the owner-approved application/infrastructure component design (proposed as ADR-022). `autonomous_mixing.application` now consists of the components `shared`, `observation`, `decision`, `admission` and `execution`, each with an explicit interface. Every public definition moved unchanged (an AST comparison of all 43 moved definitions, including private helpers, against 218c3dc found no difference). The flat `application/admission.py` became the `application.admission` package at the same dotted path. The root and the legacy modules `contracts`, `results`, `execution_contracts`, `execution_preflight` and `ports` are re-export-only facades. `decision` received its own private copy of the unique-observation check (same check and messages) so that it does not depend on `observation`. `infrastructure.audio` (`dsp`, `verification`) was not changed.
- Tests: new `tests/unit/test_application_component_compatibility.py` (identity of all 36 public definitions at their canonical interface, owner module and every old path; root `__all__` unchanged including order; constructor, function and protocol signatures equal to the baseline) and `tests/unit/test_application_infrastructure_boundaries.py` (import checker with negative and positive fixtures for absolute, relative, from-package, aliased and look-alike forms; component matrix; facade contents; infrastructure source rules; acyclic component and module graphs; fresh-process imports in several orders and of every module alone). The new fixtures were written first and failed against a checker without the new rules (90 forbidden imports accepted, 4 permitted infrastructure imports rejected). Existing tests changed only in imports, two patch/inspection targets (`application.admission.admission`, `application.execution.preflight`) and file-discovery lists.
- Observed checks (Windows, existing uv environment): baseline at 218c3dc with a clean tree, 1,305 passed; after the refactor 1,498 passed, ruff lint passed, scoped formatting check passed (48 files), CLI help and `uv lock --check` passed. A separate signature comparison with the recorded baseline found 0 differences across 120 entries. The fresh-process import checks roughly double the suite's wall time (about 15 s).
- Limits: no behavior, requirement status or research claim changed. No location resolution, workspace allocation, WAV writing, adapter or orchestration was added. F2 and F4 remain open, and F3 is not closed. The infrastructure rules govern source imports only; they establish no runtime isolation, filesystem protection or adapter. The old modules no longer re-export names they merely imported (domain records, `dataclass`, the `results.T` type variable). Left uncommitted for review.
- Open: the allowed imports and filesystem dependencies of a future processing adapter, and when the compatibility facades can be removed.

## 2026-11-02 — read-only artifact-location resolution (ADR-023)
- Implemented the owner-approved design "Read-only artifact-location resolution", proposed as ADR-023. New component `infrastructure.filesystem` with these exports:
  - `ResolvedArtifactLocation`;
  - `LocationResolutionFailureCode`, with seven codes;
  - `LocationResolutionError`;
  - `resolve_artifact_location(artifact, *, root)`.
- Resolver behavior:
  - It resolves an artifact location against an explicit native absolute root without opening content. There is no current-directory fallback, URI decoding, or environment or tilde expansion.
  - It applies lexical rejections, including any `..` component.
  - It resolves the root and the candidate strictly, then checks canonical component-wise containment. Root equality is rejected; inside-root links and junctions are allowed and outside targets are rejected.
  - Failures are typed with a fixed precedence, and only narrow exceptions are mapped.
- The original `AudioArtifact` object and all its metadata are kept unchanged. A relative location stays relative.
- `verify_resolved_wav_artifact`:
  - It re-resolves the original artifact against the recorded `configured_root` and raises `STALE_RESOLUTION` on any exact-string difference before opening content.
  - It then uses the capture/hash/decode pipeline it shares with `verify_wav_artifact`.
  - `verify_wav_artifact` is unchanged, and the audio facade now has seven exports.
  - The earlier open question on relative artifact locations is answered in the overview.
- Implementation choices observed in code:
  - The URI pattern is reused from the verifier, so a POSIX relative name like `take:1.wav` is rejected.
  - Two leading separators are treated as UNC on all platforms.
  - Containment compares components exactly, so a Windows case-only mismatch would fail closed as `OUTSIDE_ROOT`. No dedicated test covers this.
  - The stale comparison uses exact strings.
  - The Windows `..` check matches exact components, with containment as backstop.
  - Only an exact `RuntimeError` maps to `RESOLUTION_LOOP`.
- Evidence:
  - Implementer rerun: full suite 1,870 passed, 1 skipped (POSIX-only permission test in `tests/unit/test_artifact_locations.py`, "POSIX non-root only").
  - Independent review: 1,866 passed, 5 skipped; four additional junction tests could not run because of sandbox permissions in the review environment. Ruff lint, scoped formatting and CLI help passed.
  - Implementer real-link evidence on Windows 11 (Developer Mode): symlinks and junctions inside→inside allowed, inside→outside rejected, root aliases, real symlink and junction cycles.
  - Permission failures, the `ELOOP` branch and unexpected-error propagation were exercised only through test doubles, not as real-platform evidence.
- Observation: an import-order test failed once in the implementer's baseline full run, before any change, and was not reproduced in later runs. Its cause has not been diagnosed, and no fix is claimed.
- Limits:
  - There is no race-free confinement, write or source protection, hard-link uniqueness, exclusive access, workspace allocation, WAV writing or connected execution pipeline.
  - F2 and F4 remain open, and F3 is unchanged.
  - No requirement is completed and no requirement status changed.
  - No perceptual or research-performance result follows.
  - Left uncommitted for review.
- Open: who supplies and records the root in a run; workspace allocation; alias and race handling; whether the POSIX name restrictions are intended.

## 2026-11-02 — clarification of the resolver documentation (owner decisions)
- This entry clarifies the preceding 2026-11-02 resolver entry and does not change it.
- Windows alternate data streams, and any colon outside the drive prefix, are rejected by intent.
- The URI-style, Windows-drive and two-leading-separator (UNC) exclusions are intentional supported-input restrictions on all platforms. Valid POSIX names such as `take:1.wav`, `a:b.wav` or `//`-prefixed paths are outside the supported input form. The earlier open item asking whether these POSIX restrictions are intended is closed.
- Containment is exact path-component comparison after strict canonical resolution. The earlier remark that a Windows case-only mismatch would fail as `OUTSIDE_ROOT` is superseded. The independent reviewer's native Windows casing probe passed: a differently cased but equivalent path resolved within the root. This was a one-off review probe; the suite has no dedicated casing test.
- Unchanged:
  - the exact-string `STALE_RESOLUTION` rule;
  - all verification figures and their attributions;
  - ADR-023 remains Proposed;
  - there is still no race-free confinement, write or source protection, workspace allocation, WAV writing or connected pipeline;
  - F2 and F4 remain open.

## 2026-11-02 — fresh output workspace allocation (ADR-024)
- Implemented the owner-approved design "Fresh output workspace allocation", proposed as ADR-024.
- New component `infrastructure.workspaces` with six exports: `WorkspaceRoot`, `WorkspaceAllocationRequest`, `AllocatedWorkspace`, `WorkspaceAllocationFailureCode` (nine codes), `WorkspaceAllocationError(code, message, *, created_directory=None)` and `allocate_workspace(request)`.
- Imports: `allocation` imports only the standard library and the `domain.project`, `application.execution` and `filesystem` public interfaces. This is the first narrowly scoped infrastructure→application dependency. The domain and application still never import infrastructure, and importing `audio` or `filesystem` loads no workspaces or application modules.
- Allocation steps:
  - It requires exact root-key agreement and an explicit existing root in the resolver's native absolute syntax.
  - It uses `directory_token` unchanged as the sole child name, rechecks its ASCII pattern and, on Windows, rejects reserved device names.
  - It requires the protected locations to cover the union of current audio members and fixed track-gain input baselines with exactly equal metadata. Caller-supplied history entries get the same checks but are not proven exhaustive.
  - It re-resolves every protected entry freshly, requires exact record equality and a regular-file stat, and opens no content.
  - It rejects component overlap with the planned child (`PurePath.is_relative_to`, case-insensitive on Windows; per-directory case sensitivity is not handled).
- Creation and failures:
  - It creates the child with one exclusive `mkdir(parents=False, exist_ok=False)`. Any existing child is a `COLLISION` and is left untouched, with no reuse, suffix or retry.
  - After creation it re-resolves the root and child, rechecks the root directory, and requires an exact direct child that is a real directory and empty. Expected failures give `WORKSPACE_CHANGED` with `created_directory`, and the directory is retained with no cleanup.
  - Narrow mappings: a root `ELOOP` before `mkdir` gives `INVALID_ROOT`; `ELOOP` in root inspection, `lstat` or the listing after creation gives `WORKSPACE_CHANGED`; unrelated errors propagate.
  - The post-creation root directory recheck was added during the review-driven `ELOOP` correction.
  - Resolver, verifier and DSP behavior and exports are unchanged (`filesystem` 4, `audio` 7).
- Evidence:
  - Coordinator-reported full run: 2,289 passed, 2 platform skips (`tests/unit/test_artifact_locations.py` "POSIX non-root only"; `tests/unit/test_workspace_allocation.py` "POSIX hosts impose no Windows device-name restriction").
  - Independent correction review: 645 passed, 5 skips; four of these are additional junction skips caused by sandbox restrictions in the review environment. Independent scoped lint and formatting passed.
  - No fresh lockfile check: uv was unavailable in the environment; `pyproject.toml` and `uv.lock` are unchanged.
  - Implementer-reported native evidence (Windows 11, Developer Mode): real collisions with file, directory, symlink, dangling-link and junction children; real root aliases via symlink and junction; real post-`mkdir` replacements; concurrent same-assignment allocation over 10 rounds, each giving one success and one `COLLISION`.
  - Permission errors, reparse attributes, `ELOOP` and unexpected-error propagation were exercised only via injected doubles, not as real-platform evidence.
- Limits:
  - There is no complete historical inventory guarantee, durable ownership, execution lock, race-free protection or confinement, or cleanup and recovery.
  - There is no WAV writing and no connected execution pipeline, and the result is not a security capability.
  - F4 remains open (reduced, not closed), and F2 is unaffected.
  - No requirement is completed and no requirement status changed.
  - No perceptual or research-performance result follows.
  - Left uncommitted for review.
- Open: a history and retention registry; durable ownership and cleanup; execution locks; the writer's no-overwrite protocol; per-directory case sensitivity in overlap checks.

## 2026-11-03 — exclusive WAV output and workspace revalidation (ADR-025)
- Implemented the owner-approved design "Exclusive WAV output", proposed as ADR-025. Documented after independent review; the code is uncommitted.
- New public workspace revalidation `validate_allocated_workspace(workspace: AllocatedWorkspace) -> None` in `workspaces.validation`. It is read-only, does not allocate and does not require an empty directory. The `workspaces` facade now has seven exports; `allocation` is unchanged.
- New component `infrastructure.wav_output` with four exports: `WrittenWav` (frozen, 11 fields), `WavOutputFailureCode` (8 members), `WavOutputError(code, message, *, created_file=None)` and `write_wav_output(workspace, filename, samples, *, render_spec, processing_spec, max_file_bytes, max_decoded_bytes) -> WrittenWav`.
- Imports: `writing` imports only the standard library, NumPy, soundfile, `domain.project`, `domain.observation` and the `workspaces` interface. `audio` and `filesystem` imports load neither `workspaces` nor `wav_output`. Nothing imports `wav_output` yet.
- Protocol:
  - In-memory WAV/DOUBLE encoding, validated before the destination is created, with exact sample preservation including signed zeros, subnormals and finite overrange values.
  - Explicit size limits; bounded chunked I/O of at most 1 MiB per read or write, so huge limits are supported.
  - Revalidation immediately before creation, then one `open(path, "x+b", buffering=0, opener=...)`; soundfile never opens the destination path.
  - On Windows the opener calls `CreateFileW` with `CREATE_NEW | FILE_FLAG_OPEN_REPARSE_POINT` through ctypes, then `msvcrt.open_osfhandle`. Reason: plain `x+b` followed a dangling file symbolic link and created its target outside the workspace. This was found during implementation, and the owner approved this opener (Option A). POSIX uses the default exclusive opener.
  - Readback and SHA-256 through the created handle (captured bytes, not the encoding buffer), covering metadata, subtype and exact samples; a second revalidation; a successful close before success is reported.
  - Collision rejection for every existing form (file, directory, symbolic links, dangling links, junctions), with no overwrite or truncation.
  - Failures after creation keep the file and set `created_file`; there is no deletion, retry or cleanup.
  - Close-error priority: the primary failure is kept when an ordinary secondary close error occurs, with a note on `WavOutputError` only; foreign exceptions propagate unchanged. Correction: if descriptor attachment fails and the raw-handle close also fails, the original attachment exception is re-raised as the same object.
- Implementation deviations from the written design:
  - Sample rates above `2**31 - 1` are rejected with plain `ValueError` before encoding, because soundfile raises `OverflowError`.
  - `WrittenWav` also cross-checks sample rate and channel count against `render_spec`.
- Evidence:
  - Coordinator-reported full run: 2,778 passed, 3 platform skips: `tests/unit/test_artifact_locations.py:730` ("POSIX non-root only"), `tests/unit/test_wav_output.py:1181` ("POSIX keeps the default O_CREAT | O_EXCL opener") and `tests/unit/test_workspace_allocation.py:610` (POSIX device-name test).
  - Independent correction review: all 12 new regressions passed.
  - Independent writer-focused run: 275 passed, 4 skips. Three were junction skips caused by sandbox restrictions; one was POSIX-only.
  - Independent scoped lint and formatting passed.
  - No fresh lockfile check: uv was unavailable; `pyproject.toml` and `uv.lock` are unchanged.
  - Implementer-reported real Windows 11 evidence, not rerun by the coordinator except through the full suite: collision forms including dangling links with the target not created; same-name concurrency over 10 rounds, each giving one success and one `COLLISION`; the bit-exact roundtrip; a real protected-file deletion giving `WORKSPACE_CHANGED` with the file retained.
  - Implementer-reported injected-only evidence (controlled doubles, not real-platform behaviour): short, zero and invalid writes; flush, seek, read and close failures; corrupted readback; attachment and close failures.
  - Documentation probe (2026-11-03, one-off, not regression coverage), using the repository's existing environment (soundfile 0.14.0, libsndfile 1.2.2): two in-memory encodings of identical samples about one second apart contained a PEAK chunk and differed in bytes. Python 3.11 maps Win32 error 1921 to a plain `OSError` with errno 22, not `ELOOP`.
- Limits:
  - Exact sample preservation does not imply reproducible WAV bytes or hashes; libsndfile 1.2.2 writes a PEAK chunk with a timestamp, so bytes and hashes can differ between encodings of identical samples.
  - An unexpected descriptor-attachment failure may leave an empty file without `created_file`.
  - Ordinary secondary close errors preserve the primary failure, but a secondary `KeyboardInterrupt` or `SystemExit` may supersede it.
  - Parent paths are not pinned. There is no race-free confinement, fsync durability, atomic publication, two-output transaction, lock or complete history guarantee.
  - No connected DSP processing adapter or execution pipeline exists.
  - F2 is unaffected and F4 stays open. Subtype mapping is implemented at this writer boundary only.
  - No requirement is completed and no requirement status changed. No perceptual or research-performance result follows.
  - Left uncommitted for review.
- Open: hash reproducibility policy; Windows error 1921 propagating as unexpected; the empty-file-on-attachment-failure limit; whether the Windows opener should deny concurrent writers.

## 2026-11-03 — M0 CLI report destination guard (defect correction)
- Bounded defect correction, no ADR. Before it, `autonomous-mixing analyze` wrote the report to `--output` without comparing it with the inputs, so a destination naming an input stem replaced that source file with JSON. Documented after independent review; the change to `src/autonomous_mixing/cli.py` and `tests/test_cli.py` is uncommitted.
- Behaviour: after successful analysis and input validation, the CLI compares filesystem identity (`os.stat`, following symbolic links, plus `os.path.samestat`; no string comparison) of the destination with each input, before creating the parent directory and again after, immediately before writing. Direct paths and relative/absolute, symbolic-link and hard-link aliases are covered where the platform supports them. Rejection: exit code 2, one-line `error: …` on stderr, no traceback, source bytes preserved. A nonexistent destination is allowed; any other `OSError` while inspecting an existing destination or an input rejects without writing. New reports and replacement of unrelated existing reports still work; arguments, report schema and extension handling are unchanged.
- Evidence (by source):
  - Implementer full run: 2,791 passed, 3 skips.
  - Independent full run: 2,777 passed, 17 platform/sandbox skips.
  - Both original source-overwrite audit probes now pass.
  - An independent controlled second-check probe passed; it is not native POSIX evidence or permanent regression coverage.
  - Lint, formatting and CLI help passed.
  - No fresh lockfile check: uv was unavailable; dependency files are unchanged.
  - Identity was exercised on Windows 11 NTFS only.
- Correction to the briefed behaviour change for an output whose parent component is an existing file: it was stated as now giving exit 2 with `error: cannot verify …` instead of a traceback. That follows from the code only where `os.stat` raises a non-`FileNotFoundError` error (expected on POSIX, not exercised natively). A documentation probe on Windows 11 (2026-11-03, one-off, not regression coverage) observed `FileNotFoundError` from `os.stat`, so the first check allowed the path and parent creation raised an uncaught `FileExistsError` traceback, as before; no input was written.
- Limits: not a lock and not race-free; parent directories created before a second-check rejection remain. F4 (future file adapter) is unaffected. No requirement status changed; QR-01 remains untested as recorded.
- Open: the Windows file-as-parent traceback; native POSIX behaviour of the guard.

## 2026-11-03 — M0 CLI report-parent creation failures (follow-up correction)
- Supersedes the correction bullet and the open item "the Windows file-as-parent traceback" in the earlier 2026-11-03 entry "M0 CLI report destination guard (defect correction)": that traceback is resolved. The earlier entry is left unchanged. Documented after independent review; the follow-up change to `src/autonomous_mixing/cli.py` and `tests/test_cli.py` is uncommitted.
- Behaviour: only `path.parent.mkdir(parents=True, exist_ok=True)` is wrapped. On `FileExistsError`, `NotADirectoryError`, `PermissionError` or `FileNotFoundError` the CLI prints `error: cannot create report directory <parent>: <exc>` on stderr and returns 2. No report is written and no `Wrote …` line is printed; inputs and blocking files are unchanged. The order stays check, parent creation, check, write, and both identity checks remain.
- Evidence (by source):
  - Implementer full run: 2,801 passed, 3 platform skips.
  - Independent focused review: 25 CLI tests passed; 2 hard-link skips were caused by sandbox permissions.
  - Independent scoped lint, formatting and CLI help passed.
  - No independent full-suite rerun for this small follow-up.
  - Native Windows file-as-parent cases passed; there was no native POSIX run. On POSIX the identity check is expected to reject these cases first with `error: cannot verify …`; this is untested.
  - uv was unavailable; dependency files are unchanged.
  - No real `PermissionError` from parent creation was produced; that type is covered only by an injected test.
- Limits: unexpected errors from parent creation still propagate, and report-writing errors are not covered by this change; not every CLI filesystem error is handled. Parent directories created before a failure are not cleaned up. No locking or race-free guarantee is added. No requirement status changed.
- Open: native POSIX behaviour of the guard and of these cases.

## 2026-11-03 — gain/full-mix processor adapter (ADR-026)
- Implemented the owner-approved design "Gain/full-mix processor adapter" (`docs/architecture/gain-mix-processor-design.md`, D1–D5 as recommended, approved 2026-11-03), proposed as ADR-026. This is the first implementation of the `AudioProcessor` port (ADR-020 §5) and the gain part of roadmap M2; EQ is not included.
- New component `infrastructure.processing` with three exports: `GAIN_MIX_PROCESSOR`, `ProcessingLimits` and `GainMixProcessor(workspace: AllocatedWorkspace, limits)`. The caller allocates the workspace; inputs come from its protected-location records. It composes `verify_resolved_wav_artifact`, `apply_absolute_gain`, `sum_stems` and `write_wav_output` and adds no numerical behaviour.
- Behaviour: wiring errors raise `ValueError` before file access; every read input is verified before the first write; the obsolete target stem and the current mix are never opened; `target.wav` then `mix.wav` are written; expected failures return `ProcessingFailure(FAILED, ...)` with retained files named; unexpected exceptions propagate.
- Deviation from the written design: the wiring checks also reject inputs that disagree with the render settings, frame count or timeline start (normally guaranteed by preflight).
- Import rule: `gain_mix` may import the standard library, NumPy, `domain.project`/`shared`/`action`, the `application.execution` interface and the `audio`, `filesystem`, `workspaces` and `wav_output` interfaces. It is the second infrastructure→application dependency and the only `wav_output` consumer.
- Evidence (implementer, Windows 11, repository `.venv`; `uv` was not on PATH, so `uv run` was not used and no lockfile check was made; dependency files are unchanged):
  - Full suite on the final, formatted code: 2,893 passed, 3 platform skips (the same three as before this change). Ruff lint, scoped `ruff format --check` and CLI help passed.
  - 35 new processor tests: bit-exact equality with the kernels (mono and stereo); no repeated gain on non-target stems and exclusion of the obsolete target; output records that verify against the output root and pass `validate_processed_candidate`; unchanged source hashes; corrupted obsolete target and current mix never read; identical samples in a fresh workspace; six wiring rejections leaving the workspace empty; input hash and size failures, gain and sum overflows with no outputs; real target and mix collisions, with `target.wav` retained after a mix collision; propagation of an injected unexpected kernel exception (the only double).
  - Boundary tests extended with the new rules, look-alike fixtures, real-edge, export, fresh-process import-order and runtime-load checks.
  - No independent review yet.
- Limits: no two-output transaction or cleanup; output hashes not reproducible (PEAK chunk); peak memory unbounded by the limits; environment provenance not recorded. F3 and F4 are narrowed, not closed; F2 is unaffected. No execution service exists and nothing imports `processing`. No requirement status changed. No perceptual or research-performance result follows. Left uncommitted for review.
- Open: whether acceptance (F2) should compare samples instead of output hashes; where environment provenance is recorded (QR-03); whether a mix-write failure should be reported as uncertain rather than failed.

## 2026-11-03 — architecture review and proposed restructure (ADR-027)
- Review of `src/` against the thesis proposal's loop (observe, diagnose, decide, act, evaluate, iterate/rollback). Findings: the layer direction is clean and test-enforced, but each concept is split across domain, application and infrastructure; no component composes the stages, so no end-to-end control flow is visible; nine compatibility facades and shims are imported only by tests; `execution`, `processing`, `validation` and `audio` each name several different things; M0 `audio/` and the CLI do not use the domain or application code.
- Proposed ADR-027: hexagonal modular monolith with the control loop in `core` (MAPE-K-style), stage rules as pure functions over immutable records, DSP, rendering and the Claude `decision_agent` as adapters, and `evaluation` reachable only from the experiment runner. Four import rules replace the ADR-017/ADR-022 matrices on acceptance. Rules for contributors are in `docs/project/engineering-conventions.md`, which `CLAUDE.md` now imports so that Claude Code and Codex read the same text.
- Naming conflict recorded, not silently resolved: the proposal treats the whole loop as "the agent", ADR-005 reserves "agent" for the decision component. ADR-027 keeps ADR-005 for code names and allows the broader definition in thesis text.
- Evidence: documentation only. No code moved, no tests run, no requirement status changed. The uncommitted ADR-026 processor work is untouched.
- Open: the questions listed in ADR-027 (scope of `core.records`, `Situation` versus `DecisionRequest`, run-record persistence, optional type checker).

## 2026-11-03 — ADR-027 migration plan and amendments
- Added `docs/architecture/adr-027-migration-plan.md` (Planned): module-by-module mapping from the domain/application/infrastructure layout to `core`, `adapters` and `drivers`; seven behavior-preserving steps (M1 records, M2 ports, M3 admission/verification/loop, M4 adapters and drivers, M5 single architecture test, M6 vocabulary renames and `slots=True`, M7 documentation), each with exit criteria; a paper walkthrough of the loop against the existing contracts; estimated 3 to 4 working days.
- Owner adopted MD-3 and MD-4; ADR-027 was amended while still Proposed and `engineering-conventions.md` updated accordingly: (A) no `core.measurement` or `core.decision` packages, because port request/response types and their checks live with the port in `core.ports`, and stage packages may import `core.records` and `core.ports`; (B) code is moved first and the control loop is built afterwards, instead of writing the loop first.
- Walkthrough findings, to be settled during the loop work and not during the move: `DecisionResponse` only wraps one `Decision`; `ExecutionRequest` partly duplicates `ActionAdmissionRequest`; `ExecutionReceipt` overlaps `ProcessedCandidate`; `RollbackReceipt` may reduce to a recorded disposition under immutable states; `DecisionRequest` lacks iteration history and problem candidates required by FR-06.
- Evidence: documentation only; no code moved, no tests run, no requirement or roadmap status changed.
- Open: MD-1 (commit the ADR-026 work first), MD-2 (accept ADR-027), MD-5 (vocabulary renames in M6); whether the roadmap dates for M3/M4 shift.

## 2026-11-03 — Codex review of ADR-027 and revised migration plan
- An independent Codex review approved the ADR-027 direction conditionally and raised five issues. All five were checked against the code and confirmed:
  1. Ports → loop dependency: `application/decision/contracts.py` imports `BudgetLimits` and `BudgetUsage` from `domain.run`, which the plan mapped to `core.loop`. A further check found that records call cross-record checks in `__post_init__` (`CorrectionAttempt` calls `validate_receipt_against_checkpoint` and `validate_rollback_references`; `DecisionRequest` calls `validate_observation_sources`), so those checks must stay with the records.
  2. The plan's intermediate steps could not pass the existing architecture and compatibility tests unchanged.
  3. "Behavior-preserving" covered deliberate API changes (import-path deletion, renames, `slots=True`).
  4. The ADR overstated immutability as establishing rollback and complete history.
  5. The import rule for `evaluation` does not by itself satisfy SR-10. No SR-10 acceptance test exists in the suite today (no test mentions hidden data).
- Revisions: ADR-027 amended again while Proposed. Every core data type, including port requests and responses, lives in `core.records` (narrowing the earlier MD-3 amendment); ports, stages and the loop hold behavior only. Steps are classified as move, API break, rename (optional) or slots (optional); only moves and the API break precede the loop. A guarantee ledger (G1–G12) in the migration plan maps every old architectural assertion to a replacement or a recorded drop. M1 is a pilot whose measured effort decides the rest. The immutability rationale and the SR-10 statement were narrowed. `engineering-conventions.md` updated to match.
- Superseded: the first plan version's "every step is behavior-preserving", "same behavior-test count" as sole exit evidence, budgets and run records in `core.loop`, and the 3-to-4-day estimate as a planning fact. Those entries above are left unchanged.
- Not resolved: the review names an ADR-026 "processor location-contract gap" that is not documented under that name (new owner decision MD-6). One candidate is that `AudioArtifact.location` does not record which root it is relative to.
- Evidence: documentation only; no code moved, no tests run.

## 2026-11-03 — second Codex review of ADR-027 (targeted revisions)
- Codex's second review kept the direction and asked for four targeted revisions before authorizing migration; each was checked and applied:
  1. "Every data type in `core.records`" was too broad: adapter-local data such as `VerifiedAudio` (holds a NumPy array), `AllocatedWorkspace`, `WrittenWav` and resource limits is not core vocabulary. The rule now covers core-facing business and port records only; immutability rules and test G11 apply to core records only.
  2. Confirmed module cycle in the record mapping: `DecisionRequest` needs the budget records, which were mapped into `records.run`, whose `RunConfiguration` needs `ControllerIdentity` from `records.decision`. Budgets now get their own module (`decision → budgets`, `run → budgets, decision`). The plan lists the full acyclic module graph of `core.records`, derived from the current imports, for the M1 pilot to check.
  3. MD-6 corrected. The gap is not root-less locations in general but a reproduced integration case from Codex's architecture audit: equal relative input and output location strings under different roots make the processor succeed and `validate_processed_candidate` then reject the result lexically. Options and the recommended bounded guard (before M1, as its own behavior change with ADR-026 re-review) are recorded in the plan. The earlier candidate explanation in the previous entry is superseded.
  4. ADR-027 point 2 contradicted itself about where port request/response types belong; it now says ports exchange them and their definitions live in `core.records`.
- Process note: the audit recommended re-reviewing the location-gap fix before committing the ADR-026 adapter. The adapter was committed earlier today (`a13d196`, owner decision MD-1) without that fix; ADR-026 stays Proposed until the MD-6 disposition is implemented and re-reviewed.
- Evidence: documentation only; no code changed, no tests run.

## 2026-11-03 — processor output-location guard (MD-6, ADR-026 amendment)
- Owner chose option 1 for MD-6. `GainMixProcessor` now rejects, during its no-I/O binding and before input lookup, verification, DSP or writing, any plan in which a planned output location string (`<directory_token>/target.wav`, `<directory_token>/mix.wav`) equals the location string of the fixed target input or of any current stem. This is the same set `validate_processed_candidate` compares lexically; the current mix is not compared, as in that check. The rejection is a wiring `ValueError`, consistent with ADR-026 point 4. The output-location string is built by one helper used for both the guard and the output records.
- This is a conservative supported-layout restriction, not root-aware location identity: physically distinct files under different roots with equal relative strings are now rejected up front instead of being rendered and then rejected by the caller. ADR-026 amended (point 3.1 and a consequence) while Proposed.
- Evidence (Claude Code, Windows 11, repository `.venv`; `uv` not on PATH, so `uv run` was not used and no lockfile check was made; dependency files unchanged):
  - The gap was reproduced first with the guard disabled in a scratch script (not committed): the processor returned a `ProcessedCandidate`, and `validate_processed_candidate` raised "output locations must differ … (lexical check)".
  - 6 new tests: rejection with an empty workspace for the fixed target input, a non-target stem and the obsolete target stem at `<token>/target.wav` or `<token>/mix.wav` (the input file is corrupted, so a rejection cannot come from verification); successful processing and validation for `other/target.wav`, a different spelling (`<token>/target.WAV`) and the current mix at `<token>/mix.wav`.
  - Processor tests: 41 passed. Full suite: 2,899 passed, 3 skipped (baseline 2,893 + 6). The first full run had one failure in `test_fresh_process_imports_succeed_in_every_order_without_partial_initialization`; it passed alone and in a second full run. Its cause was not determined (the test starts subprocesses with a 120-second timeout).
  - `ruff check` passed; `ruff format --check` passed on the changed files after formatting.
  - No independent review yet.
- Limits: equal strings under different roots stay unsupported; the gain-scalar limitation from the same audit (a NumPy float64 gain passes record construction but is rejected by the kernel) is unchanged. No requirement status changed.

## 2026-11-03 — ADR-026 and ADR-027 accepted; MD-5 decided; M0 baseline
- ADR-026 accepted by the owner after Codex's independent re-review of the MD-6 output-location guard (`56da4ab`).
- ADR-027 accepted by the owner after two Codex reviews. It supersedes ADR-017 and ADR-022; their rules stay enforced by the existing architecture tests until each migration step retires them through the guarantee ledger. The M1 pilot still decides whether the remaining steps proceed as planned. ADR index, `CLAUDE.md`, `engineering-conventions.md` and `overview.md` updated to the accepted status.
- MD-5 decided: vocabulary renames are done in step M5, after the moves and the API break. The migration plan now has a rename table (section 7a, 20 identifiers). Only Python identifiers change; enum values, failure-code strings, messages and `VersionRef` names stay, because they can appear in recorded data. Contracts that the loop work may merge or remove (`ExecutionReceipt`, `ExecutionStatus`, `ExecutionIssue`, `DecisionResponse`, `RollbackReceipt`) are not renamed.
- M0 baseline for the migration: commit `56da4ab`, full suite 2,899 passed, 3 skipped (Windows 11, repository `.venv`, `uv` not on PATH). One intermittent failure of the fresh-process import test was seen once in the run before and is unexplained.
- All owner decisions MD-1 to MD-6 are now closed; M0 is complete. Next: M1 pilot.

## 2026-11-03 — ADR-027 migration step M1 pilot (class a: records move)
- Moved every core-facing business and port record from `domain/*` and `application/*` into `autonomous_mixing.core.records` (16 modules, 120 public names), following the migration plan section 4. Behavior (`admit_action`, `preflight_execution`, response checks, `validate_*_references`, `derive_candidate_project_state`, `validate_gain_execution`) stays in its old module until M2. Fully moved old modules are re-export shims; `domain/action/execution.py` and `application/execution/preflight.py` keep their behavior and import the moved records. No field, validation, message or numerical behavior changed; only module locations and import statements.
- Done with a one-off generator script kept outside the repository (scratchpad), then `ruff --fix`/`ruff format`. Two manual corrections were needed: definition order in `records/actions.py` (`SetTrackGain` before `Action`), and the duplicate `_require_unique_artifacts` now defined once in `records/project` and imported by `records/actions`.
- Pilot findings:
  - `derive_candidate_checkpoint` is called by `CorrectionAttempt.__post_init__`, so under the placement rule it moved to `records/actions`, not to `core/loop` as mapped. The plan mapping was updated.
  - The actual records graph has two edges the plan table lacked: `identifiers → invariants` and `admission → actions`. Both are acyclic; the plan table and the test now list them.
  - 25 old tests in 13 files failed after the move (plus the intermittent fresh-process test), all architecture or ownership assertions, none behavioral, confirming Codex's review finding that intermediate steps cannot pass old tests unchanged. Each was updated in this same change: runtime-load and source-import allow lists admit `autonomous_mixing.core` and `core.records` (no other rule relaxed); ownership checks assert identity through legacy paths for moved names, with exact ownership moved to the new inventory test; one dependency-direction test now checks the same direction between `records.rendering` and `records.admission`; one test reads the directory-token pattern from its new owner.
- New `tests/architecture/test_core_records.py` (8 tests): planned module set; records import only the standard library and their planned records modules; the records interface imports only records modules; the planned graph is acyclic; explicit 120-name inventory with AST definition sites (G9); all record dataclasses frozen with no mutable or array field types (G11); no dataclass in `core` outside `records`; importing the records loads only standard-library and `core` modules (G4). Guarantee ledger G1–G11 updated in the migration plan.
- Evidence (Claude Code, Windows 11, repository `.venv`; `uv` not on PATH; dependency files unchanged):
  - Full suite: 2,907 passed, 3 skipped (baseline 2,899 + 8 new). Of four full runs after the move, two had one failure in `test_fresh_process_imports_succeed_in_every_order_without_partial_initialization`; it passes alone, and the same intermittent failure occurred once before M1. Cause not determined.
  - `ruff check` passes; `ruff format` applied.
  - 54 changed files, 17 new; the diff is +390/−2,461 lines because definitions moved into new files.
  - Effort: about 15 minutes of assistant execution time (16:56 to 17:10). This is not a human-effort estimate and excludes review.
  - No independent review yet.
- Owner decision after the pilot: the core is not split further into component sub-packages (it is already divided into records, ports, stage packages and loop; records modules are grouped by stage or port). The convenience re-exports in `core/records/__init__.py` are removed in step M4 so that every record has one import path.
- Go/no-go input for the owner: the move was mechanical and behavior tests were unaffected; the cost lies in the old architecture tests, as predicted. Open: G3 (moving the full import checker into `tests/architecture/`) is only partly done.

## 2026-11-03 — M1 correction after Codex review; cause of the intermittent import-order failure
- Codex reviewed the M1 pilot (`7f71859`): direction supported and moved behavior preserved (122 moved definitions matched structurally; 2,893 passed with 17 platform/sandbox skips in its environment), but sign-off required three corrections. All were confirmed and fixed (`fix: restore lost legacy exports …`):
  1. `from autonomous_mixing.domain.action.execution import ExecutionIssue` failed. A scripted audit of all 72 legacy modules against the M0 baseline `495c123` (names defined at top level) found that this was the only lost public name, and that 9 moved private helpers were also missing from their old paths. All 10 are restored as explicit aliases.
  2. `test_domain_component_compatibility.py` had used `getattr(module, name, obj)`, which passes when the attribute is missing; it now requires the attribute and checks identity. A new test pins the 9 private helpers until M4. Both tests fail against `7f71859` and pass after the fix.
  3. G11 is qualified: `Success[T].value` is an inherited, unconstrained generic payload, so a frozen `Success` can hold a mutable value. Its constructor is unchanged; the exception is listed explicitly and a new test fails if any other record gains a TypeVar, `Any` or `object` field. Ledger G7/G11 and `engineering-conventions.md` updated.
- While fixing, a comment containing "re-exports" broke `test_preflight_is_pure_and_invokes_no_processor`, which checks that the substring "ports" does not occur in the preflight source; the comment was reworded.
- Intermittent failure explained: the failure detail of `test_fresh_process_imports_succeed_in_every_order_without_partial_initialization` was "OpenBLAS error: Memory allocation still failed after 10 retries, giving up". The test starts about 150 probe processes in parallel and each loads NumPy through the infrastructure audio package, so each OpenBLAS starts a full thread pool. The probes now run with `OPENBLAS_NUM_THREADS=1` (test harness only; no product code changed). Before: the failure occurred in 3 of about 7 full runs since M0. After: 5 of 5 consecutive full runs passed. This is evidence, not proof, that the cause is removed.
- Evidence (Claude Code, Windows 11, repository `.venv`; `uv` not on PATH): full suite 2,909 passed, 3 skipped (M1 2,907 + 2 new); `ruff check` and `ruff format --check` pass.
- M2 is not started; the correction awaits Codex re-review.

## 2026-11-03 — correction to the preceding entry (failure frequency)
- The preceding entry says the fresh-process failure occurred "in 3 of about 7 full runs since M0". Recounted from this session's runs, it failed in at least 5 of about 11 full runs (roughly half) before the OpenBLAS limit. The other statements of that entry are unchanged.

## 2026-11-03 — ADR-027 migration step M2 (class a: behavior move)
- Owner decision: start M2 before Codex's re-review of the M1 correction (`28a21da`, `5e8766c`). That re-review is still pending; findings from it apply to M2 as well.
- Moved all remaining behavior into core packages: `core/ports` (`analysis`, `decision`, `rendering`: port protocols and response checks, including `validate_decision_references`), `core/admission` (`admission`: `admit_action`; `preflight`: `preflight_execution`), `core/verification/consistency` (`validate_validation_references`) and `core/loop` (`transitions`: `validate_gain_execution`, `derive_candidate_project_state`; `references`: `validate_attempt_references`). 11 legacy modules became complete shims; no legacy module in `domain` or `application` defines anything any more. No field, validation, message or numerical behavior changed.
- Package initializers of `ports`, `admission`, `verification` and `loop` hold only a docstring (no re-exports), following the one-import-path decision.
- Lessons from M1 applied: shims re-export public names via `__all__` and private helpers and the M1 record aliases via explicit `name as name`; the scripted legacy audit against `495c123` (72 modules, top-level definitions) finds nothing missing; the 5 newly moved private helpers are pinned by the compatibility test.
- Tests: 19 old architecture or ownership tests failed after the move, plus one behavior test that monkeypatched `application.admission.admission`; all updated in this change. Allow lists widened from `core.records` to `core` only; the monkeypatch now targets `core.admission.admission`; one dependency-direction test now checks that `core.admission.preflight` reads the admission and rendering records. New `tests/architecture/test_core_layers.py` (6 tests): planned packages and behavior modules; rule (a) core imports only the standard library and core; rule (b) per-package allowed imports; behavior initializers re-export nothing; behavior inventory defined exactly once; importing all of core loads no third-party module.
- Evidence (Claude Code, Windows 11, repository `.venv`; `uv` not on PATH): full suite 2,915 passed, 3 skipped in 3 of 3 consecutive runs (M1 correction 2,909 + 6 new); `ruff check` and `ruff format --check` pass; `autonomous-mixing --help` works. 23 changed and 9 new files.
- No independent review yet. Next per plan: M3 (infrastructure, M0 audio and CLI into `adapters` and `drivers`).

## 2026-11-03 — correction to the M2 entry (shim count)
- The M2 entry says 11 legacy modules became complete shims; the correct number is 12 (two observation, three decision, two execution port/validation modules, plus admission, preflight, consistency, action execution and run references). Nothing else in that entry changes.

## 2026-11-03 — Codex review of the M1 correction and M2: two architecture-test gaps fixed
- Codex reviewed `28a21da`, `5e8766c` and `63f3739`. Runtime moves and compatibility corrections passed: 140 current core definitions structurally match `7f71859`; the legacy audit against `495c123` (72 modules, 141 definition paths) found no missing names or identity errors; focused checks 53 passed; full suite 2,901 passed with 17 platform/sandbox skips in its environment; lint, formatting and CLI help passed; no import-order failure recurred. Two test-guarantee gaps were reported and confirmed:
  1. Rule (b) could be bypassed with package-form imports: `from autonomous_mixing.core import loop` and `from .. import loop` in `core.ports.analysis` resolved only to `autonomous_mixing.core`, which the rule skipped. No such production edge existed.
  2. G11's unconstrained-payload check looked only at the top-level annotation, so `tuple[Any, ...]` and `tuple[object, ...]` passed.
- Fixes (test code only; no product code changed): a shared `tests/architecture/import_resolver.py` resolves `from package import child` and `from .. import child` to the child module and treats escaping relative imports as violations. `test_core_layers.py` checks rules (a) and (b) with it and adds 21 forbidden and permitted counterexamples, including both reported forms. `test_core_records.py` uses the same resolver for the records graph (13 counterexamples) and inspects annotations recursively for TypeVar, `Any` and `object`, with 14 positive and negative probes; `Success.value` stays the only documented exception.
- Ledger updated: G1 and G11 record the gaps and fixes; G3 notes the shared resolver; G6 is clarified to mean one canonical definition and owner per name (legacy shims may still expose a name until M4); G5's "cause not determined" now records the captured OpenBLAS cause and its harness mitigation.
- Evidence (Claude Code, Windows 11, repository `.venv`): architecture tests 62 passed; full-suite results in the commit message. No independent re-review of this delta yet.

## 2026-11-03 — ADR-027 migration step M3 (class a: adapters and drivers)
- Started after `e66e693` by owner decision; Codex's re-review of `e66e693` is still pending.
- Moved with `git mv` (history kept): the infrastructure leaves into `adapters/rendering` (`dsp`, `integrity` (was `audio/verification`), `locations`, `workspaces` (was `workspaces/allocation`), `revalidation` (was `workspaces/validation`), `wav_output` (was `wav_output/writing`), `gain_mix`); the M0 `audio` modules into `adapters/dsp_analysis` (`io`, `features`, `analysis`; still not an `AudioAnalyzer`, kick/bass deviation unchanged); `cli.py` into `drivers/cli.py`. Their `domain`, `application` and sibling imports now point to `core.records` and the adapter modules; no other line changed, so no field, validation, message, file or numerical behavior changed. All 11 old leaf paths are complete shims (public names, private helpers); adapter package initializers hold only a docstring.
- Plan deviation: `autonomous_mixing/cli.py` remains a shim and the `pyproject.toml` entry point stays unchanged until M4, because `uv` was not on PATH to resynchronize the environment and `pip install` is not allowed here. The plan's M3 and M4 rows record this.
- Tests: four tests patched or inspected internals through old leaf paths (for example `monkeypatch.setattr(locations, "_lexical_problem", spy)`); with shims those patches no longer reached the real module, and one left a filesystem ban active that crashed pytest's own reporting. Leaf-module aliases in 7 test files now import the adapter modules; package-level legacy aliases are unchanged. The fresh-process identity probe now looks up leaves at their adapter paths and still checks that the legacy package interfaces export the same objects. In the old boundary test, the four exact-edge tests and three runtime-load tests of the moved leaves were replaced by one shim test; the real-tree scan skips the shims; the "outside the application" test now expects no exception at all, since allocation and the processor import `core.records`.
- New `tests/architecture/test_adapters.py` (38 tests): rule (c) with 20 counterexamples; exact edges and third-party packages of every rendering and dsp_analysis module (G10 kept); adapter initializers import nothing; runtime isolation of rendering, of its filesystem parts (no NumPy, soundfile or SciPy) and of dsp_analysis (G4).
- Evidence (Claude Code, Windows 11, repository `.venv`; `uv` not on PATH): full suite 2,994 passed, 3 skipped in 3 of 3 consecutive runs (2,962 + 38 new − 7 replaced + 1 shim test); legacy audit against `495c123`, now covering 90 modules including infrastructure, M0 audio and the CLI, finds nothing missing; `ruff check`, `ruff format --check` and `autonomous-mixing --help` pass.
- No independent review yet. Next per plan: M4 (API break: entry point, deletion of shims and legacy packages, records re-exports, retirement of the old architecture tests).

## 2026-11-03 — Codex review of e66e693 and M3; legacy CLI module execution restored
- Codex reviewed `e66e693` and `409d007`. Both M2 test gaps are cleared. M3 equivalence: all 11 moved leaves (89 top-level definitions) have ASTs equal to `63f3739`, complete module bodies match apart from imports and `__all__`; against `495c123`, 90 legacy modules and 230 definition paths resolve to identical objects. Its run: full suite 2,980 passed, 17 platform/sandbox skips; lint and formatting passed. `uv` was unavailable there too; no lock check is claimed.
- Blocker found and confirmed: the `autonomous_mixing/cli.py` shim had lost the original `if __name__ == "__main__": sys.exit(main())`, so `python -m autonomous_mixing.cli --help` exited 0 with no output (the console script was unaffected because it calls `main`). The definition-based audit could not detect this. The guard is restored in the shim; `cli.py` was the only module with such a guard at `495c123`. Three new subprocess tests in `tests/test_cli.py` run both module paths (`--help`, an unknown command, and an identity comparison of exit code, stdout and stderr for three argument sets); they fail against `409d007` (3 failed) and pass after the fix.
- Nonblocking points addressed: the adapter initializer test now asserts the exact AST shape (a single string expression), so an import-free statement would also fail. Ledger G4 now states that importing the whole rendering adapter loads NumPy and soundfile by design and only its filesystem parts are asserted free of numerical libraries; G7 records the CLI correction and that the identity audit does not cover module execution.
- Recorded limits, unchanged: the architecture checks are static (no `importlib`/`__import__` analysis; none is used in `src`); unknown child names resolve to their parent; G3 stays partial until M4.
- Evidence (Claude Code, Windows 11, repository `.venv`): full suite 2,999 passed, 3 skipped in 2 of 2 runs (2,994 + 5 new); `ruff check` and `ruff format --check` pass.

## 2026-11-04 — ADR-027 migration step M4 (class b: API break)
- Codex's review of M3 (`409d007`) required the CLI module-execution fix (`0f6cbac`); with that, M4 started on the owner's go-ahead. `uv` 0.13.7 was found at the owner-supplied path; all checks below ran through `uv run`.
- Entry point: `pyproject.toml` now runs `autonomous_mixing.drivers.cli:main`; `uv sync --group dev` reinstalled the editable package (still imported from `src`); `uv lock --check` passes and `uv.lock` is unchanged. This closes the M3 deviation.
- Deleted (deliberate break of old import paths): `domain`, `application`, `infrastructure`, M0 `audio` and `cli.py` (94 files in all, including the four old architecture tests). `core/records/__init__.py` re-exports nothing any more. All remaining imports in `src` and `tests` were rewritten by a one-off script that maps every imported name to the module that defines the identical object (so same-named private helpers resolve to the right owner); 23 files changed. Mid-file imports regained their `# noqa: E402`, which the rewrite had dropped.
- Retired tests, all of which checked only the old layout: the four old architecture test files (581 tests) and 40 legacy-interface or layer tests in 14 other files (old facades' `__all__`, legacy layer allow lists, the old domain and application checkers and their parametrized fixtures, runtime-load tests of legacy packages, the legacy CLI path). A per-file comparison of collected tests against `0f6cbac` (3,002 vs. 2,381 before the G5 test) shows no other test removed; no behavior test was lost. One test that also patched the deleted workspaces facade now patches only the real module.
- New `tests/architecture/test_layout.py` (20 tests) completes G3 and G5: every module belongs to a ring; the old layout is gone; every project import resolves, including `from package import missing` (valid because every project package initializer is docstring-only, which is also asserted); nothing outside the drivers imports them; look-alike packages are not treated as rings; the console script points at the driver; every module imports alone in a fresh process. `test_core_records.py` iterates the inventory modules and now requires inventory completeness.
- Ledger: every row G1–G11 has a final M4 status (G2 and G3 with stated qualifications, G7 closed, G8 retired with the reason); G12 (SR-10 tests) remains open outside the migration. `engineering-conventions.md` and `CLAUDE.md` no longer describe the old layout as current; the broader documentation update is step M7.
- Evidence (Claude Code, Windows 11, `uv run`): full suite 2,379 passed, 3 skipped in 2 of 2 runs; `ruff check` and `ruff format --check src tests` pass (`scripts/generate_test_audio.py` was already unformatted before the migration and is untouched); `uv lock --check` passes; `uv run autonomous-mixing --help` works.
- No independent review yet. Remaining: M5 (renames) and M6 (slots), both optional; M7 (documentation).

## 2026-11-04 — Codex review of M4: surviving-contract checks restored (correction to the M4 entry)
- Codex reviewed `2fff337`: surviving production bodies unchanged; deletions, the records-interface removal and the entry-point change match M4; 577 rewritten test import bindings resolve to the same canonical definitions; the missing-child and initializer checks reject violations; installed metadata points to `drivers.cli:main` and stays editable. Its run: 2,365 passed, 17 platform/permission skips; lint and formatting passed; lockfile unchanged (uv not rerun there).
- Correction: the M4 entry says the four retired files "checked only the old layout". That was wrong. `test_shared_result_types_keep_their_generic_shape_and_codes` checked the `PortResult` union, the generic `Success` payload, the exact `PortFailureCode` values and Protocol inheritance. Codex changed one enum value in memory and all 99 relevant remaining tests still passed. Re-scanning the retired files found more contract assertions of the same kind: the signature-baseline tests for the port records and protocols, admission (including exact `AdmissionRejectionCode` values), execution and the cross-record functions, and the outcome-union checks (`AdmissionResult`, `ProcessingOutcome`, `PreflightResult`).
- All of these are restored in `tests/unit/test_public_contracts.py` (6 tests), with bodies taken from `0f6cbac` and only the imports rewritten to owner modules. Mutation check: changing `PortFailureCode.UNAVAILABLE`'s value fails `test_shared_result_types_keep_their_generic_shape_and_codes` (the names-only test in `test_application_contracts.py` still passed); renaming `preflight_execution`'s parameter fails the execution signature baseline. Both source changes were reverted.
- Ledger: G8 records that its retirement was wrong and is corrected; G2 now states that general within-package acyclicity was dropped and only the records graph keeps a static guarantee; G6 now says "one canonical definition and owner" instead of "exactly one import path" (imported symbols stay accessible as attributes), with the same wording fix in `core/records/__init__.py` and `test_core_records.py`.
- Evidence (Claude Code, Windows 11, `uv run`): see the commit message.

## 2026-11-04 — ADR-027 migration step M5 (class c: vocabulary renames)
- Started after Codex's review of the M4 correction (`5860bde`) by owner decision; that review is not yet confirmed.
- Renamed the 20 identifiers of the migration plan's table (section 7a), for example `AudioProcessor` → `Renderer`, `ProcessingPlan` → `RenderPlan`, `DecisionRequest` → `Situation`, `DecisionController` → `DecisionMaker`, `ValidationResult` → `VerificationResult`, `Run` → `RunRecord`, `verify_wav_artifact` → `check_wav_integrity`. Not renamed, as planned: `AudioAnalyzer`, `ProcessingSpec`, `ExecutionReceipt`, `ExecutionStatus`, `ExecutionIssue`, `DecisionResponse`, `RollbackReceipt`, admission names, and field or parameter names such as `decision_request`.
- Method: a one-off token-level script (scratchpad) renamed NAME tokens exactly, and whole words inside strings and comments; for `Run`, an English word, only the label form `Run.<field>` and the exact string `"Run"`. 454 edits in 29 files across `src` and `tests`, no alias left behind.
- Plan amendment: section 7a said error messages stay unchanged. Followed literally, messages such as `"ProcessingPlan.execution_id"` would have named a class that no longer exists, while messages built from `cls.__name__` would change anyway. Class names inside docstrings, comments and exception messages are therefore renamed too. Recorded values are unchanged and were checked: enum values, failure-code strings such as `input_verification_failed`, and `VersionRef` names. No changed string literal in `src` contains anything other than a renamed name. No test matched on an old name.
- G8: the restored signature baselines in `tests/unit/test_public_contracts.py` were rebased in the same change; they refer to the renamed objects and no signature changed.
- Evidence (Claude Code, Windows 11, `uv run`): full suite 2,385 passed, 3 skipped in 2 of 2 runs (same count as before, as expected for a pure rename); `ruff check`, `ruff format --check src tests` and `uv lock --check` pass; `autonomous-mixing --help` works; no old identifier remains in `src` or `tests` (only stale `__pycache__` files and English uses of "Run").
- Docs outside the code (ADRs, overview, conventions vocabulary) are updated in M7; accepted ADRs keep the names of their time.

## 2026-11-04 — Codex review of the M4 correction and M5: passed
- Codex reviewed `5860bde` (restored surviving-contract checks) and `a61c5cd` (M5 vocabulary renames) and reported that the review passed; the owner relayed the result without further findings. ADR-027 migration steps M0 to M5 are therefore reviewed. Remaining: M6 (`slots=True`, optional, not decided) and M7 (documentation).

## 2026-11-04 — ADR-027 migration step M7 (documentation) and close of the migration
- Owner decision: M6 (`slots=True` on all records) is skipped. Records are already frozen and their field types are checked (ledger G11); `slots=True` stays optional and can be added later as its own step if a concrete need arises.
- `docs/architecture/overview.md` edited in place, not regenerated: a new "Layout" section maps every package and module to its contents and former location, lists the packages not yet created and the enforcing tests, and states that names follow the M5 vocabulary (with the mapping in the migration plan). The former domain, application and infrastructure sections keep their component descriptions under new headings, each with a dated "superseded in part" note; their dependency tables, compatibility policies and the ADR-022 to ADR-026 import-rule table are replaced by superseded notes pointing to the ADR-027 rules and `tests/architecture/`. Module paths and identifiers in the remaining prose follow the new layout, references to the four retired test files are marked as retired, two open questions are marked answered (adapter import boundary; the OpenBLAS cause of the import-order failure), and one entry lists the migration follow-ups (G12 SR-10 tests, G2 within-package acyclicity, the loop-walkthrough contract questions).
- `engineering-conventions.md`: status completed, `CheckedAudio` instead of `VerifiedAudio`, `slots=True` described as optional after M6 was skipped. `gain-mix-processor-design.md` (ADR-026's design page) keeps its original names and paths with a note mapping them to the current ones. `CLAUDE.md` state line updated. The migration plan is marked completed and kept as the migration record. Accepted ADRs are unchanged and keep the names of their time.
- Not changed: `docs/project/roadmap.md` and `docs/project/requirements.md`. The migration changes no milestone exit criterion or requirement status, so neither needs an update; the roadmap's M3 (Claude adapter, planned for Nov 2–8) is not done, and whether its dates move is an owner decision.
- Checks: every relative Markdown link in the edited files resolves; full suite 2,385 passed, 3 skipped (`uv run`); no code changed.
- Migration summary: ADR-027 steps M0–M5 and M7 are complete; M0–M5 were reviewed by Codex, this documentation step is not yet reviewed. Next development step: the control loop in `core.loop` (roadmap M4 vertical slice), starting from the open contract questions in section 5 of the migration plan.

## 2026-11-04 — Control-loop increment 1: pure budget gate (Task 1 of the budget-gate plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-04-control-loop-budget-gate-plan.md`, implementing the counter and deadline semantics of the approved attempt contract (sections 25–26, 29). Base `41ed7cd` on `docs/thesis-report`; the planning documents under `docs/superpowers/` were untracked and are preserved.
- Added to `core.records.budgets`: `BudgetOperation`, `BudgetBlockReason`, frozen `BudgetGrant` and `BudgetBlock` (a block rejects a reason unrelated to its operation) and `BudgetAssessment`. `BudgetLimits` and `BudgetUsage` are unchanged. New `core.loop.budgets.check_budget(operation, *, limits, usage, elapsed_seconds)`: elapsed time at or above its limit blocks first, then the operation's own inclusive count limit, then (render only) missing unused recovery capacity; otherwise it returns the usage after one charge of that operation. Recovery is not blocked by exhausted decision/attempt/render counters; overruns are not clamped; large integer counts stay exact. The architecture inventories gained exactly the five record names and `loop.budgets: check_budget`.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the record tests failed at collection with `ImportError` before the records existed and then passed; the behavior tests failed at collection with `ModuleNotFoundError` for `core.loop.budgets` before it existed and then passed (113 tests in `tests/unit/test_loop_budgets.py`). Mutation probes, each reverted (file restored byte-identical): removing the render recovery-capacity guard failed 2 tests; allowing a count equal to its limit failed 21 tests.
- Checks: architecture and public-contract tests 126 passed; full suite 2,498 passed, 3 skipped (POSIX-only); `ruff check .` and `ruff format --check src tests` pass; `autonomous-mixing --help` works; `uv lock --check` passes; `pyproject.toml`, `uv.lock` and every package initializer are unchanged.
- Limits: this is budget-enforcement groundwork only. A grant is a proposed charge, not authorization, a reservation or proof of dispatch; no live counter, clock, recovery reservation, dispatch, retry, journal or terminal reason exists, and there is no runnable control loop. QR-04 and OP-04 are not met; no research result follows. Not yet reviewed by Codex; uncommitted.

## 2026-11-04 — Control-loop increment 2A: diagnosis records (Task 1 of the diagnosis-records plan)
- Scope: Task 1 (Steps 1–3) of `docs/superpowers/plans/2026-11-04-control-loop-diagnosis-records-plan.md`, giving the attempt contract's section 12 (candidates, evidence strength, coverage) an immutable record form. Base `77a925d` (budget gate, reviewed and committed); the untracked diagnosis plan and prompt are preserved.
- Added `ProblemCandidateId` and `DiagnosisCoverageId` to `core.records.identifiers` and the new module `core.records.diagnosis` (allowed siblings `identifiers`, `invariants`, `observation`, `project`): `ProblemFamily`, `UncertaintyRepresentation` (qualitative/uncalibrated only), `DiagnosisCoverageStatus` (assessed/unavailable/incomplete), `DiagnosticEvidence`, `DiagnosisCoverage`, `ProblemCandidate`, `DiagnosisReport` and `validate_diagnosis_references(report, *, state, scope, observations)`. Candidates are bound explicitly to one coverage row (same family and method, contained scope); UNAVAILABLE rows carry no candidates and INCOMPLETE rows only insufficient ones. The validator checks state identity, run-scope containment, observation types and unique IDs, and current-checkpoint source provenance of cited evidence (retained members with older production revisions pass; superseded artifacts fail), and requires insufficiency when all cited results are `Unavailable`.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the constructor tests failed at collection with `ModuleNotFoundError` for `core.records.diagnosis`, then passed (103); the reference tests failed at collection with `ImportError` for `validate_diagnosis_references`, then passed (140 in `tests/unit/test_diagnosis_records.py`). One own test expectation was corrected during green: a coverage scope with an unknown track is rejected by the snapshot's known-track check, so it became a separate test. Mutation probes, each reverted (file restored byte-identical and rerun after formatting): dropping the report/state revision check failed 3 tests; allowing candidates under UNAVAILABLE coverage failed 2; omitting current-checkpoint source validation failed 3.
- Checks: architecture and public-contract tests 126 passed; full suite 2,638 passed, 3 skipped (POSIX-only); `ruff check .` and `ruff format --check src tests` pass; `autonomous-mixing --help` works; `uv lock --check` passes; dependency files, package initializers and existing record definitions are unchanged.
- Limits: descriptive contract groundwork only. No detector, DSP method, threshold, calibrated probability, action gate, `core.diagnosis` package or `Situation` integration exists; the reference check establishes structure and provenance, not that a method ran or that a candidate is perceptually real. D11 remains open; FR-05 and FR-06 are not met. Not yet reviewed by Codex; uncommitted.

## 2026-11-04 — Control-loop increment 2B: action capability view (Task 1 of the action-capabilities plan)
- Scope: Task 1 (Steps 1–3) of `docs/superpowers/plans/2026-11-04-control-loop-action-capabilities-plan.md`, giving the attempt contract's permitted-action view (sections 11, 14, 28) a lower-level record form and a pure builder. Base `a8fb623` (diagnosis records, committed); the untracked plan and prompt are preserved.
- Added `core.records.capabilities` (allowed siblings `identifiers`, `invariants`, `observation`): `GainBounds`, `RendererCapabilities`, `AvailableTrackGain`, `ActionCapabilityView`. Added `core.admission.capabilities.build_action_capability_view(*, state, scope, context, policy, renderer)`: validates scope, context, policy project and every permission track before filtering; then, in scope order, omits protected tracks, tracks without permission, all tracks when the renderer declares no gain support, and disjoint ranges, and otherwise advertises the exact intersection of policy and renderer bounds. Existing admission, preflight, permission and decision records are unchanged; architecture inventories gained exactly the four records, the `capabilities` edges and `admission.capabilities: build_action_capability_view`.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the record tests failed at collection with `ModuleNotFoundError` for `core.records.capabilities`, then passed (44); one own fixture defect (a `scope=None` override silently replaced by the default scope) was corrected to a wrongly typed scope. The builder tests failed at collection with `ModuleNotFoundError` for `core.admission.capabilities`, then passed (71 in `tests/unit/test_action_capabilities.py`). Mutation probes, each reverted (file restored exactly): removing protected-track filtering failed 3 tests; using `min` for the lower bound failed 8; omitting validation of unknown permission tracks failed 3.
- Checks: architecture and public-contract tests 126 passed; full suite 2,709 passed, 3 skipped (POSIX-only); `ruff check .` and `ruff format --check src tests` pass; `autonomous-mixing --help` works; `uv lock --check` passes; dependency files and package initializers are unchanged.
- Limits: a descriptive view only, not execution permission. `admit_action` does not yet enforce the renderer descriptor or advertised scope; no driver supplies a renderer descriptor; the view is not in `Situation`; gain bounds remain a D5/configuration decision; FR-07, FR-08 and FR-11 are not met. Not yet reviewed by Codex; uncommitted.

## 2026-11-04 — Control-loop increment 2C: compact decision feedback (Task 1 of the feedback-records plan)
- Scope: Task 1 (Steps 1–3) of `docs/superpowers/plans/2026-11-04-control-loop-feedback-records-plan.md`, giving the attempt contract's compact feedback (sections 13–15) an immutable record form. Base `53ded0a` (action capability view, committed); the untracked plan and prompt are preserved.
- Added `DecisionCallId` to `core.records.identifiers` and `core.records.feedback` (allowed siblings `identifiers`, `invariants`, `actions`, `observation`, `verification`, `results`, `budgets`, `project`) with the 14 planned names: `ActionFeedbackDisposition`, `FeedbackStage`, `ObservationFeedback`, `ActionFeedback`, `NoChangeFeedback`, `AbstentionFeedback`, `ContextRequestFeedback`, `InvalidResponseFeedback`, `PortFailureFeedback`, `NotDispatchedFeedback`, `FeedbackOutcome`, `DecisionFeedback`, `DecisionHistory` and `validate_decision_history`. The records inventory was updated in two stages: the first twelve names with Step 1, `DecisionHistory` and `validate_decision_history` with Step 2.
- Interpretation recorded for review: an UNRESOLVED action may not carry a VERIFIED rollback (that outcome is ROLLED_BACK), so a verified restoration is never summarized as unresolved. History checks run per entry in order (run, project, sequence, chain, usage, candidate freshness, observation revisions and contents) before the ID-uniqueness checks.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the record tests failed at collection with `ModuleNotFoundError` for `core.records.feedback`, then passed (158); the history tests failed at collection with `ImportError` for `DecisionHistory`, then passed (203 in `tests/unit/test_decision_feedback.py`). Own test defects corrected during green: a fixture override path for `disposition`, missing copied evidence in one rolled-back case, a default selection fixed to `r1` instead of the entry's before revision, a stale-chain case without a matching selection and a usage case that did not decrease. Mutation probes, each reverted (file restored exactly): letting an ACCEPTED action select any revision failed 2 tests; dropping chain continuity failed 1; dropping the conflicting-observation-content check failed 2.
- Checks: architecture and public-contract tests 126 passed; full suite 2,912 passed, 3 skipped (POSIX-only); `ruff check .` and `ruff format --check src tests` pass; `autonomous-mixing --help` works; `uv lock --check` passes; dependency files, package initializers and existing record definitions are unchanged.
- Limits: a compact descriptive prefix only. No projection builder from a full trace, raw provider capture, persistent journal, routing, retries, physical integrity verification, No Change decision variant or `Situation` integration exists; FR-06, FR-12 and QR-03 remain incomplete. Not yet reviewed by Codex; uncommitted.

## 2026-11-04 — Codex review of increment 2C: UNRESOLVED narrowing withdrawn (correction to the 2C entry)
- Codex reviewed the uncommitted feedback records at `53ded0a` and found one P2 deviation: the 2C entry's interpretation that "an UNRESOLVED action may not carry a VERIFIED rollback" was an unsupported narrowing. The plan's rule is an OR: uncertain execution, or a failed/uncertain rollback. Execution uncertainty and saved-state integrity are separate facts; restoring the saved reference need not account for every effect of an interrupted execution, and existing `CorrectionAttempt` accepts UNCERTAIN execution with a VERIFIED rollback as UNRESOLVED. That interpretation is superseded; the 2C entry above is left unchanged.
- Correction: the extra condition is removed from `ActionFeedback`, and its docstring now states the OR rule. FAILED or NOT_STARTED execution with a VERIFIED rollback is still rejected under UNRESOLVED, because neither unresolved condition applies. Execution status and recorded disposition are kept as supplied; nothing is canonicalized to ROLLED_BACK, and `CorrectionAttempt` is unchanged.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the rejecting regression (UNCERTAIN execution plus VERIFIED rollback) was replaced by a NOT_STARTED-plus-VERIFIED rejection and a new passing test over all six permitted UNRESOLVED stages, which also builds a `DecisionFeedback` selecting its known before revision. It failed 6 cases before the fix and passed after. An exhaustive scratch matrix (disposition, stage, execution status, rollback status, verification verdict, attempt presence: 6,480 cases) against an oracle written from the plan table found 0 mismatches. The three earlier mutation probes still fail 2, 1 and 2 tests.
- Checks: `tests/unit/test_decision_feedback.py` 209 passed; architecture and public-contract tests 126 passed; full suite 2,918 passed, 3 skipped (POSIX-only); `ruff check .` and `ruff format --check src tests` pass; `autonomous-mixing --help` works; `uv lock --check` passes. Codex's own run (repository .venv) reported 2,898 passed, 17 skipped, with the extra skips from hard-link/junction permissions. Uncommitted; awaiting confirmation of the correction.

## 2026-11-05 — Control-loop increment 2D: enriched decision input (Task 1 of the Situation-integration plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-05-situation-integration-plan.md` (spec `docs/superpowers/specs/2026-11-05-situation-integration-design.md`, approved by the owner on 2026-11-05; attempt contract, sections 11–15). Baseline: branch `feature/budget`, HEAD `1feb49c`, clean tree apart from the three untracked planning documents; uv 0.13.7 at the owner-supplied path; baseline full suite 2,918 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests`, `autonomous-mixing --help` and `uv lock --check` passed.
- API break: `Situation` keeps `state, context, controller, observations, usage, limits` and appends six required fields without defaults: `run_id: RunId`, `scope: AnalysisScope`, `criteria: AcceptanceCriteria`, `diagnosis: DiagnosisReport`, `capabilities: ActionCapabilityView`, `history: DecisionHistory`. Production change only in `core/records/decision.py`: type checks; run scope against the snapshot; every criteria selector against the snapshot and contained in the run scope (local private helper; closed endpoints; explicit contained band when the run scope restricts frequency); `validate_diagnosis_references`; capabilities bound to state project and revision, context ID and version and exactly the run scope; `validate_decision_history` against the independent `run_id`, the state and `usage`, which includes this call's charge. New records edges for `decision`: `capabilities`, `diagnosis`, `feedback`, `verification` only.
- Callers: the three `Situation` constructors were all in tests (`test_action_admission.py`, `test_execution_preflight.py`, `test_application_contracts.py`). Each gained an explicit `_situation_inputs` helper (one labelled UNAVAILABLE diagnosis row because no method exists, an empty capability view, criteria within the run scope, the empty first-call history); their usage already charged one call, so no uncharged snapshot needed migrating. The usage-beyond-limits test now supplies the complete prefix of eight earlier calls for its nine charged calls instead of weakening history validation. In `test_application_contracts.py` the new fields are derived from the final state and context only when those are valid records, so the wrong-type cases still fail on their own field. No existing assertion was removed or relaxed. The public signature baseline was extended for `Situation` only.
- Interpretation recorded for review: `DiagnosisReport` requires at least one coverage row, so the spec's "empty coverage" is tested as coverage that reports no problem (an ASSESSED row without candidates and an UNAVAILABLE row), not as an empty tuple. `DiagnosisReport` is unchanged.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_situation_integration.py` (74 tests) failed 74 of 74 before the change (`unexpected keyword argument 'run_id'`). Two of my tests first passed vacuously (omission tests via the old constructor's keyword error; one wrong-type case that failed inside the fixture); both were tightened to assert the missing field and the attributed field before implementation. After the change: 74 passed; three fixture mistakes (an over-long observation and two capability views advertising a track outside their scope) were corrected in the tests, not in production code. Mutation probes on the final code, each restored byte-identically (SHA-256 checked): capability revision check omitted 1 failure; diagnosis reference validation omitted 3; history validation omitted 6; criteria time end bound relaxed by 1 s 4.
- Checks: see the handoff; no dependency files changed.
- Limits: no metric-catalog, unit or render-Nyquist check (no analysis or render spec is carried); no binding to an authoritative run configuration, policy or renderer; `run_id` does not prove a run exists; advertised capabilities are not authorization (`admit_action` and preflight unchanged); decision outcomes unchanged (no No Change variant, context-question requirement or structured justification yet); no loop, provider, detector or requirement completion. Left uncommitted for Codex review.

## 2026-11-05 — Control-loop increment 2E: decision outcomes and proposal references (Task 1 of the decision-outcomes plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-05-decision-outcomes-plan.md` (spec `docs/superpowers/specs/2026-11-05-decision-outcomes-design.md`, schema approved by the owner on 2026-11-05; attempt contract, sections 12–15). Baseline: branch `feature/budget`, HEAD `2850551` (increment 2D committed), clean tree apart from the three untracked planning documents; uv 0.13.7; full suite 2,992 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests`, `autonomous-mixing --help` and `uv lock --check` passed.
- Production changes only in `core/records/decision.py` and `core/ports/decision.py`. New `ActionJustification(reasoning, uncertainty, assumptions, limitations)` and `NoChange(explanation)`. Intentional API changes: `ProposeAction` appends required `candidate_ids` (nonempty, distinct `ProblemCandidateId`) and `justification`; `Decision.outcome` becomes `ProposeAction | NoChange | Abstain`; `Abstain(MISSING_CONTEXT)` requires at least one question (signature and enum values unchanged). `validate_decision_response` additionally requires selected candidates to exist in `request.diagnosis` and their evidence to be cited (subset; extra evidence allowed; unselected candidates ignored). `validate_decision_references` and `admit_action` are unchanged; admission therefore rejects bad candidate references as INVALID_REFERENCES first and a valid NoChange as NOT_AN_ACTION after the policy-project check.
- Callers and migration: five test files built proposals (`test_action_decision.py`, `test_execution_records.py`, `test_application_contracts.py`, `test_action_admission.py`, `test_execution_preflight.py`). Each proposal now names candidate `cand-1` and a labelled fixture justification. Where response validation runs (contracts, admission, preflight), the 2D `_situation_inputs` helper gained an `evidence` argument that adds one labelled ASSESSED test-double coverage row and candidate `cand-1` citing the file's actual observation (`o1` or `o-a`); without it the earlier UNAVAILABLE row remains. In the contracts fixture the candidate is added only when `o-a` is among the supplied observations, so its negative cases keep failing on their own field. The enum-coverage test supplies a question for MISSING_CONTEXT, and the invalid-request test gained an explicit empty-questions rejection case. No existing assertion was removed or relaxed. Records inventory: `ActionJustification` and `NoChange` added. Public contracts: `ActionJustification`, `ProposeAction` and `NoChange` constructor baselines and the `Decision` outcome union pinned.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_decision_outcomes.py` (47 tests) failed at collection with `ImportError` for `ActionJustification` before the change; a probe on the unchanged code showed `Abstain(MISSING_CONTEXT)` constructing without questions and the outcome union as `(ProposeAction, Abstain)`. After the change: 47 passed, after correcting one fixture mistake (single-track observations had been given a three-track scope). Mutation probes on the final code, each restored byte-identically (SHA-256 checked): missing-context question check removed 2 failures; candidate existence check removed 3 (the missing candidate then surfaces as a `KeyError` instead of the specified `ValueError`); selected-candidate evidence inclusion removed 2; the selected tests passed again after restoring (119).
- Checks: see the handoff; no dependency files changed.
- Limits: structural references only, not the semantic evidence/context gate; no sufficiency check of candidate evidence, no target-to-candidate scope rule, no capability enforcement, no criteria evaluation or success claim for NoChange; ending a run on missing context is loop and driver work. No requirement is met by this increment alone. Left uncommitted for Codex review.

## 2026-11-06 — Control-loop decision gate (Task 1 of the decision-gate plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-06-decision-gate-plan.md` (owner-approved gate contract in that plan; extends attempt contract, sections 12–15). Baseline: branch `feature/budget`, HEAD `ab8cb3f` (increment 2E committed; `NoChange`, `ActionJustification`, candidate IDs and the three-way outcome union present), tree clean apart from the untracked plan; uv 0.13.7; full suite 3,040 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests`, `autonomous-mixing --help` and `uv lock --check` passed.
- Added `core.records.decision_gate` (frozen `InvalidResponse`, `KeepState`, `RequestContext`, `DeclineAction`, `EvidenceBlocked`, `ReadyForAdmission` and the union `DecisionGateResult`; imports only `decision`, `identifiers`, `invariants`) and `core.admission.decision_gate.assess_decision(situation, response)`: argument type checks, one call to `validate_decision_response` (its `ValueError` becomes `InvalidResponse` with the original message; other exceptions propagate), then NoChange → KeepState, MISSING_CONTEXT → RequestContext, other abstentions → DeclineAction, and per-candidate evidence for proposals (blocked if marked insufficient or none of its own observations is available; all blocked IDs in proposal order) → EvidenceBlocked or ReadyForAdmission. Architecture inventories: the new records module with its exact edges and seven public names, and `admission.decision_gate` with `assess_decision`. `admit_action`, its tests and every other production module are unchanged.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_decision_gate.py` (53 tests) failed at collection with `ModuleNotFoundError` for `core.admission.decision_gate` before the change, then passed. Fixtures are labelled metadata: one test-double diagnosis whose candidates cite the fixture's own observations, two of them `Unavailable` and one a measured zero, with the diagnosis order deliberately different from the proposal orders. Mutation probes on the final code, restored byte-identically (SHA-256 checked): insufficiency flag ignored 2 failures; blocked IDs reported in diagnosis order 1; MISSING_CONTEXT routed to DeclineAction 2; availability check ignored 0 (the probe survived).
- Finding (surviving probe): `validate_diagnosis_references`, which every `Situation` runs, already requires a candidate whose cited results are all `Unavailable` to be marked insufficient. In any valid `Situation` the insufficiency flag therefore blocks such a candidate first, and the gate's availability rule can never be the deciding check. The rule matches the approved contract and is kept as defence in depth; demonstrating it would require bypassing record validation, which was not done. Open for review: whether to keep the redundancy or test it through a deliberately invalid-state fixture.
- Checks: see the handoff; no dependency files changed.
- Limits: standalone gate only; no loop calls it, no routing, rendering, budget charging or persistence; `ReadyForAdmission` is not permission and applies no scope, capability or gain rule; `KeepState` claims no success; `RequestContext` does not end a run by itself. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-06 — Control-loop verification evidence matching (Task 1 of the verification-evidence plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-06-verification-evidence-plan.md` (owner-approved contract in that plan; evidence portion of attempt contract, sections 19–20). Baseline: branch `feature/budget`, HEAD `cee8220` (decision gate committed), tree clean apart from the untracked plan; uv 0.13.7; full suite 3,093 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests`, `autonomous-mixing --help` and `uv lock --check` passed.
- Added `core.records.verification_evidence` (`SourceRequirement`, `MeasurementDefinition`, `StateEvidence`, `EvidenceUnavailableCode`, `MatchedEvidence`, `EvidenceUnavailable`, union `EvidenceMatch`) and `core.verification.evidence.match_evidence(definition, evidence)` with the plan's precedence: exact metric/scope (MISSING, then AMBIGUOUS before anything else), settings and declared alignment, `validate_observation_sources` against the bundle state's checkpoint (only `ValueError` converted), ordered source subjects, exact source metadata, Unavailable result, unit. Architecture inventories: the new records module with its six edges and seven public names; `verification.evidence` with `match_evidence`. No other production module changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_verification_evidence.py` (71 tests) failed at collection with `ModuleNotFoundError` for `core.verification.evidence`, then passed. Fixtures are labelled metadata: state r2 retains stem s1 produced at r1 next to a fresh stem s2 and a summed mix with the same track coverage, with stem s2-old superseded; state r3 has fresh IDs for the same subjects. Covered: every code and its precedence, the original observation returned on success, measured zero, retained member, fresh candidate IDs, superseded non-member, timeline and Nyquist coverage, reordered stems, summed mix versus stem pair, kind and contributor order, each metadata field, settings and alignment, units, ambiguity with one otherwise usable match, and propagation of non-`ValueError` failures. Mutation probes on the final code, restored byte-identically (SHA-256 checked): ambiguity resolved by taking the first match, contributor order ignored, declared alignment not compared, frame count not compared; each caused 1 failure.
- Checks: see the handoff; no dependency files changed.
- Limits: declared-metadata matching only; no physical alignment, file integrity, cross-state binding, method validity or threshold justification; definitions supplied explicitly; no conditions, verdicts or loop integration (the multi-state verifier is the next task). No requirement status changes. Left uncommitted for Codex review.

## 2026-11-06 — Control-loop verification verdicts (Task 1 of the verification-verdict plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-06-verification-verdict-plan.md` (owner-approved; attempt contract, sections 19–21). Baseline: branch `feature/budget`, HEAD `25eba30` (evidence matcher committed), tree clean apart from the untracked plan; full suite 3,164 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Added `core.records.verification_assessment` (`ConditionMeasurement`, `VerificationAssessment`) and `core.verification.assessment.assess_verification(request)`: one check per condition in configuration order, each operand matched with the condition's bound definition through `match_evidence`, exact stored-scalar comparisons, the plan's target-status and INITIAL/ATTEMPT verdict precedence, and `validate_verification_references` on the result. Architecture inventories: the new records module with four edges and two public names; `verification.assessment` with `assess_verification`. No other production module changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_verification_assessment.py` (128 tests) failed at collection with `ModuleNotFoundError` for `core.verification.assessment`, then passed. Fixtures are labelled metadata (states r1 initial, r2 before retaining the r1 stem, r3 candidate with a fresh source ID or retaining the stem). Covered: binding coverage, selector and unit agreement including deferred INITIAL checks, baseline presence and revision rules, project, equal-revision and observation-ID consistency, identical reuse cited once, all four operators at and beside their boundaries for targets and absolute guards, both improvement directions at the exact minimum, delta guards in both directions, before-versus-initial baseline selection, stored-float arithmetic without tolerance (0.1 + 0.2 against 0.3; 0.3 - 0.1 against 0.2), float and integer differences that are not finitely representable, unavailable operand roles and codes, deferred INITIAL checks matched against no evidence, configuration order independent of binding order, matcher errors propagating, and independent ATTEMPT (15 cases) and INITIAL (7 cases) verdict tables. These include satisfied targets with a failing versus an unavailable improvement (ACCEPTED versus INCONCLUSIVE) and a failing guard rejecting while every other check is unavailable. Mutation probes on the final code, restored byte-identically (SHA-256 checked), each caused failures: rule 2 dropped (3), target UNAVAILABLE checked before FAIL (3), INITIAL delta guard compared with before (2), improvement minimum exclusive (2), identical IDs not deduplicated (1), nonfinite difference accepted (2).
- Checks: see the handoff; no dependency files changed.
- Limits: no loop consumes the result; state selection, rollback and acceptance remain loop work. Evidence agreement is declared-metadata matching only. No guard metrics, thresholds or minimum improvements are supplied or justified. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-06 — Control-loop verification routing (Task 1 of the verification-routing plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-06-verification-routing-plan.md` (attempt contract, sections 20–22 and 27). Baseline: branch `feature/budget`, HEAD `3926a29` (verdict computation committed), tree clean apart from the untracked plan; full suite 3,292 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Added `core.records.verification_routing.VerificationRoute` (seven members, lowercase values, standard library only) and `core.loop.verification_routing.route_verification(result, criteria)`, which checks types, runs `validate_verification_references` and maps mode, verdict and (for ATTEMPT acceptance) target status to a route. Architecture inventories: the new records module with an empty records edge set and one public name; `loop.verification_routing` with `route_verification`. No other production module changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_verification_routing.py` (38 tests) failed at collection with `ModuleNotFoundError` for `core.loop.verification_routing`, then passed. Fixtures are structurally consistent metadata results. Covered: exact members and values, an independent 15-row route table reaching all seven routes, rejected versus inconclusive with equal target status (INITIAL SATISFIED and UNKNOWN; ATTEMPT SATISFIED, UNMET and UNKNOWN), malformed argument types, criteria ID and version mismatches, checks not matching the criteria, five structurally inconsistent results, the validator running before routing, and result and criteria left unchanged.
- Checks: see the handoff; no dependency files changed.
- Limits: routes are future obligations; confirmed acceptance, verified restoration, budget checks, finalization and the terminal reasons belong to the coordinator. Routing does not authenticate a verdict. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-09 — Control-loop acceptance contract (Task 1 of the acceptance-contract plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-09-acceptance-contract-plan.md` (attempt contract, section 29). Baseline: branch `feature/budget`, HEAD `d3cedae` (verification routing committed), tree clean apart from the untracked plan; full suite 3,330 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Added `AcceptanceId`, `core.records.acceptance` (eleven public names), the `core.ports.acceptance.AcceptanceJournal` protocol with `validate_acceptance_commit_response` and `validate_acceptance_query_response`, and `core.loop.acceptance.validate_acceptance_event`, which reuses `derive_candidate_project_state` and `assess_verification`. Architecture inventories: the new identifier, the records module with six edges, the port's three names and the loop function. No other production module changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_acceptance_contracts.py` (103 tests) failed at collection with `ModuleNotFoundError` for `core.loop.acceptance`, then passed. Fixtures are labelled metadata: a one-track state r1, a gain action and CANDIDATE_READY receipt, the candidate r2 from the existing derivation and an ACCEPTED SATISFIED result from the real verifier. Covered: record shapes and required fields, sequence zero and increment, every event cross-link, CANDIDATE_READY status, stale expected state, candidates with a different gain, an altered artifact hash or a retained superseded stem, an inconsistent receipt, a tampered but structurally valid verdict, an ACCEPTED verdict the evidence does not support, identical duplicate evidence versus conflicting evidence, commit and query response identity (wrong event, altered event, wrong run, wrong ID, wrong result family), and the protocol shape with a scripted test double (response contracts only). Mutation probes on the final code, restored byte-identically (SHA-256 checked): derived candidate not compared (3 failures), verification not recomputed (2), committed event identity ignored (2), query run ignored (4), expected state not bound to before evidence (1), sequence increment not required (4), execution candidate revision not linked (1). The committed-response accepted-reference check survives its probe: `AcceptanceCommitted` already enforces that reference once the event is identical, so the check is defensive and unreachable today.
- Checks: see the handoff; no dependency files changed.
- Limits: no journal adapter, dispatch or coordinator; idempotent storage and compare-and-set behaviour await the in-memory journal. Run, attempt and decision membership, authoritative criteria and rendered-file integrity remain coordinator obligations. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-09 — In-memory acceptance journal (Task 1 of the memory-acceptance-journal plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-09-memory-acceptance-journal-plan.md`. Baseline: branch `feature/budget`, HEAD `e4c1c39` (acceptance contracts committed), tree clean apart from the untracked plan; full suite 3,433 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Added `adapters.journal` (docstring-only initializer) and `adapters.journal.memory.InMemoryAcceptanceJournal`: a NON_DURABLE one-run journal whose acknowledgement tuple is the committed prefix, with exact-duplicate idempotency checked before the expected-reference check, full-reference compare-and-set, definite queries and authority-unknown for other runs, serialized by one lock. `tests/architecture/test_adapters.py` gained the journal's exact edges (records `acceptance`, `identifiers`, `invariants`; no third-party packages), module-set and initializer checks and a fresh-process load-isolation test; existing assertions are unchanged. No production module outside the new package changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_memory_acceptance_journal.py` (31 tests) failed at collection with `ModuleNotFoundError` for `adapters.journal`, then passed. Events are labelled metadata built with the existing derivation and verifier and pass `validate_acceptance_event`. Covered: initial and type validation, read-only properties, first and chained commits, exact duplicates returning the original acknowledgement object after later commits (including an equal, separately built event), reused IDs with different contents, stale sequence and same-revision altered state, superseded heads, wrong-run commits and queries, historical query references, definite absence for unknown and refused IDs, fresh-instance history loss, two barrier-started competing commits (exactly one committed, prefix and head agree) and two test-only lost-acknowledgement wrappers resolved through queries; every response passes the port validators. Mutation probes on the final code, restored byte-identically (SHA-256 checked): head checked before duplicate lookup (3 failures), duplicate returns a new acknowledgement object (3), different event under a reused ID accepted (2), expected reference compared by revision only (3), wrong-run commit not refused (1), wrong-run query answered from this run (1), nonzero initial sequence allowed (2). Removing the lock survives: under the CPython GIL the barrier-started commits do not interleave inside `commit` in practice, and forcing the interleaving would need injected scheduling with a timeout, which the plan excludes.
- Checks: see the handoff; no dependency files changed.
- Limits: NON_DURABLE; no coordinator integration; the lock's necessity is argued, not demonstrated by a failing test; the engineering-conventions target layout does not list `adapters/journal/` (outside this task's paths). No requirement status changes. Left uncommitted for Codex review.

## 2026-11-09 — Follow-up: journal in the engineering-conventions layout
- At the owner's request, `docs/project/engineering-conventions.md` (target layout) now lists `adapters/journal/` (implements `AcceptanceJournal`; memory is NON_DURABLE, one run per instance) and names `AcceptanceJournal` among the port protocols. This resolves the layout gap recorded in the previous entry; the architecture overview's limit note was updated in place. Documentation only; no code or test changes. Left uncommitted for Codex review.

## 2026-11-09 — State-integrity contract (Task 1 of the state-integrity-contract plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-09-state-integrity-contract-plan.md` (attempt contract, sections 22, 28 and 29). Baseline: branch `feature/budget`, HEAD `063c8eb` (in-memory journal committed), tree clean apart from the untracked plan; full suite 3,466 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Added `core.records.integrity` (`ArtifactRootBinding`, `StateIntegrityRequest`, `IntegrityStatus`, `ArtifactIntegrityResult`, `StateIntegrityReport`) and `core.ports.integrity` (`StateIntegrityInspector`, `validate_state_integrity_response`). The hash-shape check reuses the private `_SHA256_HEX` pattern from `core.records.artifacts`, so `AudioArtifact` and integrity results accept exactly the same digests. Architecture inventories: the records module with four edges and five names; the port's two names. No other production module changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_state_integrity_contracts.py` (89 tests) failed at collection with `ModuleNotFoundError` for `core.ports.integrity`, then passed. Fixtures are labelled metadata on a three-track state r2: a retained stem produced at r1, a fixed input that is also a current member, a mix, and two superseded fixed inputs listed in a non-track gain order. One drafted fixture (a fixed input shared by two tracks) was replaced because `TrackGainState` requires each input to be a stem of exactly its own track, so that case cannot be constructed; deduplication is covered by the member-and-input case. Covered: required order and deduplication, older production and superseded inputs, binding order freedom, missing, duplicate, extra and empty bindings, types, immutability, hash shape (uppercase, length, non-hex, whitespace, non-string), VERIFIED hash equality, FAILED and UNCERTAIN with matching, different or absent hashes, coverage (missing, duplicate, order, foreign, altered location or hash, empty), aggregate precedence and its derivation, the protocol shape and exact request binding (other roots, reordered bindings, other state, an equal rebuilt request). Mutation probes on the final code, restored byte-identically (SHA-256 checked): fixed inputs not deduplicated (14 failures), superseded fixed inputs omitted (module fixture fails at collection), extra bindings ignored (1), VERIFIED hash equality not required (1), coverage compared by ID set (4), uncertainty dominating failure (3), uppercase hash accepted (2), response compared by state only (2).
- Checks: see the handoff; no dependency files changed.
- Limits: structure only; VERIFIED is an inspector claim until the file-backed inspector supplies evidence; integrity is independent of journal authority and is not restoration or publication. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-09 — File-backed state inspector (Task 1 of the file-state-inspector plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-09-file-state-inspector-plan.md`. Baseline: branch `feature/budget`, HEAD `6bb883b` (state-integrity contracts committed), tree clean apart from the untracked plan; full suite 3,555 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Added `adapters.rendering.state_integrity.FileStateIntegrityInspector`, reusing `resolve_artifact_location`, `check_resolved_wav_integrity` (its `verified_sha256`) and the verifier's private `_require_limit` inside the same adapter. `tests/architecture/test_adapters.py` gained the module's exact edges (rendering `integrity` and `locations`; records `artifacts`, `integrity`, `invariants`; no direct third-party imports) and a fresh-process test that it loads no other adapter, gain/mix or WAV-output module, driver, stage or provider; existing assertions are unchanged. No other production module changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_file_state_integrity.py` failed at collection with `ModuleNotFoundError` for `adapters.rendering.state_integrity`, then passed; final count 68 tests. WAV files are tiny temporary numerical fixtures in `tmp_path` on generic tracks. Native evidence (19 tests, real files on this platform): every required artifact verified with its observed hash and original object, relative and absolute locations, a superseded fixed input under its own root, one inspection per member-and-input artifact, configured limits passed through, root snapshot after caller mutation, missing file, changed content (hash mismatch, no invented hash), metadata mismatch and invalid WAV with correct hashes, non-finite samples, a directory at the location, wrong-root not-found, absolute location outside its root, URI location, a root that is a file, the file-size limit, an unconfigured root key, failure dominating uncertainty, continued coverage after failures, and file hashes unchanged by inspection. Injected evidence (24 tests, labelled): every location and integrity failure code mapped exactly with inspection continuing (covers NOT_READABLE, RESOLUTION_LOOP, STALE_RESOLUTION and the verifier's NOT_FOUND and UNSUPPORTED_PATH, which this platform cannot produce reliably after resolution), stale resolution raised by the verifier, propagation of OSError, MemoryError, RuntimeError and plain ValueError from either stage, and a verifier reporting an inconsistent hash. Other tests (25) cover construction, port shape and mapping-table completeness. Every report passed `validate_state_integrity_response`. Mutation probes on the final code, restored byte-identically (SHA-256 checked): roots not snapshotted (1 failure), limits swapped (1), expected hash invented on failure (11), integrity failure stopping inspection (15), unreadable file as FAILED (1), stale resolution as FAILED (2), unconfigured root raising (2), verified hash copied from the record (1; caught by the inconsistent-verifier test added after this probe first survived).
- Checks: see the handoff; no dependency files changed.
- Limits: captured-bytes evidence only; no race-free confinement, immutability, alignment, restoration or authority; no wall-clock bound; not yet called by a coordinator. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-09 — Acceptance reconciliation (Task 1 of the acceptance-reconciliation plan)
- Scope: Task 1 of `docs/superpowers/plans/2026-11-09-acceptance-reconciliation-plan.md` (attempt contract, sections 22, 28 and 29). Baseline: branch `feature/budget`, HEAD `3ac2831` (file-backed state inspector committed), tree clean apart from the untracked plan; full suite 3,625 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Added `core.records.reconciliation` (`ReconciliationOutcome`, `ReconciliationResult`) and `core.loop.reconciliation.reconcile_acceptance`, reusing `validate_acceptance_event`, `validate_acceptance_query_response` and `validate_state_integrity_response`; outcomes are chosen with exhaustive `match`/`assert_never` over the authority type and the integrity status. Architecture inventories: the records module with two edges and two names; `loop.reconciliation` with `reconcile_acceptance`. No other production module changed.
- Test-first evidence (Claude Code, Windows 11, `uv run --locked`): the new `tests/unit/test_acceptance_reconciliation.py` (65 tests) failed at collection with `ModuleNotFoundError` for `core.loop.reconciliation`, then passed. The event comes from the existing derivation and the real verifier on generic identities; integrity reports are labelled metadata records. Covered: exact outcome members, valid and invalid result shapes, all seven outcomes with original reference objects, known candidate authority with a partially failed report keeping the authoritative reference and no verified reference, confirmed acceptance versus verified previous state, unknown authority rejecting tempting verified previous-state or candidate evidence, missing request or report, evidence about the wrong state, the same revision with altered metadata, a report for other root bindings, any root choice when the report answers the supplied request, wrong run or acceptance identity in all three answer types, a found event with altered contents under the same IDs, an equal rebuilt event, a tampered verification, type checks, propagation of unexpected errors and the keyword-only signature. Mutation probes on the final code, restored byte-identically (SHA-256 checked): event not validated (3 failures), authority identity not validated (8), integrity evidence allowed with unknown authority (4), found event compared by IDs only (1), request state compared by revision only (1), report not bound to the request (2), found and absent verified outcomes swapped (4), uncertain reported as failed (2), verified reference allowed on failure outcomes (3).
- Checks: see the handoff; no dependency files changed.
- Limits: serial-run assumption for the absent branch; no port calls, selection, recording or rollback receipts; these remain coordinator obligations. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-09 — Coordinator runtime contracts (resumed implementation)
- Scope: runtime-contract portion of `docs/superpowers/plans/2026-11-09-coordinator-runtime-contracts-plan.md`, following the approved controlled-coordinator design. Codex resumed Claude's partial uncommitted implementation on `feature/budget` at `888fcb4` at the owner's request. The inherited tree already contained runtime records, ports, the measurement-validator extraction, architecture inventories and tests. Its focused/assessment/public-contract/architecture checks returned 383 passed, with lint and formatting passing. Claude's original test-first evidence was unavailable in this session and is not claimed as independently observed.
- Implemented records: `DecisionRetryPolicy`, `ClockReading`, `DiagnosisRequest`, `RunRenderRequest`, `RenderPreparationFailure`, `RunRenderOutcome` and `RunRequest` in `core.records.coordinator_runtime`. Implemented ports: `DiagnosisSource`, `RunRenderer`, `RunClock`, `IdentitySource`, `validate_diagnosis_response` and `validate_run_render_response`. The shared `validate_condition_measurements` was extracted from `VerificationAssessment` and reused by `RunRequest`. New inventory edges are explicit and the records graph remains acyclic. Package initializers and dependency files are unchanged.
- Codex found and corrected three before-state binding gaps. A render request accepted the current processed stem as its fixed target input, a stem ID as the current mix, and a mix with incomplete recipe contributors. Three new regressions failed with DID NOT RAISE before correction and passed after it. The request now checks the target's configured processing baseline and a current MIX with the recipe contributors. These strengthen the established absolute-gain and mix-reconstruction semantics. The new runtime test file contains 117 tests, including these regressions. Eleven direct tests of the extracted measurement validator retain the existing assessment assertions.
- Final verification with the repository .venv: focused runtime, assessment, public-contract and architecture tests 386 passed; full suite 3,804 passed, 17 skipped. Skips comprise three platform cases and fourteen hard-link/junction permission cases in the Codex execution environment. Ruff lint and `ruff format --check src tests` passed (116 files); CLI help exited 0. `uv lock --check --offline --python .venv/Scripts/python.exe` passed with an explicitly writable cache directory (31 resolved packages). A fresh read-only reviewer independently ran 318 runtime/assessment/core-architecture tests and found no actionable issues.
- Limits: contracts and metadata fixtures only. Ordered recording and terminal envelopes are the next part of design Task 1, followed by the serial coordinator. Clock progression, identity freshness, retry execution, authoritative policy/capability enforcement and actual diagnosis/outer-render implementations remain integration work. First real musical testing uses owner-provided FL Studio exports with generic track identities and later project-metadata ingestion. Requirement statuses are unchanged. Changes are left uncommitted for owner review.

## 2026-11-09 — Ordered run recording and completion contracts
- Scope: `docs/superpowers/plans/2026-11-09-run-recording-contracts-plan.md`, the remaining contract portion of the approved controlled-coordinator design. Codex implemented this task at the owner's request after Claude exhausted its token allowance. Baseline HEAD `888fcb4` on `feature/budget`; the completed uncommitted runtime-contract work was preserved. The prior full-tree check returned 3,804 passed and 17 platform/permission skips.
- Added `RunEventId`, 32 `TerminationReason` codes, typed dispatch/observation events, ordered trace and acceptance prefixes, append outcomes, the `RunJournal` Protocol and its response validators, and `RunReport`. `RunRecord.termination_reason` now requires the enum and FINISHED records also require `termination_explanation`, with coarse outcome/reason consistency checked. Existing run and execution fixtures were migrated explicitly. The trace sequence and acceptance sequence remain independent; pending intents and unknown append outcomes stay representable. Exact architecture inventories retain an acyclic records graph.
- Test-first evidence: the recording tests failed at collection because `core.ports.run_journal` was absent; the report tests failed because `core.records.run_report` was absent. New coverage totals 85 parametrized tests across `test_run_recording_contracts.py` and `test_run_report_contracts.py`, using generic metadata fixtures and the existing candidate derivation/verifier. An independent loop inside the reason test checks all 32 reasons against all five coarse outcomes. All six operation kinds, usage progression, event/intent links, acceptance chains, frozen required fields, request/root bindings, original reference retention and terminal acknowledgement outcomes are covered.
- Review corrections: one regression failed before rejecting a definitely unwritten terminal event also present in the stored trace. Two regressions failed before checking that UNCHANGED uses acceptance sequence zero and ACCEPTED_EDITS_RETAINED uses a positive sequence. A fresh reviewer found that completion could upgrade a recorded failure to success or change authority/integrity during terminal recording. Five review regressions failed before that correction. Completion now preserves authoritative/verified references and disposition, permitting only the original outcome/reason or defined recording-failure/deadline changes with higher-priority failures preserved. Re-review found no remaining actionable issue and independently ran 84 tests before the final field-shape test was added. Initial implementation also corrected two missing `distinct` keyword arguments to the existing tuple validator; subsequent focused checks passed.
- Verification with the repository .venv: full suite 3,889 passed, 17 skipped in 109.80 seconds. Skips are three platform cases and fourteen hard-link/junction permission cases. Ruff lint and formatting passed (122 files); CLI help exited 0; offline `uv lock --check` with an explicit writable cache and repository Python passed (31 packages). No dependency files, package initializers or audio changed. Previous research-log bytes are preserved and this entry is appended.
- Limits: these contracts validate typed records and recorded consistency. Coordinator integration must establish actual effect ordering, charging, retry/recovery gates, terminal-path reachability and complete provenance. RunJournal append/snapshot storage is not yet implemented. First reports are explicitly non-durable; raw provider capture, durable publication and scientific performance claims remain later work. The owner supplies real MVP music through FL Studio exports. Requirement statuses are unchanged. Changes remain uncommitted for owner review.

## 2026-11-09 — In-memory run journal (memory-run-journal plan; Codex implementation, Claude completion)
- Scope: `docs/superpowers/plans/2026-11-09-memory-run-journal-plan.md`, finished under `docs/superpowers/plans/2026-11-09-memory-run-journal-continuation.md`. Baseline HEAD `e53d857` (coordinator runtime and run recording contracts committed); the owner interrupted the original session before documentation.
- Implementation (Codex): `adapters.journal.run_memory.InMemoryRunJournal`, composing `InMemoryAcceptanceJournal` under one outer lock; `tests/unit/test_memory_run_journal.py` (25 tests); `tests/architecture/test_adapters.py` gained the module's exact edges (`adapters.journal.memory`; records `acceptance`, `identifiers`, `invariants`, `results`, `run_trace`; no third-party imports) and a fresh-process load-isolation test, with existing assertions unchanged. No core contract, existing acceptance implementation, initializer or dependency file changed.
- Evidence recorded by Codex (from the continuation document, not rerun as stated): the new test file failed at collection before the adapter existed; the 25 tests then passed, covering ordering, idempotency, refusal without mutation, acceptance delegation, immutable snapshots, wrong runs, unexpected validation and allocation errors, and unknown trace acknowledgements before and after an actual write; competing appends use a barrier and snapshot/commit serialization uses explicit events with a test-only observed lock, without production fault flags or sleeps. Combined journal, acceptance, trace, report and architecture checks: 267 passed. Full suite: 3,916 passed, 17 skipped in 113.01 s (three platform skips and fourteen filesystem-permission skips in Codex's environment). Ruff lint and format (124 files), CLI help and an offline `uv lock` check (31 packages) passed. A fresh read-only reviewer found no actionable issues.
- Checks by Claude Code (Windows 11, `uv run --locked`, 2026-11-09), on the unchanged code (SHA-256 `83b6ae5f…` for `run_memory.py`, `65dbaa8c…` for the test file, `0a7111d2…` for `test_adapters.py`): the 25 tests passed; journal, acceptance, run-recording and all architecture tests together: 337 passed. Mutation probes, file restored byte-identically (SHA-256 checked): duplicate lookup removed (2 failures), duplicate returning a new acknowledgement object (2), prefix validation skipped (9), commit outside the outer lock (1), snapshot outside the outer lock (1). Removing the explicit wrong-run check survives because the prospective-snapshot validation also refuses another run's event with `TraceNotAppended`; the check is a clearer early refusal, not a separate guarantee. No code changes were needed. Final repository checks are reported in the handoff.
- Limits: NON_DURABLE; no coordinator calls the journal; persistent storage is deferred; precommit validation, dispatch, retries and termination policy remain coordinator work. No requirement status changes. Left uncommitted for review.

## 2026-11-09 — Controlled coordinator composition (Claude Code)
- Scope: the owner-approved `2026-11-09-controlled-coordinator-composition-plan.md` (stored in the Codex project folder) against the controlled-coordinator design and attempt-contract sections 25-30. Starting HEAD `004b96d` (the reviewed prerequisite), clean tree; baseline full suite 3,930 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Contract completions (owner-approved in the plan): `RunRequest.output_root_key` (required, non-blank logical root key, placed after `root_bindings`) and `TerminationReason.DIAGNOSIS_FAILED` mapped to FAILED (33 reasons). Red evidence: affected contract tests failed at collection (`RunRequest` rejected the new keyword) before the change. Both `RunRequest` factories now pass an explicit output root; no default was added.
- Added `core.loop.coordinator.run` (one public function; nested local state; no new records) and `tests/unit/test_coordinator.py` with its controlled collaborators (the plan's `tests/support` path is not importable under the current pytest layout, so the helpers live in the test module). Architecture inventory: `loop.coordinator` with `run`; no other module or import rule changed. Red evidence: with the coordinator file moved aside, the test module failed at collection with `ModuleNotFoundError`; restored byte-identically.
- Orchestration evidence (controlled doubles, real `InMemoryRunJournal`; not scientific or musical evidence): 74 coordinator tests. They cover initial success, initial integrity failure/uncertainty, initial inconclusiveness and unavailable baselines; journal binding errors; one accepted correction; intermediate progress with complete history and preserved observation-state associations; repeated edits with the fixed input and latest stem/mix bindings; rejection with verified recovery and a new decision; missing context with recorded questions; two separately configured contexts; all abstentions, NoChange, evidence blocks, admission and renderer-bound rejections; invalid and stale decision, diagnosis, analysis and render responses; retries and their exhaustion; every count limit; cancellation and deadline before and after acknowledged decision and render intents; decreasing or invalid clocks; render, preparation, candidate-analysis and verification failures with recovery; failed, uncertain and unperformed restoration; refused commits, lost acknowledgement after a real commit, confirmed absence, unknown authority and a confirmed candidate with failed integrity; unacknowledged intents, result, reconciliation and terminal recording failures; finalization across the deadline; snapshot failure at finalization; propagation of unexpected errors with a recorded terminal event; and repeated identities. Every one of the 33 termination reasons is asserted reachable. Trace invariants are checked on six scenarios: each charged decision slot has exactly one feedback entry, each Situation carries the complete prior-call prefix, every intent has its observed or skipped outcome, and render intents carry the render charge.
- Mutation probes required by the plan, on the final code, restored byte-identically (SHA-256 checked): dispatch despite an unknown intent acknowledgement (2 failures, caught by the unacknowledged-intent test), promotion before a confirmed commit (2, refused and absent commits), omitted recovery verification before iteration (3, rejection and restoration tests), stale history to the next decision (13), gain reapplied to the prior rendered target (37, including the repeated-edit test), accepted edits erased after a recording failure (2, result and reconciliation recording tests).
- Final checks (Windows 11, `uv run --locked`): full suite 4,012 passed, 3 skipped (the same three POSIX-only cases); `ruff check` passed; `ruff format --check src tests` passed (126 files); `autonomous-mixing --help` exited 0; `uv lock --check` passed (31 packages). No dependency changes.
- Deviations: helpers stay in the test module rather than `tests/support` (import layout); the coordinator imports the private `_REASON_OUTCOMES` mapping instead of adding a public accessor; a committed candidate counts as the known selected reference without a post-render integrity inspection, as the plan directs; candidate evidence comes only from the single candidate analysis.
- Limits and open work: controlled and NON_DURABLE only; deadlines are cooperative; no real analysis, diagnosis method, provider decision maker, outer rendering adapter, driver composition or FL Studio material is connected; no durable recording, crash recovery or race-free file guarantee; no research-performance, perceptual or musical result is claimed. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-10 — Correction: coordinator review findings (Claude Code)
- Scope: the five Codex review findings on the uncommitted coordinator recorded in the 2026-11-09 "Controlled coordinator composition" entry, reproduced by Codex's probes (`coordinator_review_probes.py` in the Codex project folder). That entry's statements about the commit gate, reconciliation stops, completion timing and retry precedence are superseded as described below; the entry itself is unchanged. Starting state: HEAD `004b96d` with the coordinator work uncommitted; all five probes failed against it.
- Red evidence: 14 new coordinator regression tests were added before the fixes; 11 failed (all five findings). Three related cases already passed under the first version because its recording-state and pre-gate checks blocked them: an unrecorded authority-query observation, an unrecorded inspection observation, and cancellation after a retryable decision failure. They are kept as regressions.
- Finding 1, acceptance dispatch gate: cancellation and elapsed time are rechecked after the acceptance event's acknowledgement and before `journal.commit`; a blocked commit is not dispatched, recovery follows, and when recovery is blocked too the run ends with `REQUIRED_RECOVERY_NOT_PERFORMED`, initial authority and an unknown final state. Tests assert no journal commit, the counts (1, 1, 1, 0) and one render.
- Finding 2, reconciliation stops: stops from observing or recording the authority query and the integrity inspection are kept. After an unrecorded or untimed authority answer the authority fact is kept and no inspection starts (`REQUIRED_RECOVERY_NOT_PERFORMED`); after an untimed or unrecorded inspection the reconciled facts are applied and recorded where possible, and the run ends with the observed stop (`RUNTIME_CONTRACT_FAILED` or `RECORDING_FAILED`) with retained candidate authority, never continuing or reporting success. A stop observed inside a verified recovery workflow is no longer discarded either, and a recording failure while recording a skipped dispatch now outranks the cancellation or limit.
- Finding 3, invalid completion clock: the invalid or backward completion reading is surfaced as `RUNTIME_CONTRACT_FAILED` for an acknowledged result that is not already FAILED, keeping the last valid elapsed observation and the known authority, integrity and final-state disposition. Contract conflict, identified before changing it: `RunReport._validate_finalization` allowed only the recording-failure and elapsed-limit transitions, so this reachable case could not be represented without fabricating a reading. Narrow change: one further permitted transition, from an acknowledged terminal whose proposed outcome is not FAILED to (FAILED, `RUNTIME_CONTRACT_FAILED`). Three new report-contract tests show it is accepted for an acknowledged success and still rejected for an established failure, an unacknowledged terminal and a higher-priority reason; the first failed before the change.
- Finding 4, completion timing: the final snapshot read-back now precedes the completion clock reading; a 61 s read-back after initial success is reported as `ELAPSED_TIME_LIMIT` with the terminal snapshot still proposing `INITIAL_CRITERIA_MET`.
- Finding 5, retry precedence: after a retryable UNAVAILABLE decision failure the run checks cancellation, then the time limit, then the global decision-call limit (via `check_budget`, recorded as a `BudgetBlock`), then local retry exhaustion. Tests cover the global limit coinciding with exhaustion (`DECISION_CALL_LIMIT`), time with both (`ELAPSED_TIME_LIMIT`) and cancellation (`USER_CANCELLED`), each with two or one dispatched decisions and exact usage.
- Mutation probes on the final code, restored byte-identically (SHA-256 checked): the plan's six earlier probes remain caught (2, 2, 3, 15, 45 and 4 failures); reverting each fix is caught by its regression: F1 (2 failures), F2 (1), F3 (4), F4 (1), F5 (2). Codex's original probe file also passes unchanged.
- Checks (Windows 11, `uv run --locked`): coordinator, architecture, public-contract and run-contract tests 433 passed; full suite 4,029 passed, 3 skipped (POSIX-only); `ruff check` passed; `ruff format --check src tests` passed (126 files); CLI help exited 0; `uv lock --check` passed. No dependency changes.
- Limits unchanged from the earlier entry: controlled collaborators only, NON_DURABLE, cooperative deadlines, no real adapters or musical evidence. No requirement status changes. Left uncommitted for Codex re-review.

## 2026-11-10 — File-backed run renderer (Claude Code)
- Scope: the owner-approved `2026-11-10-file-run-renderer-design.md` and plan (Codex project folder). Starting HEAD `c2194b3` (reviewed coordinator commit), clean tree; baseline full suite 4,029 passed, 3 skipped (POSIX-only); `ruff check`, `ruff format --check src tests`, CLI help and `uv lock --check` passed.
- Contract completion: `RunRenderRequest.protected_root_bindings` (required fourth field). Red evidence: the new constructor tests failed at collection (`unexpected keyword argument 'protected_root_bindings'`). Direct callers updated explicitly: `core.loop.coordinator` (passes `before_request.bindings`; no lifecycle change), the runtime-contract factory (explicit bindings derived per test from the before bindings, `retained` for extras) and the run-recording render-intent factory. No further `RunRenderRequest(` callers exist. Tests cover wrong types, duplicate, missing and extra bindings, conflicting required roots, a reordered tuple kept unchanged, an explicitly bound retained artifact and the unchanged metadata and candidate-ID checks.
- Added `adapters.rendering.run_renderer.FileRunRenderer` and `tests/unit/test_file_run_renderer.py` (38 tests plus one POSIX-only skip). Red evidence: the test module failed at collection with `ModuleNotFoundError` before the adapter existed. Architecture: the module's exact edges, checker cases rejecting loop, stage, driver, evaluation and other-adapter imports (including package forms) and a fresh-process probe showing it loads no coordinator, stage, driver, other adapter or provider.
- Native filesystem evidence (real WAV/DOUBLE fixtures of four stereo frames in `tmp_path`, three input roots, a retained-file root and a separate output root): configuration copied at construction with no file access; real outputs under the output root that resolve and pass WAV integrity with samples equal to the fixed input's absolute gain and the recipe-order sum; source and retained file hashes unchanged; every protected artifact, including the retained file, resolved in order and passed to allocation as the original objects; a missing protected file (`location_resolution:not_found`); an absolute location outside its root (`location_resolution:outside_root`); a retained file inside the planned workspace (`workspace_allocation:protected_overlap`, processor never run); a repeated workspace assignment colliding without re-running processing; two successive edits where the second uses the original fixed input at a new absolute gain (never compounded) with the latest target and mix bindings. A POSIX-only symbolic-link escape test is skipped on Windows.
- Injected evidence (one owner-module name replaced, labelled in the tests): an allocation failure reported after a real directory creation (logical workspace kept, physical path named, directory left in place, no processing); unexpected `OSError`, `MemoryError`, `ValueError` and `RuntimeError` from resolution or allocation propagating as the same objects; a location error raised by the allocator not relabelled; scripted inner failures and a real inner success returned as the same objects, inner exceptions propagating unchanged, one processor per call; a mix-write failure after a real target write keeping the target file, reporting it and preserving the inner `output_failed:io_failed` classification.
- Controlled coordinator integration: one correction through the real coordinator, `FileRunRenderer`, `FileStateIntegrityInspector` and `InMemoryRunJournal`, with labelled controlled analysis values, diagnosis and decision (no measurement method, detector or LLM). It finishes `CANDIDATE_CRITERIA_MET` with retained edits; asserted: committed authority, operation order, usage (1, 1, 1, 0), ACCEPTED feedback, the fixed input kept with the new absolute gain, real candidate files passing WAV integrity with the analytical samples, unchanged source hashes and the analyzer seeing the actual candidate state. This test was added after the adapter existed, so it has no separate red run.
- Mutation probes on the adapter, restored byte-identically (SHA-256 checked): resolving only required artifacts (3 failures), skipping the all-keys precheck (4), constructing a processor after a preparation failure (4), erasing `created_workspace` after a post-creation failure (1), relabelling an inner failure as preparation (3).
- Final checks (Windows 11, `uv run --locked`): focused renderer, runtime-contract, run-recording and coordinator tests 316 passed, 1 skipped; architecture and public-contract tests 144 passed; full suite 4,092 passed, 4 skipped (three POSIX-only cases plus the symbolic-link test); `ruff check` passed; `ruff format --check src tests` passed (128 files); CLI help exited 0; `uv lock --check` passed. No dependency changes.
- Limits: real WAV rendering only; no driver composes the adapter; no real analysis, scientific diagnosis, provider, FL Studio metadata, durable journal, fsync, atomic publication, hard deadline or race-free confinement. No requirement status or roadmap change. Left uncommitted for Codex review.

## 2026-11-10 — Coordinator component refactor completed (Codex implementation, Claude Code completion)
- Scope: the owner-approved coordinator component refactor (design and plan in the Codex project folder), implemented by Codex and finished under `2026-11-10-coordinator-refactor-claude-continuation.md`. HEAD `1982c92`; ADR-027 is unchanged: this decomposes `core.loop` within its existing boundaries and changes no public contract, dependency or requirement status.
- Result (Codex): `core.loop.coordinator.run` keeps its signature and composes eight loop components (`runtime`, `observation`, `decision_round`, `correction`, `recovery`, `acceptance_flow`, `feedback`, `completion`); frozen `RuntimeProgress`, `PreparedCorrection`, `AssessedCorrection` and `Stop` in the new `core.records.coordinator_progress`; architecture inventories and component tests; progress-record tests. Two rulings: an exception progress observer (`remember`, only `nonlocal latest`) preserves the latest immutable progress for unexpected-error finalization while normal flow uses returned progress; recovery returns the confirmed `VerificationRoute` and `promote` lives in `runtime`, so acceptance and recovery never import each other.
- Evidence recorded by Codex (from the continuation, not rerun as stated): structural tests red against the original closure (2 failed, 2 passed); progress-record tests red before the record module existed; two phase-invariant tests red before their fixes (2 failed, 13 passed); all 88 existing coordinator tests unchanged and passing; a first differential capture of 111 outcomes exactly equal; Codex's latest full suite 4,097 passed, 18 skipped (4 platform plus 14 permission-related skips in that environment). A fresh reviewer found one typing defect: `runtime.promote` annotated `PreparedCorrection` while reading `ctx.receipt`.
- Claude Code completion (2026-11-10, Windows 11, `uv run --locked`): `promote` now takes `AssessedCorrection` (an AST scan found no other `PreparedCorrection` parameter reading assessed-only fields); concrete `ArtifactId`, `TrackId`, `Revision`, tuple and `Observation` annotations for the five private runtime helpers; one unreachable `return` removed from `fresh`; a throwaway variable and an index-based selection tuple in `promote` replaced by direct values; `RuntimeProgress` built with keyword arguments; module docstrings stating each component's responsibility, the observer and the shared-selection ownership. No operation, trace event or control path changed. The migration scripts were not rerun.
- Differential comparison repeated after these edits with the trusted baseline coordinator (`1982c92`, SHA-256 `2536220b…` verified) and Codex's capture plugin: 111 baseline and 111 current captures (107 complete `RunReport`s, 4 exception type/message outcomes), exactly equal with `==`; both capture runs passed 88 coordinator tests.
- Final checks: see the handoff. Limits unchanged: controlled scientific and provider collaborators, NON_DURABLE recording, cooperative deadlines and the source-safety limits stated for the renderer and inspector.

## 2026-11-10 — Shared read-only audio access component (ADR-028, Proposed)
- Scope: the owner-approved shared-audio-read plan, implementing only the shared-read extraction of the file-audio-analyzer design. Starting HEAD `518dc53`, clean tree; baseline full suite 4,111 passed, 4 skipped (three POSIX-only cases and the Windows symbolic-link test); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed. ADR number 028 was free.
- Change: `adapters.rendering.locations` and `adapters.rendering.integrity` moved to the new `adapters.audio_io` component (docstring-only initializer) with unchanged implementations; new frozen `audio_io.limits.AudioReadLimits`; the reader's private `_require_limit` moved unchanged into `limits`; consumers `rendering.workspaces`, `gain_mix` and `run_renderer` changed imports only, and `state_integrity` validates its limits through `AudioReadLimits` at the same point. Old paths removed without aliases. Nine behavior-test files changed import lines only (22 lines replaced, no assertion touched); their module-level patch aliases now point at the implementation modules. New ADR-028 (Proposed) and index row; engineering conventions and overview updated in place.
- Red evidence: the new limit tests failed at collection (`ModuleNotFoundError: adapters.audio_io`); 18 architecture cases failed against the old layout (module sets, exact edges, initializers, single ownership, removed paths, a package-form client import and fresh-process isolation).
- Source comparison against the saved baseline (AST of every top-level node except imports): `audio_io/locations.py` byte-identical to the former module; `integrity` differs only by the removed `_require_limit`, which is AST-identical in `limits`, and by imports (new owner paths; unused `typing.Any` dropped); `workspaces`, `gain_mix` and `run_renderer` differ in imports only; `state_integrity` differs only in `__init__` (identical signature), where two `_require_limit` lines became an `AudioReadLimits` construction storing the same attributes.
- Architecture: `adapter_violations` now allows exactly the four client modules' listed shared modules and rejects private-name imports from the component; AUDIO_IO_EDGES replace the former rendering `locations`/`integrity` edges; the rendering edges for the four clients name their genuine new imports; unrelated edges and third-party restrictions are unchanged. Guarantees retained or replaced: rule (c) real-tree scan (retained, with the exact exception); module-inventory completeness (extended to `audio_io` and to the set of adapter packages); exact edges for the moved modules (replaced by AUDIO_IO_EDGES with identical content apart from integrity's new `limits` edge); docstring-only initializers (extended to `audio_io`); NumPy-free filesystem loading (the former `rendering.locations` case moved to `audio_io.locations`, with workspaces and revalidation kept in both files); rendering, analysis, journal, inspector and renderer isolation probes (retained). New: single ownership of every moved name, removed old paths, exact client counterexamples (consumer, other-adapter, loop, stage, driver, evaluation, unlisted rendering module, unlisted shared module, private names, package forms, unknown children and look-alike names) and integrity/initializer isolation.
- Mutation probes on the final code, restored byte-identically (SHA-256 checked): shared integrity importing rendering (3 architecture failures), an unrelated adapter importing `audio_io` (2), `locations` importing NumPy (6), a client importing the private limit helper (1, caught by the private-name check).
- Final checks (Windows 11, `uv run --locked`): focused resolver, verifier, allocator, writer, processor, inspector, renderer and limit tests 1,260 passed, 4 skipped (the same platform cases); architecture and public-contract tests 189 passed; full suite reported in the handoff; no dependency changes.
- Limits: no behavior or policy change and no analyzer yet; `AnalysisRequest` completion, level kernels, the file-backed analyzer and real-measurement coordinator tests are later increments. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-10 — Explicit analysis jobs and current-artifact roots (analysis-jobs contract plan)
- Scope: the owner-approved analysis-jobs contract plan, the request-completion increment of the file-audio-analyzer design. The owner approved its design clarification: a required `RunRequest.analysis_definitions` carries all analysis jobs, so diagnostic-only jobs beyond the verification criteria are allowed; this supersedes the design sentence deriving all jobs from `RunRequest.measurements`. Starting HEAD `eb13065` (the shared-reader work already committed), clean tree; baseline full suite 4,185 passed, 4 skipped (three POSIX-only cases and the Windows symbolic-link test); `ruff check`, `ruff format --check src tests` and `uv lock --check` passed.
- Contract changes: `AnalysisRequest` gained required `definitions` and `root_bindings`; new record-local `deduplicate_analysis_definitions` and `require_analysis_scope_within` (the former private port helper, moved unchanged and removed from the port); `validate_analysis_response` requires the exact requested metric-and-scope set; `RunRequest` gained required `analysis_definitions` after `measurements` and validates the initial request and exact criterion-job equality; `core.loop.observation.analysis_bindings` is new and `analyze` takes a required `bindings` keyword; initial and candidate analyses pass explicit roots, candidate outputs on the plan's assigned workspace root. `AnalysisResponse` and `AudioAnalyzer.analyze` are unchanged. New record edges: `analysis` to `integrity` and `verification_evidence`; `coordinator_runtime` to `analysis` and `verification_evidence` (the plan listed only `analysis`; `verification_evidence` is needed for the field type). The records graph stays acyclic.
- Test migration: the `RunRequest` factories in the run-recording and runtime-contract tests pass an explicit `ANALYSIS_DEFINITIONS` (the fixture's one shared criterion definition, deduplicated); callers that change the criteria (the two-metric baseline test and the real-renderer coordinator test) pass their jobs explicitly. Application-contract analysis tests now request their scopes explicitly: the observation-outside-request cases state jobs within the narrowed request scope, the second-scope case requests both scopes. Exact field and signature baselines updated (`AnalysisRequest`, `RunRequest`, records and loop inventories). No assertion was removed or weakened.
- Red evidence: before implementation, seven test modules failed at import (`deduplicate_analysis_definitions`, `analysis_bindings` missing) and 31 architecture, public-contract and application-contract cases failed.
- Green evidence: new `tests/unit/test_analysis_jobs.py` (deduplication identity, order and conflicts in unit, settings, analyzer, alignment and sources; request jobs and roots, including two scopes for one metric, diagnostic-only jobs, retained older-production members, fixed inputs rejected, no filesystem access; scope-helper ownership; RunRequest jobs; exact completeness with `Unavailable`; the binding helper). Coordinator regressions assert the actual initial and candidate requests: shared criterion job once, checkpoint-order current roots, fixed inputs absent, outputs on `renders` while inputs use `exports`, a retained older member on its own root, a diagnostic-only and a second-scope observation reaching diagnosis and the Situation, an omitted requested scope ending as a runtime-contract failure, and clock reads, identities and usage equal to the HEAD counts (22/37/(1,1,1,0) and 14/16/(1,0,0,0)). The real-renderer coordinator test checks that every analysis root locates the real file and that the candidate outputs were bound to `renders`.
- Mutation probes, restored byte-identically (SHA-256 checked): completeness reverted to metric-only (3 failures); diagnostic-only jobs dropped during assembly (3); an arbitrary default root for a missing member (3); candidate output bindings omitted (39); a conflicting duplicate definition ignored (6).
- Final checks: reported in the handoff (Windows 11, `uv run --locked`).
- Limits: the real analyzer is still unimplemented; no level kernels, `FileAudioAnalyzer`, provider, driver or musical example. Structural completeness says nothing about measurement validity; an `Unavailable` observation is not evidence of a value. Integrity-inspection root bindings are unchanged and still default unknown IDs to `output_root_key`. No requirement status changes. Left uncommitted for Codex review.

## 2026-11-11 — File-backed level analyzer and real-measurement coordinator run (Claude Code)
- Scope: the kernel, analyzer and connected-run increments of the owner-approved file-audio-analyzer design (Codex project folder), using the explicit analysis jobs and root bindings already in the repository. Starting HEAD `b1fe8b4`, clean tree, branch `feature/budget`.
- Change: new `adapters.dsp_analysis.levels` (full-band sample peak and pooled-channel RMS in dBFS, RMS through peak scaling; exact silence and empty selections `Unavailable`) and `adapters.dsp_analysis.file_analyzer.FileAudioAnalyzer` (identity `autonomous_mixing.file_level_analyzer@1`; metrics `audio.sample_peak_dbfs@1`, `audio.sample_rms_dbfs@1`; unit `dBFS`). Whole-batch validation before file access (`UNSUPPORTED`, then `INVALID_INPUT`), one clock reading per call, one verified capture per distinct source through `adapters.audio_io`, start-inclusive/end-exclusive frame selection by lower-bound search over the declared timestamp expression, typed reader errors as non-retryable `UNAVAILABLE`, fresh per-instance observation IDs and port validation of the response. Architecture: exact edges for both modules, the analyzer added as ADR-028's reserved shared-reader client (public names only), allowed and forbidden import cases and fresh-process isolation probes. Docs: overview section, engineering-conventions exception and a dated update note in ADR-028 (still Proposed). No core record, port, loop or M0 change; no dependency change.
- Tests: `tests/unit/test_dsp_levels.py` (analytical constant, square, pooled, antiphase, silence, empty, subnormal, `1e300` and float64-max, above-full-scale values; input contract and immutability) and `tests/unit/test_file_audio_analyzer.py` (construction; real WAV/DOUBLE fixtures in two roots; time windows, two scopes of one metric, subset scope on a stem; once-per-source capture; silence and empty selection citing their source; metadata-only frame-bound cases with non-grid and offset times; unsupported analyzer, metric version, unit, band, pair and contributor-subset jobs; missing, ambiguous, non-current, uncovered and unconfigured-root subjects; hash, missing-file, metadata, invalid-WAV and read-limit failures; unexpected errors propagating; clock and identity contracts; source hashes unchanged). The tests were written after the implementation, so there is no red-first evidence; mutation probes stand in for it.
- Connected run: coordinator with the real analyzer, `FileRunRenderer`, `FileStateIntegrityInspector` and `InMemoryRunJournal`, controlled diagnosis and decision (-6 dB on T1) and labelled test criteria (T1 stem peak target <= 0 dBFS, improvement >= 1 dB; mix RMS delta guard 10 dB). The run succeeds with `CANDIDATE_CRITERIA_MET`; the initial stem peak equals `20 log10 1.5`, the candidate peak is 6 dB lower (to 1e-9 dB), the mix RMS equals the closed-form value of the real files in both states, and all verification checks cite observation IDs produced by the real analyzer. Source and retained-file hashes are unchanged.
- Mutation probes on the final code, restored byte-identically (SHA-256 checked), focused files 90 cases: RMS by direct squaring (2 failures); RMS of a mono fold-down (8); an epsilon floor instead of `silent_signal` (4); rounded instead of lower-bound frame bounds (3); first match taken on ambiguity (1); frequency scopes accepted (1); one capture per job instead of per source (1); time selection ignored (2).
- Final checks (Windows 11): focused analyzer, kernel, analysis-jobs, renderer, inspector, coordinator and audio-io tests 359 passed, 1 skipped; architecture 202 passed; full suite 4,356 passed, 4 skipped (three POSIX-only cases and the Windows symbolic-link test); `ruff check` clean; `ruff format --check` clean for all changed files (five pre-existing files outside this change, four plan documents and `scripts/generate_test_audio.py`, are still reported); `autonomous-mixing --help` works; `uv lock --check` passed.
- Limits: two full-band descriptors only; analytical numerical fixtures, not musical material or evaluation data; tolerances are float64 rounding, not scientific thresholds, and no cross-platform bitwise identity is claimed. The run shows that measured levels respond to real gain changes and feed verification, not that a level change is musically correct. Diagnosis, provider decisions, justified thresholds, a run driver and evaluation remain open. No requirement status or roadmap change. Left uncommitted for Codex review.

## 2026-11-11 — Correction: RMS kernel underflow under a raising NumPy policy (Codex review)
- Finding (Codex review of the file-backed level analyzer entry above): `sample_rms_dbfs` raised `FloatingPointError` for valid finite samples such as `[1.0, 1e-200]` when the caller set NumPy's underflow policy to `"raise"`; the expected RMS is about -3.0103 dBFS.
- Fix: the peak scaling and squaring in `adapters.dsp_analysis.levels` now run inside a local `np.errstate(under="ignore")`. Rounding negligible terms to zero is harmless because the largest scaled magnitude is exactly 1, so the mean square stays at least `1 / n`. The caller's error policy is restored afterwards, and overflow and invalid-operation policies are unaffected. The numerical definition and the analyzer are unchanged.
- Regression: two cases under `np.errstate(under="raise")`, one where squaring underflows (`[1.0, 1e-200]`, -3.0103 dBFS) and one where scaling underflows (`[1e300, 1e-300]`); both also check that the caller's policy is restored. With the guard removed, both fail with `FloatingPointError`; the source was restored byte-identically (SHA-256 checked).
- Checks (Windows 11): kernel and analyzer tests 92 passed; full suite 4,358 passed, 4 skipped; `ruff check` and `ruff format --check src tests` clean; CLI help works; `uv lock --check` passed. Codex's independent run reported 4,342 passed with 18 platform or permission skips; the different split comes from that environment's skips. Left uncommitted.

## 2026-11-11 — MPEG psychoacoustic front end: source trace and dist10 reference fixture (Task 2, draft for review)
- Scope: source tracing and reference evidence for the inputs of the directional margin kernel. No production front end, analyzer integration or report change. Draft contract: `docs/superpowers/specs/2026-11-11-mpeg-psychoacoustic-front-end-contract.md`.
- Sources: Ronan's thesis could not be read. The QMRO URL returns 404, and the CORE copy is behind a bot check, which was not bypassed. The author's SoundSoftware repository refused connections. The withdrawn arXiv preprint 1803.09960v1 (§3.4, Eqs. 13–18) was used as secondary evidence. ISO/IEC 11172-3 Annex D was not consulted (paywalled). The thesis equation numbering, the paper's "maximum of three values" wording and the exact implementation Ronan used remain open questions.
- Identification: the stated TMN 29 dB / NMT 6 dB, `minval`, unpredictability tonality, two-previous-frame pre-echo control and scale-factor-band energy and threshold match MPEG-1 psychoacoustic model 2 in its Layer III form as implemented by ISO dist10 `L3psycho_anal` (original archive `dist10.tar.xz`, SHA-256 `79f8321b…f369`). The preprint also cites the MPEG-2 AAC paper for band energy and threshold; that alternative is recorded as unresolved.
- Reference evidence (owner approved the downloads and the container run): an observation-only three-line patch exposes `en[sb]`/`thm[sb]`. A harness calls the unmodified function per 576-sample granule. It was built with `-g -DUNIX` in `gcc@sha256:d47e63a2…` (GCC 13.5.0, x86_64) without network access; two runs were byte-identical. Fixture `tests/fixtures/mpeg_psy_model2_dist10/` (44.1 kHz, mono int16, seven signals) has full provenance and a verification script.
- Findings: call `k` analyses samples `[576k − 768, 576k + 256)`; an impulse at 1983 reaches call 3 and one at 1984 does not. The returned ratio lags one call. The first two calls use threshold in quiet because the pre-echo state starts at zero, and loud signals take the short-block path there. FFT energies have a 0.0005 floor on half of the bins, so band energy is never zero, even for silence. Energies are in unnormalised-FFT int16 units, so a [−1, 1] input scale is off by 2³⁰. Cross-adaptive margins change with a common −40 dB gain (for example 95.0 to 69.2 dB in one band) because threshold in quiet is absolute. The FFT runs in float32 (`FLOAT` is `float` under UNIX).
- Checks: fixture verification passed; `ruff check` and format clean; full suite 4,422 passed, 4 skipped. Limits: one rate, mono, synthetic signals, short-block path not instrumented, no reimplementation tolerance yet. This verifies reproduction of dist10, not model validity or agreement with Ronan's implementation. Left uncommitted for Codex review.

## 2026-11-11 — MPEG front end revision 2: thesis source trace, reference profile, long-band mapping probe and silent-masker control (Task 2, draft for review)
- Scope: revision of the Task 2 draft contract and extension of the dist10 fixture. Production code is unchanged. Contract: `docs/superpowers/specs/2026-11-11-mpeg-psychoacoustic-front-end-contract.md` (revision 2).
- Supersedes the previous entry's "Ronan's thesis could not be read". The institutional copy was found through the C4DM theses page at QMRO handle `123456789/55527` (the old `xmlui` path returns an empty page). File `RONAN_David_PhD_Final_110119.pdf`, SHA-256 `216f5571…77b9f2`; it is not stored in the repository. Ch. 7, §§7.2.4.1–7.2.4.2 (pp. 105–109) define the cross-adaptive calculation: Eqs. 7.10–7.13, `T_max = 20 dB`. They cite Brandenburg & Stoll for the model and the AAC paper (Bosi et al.) for `B(dz)`, `E_sf` and `T`. They state the "maximum of three values" threshold wording, and no sample rate, FFT, block switching, channel handling or code. dist10 is now labelled as our chosen backend. The threshold-wording discrepancy with dist10's `max(qthr, min(nb, 2·nb₋₁, 16·nb₋₂))` and the band-table provenance (Layer III vs AAC) remain open.
- Contract changes: reference profile v1 is pinned to 44.1 kHz, mono, int16 and one masker; float-WAV conversion, stereo, 48 kHz and multi-masker sums are deferred. Final-frame rule: zero-fill the last partial granule, as dist10's `encode.c` does; frame `k` is valid iff `k ≥ 2` and `576k + 256 ≤ N`. This holds because the short FFTs read inside the long window, so call `k` depends only on samples below `576k + 256`. Activity and action thresholds are left to a separate decision; the front end is to report an exact silent-window flag, threshold in quiet and the share of the threshold that threshold in quiet decided.
- Fixture: the original encoder-path capture (probe A, `expected/`) is kept. A separately labelled long-band mapping probe B (`expected_long_mapping/`, observation-only patch and its own harness) applies the encoder's long-band expressions to the long partition values before the block-switching branch on every call. New inputs: digital silence (12 granules) and the 2 kHz target cut to 6536 samples. Recapture used a fresh extraction of the pinned archive in the same offline container: probe A's seven earlier outputs and its binary were byte-identical to the first capture. Two runs of both probes were byte-identical.
- Findings:
  - Probe B equals probe A bit for bit on all 69 long-path calls and gives finite values on the 11 short-path calls.
  - At the burst onset (call 4, `pe` 9219), band 6 has `en = 3.07e12` but `thm` equals threshold in quiet (0.048), because pre-echo control caps the threshold from the silent history.
  - The truncated clip equals the full clip exactly on calls 0–10 and differs on call 11, whose window passes the end.
  - A silent masker gives threshold in quiet exactly; its signal-derived part is at least 31 dB below. Against the active targets it gives 0 of 210 cells with `T > E` (margins −120.6 to −5.9 dB).
  - A silent target is "masked" in 210 of 210 cells, even by a silent masker (12.6 to 40.7 dB), because threshold in quiet lies above the FFT floor. The window's nonzero-sample count separates such frames exactly; across all 92 probe B records it coincides with floor energy.
- Checks: fixture verification passed (hashes and probe relations); `ruff check` and format clean for the changed Python; full suite reported in the handoff. Limits: one rate, mono, synthetic signals; probe B's short-path values have no encoder counterpart; no reimplementation tolerance yet. Left uncommitted for Codex review.

## 2026-11-11 — dist10 long-block sample framing (Task 3A, Claude Code)
- Scope: the framing step of the fixed long-band dist10 front end (contract revision 2, §2). There is no FFT, threshold, WAV conversion, diagnosis or report change, and the Task 2 evidence is untouched.
- Change: new `adapters.dsp_analysis.framing` with `frame_long_blocks(samples, *, sample_rate_hz) -> LongBlockFrames`.
  - Profile v1 only: 44,100 Hz and one-dimensional int16 samples; either byte order is accepted.
  - Call `k` has the window `[576k − 768, 576k + 256)`, and a clip has `ceil(N / 576)` calls.
  - Positions before sample 0 and in the final partial granule are zero-filled.
  - Every call is kept, including the start-up calls whose history the threshold stage needs.
  - `eligible` is true iff `k ≥ 2` and `576k + 256 ≤ N`.
  - `nonzero_samples` is the exact count of nonzero int16 values per window.
  - All arrays are fresh and read-only, and the input is never modified.
- Architecture: `framing` was added to the dsp_analysis edge inventory (standard library and NumPy only) and to both fresh-process isolation probes.
- Tests: `tests/unit/test_dsp_framing.py` was written before the implementation; red evidence is a `ModuleNotFoundError` at collection, plus four architecture failures. The tests cover:
  - call indices, window bounds, eligibility and nonzero counts against all nine recorded probe B captures, and call indices against the eight probe A captures;
  - the 1983/1984 impulse boundary;
  - the 6,536-sample truncation, where windows 0–10 equal the full clip's and the last window holds 56 fill zeros;
  - the silent fixture, and the 1,407- and 1,408-sample lengths;
  - window content against a sample-by-sample reference, and invalid inputs (dtype, shape, masked array, rate);
  - unchanged and unshared input, read-only output, and non-contiguous, read-only and byte-swapped input.

  Three expectations written in the red step were wrong: two hand-derived window memberships and the fixture input count. They were corrected against the contract bounds; the implementation was unchanged.
- Mutation probes, restored byte-identically (SHA-256 checked); each line gives the number of the 80 focused tests that failed:
  - strict end bound: 2;
  - first eligible call 1: 20;
  - lookback 767: 33;
  - floor instead of ceiling call count: 31;
  - nonzero fill: 6;
  - 2-D input accepted: 1.
- Checks (Windows 11): focused framing and architecture tests 288 passed; fixture verifier passed; full suite 4,505 passed, 4 skipped; scoped `ruff check` and `ruff format --check` clean; `ruff check .` clean.
- Limits: framing only. Samples at or after `576(calls − 1) + 256` fall in no call's window, as in dist10. Left uncommitted for Codex review.

## 2026-11-12 — Correction: framing memory use (Codex review of Task 3A)
- Finding: `frame_long_blocks` built an int64 index for every window sample, four times the size of the int16 windows it returns.
- Fix: windows are now a copy of a strided view (`sliding_window_view` with a step of 576). An empty clip still yields a `(0, 1024)` array.
- Further fix: measurement also showed that `count_nonzero(windows, axis=1)` built a temporary about half the size of the windows. Nonzero counts are now taken one row at a time.
- Unchanged: call indices, bounds, padding, eligibility and counts.
- Regression test: the peak traced allocation for a 400-granule clip must stay below the returned windows, plus the zero-led int16 buffer, plus 64 KiB. Before the fix the peak was 1.77 MB, against 1.28 MB for windows and buffer.
- Mutation probes: each failed only the new test; the source was restored byte-identically (SHA-256 checked).
  - per-sample index restored;
  - whole-array count restored;
  - view returned without a copy, which fails the owns-data check.
- Checks (Windows 11): focused framing and architecture tests 289 passed; fixture verifier passed; full suite 4,506 passed, 4 skipped; scoped `ruff check` and `ruff format --check` clean; `ruff check .` clean. Left uncommitted.

## 2026-11-12 — dist10 long-window FFT reference capture (Task 3B, Claude Code)
- Scope: reference evidence for the long-window FFT stage. There is no Python FFT kernel; short FFT, tonality, spreading and threshold come later. Probes A and B, their outputs and the framing code are unchanged. Contract revision 3 (§3.1) documents the stage.
- Probe C is observation-only and built on probe B (`capture/make_probe_fft.py`, `l3psy_subs_fft_probe.diff`, `harness_fft.c`, `run_fft_in_container.sh`).
  - It copies `window[]` and `wsamp_r[]` before the Layer III long `fft()` call, and `energy[]`/`phi[]` after it.
  - Inside `fft()`, only while armed by that call, it copies each energy right after computation and before the floor test, and applies the same bit-reversal swap to that copy.
  - It writes only probe globals.
  - Selected calls: silence 2; impulses at 1983 and 1984, calls 3 and 4; the four level-case tones, call 6.
- Build: a fresh extraction of the pinned archive (SHA-256 `79f8321b…f369`) in `gcc@sha256:d47e63a2…`, GCC 13.5.0, `-g -DUNIX`, `--network none`. Two runs were byte-identical in outputs, window files and binary (`05309b3a…`).
- Downstream unchanged: every probe C line carries probe B's fields equal to `expected_long_mapping`. The two inputs without selected calls produced output byte-identical to probe B's.
- Source conventions confirmed by the capture:
  - window = float32(0.5(1 − cos(2·PI·(i − 0.5)/1024))) with `PI = 3.14159265358979`, exactly; it is neither the periodic nor the symmetric Hann window;
  - windowed samples = float32 product of window and frame, exactly;
  - forward transform, unnormalised, natural bin order after bit reversal. Against a float64 FFT: error ≤ 1e−7 of the peak energy, Parseval within 4e−8, phase within 2.4e−5 rad on strong bins, impulse energy v² in every bin;
  - the bins `L3psycho_anal` consumes: energy 0–512, phase 0–5.
- Correction to revision 2: the floor applies to even *pre-reorder* positions, which are natural bins 0–511. Nyquist and bins 513–1023 are never floored. The quiet 2 kHz target floors bins 169–170 inside an active window, and the stored floor value is float32(0.0005).
- Verifier: `verify_fixture.py` now checks the probe C hashes, downstream identity, window formula, windowed samples rebuilt from the raw inputs, scaling, Parseval, phase, impulse energy and the exact floor set. A new framing unit test checks that window × `framing.windows` equals the captured FFT input for all selected calls.
- Error injection into a temporary copy of the evidence; all were detected except the last:
  - periodic Hann window: 9 failures;
  - frame offset by one sample: 16;
  - 1/N² energy: 30;
  - conjugate phase: 7;
  - floor on even natural bins: 8;
  - floor on all bins: 5;
  - double 0.0005 floor value: undetectable after float32 storage (documented).
- Checks: reported in the handoff. Left uncommitted for Codex review. The Task 2/3A files were already staged by someone else; the index was left as found.

## 2026-11-12 — dist10 long-window spectral kernel (Task 3C, Claude Code)
- Scope: the long-window spectrum only. There is no short FFT, tonality, spreading, temporal threshold, WAV conversion or diagnosis. Framing, the probes and the fixtures are unchanged, and the staged index was left as found.
- Change: new `adapters.dsp_analysis.long_spectrum` with:
  - `dist10_long_window()` (float32, read-only);
  - `apply_long_window(windows)`;
  - `apply_long_energy_floor(energy_prefloor)`;
  - `long_window_spectrum(windows) -> LongSpectrum`, with float32 `energy_prefloor`, `energy` and bool `floored`, each `(calls, 513)`, and float32 `phase` `(calls, 6)`.
- Computation, per the owner's specification:
  - window from dist10's formula and `PI`, stored as float32;
  - float32 product with the int16 samples;
  - unnormalised float64 real-input FFT, natural bins 0–512;
  - |X|² rounded to float32;
  - floor where the widened float32 energy is `<= 0.0005`, on bins 0–511 only, with replacement float32(0.0005);
  - phase of bins 0–5 as float32, zeroed where floored.

  Work is done in chunks of 256 calls to bound the temporaries. Architecture: inventory entry (stdlib and NumPy) and both isolation probes.
- Tests: `tests/unit/test_dsp_long_spectrum.py` was written first; red evidence is a `ModuleNotFoundError` at collection and 4 architecture failures. Against all nine Probe C calls:
  - window coefficients and windowed samples match exactly;
  - pre-floor energy is within the verifier's 1e−6 of peak (worst 3.1e−7);
  - floor masks are identical, with no differences;
  - floored energies are bit-identical to dist10;
  - phase on strong bins 0–5 is within 1e−4 rad (worst 9.8e−7). Strong bins exist only for the impulses (6 of 6) and the quiet target (2 of 6); the tones' low bins are below 1e−6 of peak.

  Separate cases: silence, the 1983/1984 boundary, the quiet tone's bins 169–170, start-up calls, energies just above (5.0162e−4) and just below (4.9830e−4) the cutoff, Nyquist kept below the floor, zero- and tiny-energy phase, float32 neighbours of 0.0005, chunk boundaries, and input validation.
- Mutation probes, restored byte-identically (SHA-256 checked); failing tests out of 73:
  - floor on Nyquist: 9;
  - periodic Hann: 16;
  - 1/N FFT: 26;
  - phase not zeroed: 2;
  - double floor value: 12;
  - float64 windowed product: 10. This first survived because the spectrum loop duplicated the windowing; both paths now share one helper.
  - sign-flipped phase: 5;
  - strict `<`: survives. It is equivalent on float32 input, since no float32 equals 0.0005; this is documented.
- Limits: the nearest captured nonzero energy is 1.29e−4 from the cutoff, so a near-cutoff disagreement with dist10's float32 FFT is not exercised by the capture. A reimplementation tolerance for later stages is open. Left uncommitted for review.

## 2026-11-12 — Correction: long-window kernel window ownership and chunked floor (Codex review of Task 3C)
- Findings:
  - `dist10_long_window()` returned the module's shared window, so a caller could re-enable writes and change what the kernel used.
  - The floor ran on the whole result, which added float64 widening, mask and replacement temporaries that grew with the number of calls.
- Fix:
  - The function now returns a fresh read-only copy; the private window is unchanged.
  - The floor runs per 256-call chunk into preallocated outputs, in both `long_window_spectrum` and `apply_long_energy_floor`, and the retained phase is zeroed per chunk.
  - The FFT convention, floor predicate and tolerances are unchanged.
- Regressions:
  - Modifying a returned window leaves later spectra and windows unchanged.
  - Peak memory beyond the outputs does not grow from 1,000 to 4,000 calls (limit 1 MiB). It now measures a constant 7.36 MB per chunk; before, the peak at 4,000 calls exceeded the outputs by 10.2 MB.
- Mutation probes, restored byte-identically (SHA-256 checked):
  - returning the shared window: the protection test fails;
  - a whole-array floor in either function: the memory test fails.
- Checks (Windows 11): fixture verifier passed; spectrum, framing and architecture tests 374 passed; full suite 4,591 passed, 4 skipped; scoped `ruff check` and `ruff format --check` clean; index tree unchanged. Left uncommitted.

## 2026-11-12 — dist10 short-window FFTs and unpredictability reference capture (Task 3D, Claude Code)
- Scope: reference evidence and contract revision 4 (§3.2). There is no Python short FFT or unpredictability code. Probes A–C, their outputs, framing and the long-window kernel are unchanged, and the staged index was left as found.
- Probe D is observation-only and built on probe C (`make_probe_short.py`, `l3psy_subs_short_probe.diff`, `harness_short.c`, `run_short_in_container.sh`; outputs `expected_short/`, 557 KB). It records:
  - the three short-FFT inputs;
  - the short energy before and after the floor, and the phase, for bins 0–128;
  - the long-predictor ages and `r`/`phi_sav` history for bins 0–5;
  - `cw[0..512]` before partitioning, and the short window.

  Selected calls are consecutive: silence 0–2, the 1983 impulse 2–5, the burst 3–5, and the 8192 masker 0–4.
- Build: a fresh extraction of the pinned archive, with the probe B and C diffs regenerated identically; the same offline container. Two runs were byte-identical in outputs, window files and binary (`7ba06592…`). With the D fields removed, every line equals the stored probe C/B line, and the five inputs without D calls produced output byte-identical to the stored files.
- Traced and confirmed:
  - short blocks are `window_s[j]·savebuf[128(2+s)+j]`, i.e. stream [576k − 512 + 128s, +256);
  - the short window is float32 of the half-sample-offset Hann formula;
  - the short floor applies to bins 0–127 only;
  - the long predictor has two float32 age slots, alternating 1/0/1 and 0/1/0, with `oldest` aliasing `new` (two calls back) and zero start;
  - silence gives cw[0..5] = 1, 1/3, 0 at calls 0–2, and the tone gives 1 at call 0;
  - lines 6–205 use short bin (j + 2)/4, predicting block 1 from 2·r(block 0) − r(block 2) within the call, in groups of four;
  - lines 206–512 are 0.4;
  - `cw` reconstructs in double from the captured float32 inputs within 2.2e−16.

  The zero-denominator `cw = 0` branch is unreachable: the denominator is at least √float32(0.0005) because of the floor.
- Verifier: new checks on the hashes, downstream identity, short window, exact block offsets, short FFT and floor, history identities, `r_new` against the long energy where probe C overlaps, the `cw` reconstruction and expected evidence. Wrong rules swapped into the verifier were all detected:
  - offsets: 20–23 failures;
  - bin mapping: 7;
  - predictor block order: 7;
  - history order: 23–38.
- Uncovered: the unreachable branch; a partially floored active short block (every captured block is either silent or above the floor); stereo. Left uncommitted for Codex review.

## 2026-11-12 — Task 3D extension: partially floored short-window case (Claude Code)
- Scope: fixture and verifier only. No new input was needed, and there are no code changes.
- Case: the existing quiet 2 kHz target `target_2k_a10.24`, call 6, short block 2 floors exactly short bins 42 and 86 of 0–127. The floored pre-floor energies are at most 1.267e−4 (≤ 0.25 × 0.0005), every other bin 0–127 has at least 2.055e−2 (≥ 41 × 0.0005), and Nyquist has 42.41. Float32 rounding near the cutoff therefore cannot decide the mask. Bin 42 also lies in the predictor range (k = 2–51). A full scan of the two quiet tones found further single-bin partial floors in `masker_1k_a81.92` (calls 1, 4 and 7); these were not added.
- Capture: the only change is the probe D selection (`target_2k_a10.24` call 6) in `run_short_in_container.sh`. From a fresh extraction, the probe B, C and D diffs were regenerated identically, and two runs were byte-identical with the same harness binary (`7ba06592…`). All previously stored `expected_short` files, the remaining unselected-output hashes and `window_short.json` were reproduced byte for byte. The new file's lines, with the D fields removed, equal `expected_long_fft/target_2k_a10.24.jsonl`.
- Verifier: the generic short checks now also cover the new call. A new explicit check, driven by provenance `partial_floor_case`, checks:
  - the floored set is exactly {42, 86} in an active block;
  - floored bins are float32(0.0005) with phase 0;
  - all other bins, Nyquist included, keep their pre-floor energy;
  - the energies lie clearly on both sides of the cutoff (≤ 0.5× and ≥ 2×).

  Injected errors were each detected: a non-float32 floor value, a kept phase, an extra floored bin, a floored Nyquist and an altered unfloored energy. The unchanged record passes.
- Checks: reported in the handoff. Left uncommitted.

## 2026-11-12 — dist10 short-window spectral kernel (Task 3E, Claude Code)
- Scope: the short-window spectra only. There is no `cw` prediction or history, partitioning, tonality, threshold, WAV conversion or diagnosis. Framing, the long kernel and the fixtures are unchanged; the index was left as found (clean at `90b0293`).
- Change: new `adapters.dsp_analysis.short_spectrum`. It is self-contained (standard library and NumPy; it does not import `long_spectrum`) and provides:
  - `dist10_short_window()`, which returns a fresh read-only float32 copy;
  - `apply_short_window(windows)`, giving `(calls, 3, 256)`;
  - `short_window_spectrum(windows) -> ShortSpectrum`, with float32 `energy_prefloor`, `energy` and `phase`, and bool `floored`, each `(calls, 3, 129)`.
- Computation:
  - blocks at long-window positions 256, 384 and 512, in block order;
  - window from dist10's formula and `PI`, stored as float32, and float32 products;
  - unnormalised float64 real FFT, natural bins 0–128;
  - |X|² rounded to float32;
  - floor where the widened float32 energy is `<= 0.0005`, on bins 0–127 only, with replacement float32(0.0005) and phase zeroed;
  - processing in chunks of 256 calls.

  Architecture: inventory entry and both isolation probes.
- Tests: `tests/unit/test_dsp_short_spectrum.py` was written first; red evidence is a collection error and 4 architecture failures. Against all 16 Probe D calls (48 blocks):
  - window and windowed blocks match exactly;
  - energy is within 1e−6 of the block peak (worst 1.93e−7);
  - floor masks are identical, with no differences;
  - floored energies match dist10 bit for bit;
  - phase is within 1e−4 rad on 1,021 strong unfloored bins (worst 3.74e−5).

  Separate cases: silence; the 1983 boundary (call 3 silent in every block; call 4 at positions 191/63 of blocks 0/1; block 2 silent); the quiet target, call 6 block 2, floored exactly at bins 42 and 86; start-up calls; energies 2% above (5.10e−4) and below (4.89e−4) the cutoff; Nyquist kept below the floor; zero-energy phase; overlapping blocks; chunk boundaries; memory growth; window protection; validation.
- Mutation probes, restored byte-identically (SHA-256 checked); failing tests out of 107:

  | Mutation | Failing tests |
  | --- | --- |
  | Offsets 0/128/256 | 36 |
  | Offsets +1 | 32 |
  | Reversed block order | 35 |
  | Periodic Hann | 28 |
  | 1/N FFT | 27 |
  | Floor on Nyquist | 23 |
  | Phase not zeroed | 3 |
  | Double floor value | 12 |
  | Float64 windowed product | 17 |
  | Sign-flipped phase | 8 |
  | Whole-array floor | 1 (memory test) |
- Limits: the nearest captured nonzero energy is 3.7e−4 from the cutoff, so near-cutoff disagreement with dist10's float32 FFT is exercised only by the synthetic cases. Left uncommitted for review.

## 2026-11-12 — dist10 spectral unpredictability cw (Task 3F, Claude Code)
- Start: clean tree at `52a3e7b`, index tree `c1bfd4eb…`. Scope: `cw` only. There is no partitioning, spreading, tonality, threshold or diagnosis, and the spectra, framing and fixtures are unchanged.
- Change: new `adapters.dsp_analysis.unpredictability` (standard library and NumPy) with:
  - `dist10_unpredictability(long_energy, long_phase, short_energy, short_phase)`, giving float64 `(calls, 513)`, read-only;
  - `long_predictor_cw` (the single step from slot values);
  - `short_predictor_cw` (lines 6–205);
  - `short_bin_for_line`.

  It uses two float32 age slots (initial 0/1/0, flipping each call), reads `old`/`oldest` before overwriting them with `float32(sqrt(energy))` and the phase, and does the arithmetic in double in the reference's order. Lines 6–205 come from short bin `(j + 2) // 4` with 2·block 0 − block 2 predicting block 1; lines 206–512 are 0.4. The zero-denominator branch returns 0; floored spectra cannot reach it, since `r_new, r2 ≥ √float32(0.0005)`. Inputs are validated: plain float32 arrays, shapes, equal call counts, finite values, non-negative energies. Architecture: inventory entry and both isolation probes.
- Tests: `tests/unit/test_dsp_unpredictability.py` was written first; red evidence is a collection error and 4 architecture failures. One test was then corrected: at call 0 the long `cw` is 1 regardless of energy (r' = 0), so the boundary perturbation was moved to call 1. Coverage:
  - Captured spectra (the long bins are rebuilt from the recorded float32 `r_new`, with an exact square-root round trip asserted): consecutive calls from 0 reproduce `cw` within 1e−12 (observed ≤ 2.2e−16), and all 16 single calls match from recorded history.
  - Silence gives 1, 1/3, 0; also covered: line boundaries (k = 2 → lines 6–9, k = 51 → 202–205, k = 1 and 52 unused, long bin 6 unused), the interpolation block order, clip independence and zero start, float32 history storage, the zero branch under `errstate(all="raise")`, and validation.
- Python spectra end to end (report only; no tolerance set). Deviations scale with bin weakness:
  - strong bins: at most 5.2e−6 (short) and 6.9e−6 (long);
  - 1e−9–1e−6 of peak: at most 2.1e−4;
  - below 1e−9: at most 6.9e−3, at the burst, call 5, line 170, short bin 43, 1.2e−11 of peak.

  The long worst case is the masker, call 4, bin 5. With the captured spectra, the same calls agree to 2e−16, so the differences come from FFT precision within the reviewed spectrum bounds, not from the predictor. No discrepancy is unexplained.
- Mutation probes, restored byte-identically (SHA-256 checked); failing tests out of 46:

  | Mutation | Failing tests |
  | --- | --- |
  | old/oldest swapped | 7 |
  | Overwrite before read | 6 |
  | Ages not flipped | 8 |
  | Bin `j // 4` | 11 |
  | Block order swapped | 10 |
  | Target block 2 | 11 |
  | Denominator without abs | 8 |
  | Constant 0.5 | 6 |
  | Zero branch returns 1 | 1 |
  | `r_new` kept in float64 | 0 (equivalent: the float32 slots cast it, and the single-step API requires float32) |
- Left uncommitted for Codex review.

## 2026-11-12 — Correction: cw predictor processes calls in chunks (Codex review of Task 3F)
- Finding: `dist10_unpredictability` built its history copies and float64 temporaries for all calls at once. Peak memory beyond the output was 7.0 MB at 1,000 calls and 28.0 MB at 4,000 calls.
- Fix: calls are processed in chunks of 256. The two-slot history is a small state object, created once per clip and advanced across chunks. The arithmetic, operation order and precision boundaries are unchanged. Memory beyond the output is now a constant 1.79 MB at both sizes.
- Regressions:
  - memory beyond the output must grow by less than 1 MiB from 1,000 to 4,000 calls;
  - over 600 random calls, the long `cw` equals the closed-form two-slot recurrence exactly, across the 256 and 512 chunk boundaries, and the short lines equal the single-call values.
- Mutation probes, restored byte-identically (SHA-256 checked): a single chunk fails only the memory test, and resetting the history per chunk fails only the continuity test.
- The numerical findings stand and are kept separate. With captured spectra, `cw` agrees within 2.2e−16. With Python FFT outputs, the largest differences are 2.1e−4 (long) and 6.9e−3 (short), in weak bins. Their effect on the energy-weighted partition values is to be measured in the next stage before any end-to-end tolerance is set.
- Checks: reported in the handoff. Left uncommitted.

## 2026-11-12 — dist10 partition inputs eb/cb: trace, reference capture and comparisons (Task 3G, Claude Code)
- Start: clean tree at `aebc530`. Scope: reference evidence and contract revision 5 (§3.3). There is no production partitioning, spreading, tonality or threshold, and no change to the kernels or earlier fixtures.
- Trace (l3psy.c):
  - `partition_l` is built from the `psy_data` 44.1 kHz long block: 63 partitions whose `#lines` sum to **465**. Bins 465–512 (≈ 20.03–22.05 kHz, Nyquist included) keep the static zero initialisation and so accumulate into **partition 0** with DC (49 bins). The `tp >= 0` guard never rejects a bin, and no table entry is unused.
  - `numlines[0..38]` is overwritten by the later short-table read. `eb`/`cb` are unaffected, but `pe` uses the overwritten values; this belongs to the later block-switching stage.
  - `eb` is double; `cb` is a `FLOAT` array, so every `cb[tp] += cw[j]*energy[j]` is rounded to float32 on store.
- Probe E: observation-only, built on probe D (`make_probe_partition.py`, `l3psy_partition_probe.diff`, `harness_partition.c`, `run_partition_in_container.sh`). Calls: silence 0–2, the 1983 impulse 3–4, the burst 4, the 8192 masker 3 and the quiet target 6.
  - Build: a fresh extraction, with the B, C and D diffs regenerated identically; two runs byte-identical (binary `95538546…`).
  - Downstream: every input's output, with the E fields removed, was byte-identical to its stored D, C or B file. Only the E fields are stored (93 KB) plus `mapping_44100.json`.
- Verifier: new checks on the hashes, stripped-output hashes, mapping and table, the `numlines` overwrite, the input cross-links to probes C and D, exact `eb`/`cb` reconstruction, detectability of a double-only `cb` and of ±1-bin boundary shifts, silence `eb`, and 49 bins in partition 0 for the flat impulse. Injected errors were each detected:

  | Injected error | Failures |
  | --- | --- |
  | Shifted mapping | 11 |
  | Nyquist mapped to partition 62 | 7 |
  | `eb` changed by 1e−12 relative | 1 |
  | `cw` changed | 2 |
  | Energy changed | 6 |

  The unchanged copy passes.
- Comparisons (`capture/compare_partition_inputs.py`):
  - A, captured energy + captured `cw`: exact on 8 of 8 calls.
  - B, Python spectra + Python `cw`: `eb` relative error is at most 1.8e−5 in strong partitions (≥ 1e−6 of the call's maximum `eb`; quiet target, call 6, p16), 2.6e−4 in weak and 4.9e−3 in very weak ones. `cb` reaches **2.5e−3 even in a strong partition** (burst, call 4, p50).
  - C, captured energy + Python `cw`: `eb` exact; the strong-partition `cb` error is the same 2.5e−3. So `cw` causes it.

  Mechanism: partition 50's `cw` comes from short bins 40–42, where short block 2 is 1e−11–1e−12 of its own peak.
- Open: the end-to-end tolerance, until the effect on the tonality ratio `ctb/ecb` and the threshold is measured. Left uncommitted for Codex review.

## 2026-11-12 — dist10 long partition accumulator (Task 3H, Claude Code)
- Start: clean tree at `88b0c0c`, index tree `e7b36819…`. Scope: `eb`/`cb` only. There is no spreading, tonality or threshold, and the fixtures and the other kernels are unchanged.
- Change: new `adapters.dsp_analysis.partitions` (standard library and NumPy) with:
  - `DIST10_LONG_PARTITION_LINES_44100`: the 63 `#lines` of the pinned `psy_data` 44.1 kHz long block, embedded with its SHA-256;
  - `dist10_long_partition_map()`: a fresh read-only `partition_l`, with bins 465–512 in partition 0;
  - `dist10_partition_sums(energy, cw) -> PartitionSums(eb float64, cb float32)`, each `(calls, 63)`.

  Bins are visited in ascending order. `eb` accumulates in float64; `cb` is formed in float64 and rounded to float32 after every bin. Calls are processed in chunks of 256, including validation. Inputs are validated: plain arrays, float32 energy and float64 `cw`, shape `(calls, 513)`, equal call counts, finite, non-negative. Architecture: inventory entry and both isolation probes.
- Tests: `tests/unit/test_dsp_partitions.py` was written first; red evidence is a collection error and 4 architecture failures. Coverage:
  - exact `eb` and `cb` on all 8 Probe E calls, singly and batched;
  - the embedded table and mapping equal the captured ones, and partition 0 is DC plus 465–512;
  - every table boundary, and selected bins including 464/465 and 511/512;
  - Nyquist energy and `cw` into partition 0;
  - an order-sensitive `cb` case: partition 61 with 1e8 then 72 ones gives 1e8 in ascending order, and a different float32 value in descending order;
  - float64 `eb`: 2²⁴ + 1 is kept;
  - empty input, read-only and fresh outputs, chunk boundaries, no memory growth, mapping protection, validation.

  The Python-chain report prints the strong-partition worst residuals (`eb` 1.78e−5 at the quiet target, call 6, p16; `cb` 2.47e−3 at the burst, call 4, p50) and retains (burst, 4, 50) as the named case for the threshold comparison. One report test divided by zero on zero `cb` (a runtime warning); fixed with a guarded divide.
- Mutation probes, restored byte-identically (SHA-256 checked); failing tests out of 48:

  | Mutation | Failing tests |
  | --- | --- |
  | High bins to partition 62 | 16 |
  | Mapping shifted | 22 |
  | `cb` in float64 | 10 |
  | Descending order | 8 |
  | `eb` in float32 | 11 |
  | `cb` without `cw` | 24 |
  | Nyquist dropped | 8 |
- Left uncommitted for Codex review.

## 2026-11-12 — Correction: reject float32 overflow in the cb accumulator (Codex review of Task 3H)
- Finding: finite, valid inputs whose `cb` partition sum exceeds the float32 range produced `inf`, with only a cast warning. Under a raising NumPy policy they produced `FloatingPointError` instead of `ValueError`. Reproduced: 73 bins of partition 61 at float32 max with `cw` = 1.
- Fix: the accumulation loop runs under a local `np.errstate(over="ignore")`. Each chunk is then checked for `inf` in `cb` (an overflow persists once reached, because all terms are finite and non-negative). On overflow, a `ValueError` names the first call and partition. This also covers an overflowing float64 product `cw·energy`. Results for in-range inputs are unchanged; the 8 Probe E calls are still exact. `eb` cannot overflow (513 × float32 max ≈ 1.7e41 in float64). Profile v1 int16 inputs stay far below the limit: the largest windowed-FFT energy is about (32768·1024)² ≈ 1.1e15.
- Regressions:
  - partition 61 overflow (message names call 0, partition 61);
  - the same under `errstate(all="raise")`;
  - the first affected call in a later chunk (call 300);
  - a float64 product overflow;
  - `cb` exactly at float32 max is kept;
  - 513 × float32 max energies give a finite `eb`.

  Before the fix, 4 failed. Removing the rejection or the local guard fails the same 4 (restored, SHA-256 checked).
- Checks: reported in the handoff. Left uncommitted.

## 2026-11-12 — dist10 spreading and tonality inputs: trace, reference capture and comparisons (Task 3I, Claude Code)
- Start: clean tree at `4d1d806` (Task 3H committed), index tree `e6d9b134…`. Scope: reference evidence and contract revision 6 (§3.4). There is no production spreading, tonality or threshold code, and the earlier fixtures and kernels are unchanged.
- Trace (l3psy.c):
  - `s3_l[i][j]` is built in double from the `psy_data` `bval`; i is the output partition and j the input. The slope factor is ×3.0 for j ≥ i and ×1.5 otherwise; the bump is `8(t² − 2t)`; the zero cutoff is `tempy ≤ −60`, tested before the bump is added; the value uses `exp(·×0.2302585093)`.
  - Convolution: b outer, k inner, ascending. `ecb` is a `FLOAT*`, stored as float32 per term; `ctb` is double.
  - Ratio: `ctb/ecb` only if `ecb != 0`, then a lower clamp of 0.01 (no upper clamp), then `log`. Otherwise 0.
- Probe F: observation-only, built on probe E (`make_probe_spreading.py`, `l3psy_spreading_probe.diff`, `harness_spreading.c`, `run_spreading_in_container.sh`). Calls: all 8 probe E calls.
  - Build: a fresh extraction, with the B–E diffs regenerated identically; two runs byte-identical (binary `4c9c692d…`).
  - Downstream: every output, with the E and F fields removed, was byte-identical to the stored D/C/B file, and the E fields equalled `expected_partition`. Only the F fields and the matrix (with the `bval` strings) are stored, 65 KB.
- Findings:
  - 3,114 of 3,969 matrix entries are zero, with the formula's zero pattern and values within 1.8e−16; the matrix is not symmetric.
  - Direct reconstruction of `ecb`/`ctb`/ratio/clamp is exact on 8 of 8 calls, and the log within 5.6e−17.
  - The division ran in all 63 partitions of every call: the zero-energy guard is unreachable for floored input. The clamp is active in silence and start-up and in impulse call 3.
- Python chain (`capture/compare_spreading_inputs.py`): worst relative residuals are `ecb` 1.69e−3 (masker, call 3, p43), `ctb` 2.75e−3, ratio 2.80e−3 and tonality input 2.80e−3 absolute (masker, call 3, p50). At the retained case (burst, call 4, p50), `ctb` and ratio are 1.13e−3. Replacing only the burst's input `cb[50]` (−0.247%) leaves `ecb` unchanged and changes `ctb` exactly in outputs 47–62 (the nonzero rows of column 50): p50 by 1.08e−3, p51 by 6.1e−4, p49 by 1.6e−4, the rest below 6e−5. So the 0.247% `cb` difference reaches the ratio attenuated to at most 0.108%. The resulting `tbb` change is up to 4.6e−4, to be assessed in the threshold comparison.
- Verifier: new checks on the hashes, stripped outputs, matrix zero pattern, values and asymmetry, exact convolution, transposed and double-`ecb` detectability, ratio, clamp and log, the never-skipped division and the exercised clamp. Injected errors were each detected:

  | Injected error | Failures |
  | --- | --- |
  | Transposed matrix | 26 |
  | Entry below the cutoff made nonzero | 13 |
  | Clamp omitted | 3 |
  | Skip flag | 1 |
  | `ctb` changed by 1e−12 | 1 |

  The unchanged copy passes.
- Open: the end-to-end tolerance, pending the threshold comparison. Left uncommitted for Codex review.

## 2026-11-12 — dist10 spreading and tonality input (Task 3J, Claude Code)
- Start: HEAD `4d1d806` with Task 3I's evidence uncommitted (preserved, untouched), index tree `e6d9b134…`. Scope: spreading and the log ratio only. There is no `tbb`/SNR, threshold history or band mapping.
- Change: new `adapters.dsp_analysis.spreading` (standard library and NumPy) with:
  - `DIST10_LONG_BVAL_44100`: the 63 `bval` of the pinned `psy_data`, embedded with its SHA-256;
  - `dist10_spreading_matrix()`: a fresh read-only copy, rows = output partition;
  - `dist10_spread_tonality_input(eb, cb, *, spreading_matrix=None) -> SpreadTonalityInput(ecb float32, ctb float64, divided, ratio, log_ratio)`.

  Inputs are ascending, `ecb` is rounded to float32 per term, zero matrix entries are skipped (they add exactly 0), and the ratio is formed only where `ecb != 0`, with a 0.01 lower clamp before the log and 0.0 where skipped. Calls are processed in chunks of 1,024, validation included. A float32 `ecb` overflow is rejected (`eb` sums can reach about 1.7e41). Inputs are validated: plain arrays, float64 `eb`, float32 `cb`, float64 (63, 63) matrix, finite and non-negative. Architecture: inventory entry and both isolation probes.
- Tests: `tests/unit/test_dsp_spreading.py` was written first; red evidence is a collection error and 4 architecture failures. Coverage:
  - the generated matrix against Probe F: zero pattern, ≤ 1e−15 relative, at least 3,900 bit-identical entries (observed 3,902);
  - asymmetry and row orientation, the cutoff rule per entry, and matrix protection;
  - exact `ecb`/`ctb`/`divided`/ratio on all 8 calls with the captured matrix;
  - with the generated matrix, `ecb` within one ulp (observed 0), `ctb` within 1e−14 (observed 4.2e−16) and log within 1e−14 (observed 4.4e−16);
  - the captured silence clamp (46 partitions), single-partition orientation, order-sensitive float32 `ecb`, the zero-energy skip branch, clamp before the log, no upper clamp, read-only outputs, empty input, chunk boundaries, memory growth, overflow and validation.

  The full-chain report retains burst (4, 50): ratio 1.130e−3 and log 1.131e−3. It also retains masker (3, 50), which is the chain's worst case: ratio 2.797e−3 and log 2.801e−3.
- Mutation probes, restored byte-identically (SHA-256 checked); failing tests out of 48:

  | Mutation | Failing tests |
  | --- | --- |
  | Slopes swapped | 11 |
  | Exact ln(10)/10 | 10 |
  | Transposed matrix | 19 |
  | `ecb` in float64 | 18 |
  | Descending order | 17 |
  | No clamp | 10 |
  | Clamp after the log | 18 |
  | Skip gives log(0.01) | 1 |
  | No overflow rejection | 1 |
  | Cutoff after the bump | 0 (equivalent at 44.1 kHz: the bump region has `tempy` between −1.3 and −16.8, far from −60; documented) |
- Left uncommitted for Codex review.

## 2026-11-12 — Correction: reject ctb and ratio overflow in the spreading kernel (Codex review of Task 3J)
- Finding: `ctb` (float64) and `ctb/ecb` could become `inf` without an error: `ctb` silently, because the existing overflow suppression covered it, and the ratio with a divide warning. Reproduced with a supplied matrix: `s3[7][3] = 1e300` with `cb` = float32 max for `ctb`, and `s3[0][0] = 1e230` with `eb[0] = 1e−275` (a subnormal `ecb`) for the ratio. With the dist10 matrix (largest entry ≈ 1.0) neither can overflow: `ctb` ≤ 63 × float32 max ≈ 2.1e40, ratio ≤ ≈ 1.5e85.
- Fix: after each chunk, `ecb`, `ctb` and the ratio are checked for `inf`, and a `ValueError` names the first call and output partition. The division now runs inside the local error-state guard.
- Further finding, from the new finite-limit regression: under a caller's `errstate(under="raise")`, the float32 `ecb` store raised `FloatingPointError` when a tiny term rounded to a subnormal or to zero, which is the reference's own float32 behaviour. The guard now also ignores underflow. The formula, accumulation order and Probe F results are unchanged.
- The full chain (framing → spectra → `cw` → partitions → spreading) also runs under `errstate(all="raise")` without error on all nine fixture inputs and on random and sparse int16 windows.
- Regressions:
  - `ctb` overflow (call 0, partition 7);
  - ratio overflow (call 0, partition 0);
  - first affected call in a later chunk (call 1200);
  - finite limits with the dist10 matrix under a raising policy.

  Before the fix, 4 failed. Removing the `ctb` check, the ratio check or the underflow guard fails 2, 1 and 2 tests respectively (restored, SHA-256 checked).
- Checks: reported in the handoff. Left uncommitted.

## 2026-11-12 — Correction: check spreading accumulators before dividing (Codex review of Task 3J)
- Finding: the `ecb`/`ctb` overflow checks ran after `ctb/ecb`. When both overflowed, the division computed `inf/inf`. That gave an "invalid value encountered in divide" warning under the default policy, and a `FloatingPointError` instead of `ValueError` under `errstate(all="raise")`. Reproduced with `s3[4][2] = 1e300`, `eb[2] = 1e300` and `cb[2]` = float32 max.
- Fix: `ecb` and `ctb` are checked for `inf` right after accumulation and before the division. The division runs only on finite accumulators, and its quotient is then checked for overflow. The underflow handling, formula, order and Probe F results are unchanged.
- Regressions: both accumulators overflowing gives `ValueError` (naming `ecb`, partition 4) under a raising policy, and with warnings as errors no division warning is emitted. An additional ordering guard (`ctb` overflow with finite `ecb`, partition 9) already passed. Before the fix, 2 failed; moving the checks back after the division fails the same 2 (restored, SHA-256 checked).
- Checks: reported in the handoff. Left uncommitted.

## 2026-11-16 — dist10 tonality and partition-threshold reference capture (Task 3K, Claude Code)
- Start: branch `feature/budget`, HEAD `4d1d806`, with the Task 3I/3J work and its Codex corrections uncommitted (6 modified and 8 untracked paths; preserved and not edited except where this task appends to the same documents and verifier). The pre-existing fixture README edit had converted that file to CRLF (HEAD is LF); left as found.
- Trace (l3psy.c, original lines; contract §3.5): `L3para_read` reads the 44.1 kHz long `psy_data` columns `minval` (1 decimal, dB), `qthr` (3 decimals, unnormalised FFT energy) and `norm` (3 decimals) with `%lf` into static double arrays (l. 784); the only other `minval` assignments are under `#ifdef DEBUGP`. Per partition: `tbb = −0.299 − 0.43·cbb` → clamp to [0, 1] → `SNR = maximum(minval, 29 tbb + 6 (1 − tbb))` → `nb = ecb·norm·exp(−SNR·0.2302585093)` stored as float32 (`FLOAT*`) → `temp_1 = minimum(nb, minimum(2 nb_1, 16 nb_2))` → `thr = maximum(qthr, temp_1)`, all in double except `nb`. The history is read in the same loop iteration before `nb_2 = nb_1; nb_1 = nb`; it stores the unbounded float32 `nb`, starts from static zero, and is updated before the block-switching branch, so also on short-path calls.
- Capture: probe G (`capture/make_probe_threshold.py` → `l3psy_threshold_probe.diff`, SHA-256 `28bc6723…`; `harness_threshold.c` `ef05a93c…`; `run_threshold_in_container.sh` `097560af…`), observation only, built on probe F. Fresh extraction of the pinned archive (SHA-256 `79f8321b…` checked); the B–F diffs regenerated byte-identically. Command: `docker run --rm --network none -v <build>:/w gcc@sha256:d47e63a2…cd525e sh /w/run_threshold_in_container.sh`, run twice: outputs, window, mapping, matrix and tables files and the binary (`608b4648…`; patched source `50a22ae3…`) byte-identical. Calls: tone 8192 calls 0–5 and burst calls 0–7 (14 calls). Stored: `expected_threshold/masker_1k_a8192.jsonl` (`a8cf8e81…`), `burst_1k_a8192_onset2000.jsonl` (`ff257f84…`), `tables_44100.json` (`105d620d…`). With the E, F and G fields removed every output equals the stored D/C/B file; the E/F fields equal the stored captures. So the earlier probe outputs are unchanged.
- Comparison A (captured inputs and history): raw tonality, clamp, SNR, `temp_1` and `thr` exact; `nb` bit-identical with Python's `math.exp` on 882 of 882 partition values.
- Comparison B (Python chain from call 0, history replayed from zero; `compare_threshold_inputs.py`): worst `ecb` 2.81e−3 rel (burst 5, p40), tonality input 2.80e−3 abs and raw `tbb` 1.20e−3 abs (tone 3, p50), clamped `tbb` 5.8e−4 and SNR 1.33e−2 dB (burst 5, p47), `nb`, `temp_1` and `thr` 3.32e−3 rel (p47 of the shared tone/burst call-5 window). No change of the deciding term, clamp side or SNR term (0 of 882 each).
- Named cases: tone call 3, p50: `thr = nb` = 58.46, Python moves it only with `ecb` (4.8e−5), because `tbb` is clamped to 0 on both sides. Burst call 4, p50: `thr = qthr` = 0.18 on both sides (silent history makes the pre-echo limit 1.26e−5); the Task 3G `cb` difference is absorbed by the clamp and the quiet floor.
- History effect, observed: burst call 5 and tone call 5 analyse the same window, with identical values up to `nb`, but `thr` is set by `qthr` for the burst and by `nb` for the tone.
- Verifier (`verify_fixture.py` §7): exact reconstruction, history ages and stored value, table parse, coverage of every deciding term (`qthr`, `nb`, 2·nb₋₁, 16·nb₋₂), both SNR terms and both clamp ends, and three wrong variants: swapped ages (changes `thr` on tone call 2 and burst calls 6–7 only), `thr` stored in history (53–63 partitions per call from tone call 2 / burst call 4), quiet floor before the limit (63 partitions on every zero- or silent-history call). Tampering the stored call-3 records (swapped read ages, `thr` stored, floor-first `thr`) gives 6, 2 and 2 failures. Verifier passes on the stored fixture.
- Uncovered: the zero-energy branch (unreachable, §3.4); ties `qthr = temp_1` and between nonzero pre-echo terms (none occur; the macros return equal values, so only the label would change); the short-block threshold path; stereo; other rates.
- Open questions: the end-to-end tolerance stays open until the effect on band thresholds and margins is measured. The nearest clamp end (4.6e−4) is closer than the chain's worst raw-`tbb` residual (1.2e−3, elsewhere), and the `thr` winner's lead (≥ 1.28e−2) is about 4 times the worst `thr` residual, so other inputs could flip a decision. The derivation of the `psy_data` `minval`/`qthr`/`norm` values is not traced. The Python threshold kernel and band mapping are later tasks.
- Left uncommitted for Codex review.

## 2026-11-16 — dist10 partition-threshold kernel (Task 3L, Claude Code)
- Start: the Task 3I–3K work uncommitted (preserved). Scope: partition thresholds only; no band mapping, short-block thresholds or perceptual entropy.
- Change: new `adapters.dsp_analysis.thresholds` (standard library and NumPy) with the embedded 44.1 kHz `DIST10_LONG_MINVAL_44100`, `DIST10_LONG_QTHR_44100` and `DIST10_LONG_NORM_44100` (pinned `psy_data`, SHA-256 cited) and `dist10_partition_thresholds(ecb, log_ratio) -> PartitionThresholds(tonality, snr, nb float32, pre_echo_limit, thr)`. It follows contract §3.5 steps 1–7, with zero history per invocation and every call processed (start-up and short-path calls included). The history stores the float32 `nb`, the quiet floor comes after the limit, and processing is chunked at 1,024 calls with the last two `nb` rows carried across chunks. Since `nb` is independent of the history, the limit is formed from `nb` shifted by one and two calls. Architecture: inventory entry and both isolation probes.
- Tests: `tests/unit/test_dsp_thresholds.py` was written first; red evidence is a collection error (module missing). Coverage (45 tests):
  - the tables against Probe G and the `psy_data` strings;
  - exact replay of all 14 captured calls from call 0 with the captured `ecb` and tonality input, including the short-path calls (tone 0–1, burst 4–5) and every deciding term;
  - the history read against the captured history, and the shared tone/burst call-5 window with different `thr`;
  - start-up calls, age order (both orders discriminated), `nb` rather than `thr` stored, quiet-floor precedence, the float32 `nb`, the clamp and SNR floor;
  - a scalar transcription on random input; independent clips; chunk boundaries at 1,024 and 2,048; bounded memory; underflow under a raising policy; the largest `ecb`; read-only outputs; empty input; validation.
- Full-chain report (no tolerance): worst `thr`, `nb` and limit 3.32e−3 relative, SNR 1.33e−2 dB and tonality 5.8e−4 absolute (tone/burst call 5, p47); 0 quiet-floor decisions changed. Named: tone (3, 50) `thr` 58.4603 → 58.4631 (4.78e−5); burst (4, 50) 0.18 on both sides.
- Mutation probes, restored byte-identically (SHA-256 checked); failing tests out of 45:

  | Mutation | Failing tests |
  | --- | --- |
  | Swapped history ages | 9 |
  | Floored `max(qthr, nb)` stored in history | 9 |
  | `thr` stored in history (sequential rewrite) | 16 |
  | Quiet floor before the limit | 11 |
  | History reset at each chunk | 1 |
  | Non-zero start history | 8 |
  | `nb` kept in float64 | 16 |
  | Exact ln(10)/10 | 1 (constant test only: on the captured calls the change never moves a float32 `nb`) |
  | No tonality clamp | 19 |
  | No `minval` floor | 18 |
  | `rpelev` 2 → 4 | 8 |
  | One `qthr` value off by 0.001 | 11 |
  | `qthr` floor omitted | 22 |
- Open: the end-to-end tolerance, pending the band-threshold and margin comparison (next increment: scale-factor-band mapping). Left uncommitted for Codex review.

## 2026-11-16 — Correction: normalise ndarray subclasses in the threshold kernel (Codex review of Task 3L)
- Finding: `dist10_partition_thresholds` validated and computed on the caller's ndarray subclass. An `np.matrix` failed with a matrix-multiplication shape error, because `*` is matmul for it. A subclass with overridden indexing passed NaN through validation and was computed from its hidden slice values, so the result was silently wrong (reproduced before the fix). The sibling kernels (framing, spectra, unpredictability, partitions, spreading, masking) already normalise with `np.asarray`.
- Fix: after masked arrays are rejected, inputs are read as plain ndarray views (`np.asarray`, no copy), so validation and computation see the same data with ndarray semantics. The formula, float32 `nb` rounding, history and Probe G results are unchanged.
- Regression: `np.matrix` inputs give results identical to plain arrays, as plain ndarray outputs. A slice-hiding subclass carrying NaN, −inf or a negative `ecb` is rejected with the matching `ValueError`. Before the fix the test failed. The test filters only numpy's `np.matrix` PendingDeprecationWarning, which its own construction triggers.
- Checks: fixture verifier passes. Threshold and architecture tests with warnings as errors: 272 passed. Full suite: 4916 passed, 4 skipped. Ruff check and scoped format are clean. Left uncommitted.

## 2026-11-16 — dist10 long scale-factor-band mapping and directional margins (Task 3M, Claude Code)
- Start: branch `feature/budget`, HEAD `f1b6486`, clean working tree. Scope: reference evidence and the mapping contract only. There is no production band-mapping kernel and no tolerance.
- Trace (contract §3.6): `L3para_read` reads the `freq=44100.0 sb=20` block of `psy_data` (rows sb 0–20) with `fscanf("sb=%d cbw=%d bu=%d bo=%d w1=%lf w2=%lf")` (ll. 938–968). It checks `bo = bu + cbw` and `|1 − w1[sb] − w2[sb−1]| ≤ 0.01` only from sb 1 on; sb 0 (`cbw` 3, `bu` 0, `bo` 4) breaks the first relation unchecked. The 21 bands cover partitions 0–61 and share their endpoints; partition 62 is never read. Mapping (ll. 652–660): `w1·v[bu] + w2·v[bo]` first, then `v[bu+1 .. bo−1]` ascending, in double; `en` from `eb`, `thm` from the final `thr` (after the pre-echo limit and the quiet floor). Probe B applies it on every call, short-path calls included.
- Existing evidence reused: probe B `en`/`thm`/`thm_quiet` on all 92 calls, probe E `eb` (8 calls) and probe G `thr` (14 calls). Missing inputs: `eb`/`thr` on the other calls and the band tables as parsed. Hence probe H (`make_probe_band.py` → `l3psy_band_probe.diff` `7ac7172f…`; `harness_band.c` `ce297d96…`; `run_band_in_container.sh` `b7550f85…`), observation only, on G. It copies `eb`/`thr` as the mapping reads them and the tables. It was built from a fresh extraction (archive SHA-256 checked; B–G diffs regenerated identically) and run twice with `docker run --rm --network none -v <build>:/w gcc@sha256:d47e63a2…cd525e sh /w/run_band_in_container.sh`. Both runs were byte-identical in outputs and binary (`cffe8ec2…`; patched source `0ee14903…`). Stored: `expected_band_inputs/` (92 calls of 9 inputs, 204 KB; `bands_44100.json` `bab20379…`), with hashes in `provenance.json` `probe_band`. With the E–H fields removed every output equals its stored D/C/B file, and the E/F/G fields equal the stored captures.
- Reconstruction from captured inputs: `en`, `thm` and `thm_quiet` exact on all 92 probe B calls (13 short-path). Swapped endpoint weights and the interior moved by one partition at either end fail on every call. Interior-first summation fails `en` on 92 and `thm` on 91 calls, so the order is observable. Tampered records (`eb`/`thr` swapped, `thr[50]` × (1 + 1e−6)) are rejected.
- Python chain through the same mapping, against probe B: worst `en` 1.28e−3 relative (tone 8192, call 9, band 12) and 5.23e5 absolute (burst, call 7, band 6, of 6.13e12); worst `thm` 1.05e−3 (tone 8192, call 5, band 15) and 1.34e5 (burst, call 7, band 6). On short-path calls `thm` is exact (`thr = qthr` there) and `en` is within 1.16e−3. Partition 50 enters band 16 only. At tone call 3 its `eb` and `thr` differences (7.2e−5, 4.8e−5) become 2.9e−4 and 1.7e−4 at band level, carrying 26% and 24% of the band. At burst call 4 band-16 `thm` = `thm_quiet` = 0.6978 on both sides.
- Directional margins (approved kernel; valid frames 2–11; tone pairs at both levels, both directions): largest errors 4.67e−3, 5.55e−3, 4.16e−4 and 2.35e−4 dB. No sign change; cells `T > E` are identical (70, 60, 50, 39 of 210); the cell nearest 0 dB lies 1.1–1.8 dB away. Exact-silence controls are reported separately: every valid frame of a silent target is flagged by the int16 window (Python flag equals probe B), so its 28.7–147.7 dB "exceedances" are identifiable as FFT-floor driven.
- Coverage gaps: no short-path call with signal-derived `thr`; no margin within the errors of 0 dB; Layer III long bands, 44.1 kHz and mono only; the `w1`/`w2` derivation is not traced.
- Open questions: the end-to-end tolerance, for review. The production band-mapping kernel follows after review. Left uncommitted for Codex review.

## 2026-11-16 — Correction: framer metadata and short-path reporting in the band/margin comparison (Codex review of Task 3M)
- Findings:
  - `compare_band_margins.py` re-derived silence from its own padded stream and eligibility from a local helper instead of using the production framer's metadata.
  - Its short-path maxima masked long-path rows to zero rather than excluding them, so an all-zero `thm` summary named a long-path call (burst call 0).
- Fix:
  - The Python side keeps `frame_long_blocks`'s `LongBlockFrames`: `.windows` for the spectra, `.eligible` for eligible calls and `.nonzero_samples == 0` for silence. The duplicate padded-stream calculation is removed.
  - The reference side derives eligibility independently from the raw clip length (checked equal to Probe B's `clip_samples`) with the §2.2 rule, and takes silence from Probe B's `window_nonzero_samples`.
  - Both arrays are compared on every call, and the script stops with the input and call on the first disagreement. Directional margins use the calls eligible for both stems.
  - Short-path maxima are taken over the short-path rows only, keeping the original call IDs; inputs without short-path calls are skipped. All-zero differences are reported as exact agreement, and an empty selection as "no calls selected".
- Checks:
  - The fixture verifier passes. Metadata equals the reference on all 92 calls.
  - Short-path `thm` reports exact agreement on 13 calls (273 cells), naming no call.
  - Tone pairs: 840 eligible cells, worst 5.552e−3 dB, 0 sign changes (unchanged).
  - Deliberately flipped flags are each detected with input and call: reference eligibility (truncated clip, call 10), framer eligibility (tone, call 1), framer silence (silence, call 4) and reference silence (target, call 0). A selection without short-path rows reports "no calls selected".
  - Captures, mapping arithmetic and production kernels are unchanged. Left uncommitted.

## 2026-11-16 — dist10 long scale-factor-band mapping kernel (Task 3N, Claude Code)
- Start: HEAD `f1b6486` with the Task 3M evidence and its review fix uncommitted (preserved), empty index. Scope: the band-mapping kernel only; no analyzer integration, margin interpretation or tolerance.
- Change: new `adapters.dsp_analysis.bands` (standard library and NumPy). It embeds `DIST10_LONG_BU/BO/W1/W2_44100` (pinned `psy_data`, block `freq=44100.0 sb=20`, SHA-256 cited) and provides `dist10_long_bands(eb, thr) -> LongBandValues(en, thm)`.
  - Endpoints are summed first, then the interior partitions ascending. `bu`/`bo` are used as recorded (band 0 ends at partition 4), and partition 62 is unused.
  - Every call is kept in order. Processing is chunked at 1,024 calls.
  - Validation follows the sibling kernels: plain or subclass-normalised ndarray, float64, `(n, 63)`, equal call counts, finite and non-negative. A mapped overflow is rejected with quantity, call and band under any NumPy error policy. The result is fresh, read-only and `(0, 21)` when empty.
  - Architecture: inventory entry and both isolation probes.
- Tests: `tests/unit/test_dsp_bands.py` was written first; red evidence is a collection error. Coverage (35 tests):
  - the tables against Probe H and the `psy_data` strings;
  - exact `en`/`thm`/`thm_quiet` against Probe B on all 92 calls of 9 inputs from Probe H's `eb`/`thr` (13 short-path and 18 start-up calls);
  - one-hot partition weights, which fix the endpoints, the interior range, band 0 and partition 62;
  - summation order (a 2**53 case), the same mapping for both quantities, call order, chunk boundaries and bounded memory;
  - read-only fresh outputs, empty input, subclasses, validation, and overflow naming the call and band.
- Mutation probes, restored byte-identically (SHA-256 checked); failing tests out of 35:

  | Mutation | Failing tests |
  | --- | --- |
  | Swapped endpoint weights | 15 |
  | Interior from `bu` | 14 |
  | Interior from `bu + 2` | 14 |
  | Interior to `bo` | 16 |
  | Interior to `bo − 2` | 15 |
  | Interior first | 13 |
  | Band 0 `bo = bu + cbw` | 12 |
  | Partition 62 added to band 20 | 14 |
  | One weight off by 0.001 | 12 |
  | No overflow check | 1 |
  | No negative check | 2 |
- Comparison script: the Python chain now uses the kernel, checked equal to the verifier's independent mapping on every call (the verifier itself is unchanged). The output is byte-identical to before: 840 eligible tone-pair cells, largest margin difference 5.552e−3 dB, 0 sign changes (descriptive).
- Open: the end-to-end tolerance. Analyzer integration and margin interpretation are later tasks. Left uncommitted for Codex review.

## 2026-11-16 — Correction: band mapping independent of NumPy's underflow policy (Codex review of Task 3N)
- Finding: `dist10_long_bands` suppressed only overflow during the mapping. A weighted endpoint of a tiny value (for example 0.056 × 1e−308, a subnormal) raised `FloatingPointError` under a caller's `errstate(under="raise")`, and emitted a `RuntimeWarning` under `"warn"` (an error when warnings are errors). That is ordinary IEEE double rounding, which the reference also performs.
- Fix: the mapping now runs with overflow and underflow ignored. An infinite sum is still rejected afterwards with quantity, call and band. The table, endpoint-first order and reference checks are unchanged.
- Regression: subnormal-producing inputs (1e−308 and 5e−324 in every partition) give the scalar endpoint-first result exactly under the `raise`, `warn` and `ignore` policies, with warnings as errors. Before the fix, `raise` and `warn` failed.
- Checks:
  - Fixture verifier passes. The comparison is unchanged: 840 tone-pair cells, worst 5.552e−3 dB, 0 sign changes.
  - Band, threshold and architecture tests with warnings as errors: 313 passed. Full suite: 4957 passed, 4 skipped.
  - Ruff check and scoped format are clean.
- Left uncommitted.

## 2026-11-16 — dist10 clip-to-band front end (Task 3O, Claude Code)
- Start: HEAD `f1b6486` with the Task 3M/3N work uncommitted (preserved), empty index. Scope: composition only; no WAV conversion, analyzer integration or margin interpretation.
- Change: new `adapters.dsp_analysis.front_end` with `dist10_clip_to_bands(samples, *, sample_rate_hz) -> ClipBandAnalysis`.
  - It validates and frames with `frame_long_blocks`, then composes the long/short spectra, unpredictability, partition sums, spreading, partition thresholds and long-band mapping over every call, start-up calls included.
  - Result fields: `sample_count`, `sample_rate_hz`, `call`, `window_start`, `window_end`, `eligible`, `nonzero_samples`, `en` and `thm` (read-only float64, `(calls, 21)`). Windows and spectra are not kept; ineligible and silent calls stay.
  - Architecture: an exact edge entry (the eight kernels, NumPy) and an isolation test (loads exactly the package initializers, the eight kernels and itself; no soundfile or scipy; no forbidden layer); also added to the level-analysis isolation list.
- Tests: `tests/unit/test_dsp_front_end.py` was written first; red evidence is a collection error. Coverage (42 tests):
  - equality with the direct kernel composition on all nine fixture clips, and metadata equal to Probe B on every call;
  - the exact result fields, and start-up history (calls 0–1 give `thm_quiet`; starting the history at call 2 changes calls 2–3);
  - the shared tone/burst call-5 window, and the 1,407/1,408-sample eligibility boundary;
  - the truncated clip (eligible 2–10; calls 0–10 equal the full clip, call 11 differs);
  - exact silence (`en`/`thm` equal Probe B, the FFT floor, flagged by `nonzero_samples`) and the silence-then-burst flags;
  - empty input, byte order, the input left unmodified, and invalid rate, shape and dtype, with the rate keyword-only.
- Comparison script: the Python path uses the entry point. The lower-level kernels supply `eb`/`thr` for the partition-50 diagnostics, and the verifier's independent mapping of them must equal the entry point on every call. The output is unchanged apart from the metadata label: 840 eligible tone-pair cells, worst 5.552e−3 dB, 0 sign changes (descriptive).
- Open: the end-to-end tolerance. Left uncommitted for Codex review.

## 2026-11-17 — dist10 WAV input boundary (Task 3P, Claude Code)
- Start: branch `feature/budget`, HEAD `9523f48`, clean working tree. Scope: the file boundary of profile v1 only. There is no pair alignment, directional measurement or analyzer integration.
- Architecture: the boundary must reuse the shared verification path, but ADR-028 allowed no `dsp_analysis` client besides `file_analyzer`. New ADR-029 (Proposed; ADR-028 left unchanged) adds `dsp_analysis.wav_input` as one more exact client of `audio_io.integrity`/`limits`/`locations`. `front_end` and the kernels stay free of file access. The engineering conventions and the ADR index are updated.
- Change: new `adapters.dsp_analysis.wav_input` with `read_dist10_pcm16(location: ResolvedArtifactLocation, *, limits: AudioReadLimits) -> Dist10Pcm16Clip(artifact, samples, container, subtype, verified_sha256)`, `pcm16_counts(audio: CheckedAudio)` and `Dist10InputError`/`Dist10InputFailureCode`.
  - The declared rate and channel count are checked before any file access. The file is then verified with `check_resolved_wav_integrity`, whose errors propagate unchanged.
  - Only PCM_16 is accepted. Counts are the decoded value × 32768 (libsndfile's PCM_16 divisor), checked integral and within [−32768, 32767] before the `int16` cast.
  - The result keeps the verified `AudioArtifact` (timeline start for pair alignment). Other rates, stereo and other subtypes are rejected with codes, never converted.
- Tests: `tests/unit/test_dsp_wav_input.py` was written first; red evidence is a collection error. Coverage (36 tests, real WAV files written with soundfile to `tmp_path`):
  - exact recovery of −32768, −1, 0, 1 and 32767 and of all 65,536 counts; WAVEX accepted;
  - identical band results from the WAV and from the original `int16` array; the artifact and timeline kept;
  - 48/32/22.05/96 kHz and stereo rejected before reading; PCM_24/PCM_32/PCM_U8/FLOAT/DOUBLE rejected;
  - hash, frame-count, rate (declared 44,100 against a 48 kHz file), resource-limit and missing-file failures propagated;
  - the shared entry point called with the limits; the scaling, integrality, range and profile checks on verified audio; argument validation.
- Architecture tests: the client edge, the module's exact edges (`audio_io.integrity`/`limits`/`locations`, `core.records.artifacts`, NumPy), allowed and forbidden import cases (private names, package form, rendering, and `front_end`/`framing` importing the component), and fresh-process isolation. Removing the client entry makes rule (c) flag all three `audio_io` imports.
- Docs: contract §2.3 (boundary and producer export settings: WAV, 44,100 Hz, mono, 16-bit signed PCM, no SRC) and the §2.1 "Input samples" row; revision 9.
- Left uncommitted for Codex review.

## 2026-11-17 — Correction: check the decoded PCM_16 range before scaling (Codex review of Task 3P)
- Finding: `pcm16_counts` scaled the decoded values by 32768 before checking their range. Verified files cannot produce such values (PCM_16 decodes within [−1, 32767/32768]), but the public helper also accepts other `CheckedAudio`. There a huge finite value (for example 1e308) overflowed to infinity in the scaling: `FloatingPointError` under `errstate(over="raise")`, a `RuntimeWarning` otherwise. NaN, and values just outside the range, were reported as non-integral rather than out of range.
- Fix: the range is checked first on the decoded values, against the exact doubles −32768/32768 and 32767/32768, written as "not within" so NaN is rejected too. Only in-range values are scaled, which cannot overflow, and integrality is checked afterwards. The verified-file path, the scaling and the results for valid PCM_16 are unchanged.
- Regression: ±1e308, the float64 maximum, ±inf and NaN give `OUT_OF_RANGE_SAMPLES` naming the frame under the `raise`, `warn` and `ignore` policies, with warnings as errors. The exact bounds −1.0 and 32767/32768 convert, and their next doubles outward are out of range. Before the fix, 10 of these cases failed.
- Checks: reported in the handoff. Left uncommitted.

## 2026-11-17 — FL Studio gain feasibility trial, owner-authorized under ADR-009 (Claude Code)
- Authorization: the owner explicitly assigned an FL Studio gain feasibility trial under ADR-009 (FL Studio integration deferred and optional). It is a **technical feasibility test** on a disposable project or a dedicated project copy. FL Studio's documented scripting interface makes the mixer change, and FL Studio's own save and export commands are used, by hand for this trial. External Python-to-FL messaging and virtual MIDI installation are deferred. FR-14 stays withdrawn; ADR-009 and the `.flp` exclusion in `requirements.md` are unchanged. No repository code parses or writes `.flp` files. A proposed ADR and requirement for adopting FL Studio as the thesis renderer follow after the trial establishes what works. The producer's kick/bass project and any musical evaluation come later.
- Start: HEAD `9523f48`. Uncommitted at the start: the Task 3P work (WAV input boundary, ADR-029) and Codex's handoff (`scripts/fl_studio/device_gain_trial.py`, `scripts/fl_studio/test_gain_trial.py`, `docs/research/fl-studio-gain-trial.md`, 2026-11-17 13:40). Claude Code took ownership of the handoff and preserved its modes, guards, bounds and procedure.
- Environment:
  - FL Studio 2026 build `26.1.7.5654`. No producer `.flp` was found, so a disposable project is planned.
  - MIDI input: WinMM reports 0 inputs. FL Studio's device records list MIDI outputs only, both after its 13:14 settings write and after a 14:03 start (that session left open). Windows MIDI Services runs but exposes only its diagnostic "Service Test Loopback A/B" endpoints, with no app loopback pair and no tools installed.
  - Result: no MIDI input can host the controller script, so the live steps are pending. Owner setup step: make one MIDI input available, for example a USB MIDI controller, enable it in FL Studio's MIDI settings and assign "Thesis Gain Trial (user)". The Input list in that window remains to be confirmed by eye.
- API check against the Image-Line FL Studio API stubs: the draft called `general.getProjectTitle()` and `mixer.getTrackCount()`, which are not in the documented API, and would have failed in FL Studio. They are replaced by `ui.getProgTitle()` (the copy's file name must appear in the window title) and `mixer.trackCount()` (inserts 1 … `trackCount() − 2`; Master and the current track are excluded). The minimum API is 29 (`safeToEdit`). The stubs leave open which `getTrackVolume` mode returns dB, and the normalized-to-dB curve.
- Change:
  - The script records the intended dB change (`INTENDED_DB_CHANGE`, bounded to a cut of at most 3 dB) separately from the normalized value sent and FL Studio's dB read-back. It reports `measured_db_change`, `intended_minus_measured_db` and a label: either the intended change was reached within 0.05 dB at this one point, or the result is a bounded normalized-fader change with a measured dB change.
  - All results print as `RESULT key=value` lines.
  - New `scripts/fl_studio/check_exports.py` checks exports without modifying them: hashes, container, subtype, rate, channels and frames; profile-v1 compliance (mono, 44,100 Hz, PCM_16) with named mismatches; common rate and frame count; and per-role alignment evidence (bit identity, cross-correlation lag, least-squares gain and residual for the changed role). The procedure document is updated in place.
- Checks:
  - The device script's local checks (simulated FL modules exposing only documented names, plus a source check of the called names): 8 passed. Restoring `getTrackCount` makes them fail (1 failure, 15 errors; source restored byte-identically).
  - `tests/unit/test_fl_export_check.py`: 10 passed with warnings as errors.
  - Pending live: insert identity, starting gain and the `DB_MODE` plausibility check, the bounded change with dB read-back, manual save/reopen persistence, baseline and candidate exports, and the export check.
- Left uncommitted for review.

## 2026-11-17 — Kick/808 manual FL Studio trial: before/after analysis (Claude Code)
- Label: manual feasibility trial under the owner's ADR-009 authorization. There is no listening or quality conclusion. The production WAV input profile (ADR-029) is unchanged; FR-14 stays withdrawn.
- Inputs: six owner exports in `C:/uni/Bachelor-Thesis/test/trap-baseline` (stereo PCM_16, 44,100 Hz, 302,400 frames each). Their hashes are in `docs/research/fl-studio-kick-808-trial.md`. The originals and `.flp` files were only read; SHA-256 was rechecked after each run.
- What changed: the kick, by a least-squares −2.974 dB (residual 2e−9). The 808 audio is bit-identical; its files differ only in the INFO title chunk. The master changed. Lag 0 everywhere and equal lengths.
- Channels: no substantial cancellation. The L/R mean loses −0.0004 dB (kick) and −6e−9 dB (808) of energy; side is 40.6 dB (kick) and 88.4 dB (808) below mid.
- Derived mono rule: `round_half_even((L + R) / 2)` on int16 counts, for all four stems. The masters stay stereo.
- New `scripts/fl_studio/analyze_trial.py`. It covers the channel report, derived mono WAVs with hashes, the dist10 front end, both margin directions on the 523 frames eligible in all four clips and all 21 bands, and silent target windows flagged and excluded. It also produces the largest changes in time and frequency, zero crossings, a breakdown by band energy above an int16 rounding-noise reference, and master peak and RMS. Tests: `tests/unit/test_fl_trial_analysis.py` (6), passing with warnings as errors. Two repeated runs gave byte-identical outputs.
- Results:
  - 808 → kick: median +2.96 dB. Cells ≥ 40 dB above rounding noise move +2.87…+3.02 dB (median +2.974).
  - kick → 808: median 0 (the kick threshold is threshold in quiet in most cells). Cells with the kick ≥ 40 dB above noise move −3.22…0 dB (median −2.973). 27 cells at kick onsets went from T > E to T ≤ E.
  - Master: peak −1.249 dB, RMS −0.620 dB.
  - Outliers (±6–8 dB) sit at kick onsets in 0.9–3.8 kHz, where the kick's band energy is within about 10 dB of rounding noise and the candidate is not a scaled copy (partition energies up to +11 dB). They reflect export re-quantization through the tonality, SNR and pre-echo stages, not the gain.
- `check_exports.py` now also accepts `role=baseline.wav:candidate.wav` for FL Studio's prefixed names; 13 tests pass. The documented command reproduces the kick −2.974 dB, the 808 identity and lag 0.
- Open: whether a renderer integration should export float or 24-bit stems (rounding noise near empty bands) and mono or stereo stems (the production profile needs mono). A listening comparison. Left uncommitted for review.

## 2026-11-17 — Correction: kick/808 trial analysis (Codex review)
- Rounding-noise reference: it now covers every bin 0–512, Nyquist included. The reproduced dist10 partition mapping accumulates bin 512 (with bins 465–511) into partition 0, although the FFT energy floor excludes it. Partition 0's reference is 49 instead of 48 bins. The regression `test_rounding_noise_includes_nyquist_in_partition_0` fails if the loop stops at bin 511.
- Labels: frequency ranges are **nominal** (`band_hz_nominal` in the output; key renamed from `band_hz`), counting bins below 465. dist10 assigns bins 465–512 (about 20.0–22.05 kHz) to partition 0, band 0's lower endpoint, so band 0 also holds energy outside its displayed 0–172 Hz.
- Rerun: only band 0's noise reference changed, 1,633.792 → 1,665.792 (+0.08 dB). Unchanged, compared field by field with the previous output:
  - inputs and derived mono hashes, master levels, eligible frames and silent windows;
  - raw margins in all listed cells, change statistics and per-band and per-frame means;
  - exceedance counts (125 → 98 and 543 → 550) and zero crossings;
  - every noise-group count and summary.

  The original FL Studio projects and exports still match their SHA-256.
- Wording: the large outliers are described as *consistent with* sensitivity to quantization in low-energy bands. The trial includes two roundings (FL Studio's PCM_16 export and the derived mono conversion), and it cannot isolate their contributions.
- Corrects the previous entry's claims, which were drawn from the top-5 lists only:
  - **Time:** the changes larger than ±3.5 dB do not sit at kick onsets. Checked over all cells, they fall in the late calls (decay) of each kick hit (calls 6–11, 105–109, 137–142, 269–273, 498–503 and others). The 27 kick → 808 zero crossings are in early calls of hits.
  - **Energy:** the kick's band energy in those cells is not uniformly "within about 10 dB" of the reference. It is at most 25 dB above it (median about 2 dB), with 69% (kick → 808, 36 cells) and 77% (808 → kick, 110 cells) within 10 dB.
  - **Bands:** 6–13 for kick → 808 and 3–20 for 808 → kick, not 6–12 for both.

  `docs/research/fl-studio-kick-808-trial.md` is corrected in place.
- Checks: reported in the handoff. Left uncommitted for Codex review.

## 2026-11-17 — Agent decision pilot 1: baseline packet, action menu and verification draft (Claude Code)
- Scope: preparation only, under the owner's ADR-009 authorization. The agent has not been asked. The producer goal is left for the owner to state, and all thresholds are pilot settings for review. Proposals stay proposals: admission, rendering and verification are deterministic (ADR-004).
- Inputs: only the baseline kick, 808 and master exports of `C:/uni/Bachelor-Thesis/test/trap-baseline`. The manual kick-cut candidate, its measurements and its result are excluded. New `scripts/fl_studio/prepare_decision_packet.py` opens only `trap-baseline_*.wav`, refuses a candidate prefix, and records the insert titles (RIFF INAM), stem and master peak/RMS, the channel relation, both directional margins on calls 2–524 × 21 bands, supporting regions and per-band evidence, and three cell categories:
  - silent target windows (excluded);
  - masker threshold equal to threshold in quiet (exceedance not attributed to the masker);
  - low-energy cells within 10 dB of the int16 rounding-noise reference (pilot setting, flagged).
- Packet: `C:/uni/Bachelor-Thesis/test/agent-pilot-packet/decision-packet.json`, SHA-256 `9ea69f8c…`, reproduced byte-identically and with no candidate reference. The original exports were unchanged.
- Observations (model exceedance, not perceptual masking):
  - kick → 808: 118 cells attributable to the kick (117 not low-energy), at the attacks of the four kick hits that start with an 808 note, bands 2–20 (nominal 0.3–19 kHz), median +5…+7.6 dB.
  - 808 → kick: 536 cells (206 not low-energy), in the decays of the same hits, all bands. The evidence without the flag is mostly in bands 0–4 (104 of 118); above 0.8 kHz most of it is low-energy flagged.
  - The four kick hits in the 808's gaps give no evidence in either direction.
- Drafts in `docs/research/agent-decision-pilot-packet.md`:
  - **Menu:** abstention plus Kick or 808 cuts of −1, −2 or −3 dB. Cuts only, matching the trial bridge. Insert indices are to be confirmed in FL Studio.
  - **Execution rule:** read-back within ±0.25 dB.
  - **Verification rule tied to the owner's goal:** a primary median change of −1.0 dB over a pre-registered baseline evidence set. Guards cover the other stem (median +1.0 dB, 10 % newly exceeding), the master (peak ≤ −1.0 dBFS, RMS change ≥ −1.5 dB) and uncertainty (flagged cells reported apart). The integrity checks are exact.
- Tests: `tests/unit/test_fl_decision_packet.py` (5; baseline-only reading proven with a candidate file present). 25 FL Studio script tests pass with warnings as errors; ruff is clean.
- Open: the producer goal (owner), review of the pilot settings, and confirmation of the insert indices. Left uncommitted for review.

## 2026-11-17 — Agent decision pilot 1: packet and verification revised after Codex review (Claude Code)
- **Evidence terms.** The previous entry's "attributable to the masker" counts (118 kick → 808, 536 808 → kick) only showed `T > E` with `T > thm_quiet` (`thm_quiet` = band mapping of the threshold in quiet). They are now called *exceedances with an elevated masker threshold*. A *masker-dependent* exceedance also requires `thm_quiet ≤ E < T`: 118 kick → 808 (unchanged) and 534 808 → kick (2 fewer, where the kick was already below the threshold in quiet). Only masker-dependent cells support observations and the evidence set. Unflagged counts are unchanged: 117 and 206.
- **Frozen sets.** `decision-packet.json` now carries, per direction, `frozen_cells.evidence` (masker-dependent, not low-energy flagged) and `frozen_cells.guard` (eligible, target window not silent, not flagged), each as `[call, band, baseline margin]`, fixed before any action. Evidence: 117 and 206 cells. Guard: 5,600 (5,483 at risk, baseline margin ≤ 0) and 1,228 (1,022 at risk).
- **Verification draft** (`docs/research/agent-decision-pilot-packet.md` §5) now states:
  - the guard on the reverse direction's frozen guard set G;
  - "newly exceeding" as a share of the at-risk subset G₀ (passing when G₀ is empty);
  - empty evidence or guard sets give *not verified* (only A0 is verifiable without evidence);
  - cells that become unusable after the edit (silent target window, undefined margin) are never dropped or imputed and make the result *not verified*;
  - the master rule `candidate RMS − baseline RMS ≥ −1.5 dB` explicitly.
- **Execution.** The pilot is executed manually. The owner confirms the insert indices and names in the FL Studio mixer before the pilot, edits a fresh copy of `trap-baseline.flp` with FL Studio's fader, and records the displayed before and after values. The action counts as executed only if the displayed change is within ±0.25 dB of the intended one (pilot setting). The scripted bridge is not used.
- **Menu file.** The packet script writes `action-menu.json` (A0 abstain, A1–A6 Kick/Bass cuts of −1, −2 and −3 dB, manual execution rule). Packet SHA-256 `5ed835c3…`, menu `da7594e1…`; both were reproduced byte-identically, with no candidate reference. The original exports are unchanged.
- **Tests and checks.** `tests/unit/test_fl_decision_packet.py` has 7 tests (new: masker-dependence requires `E ≥ thm_quiet`; flagged cells leave both frozen sets; the menu contents). 27 FL Studio script tests pass with warnings as errors; ruff is clean.
- **Open.** The owner's goal and insert confirmation. Then the decision agent runs in a fresh, isolated session (packet, goal and menu only), and its choice is recorded before the manual kick-cut result is revealed. Left uncommitted for review.

## 2026-11-17 — Agent decision pilot 1: producer goal recorded; guard conflict flagged (Claude Code)
- **Goal.** The owner's goal, verbatim: "make kick more dominant then bass". It is recorded in `C:/uni/Bachelor-Thesis/test/agent-pilot-packet/producer-goal.json` (SHA-256 `fec915c2…`), separate from the unchanged packet (`5ed835c3…`). Verification mapping: P = kick, C = 808. E = the 808 → kick frozen evidence set (206 cells, unrestricted). G = the kick → 808 frozen guard set (5,600 cells; G₀ 5,483).
- **Conflict.** It is found from baseline values only, and the agent does not get it. A 808 cut of g dB lowers the primary margins by about g but raises the kick → 808 guard margins by about g. The drafted guard (median ≤ +1.0 dB) would reject the −2 and −3 dB 808 cuts and leave −1 dB marginal. The newly-exceeding rule does not bind (at most 29 of 5,483 at-risk cells within 3 dB of 0). The guard thus treats the goal's intended effect as a regression.
- **Options for the owner:** keep the guard; bound the shift (median ≤ +3.0 dB, proposed); or use an 808 level guard. Insert indices are still to be confirmed.
- **Status.** The agent has not been run, and nothing was changed in FL Studio. Left uncommitted.

## 2026-11-17 — Agent decision pilot 1: guard finalized, bundle prepared, run not possible here (Claude Code)
- **Owner-approved guard** (recorded before any agent run): `candidate 808 RMS − baseline 808 RMS ≥ −3.25 dB`, with pooled-channel RMS on the original stereo 808 stem. The kick → 808 margin changes are reported descriptively only. Unchanged:
  - the primary check (206 frozen 808 → kick cells, median Δ ≤ −1.0 dB, fewer cells exceeding);
  - the master peak and RMS guards, the export integrity checks and the ±0.25 dB fader tolerance.
- **Packet split.** The frozen verification cell sets made `decision-packet.json` 706 KB (about 230k tokens), almost all cell lists. They now go to a verifier-only `verification-sets.json` (`9560eb7f…`); the agent-facing packet is 37 KB (`285426ec…`). `producer-goal.json` was re-recorded with unchanged text (`bebead07…`). Tests are updated (7 pass with warnings as errors).
- **Bundle.** `C:/uni/Bachelor-Thesis/test/agent-pilot-input/` contains exactly `decision-packet.json`, `producer-goal.json` and `action-menu.json` (41 KB, no candidate reference). The exact request (`agent-request.txt`, `47b5a2e1…`), a manifest and an empty run record are in `C:/uni/Bachelor-Thesis/test/agent-pilot-run/`. The original exports are unchanged.
- **Not run.** No Anthropic API key and no Claude Code CLI are available in this environment. A sub-agent or session started here could read the repository, candidate exports and trial report, so the isolation requirement cannot be met. Per the owner's instruction, work stops with the bundle prepared. No choice has been recorded and no edit was made in FL Studio.

## 2026-11-17 — Agent decision pilot 1: two-round outcome (Claude Code)
- **Report:** [`docs/research/agent-decision-pilot-1-report.md`](agent-decision-pilot-1-report.md). The packet, rules and owner decisions are in [`agent-decision-pilot-packet.md`](agent-decision-pilot-packet.md). The earlier manual kick-cut trial stays separate ([`fl-studio-kick-808-trial.md`](fl-studio-kick-808-trial.md)).
- **Sequence:** goal "make kick more dominant then bass".
  - **Round 1, A6 (Bass −3 dB):** measured −2.894 dB. The primary check passed (median −2.894 dB over the 206 frozen 808 → kick cells; 206 → 199 positive). The 808 RMS and master peak guards passed; the master RMS guard failed (−1.900 dB < −1.5 dB). Rolled back.
  - **Round 2, A5 (Bass −2 dB)**, from a fresh baseline copy after the feedback: measured −1.885 dB. Primary median −1.885 dB, 206 → 201 positive. 808 RMS −1.885 dB, master peak −2.150 dBFS, master RMS −1.288 dB. All measured criteria passed.
- **Recomputation.** New `scripts/fl_studio/verify_pilot_round.py` (tests: `tests/unit/test_fl_pilot_verification.py`, 5) recomputes both rounds from the original exports with the frozen rules and cells. It reuses `analyze_trial.py`, `check_exports.py`, the dist10 front end and the masking kernel.
  - Integrity passes: equal frames, lag 0, kick decoded bit-identical.
  - The baseline reproduces the frozen margins exactly. All owner-reported values agree.
  - Reports `verification-round1-a6.json` (`3b059563…`) and `verification-round2-a5.json` (`123e772d…`) in `C:/uni/Bachelor-Thesis/test/agent-pilot-run/` are byte-identical on rerun. The original exports are unchanged.
- **Missing evidence:**
  - the round-2 agent response (not saved locally); A5 as its choice and its stated lack of the primary criterion rest on the owner's report;
  - model ID, interface, parameters and time for both rounds;
  - round-2 isolation and the exact message as sent;
  - mixer insert indices;
  - displayed fader readings. The execution-tolerance rule therefore cannot be evaluated, and A5 is accepted on measured criteria only.
- **Criteria supplied to the agent:**
  - round 1: no verification rules;
  - round 2: round-1 outcomes and implicitly the master RMS limit, not the primary threshold or the other thresholds.

  Future runs need the full machine-readable rule set from round 1, a structured round history with every criterion's value and threshold, and the raw responses with model details saved.
- **Limits:** one development mix, a cuts-only menu, manual execution, dist10 model exceedance only. The listening judgment is pending. Left uncommitted for Codex review.

## 2026-11-17 — Correction: decision-pilot verifier gates on baseline agreement (Codex review)
- **Finding.** `verify_pilot_round.py` reported whether the baseline exports reproduce the frozen evidence margins, but the flag did not affect the outcome.
- **Fix.** A mismatch now makes the round *not verified* before any accept or roll back, and the reason is listed in `not_verified_reasons`. The guard set's baseline agreement is reported too; it does not gate, because that set is descriptive.
- **Regression.** A frozen margin shifted by 1e−9 gives *not verified* with that single reason. It fails against the previous verifier (1 of 6 tests); all 6 pass now, with warnings as errors.
- **Rerun.** Results are unchanged: A6 roll back, A5 accept on measured criteria with execution tolerance unknown, both gates passing with exact agreement. New report hashes: `verification-round1-a6.json` `f7aa67cd…` and `verification-round2-a5.json` `cac102d2…`, byte-identical on rerun. The original exports are unchanged.
- **Round-2 response.** The review asked to recover it from the development chat, but it is not in the Claude Code conversation that produced the report. The only round-2 text pasted there is the feedback message, already recorded. The response therefore stays missing, pending the owner's copy. The fader readings stay unknown and are not reconstructed from the measured gain.
- Left uncommitted.

## 2026-11-17 — Clarification: round-2 A5 response recovered as an owner-supplied transcript (Claude Code)
- **Source.** The owner supplied a transcript of the round-2 response, recovered from the separate Codex development chat, where it was posted after the round-2 feedback prompt and before the A5 render. A byte-identical copy is saved as `C:/uni/Bachelor-Thesis/test/agent-pilot-run/recovered-round-2-A5-response.txt` (SHA-256 `5dea341c…`).
- **What it is.** A transcription, not an interface export. Quotation marks are normalized and line continuations omitted. It parses as JSON with `action_id` A5 (a valid menu ID), the rationale and the uncertainty statement, including that the agent lacked the exact primary criterion.
- **Still unverified:** model identity, the original timestamp, session isolation and the exact request as sent. The displayed fader readings stay unknown.
- **Correction.** This clarifies the previous entry: the response was not lost. It was in the Codex development chat, separate from the Claude Code conversation that wrote the report.
- **Report update.** `docs/research/agent-decision-pilot-1-report.md` now records the provenance and quotes the transcript verbatim (checked programmatically against the saved file). It replaces the "missing" status with "recovered as an owner-supplied transcript". The verification results are unchanged.
- Left uncommitted for review.

## 2026-11-17 — Listening judgment recorded; FL Studio bridge still blocked on a MIDI input (Claude Code)
- **Listening judgment.** The owner's judgment is recorded in `docs/research/agent-decision-pilot-1-report.md` §8: A5 makes the kick more dominant, retains enough 808 weight, and is preferred because it sounds cleaner. It is labelled **informal**, with playback level matching unconfirmed (A5 lowers master RMS by 1.288 dB, so level may have influenced it) and no blind comparison.
- **Endpoint re-check.** Unchanged:
  - WinMM reports 0 inputs;
  - FL Studio's device records list MIDI outputs only;
  - Windows MIDI Services exposes only its diagnostic test loopbacks, with no app loopback and no tools;
  - no loopMIDI, LoopBe or rtpMIDI driver is installed.

  No usable virtual input exists, and nothing was installed. FL Studio was open with the owner's `trap-agent-A5.flp` and was left untouched.
- **Owner setup step** (in `docs/research/fl-studio-gain-trial.md`): install loopMIDI and create the port `Thesis Bridge` (or connect a USB MIDI controller), install the trial script under `Settings/Hardware/Thesis Gain Trial/`, then enable the input in FL Studio with controller type "Thesis Gain Trial (user)". The Bass test procedure (disposable copy, inspect, one apply, duplicate-command reload, back to inspect) is written out.
- **Duplicate-command handling.** The command is an absolute fader target, and every write is gated on the recorded baseline reference, with a cut larger than twice its tolerance. A resend is therefore refused before any write; the local checks pass, including the one-write assertion. Residual risk: a startup `OnInit` with `MODE = "apply"` left set on a fresh baseline copy; the procedure resets to inspect.
- **Status.** The live bounded Bass test was not run: no single write, read-back or duplicate check was done live. Save and export stay manual. Left uncommitted for review.

## 2026-11-18 — FL Studio gain trial: live single write recorded; script reconciled (Claude Code)
- **Source.** The live results come from the FL Studio Script output pasted by the owner (FL Studio Producer Edition 26.1.7, build 5654, scripting API 45). They were not captured by repository tooling.
- **Observations:**
  - **Identity:** `general.getProjectTitle()` returned the project metadata title `Thesis Bass Bridge Test`, which matched; `ui.getProgTitle()` returned only `FL Studio 2026`. Insert 2 had the exact name `Bass`.
  - **Gain:** starting at 0.800000 / 0.000000 dB, one absolute write to 0.780000 read back as −0.574523 dB. The intended −1.0 dB was **not** achieved (difference +0.425477 dB).
  - **Duplicate command:** reloading the same apply was refused by the baseline check before the write.
  - **Persistence:** after a manual save and reopen, inspect read 0.780000 / −0.574523 dB.
- **Identity scope.** The script checked the project's metadata title. It did not establish the file path.
- **Installed script** (`Documents/Image-Line/FL Studio/Settings/Hardware/Thesis Gain Trial/device_gain_trial.py`, SHA-256 `93879cf1…`) was read and left unchanged in inspect mode. It differs from the repository version in its trial configuration (insert 2 "Bass", reference (0.8, 0.0), intended −1.0 dB, target 0.78), a hard-coded title and an API guard.
- **Correction to the 2026-11-17 entries.** The claim that `general.getProjectTitle()` (and `mixer.getTrackCount()`) are undocumented was **wrong**. It came from the IL-Group stub repository only; Image-Line's MIDI scripting manual documents both from API 38. The window-title replacement could not have identified the project, because the live window title held no project name. Codex's original call was right.
- **Reconciliation.**
  - `scripts/fl_studio/device_gain_trial.py` now checks `general.getProjectTitle()` against a configurable `PROJECT_TITLE`, records the window title without checking it, and requires API ≥ 38; `DB_MODE = 1` is documented.
  - `scripts/fl_studio/test_gain_trial.py` (9 checks, all passing) replays the live values: the identity lines, intent against measurement, the duplicate refusal before any write, and verify after reopen.
  - `docs/research/fl-studio-gain-trial.md` records the live result and the corrected API table, and the procedure now uses the Project Info title. Ruff is clean.
- **Next.** The external command bridge and the normalized-to-dB conversion need their own design. Save and export stay manual. Left uncommitted for review.

## 2026-11-18 — FL Studio command bridge: contract v1 and read-only inspect round trip (Claude Code)
- **Starting state.** Git was clean at `f1b3d14` on `feature/budget`. The gain-trial script (repository and installed copy, `Thesis Gain Trial/`) was left unchanged and stays available for reproduction.
- **Evidence.**
  - FL Studio receives SysEx in `OnSysEx` and replies with `device.midiOutSysex` to the output whose port number equals the input's (Image-Line manual, API 1).
  - The embedded Python 3.12 ships `json` and `re`.
  - The project environment has no `mido` or `python-rtmidi`, so the client uses `winmm.dll` through `ctypes`, with no new dependency.
  - loopMIDI has one port, `Thesis Bridge`.
  - FL Studio's SysEx size limit is undocumented.
- **Contract** (`docs/research/fl-studio-bridge-contract.md`, draft for review):
  - **Ports:** two loopMIDI ports (`Thesis Bridge Cmd` in, `Thesis Bridge Reply` out, paired by port number).
  - **Encoding:** `F0 7D <compact sorted ASCII JSON> F7`, version 1, at most 1024 bytes (pilot setting).
  - **Commands** carry a unique ID, the expected metadata title, and the insert index and name. **Replies** carry the same ID, observed identity, normalized and dB gain, and a status.
  - **Timeout:** 2.0 s pilot default.
  - **Identity limitation:** a metadata title is not a file path.
  - **Write semantics for the later `set_gain`:**
    - an absolute target and an expected starting gain;
    - a duplicate ID with the same payload returns the recorded reply; a conflicting payload is rejected;
    - an acknowledgement timeout is uncertain and needs an inspect before another write;
    - a reload loses the in-memory duplicate record, which leaves only the precondition as protection.
- **Implemented:**
  - `scripts/fl_studio/bridge_protocol.py`, `device_bridge.py` (inspect only; `set_gain` answered `unsupported`) and `bridge_client.py`;
  - `tests/unit/test_fl_bridge.py`.
- **Simulated checks:** 42 pass (fake host and transport): malformed messages, mismatched identities, response correlation with stray and malformed replies, timeout reporting.
- **Live, transport only (not FL Studio):** over the single `Thesis Bridge` port,
  - WinMM SysEx looped back byte-exact at 64, 512 and 1024 bytes;
  - the CLI recorded its own echoed command as malformed and reported `timeout` (exit 2);
  - missing bridge ports gave exit 3.
- **Inside FL Studio: not run.** The second port, the script install and the MIDI-settings pairing are owner steps, listed in the contract. Gain writes, dB conversion, save/export automation and coordinator integration are later increments. Left uncommitted for review.

## 2026-11-18 — FL Studio bridge: reply-validation fix and script install (Claude Code)
- **Review finding (P2).** Validate successful replies before accepting them. The first draft accepted any `ok` reply carrying two numeric gain values. That included booleans, NaN, normalized values outside [0, 1], missing or extra identity fields, and an `ok` that named another project or insert.
- **Fix.**
  - `bridge_protocol.validate_reply` now checks every status:
    - exact `observed` keys and types, with integer `api` and insert index (not booleans);
    - finite gain, with normalized gain in [0, 1];
    - no gain on a mismatch, and no observations on other statuses;
    - an ID on `ok` and `identity_mismatch`, and a named error on every non-`ok` status.
  - NaN and infinity are refused by `encode` and rejected by `decode`.
  - New `reply_consistency`: an `ok` must report exactly the expected title and insert, and an `identity_mismatch` must differ from them.
  - The client ends a command as `invalid_reply` (exit 4) when a reply with its ID fails these checks; it does not accept a later reply.
  - The FL script validates its own `ok` before sending; on failure it sends `error` / `invalid_observation`.
- **Checks (simulated):** 78 bridge tests pass (42 before). Ruff is clean.
- **Install.** `device_bridge.py` and `bridge_protocol.py` were copied to `Settings/Hardware/Thesis Bridge/`, byte-identical to the repository (`e78746b8…`, `2e2bda86…`). `Thesis Gain Trial/device_gain_trial.py` is unchanged (`93879cf1…` before and after).
- **Live state.** WinMM still lists only `Thesis Bridge`; `Thesis Bridge Cmd` and `Thesis Bridge Reply` do not exist yet. The FL Studio round trip (successful inspect, title mismatch, insert-name mismatch) waits for the owner's loopMIDI ports and FL Studio's port pairing. Left uncommitted for review.

## 2026-11-18 — FL Studio bridge: live inspect recorded; bounded `set_gain` implemented and simulated (Claude Code)
- **Live inspect trial (inside FL Studio).**
  - **Evidence:** the client log retained at `C:/Users/my_goconut/.codex/.chatgpt-projects/g-p-6ac5f45645e88191bc2efa98d1049408/fl-bridge-live-inspect.jsonl`.
    - 2435 bytes, 5 records, SHA-256 `82ca7f96e71b72edaa2167e642ff0b0b35dea776be5c613aa5254ae035f2f965`.
    - Kept outside the repository; read, not modified.
    - Script installed: the inspect version, `e78746b8…` / `2e2bda86…`.
  - **Outcomes, in order:**
    - two inspect **timeouts** (11:32:47 UTC after 2.0 s; 11:34:28 UTC after 5.0 s), with no strays or malformed replies;
    - then **`ok`** at 11:39:42 UTC: API 45, `Producer Edition v26.1.7 [build 5654]`, insert 2 `Bass`, 0.7800000002607703 / −0.5745229721069336 dB;
    - then **`identity_mismatch`** for title `Wrong Trial Title` (error `project_title`) and for insert name `Wrong Insert Name` (error `insert`). Both reported the observed identity and no gain.
  - Every reply carried its command's ID. The log does not record why the first two commands timed out; this is left open rather than attributed.
  - Recorded in `docs/research/fl-studio-bridge-contract.md` ("Live inspect trial").
- **`set_gain` (feasibility increment, not run live).**
  - **Command:** ID, expected metadata title, insert index and name, expected starting normalized and dB gain, and an absolute `target_normalized`.
  - **Bounds:** cut in (0.002, 0.03], target > 0, compared at 1e-9. These are the gain trial's `MAX_NORMALIZED_CUT` and twice its tolerance.
  - **Pre-write checks, in order:** validation and bounds, API ≥ 38, project title, insert, stopped transport, `safeToEdit`, starting gain within the trial's 0.001 normalized and 0.05 dB tolerances, and the cut from the actual start.
  - **The write:** one `setTrackVolume`, then a read-back. The reply returns before, after and `db_change`, the achieved dB change.
  - **`uncertain`:** a read-back disagreement, an exception after the setter, or an invalid post-write observation.
  - **Duplicates:** the per-session history replays the recorded result (`replayed: true`, no write); a reused ID with different content is rejected (`duplicate_id_conflict`). The history is lost on reload, which leaves only the starting-gain precondition against a resend.
  - **Client:** checks bounds before sending, and checks `applied` values for consistency with the command.
  - **Write guard:** after a write timeout, invalid reply or `uncertain` reply, writes are blocked until an `ok` inspect of the same title and insert. `set-gain` requires `--log`, and the guard is rebuilt from it.
- **Size limit.** Text limits now count escaped bytes (128 for the title; 64 for the name, version and error), and FL-observed text is clipped. Worst-case command and reply sizes are tested against the explicit 1024-byte limit.
  - **Correction:** the earlier contract claimed maximal inspect messages stay well below the limit. That was wrong for non-ASCII titles, which escape to six bytes a character.
- **Runtime check.** FL Studio's own `Shared/Python/python.exe` (3.12.1, outside FL Studio) imports `math`, which is built in, `json` and `re`, and loads both bridge files.
- **Checks (simulated):** 160 bridge tests pass, written before the implementation. Scoped ruff check and format are clean.
- **Not done.** The updated script is **not installed**: the installed copy is still the inspect version. The live write, duplicate and conflict trial on `bass-bridge-test.flp` follows review. Gain stays normalized, and dB conversion, save/export automation and coordinator integration come later. Left uncommitted for review.

## 2026-11-18 — FL Studio bridge: post-write boundary and pending-write journal (Claude Code)
- **Review findings (P2, both).**
  1. Not all post-write processing ran inside the uncertain-outcome boundary. A read-back such as `None` raised `TypeError` in the `db_change` arithmetic. That reached `handle()`'s generic handler and was reported as a definite `error` after the fader had changed.
  2. The client logged a write only after its outcome. A process that died, or a send that failed, mid-dispatch left no trace, so the write guard did not hold.
- **Fix in `device_bridge.py`.**
  - From the moment the setter is called (`state["attempted"]`), everything runs inside one `try`: the setter, the read-back, the `db_change` arithmetic, the read-back rule, and the reply's own check and encoding.
  - Any failure there becomes `uncertain` through `_post_write_uncertain`, which cannot fail. It takes identity from the validated command, keeps `before` if valid, and reports no post-write values.
  - `handle()` applies the same fallback to anything that escapes after a write attempt, including encoding. Before a write, failures stay `error`.
- **Fix in `bridge_client.py`.**
  - Every write is journaled as `pending` before dispatch; with `--log`, the CLI journals it to the log. A pending write blocks like an uncertain one.
  - It is resolved only by an accepted, non-`uncertain` reply to the same ID, or by an `ok` inspect of its title and insert.
  - A failed send leaves it pending and blocked.
- **Checks (simulated).**
  - The 12 new regression tests were written first. Ten failed before the fix: the four reproductions of the reported case, the read-back-rule and `_finish` stages, and the four pending-write checks.
  - 172 bridge tests and the full suite pass (5275 passed, 4 skipped). Scoped ruff check and format are clean.
  - FL Studio's own Python 3.12.1 loads both bridge files (run with `-B`, outside FL Studio).
- **Not done.** Still not installed: the installed copy remains the inspect version. Next is the install and the live write, duplicate-replay and conflicting-ID trial on `bass-bridge-test.flp`. Left uncommitted for review.

## 2026-11-18 — FL Studio bridge: live write trial recorded; dB conversion design drafted (Claude Code)
- **Live write trial (inside FL Studio).**
  - **Source:** the captured client requests and replies in `C:/Users/my_goconut/.codex/.chatgpt-projects/g-p-6ac5f45645e88191bc2efa98d1049408/fl-bridge-live-write.jsonl`. 4701 bytes, 8 records, SHA-256 `3be5fff158af62d61afef55a209c73c14c1ab1c2bb1dc308e3534a1aa23aee7c`; kept outside the repository, read and not modified. The Script output was not captured.
  - **Installed script:** `Thesis Bridge/device_bridge.py` `477139b1…` and `bridge_protocol.py` `901c69af…`, byte-identical to the repository's reviewed versions. They were installed before the trial, not by Claude Code. `Thesis Gain Trial/device_gain_trial.py` is unchanged (`93879cf1…`).
  - **Sequence on insert 2 `Bass`:**
    - inspect `ok` at 0.7800000002607703 / −0.5745229721069336 dB;
    - `set_gain` ID `live_write_20261118_01`, target 0.76, journaled `pending` and then `applied`: read back 0.7599999997764826 / −1.1527416706085205 dB, `db_change` −0.5782186985015869;
    - the identical resend returned the same result with `replayed: true`;
    - the same ID with target 0.755 got `invalid_command` / `duplicate_id_conflict`;
    - the final inspect read 0.7599999997764826 / −1.1527416706085205 dB.
  - Every record was re-validated against the repository protocol: all consistent, no strays, and the guard ends clear.
- **Limits.**
  - That the replay made no second write rests on `replayed: true`, not on the fader, since a second absolute write would read the same.
  - Reload, timeouts, uncertain outcomes and persistence were not exercised live.
  - The project file was last saved at 09:39 UTC, so 0.76 exists only in the open session; it was left as observed.
- **dB conversion check.**
  - Image-Line's manual documents dB only as a read mode (`getTrackVolume(i, 1)`). `setTrackVolume` takes normalized 0–1.0 (optional `pickupMode`). No dB-to-normalized helper is documented.
  - The shipped, undocumented `utils.VolTodB` (FL `Shared/Python/Lib/utils.py`) is not the mixer curve: it is −4.55 to −4.72 dB off at the three live points, and it rounds to 0.1 dB.
  - A third-party variant (NI Komplete Kontrol script, ×1.25) gives H(v) = 20·log10((11^(1.25v) − 1)/10). It matches all three live points to about 2·10⁻⁶ dB (H(0.8) = 0 dB, H(1.0) = +5.59 dB). Because those points selected it, it is recorded as a **hypothesis only**.
- **Design** (`docs/research/fl-studio-db-conversion-design.md`, draft):
  - **Conversion:** the target is H⁻¹(read-back start dB + intended Δ), one absolute write.
  - **Bounds:** Δ ∈ [−3.0, −0.1] dB, the target inside the calibrated range, and a normalized move above 0.002. The 0.03 normalized cap would refuse cuts of about 0.87 dB or more from the default fader.
  - **Verification by dB read-back:** `applied` if the normalized value is within 0.001 and the dB within 0.05 of the intent; a new `applied_off_target` status, with a separate conversion block, if the fader moved but the dB missed; otherwise `uncertain` as now.
  - **Prerequisite:** a pre-registered calibration on `bass-bridge-test.flp` with a separate `probe_gain` command:
    - 11 primary points in [0.62, 0.86] and 5 wider ones, none of them the three selecting points, in a shuffled order and visited from both directions;
    - acceptance: |H − read-back| ≤ 0.01 dB at every primary point, read-back normalized within 1e-6, and no hysteresis;
    - a held-out table fallback; otherwise conversion is not established.
- **Not done.** No conversion code was written, nothing was installed, and FL Studio was not touched. Left uncommitted for review.

## 2026-11-18 — FL Studio bridge: `probe_gain` calibration command pinned and simulated (Claude Code)
- **Pinned before any run** (`bridge_protocol.CALIBRATION_*`):
  - plan `fl-mixer-cal-v1` on `Thesis Bass Bridge Test`, insert 2 `Bass`;
  - 11 primary points (0.62–0.86) twice and 5 wide points (0.30, 0.45, 0.55, 0.92, 1.00) once, none of 0.76, 0.78 or 0.80;
  - a 27-probe order drawn once with seed 20261118, under the rules: first a wide point, no repeats, and each primary point approached once from above and once from below.
  - Plan and tolerance digest `8b4512b6…fbd00`, checked by a test.
- **`probe_gain`:**
  - The target must be the pinned position for its step, or, for `restore`, a target in (0, 1] that must equal the start recorded at step 0 in the session.
  - It keeps every `set_gain` check except the cut bounds: identity, stopped transport, `safeToEdit`, starting gain against `expected`, the post-write uncertain-outcome boundary, the pending journal, duplicate replay and conflict, and the write guard. An uncertain probe also blocks `set_gain`.
- **Runner** (`calibrate`): a fresh inspect, 27 chained probes, a restore to the exact inspected normalized value, then a final inspect. After a known refusal it restores; after an unknown outcome it stops without writing, and `calibration-restore` restores from the logged start after an `ok` inspect.
- **Evaluator** (`evaluate_calibration.py`): the predeclared criteria (1e-6 stored value, |H − dB| ≤ 0.01 dB at primary points, visits within 1e-6 dB) and the held-out table fallback.
  - Noted before any run: on an H-shaped curve the fallback's own interpolation error reaches about 0.007 dB.
- **Checks (simulated):** 224 bridge test cases, 52 of them new (31 test functions) and written first; the full suite (5327 passed, 4 skipped); scoped ruff check and format are clean. FL Studio's Python 3.12.1 loads both bridge files (outside FL Studio).
- **Not done.** Not installed: the installed bridge is still the reviewed `set_gain` version (`477139b1…` / `901c69af…`). No calibration has run, and FL Studio was not touched (the live fader stays at the observed 0.76, unsaved). `set_gain_db` is the following increment. Stopped for code review; left uncommitted.

## 2026-11-18 — FL Studio calibration evaluator validates its records (Claude Code)
- **Review finding (P2).** Validate calibration records before accepting the curve. `evaluate_calibration.py` selected applied records by ID prefix and step, took targets from the pinned sequence, and never checked identity, the targets in the commands, order, or the probe-to-probe chain. A log from the wrong project, with an edited target or with swapped probes, could still yield `H_accepted`.
- **Fix.** New `check_records`. Before evaluation, every run record is checked against the protocol:
  - the command is valid (plan ID, plan project and insert, pinned target for its step);
  - the ID matches the step;
  - the reply is valid, answers the command, and passes `reply_consistency`;
  - the initial inspect is an `ok` reply for the plan's insert;
  - applied steps appear in order with no gap;
  - each step expects the previous read-back (step 0: the initial inspect);
  - second replies are faithful replays;
  - restores target the initial inspect's exact normalized gain.

  Any problem gives the verdict `invalid_records`, with the problems listed. The restore summary now uses the initial inspect as the start.
- **Regressions, written first:** 12 new tests (11 failed before the fix, and the twelfth requires the new problems list):
  - wrong identity: a reply from another project, a command for another insert, an initial inspect of another project;
  - a changed target (command and reply edited to agree), and a read-back contradicting the target;
  - swapped probe order, a gap, and a broken chain;
  - an ID not matching its step, an unfaithful replay, a malformed reply, and a wrong restore target.

  The incomplete-run test now truncates the run rather than deleting a middle step, which is now `invalid_records`.
- **Checks:** 236 bridge test cases and the full suite pass (5339 passed, 4 skipped). Ruff is clean. The plan digest is unchanged (`8b4512b6…`): positions and criteria stay as drafted.
- **Not done.** Not installed, and no calibration has run. Left uncommitted for review.

## 2026-11-18 — FL Studio calibration accepted; `set_gain_db` implemented and simulated (Claude Code)
- **Calibration recorded.**
  - **Evidence, both retained outside the repository and read without modification:**
    - log `C:/uni/Bachelor-Thesis/test/fl-calibration/fl-calibration-live.jsonl`: 61 records, SHA-256 `adbc5e58…7601e`, run `live20261118codex`;
    - evaluation `…/fl-calibration-evaluation.json`: SHA-256 `1f3e2ed2…6b6e8`.
  - **Installed script during the run:** `bda34ec4…` / `e69eac73…`, byte-identical to the reviewed repository versions. The replaced copies are kept in `test/fl-calibration/installed-before-calibration/`.
  - **Revalidated:** the repository evaluator, with record validation, reproduces the retained evaluation in every field:
    - verdict `H_accepted`, no record problems, plan digest matching;
    - 27/27 probes; stored values within 4.5·10⁻¹⁰;
    - max |H − dB| **2.40·10⁻⁶ dB** at primary points and 1.77·10⁻⁶ dB at wide points; visits identical;
    - restore exact to 0.7599999997764826 / −1.1527416706085205 dB, with a final inspect equal.
  - **Accepted:** normalized **0.62–0.86** on `Producer Edition v26.1.7 [build 5654]`, API 45, `Thesis Bass Bridge Test`, insert 2 `Bass` only. Wide points do not extend the range.
  - The log also holds the earlier no-write version check, answered by the old script before the reload.
- **`set_gain_db`** (conversion `fl-mixer-h125-v1`):
  - **Conversion:** the target is `h_inverse(start read-back dB + Δ)`. Client and script share the validation, and the script rejects disagreement (`conversion_mismatch`, > 1e-9) and unknown conversions or scope.
  - **Bounds:** Δ ∈ [−3.0, −0.1] dB; start and target inside [0.62, 0.86]; start on H within 0.01 dB.
  - **Pre-write checks:** the script adds build, actual-start range and curve checks to every `set_gain` check.
  - **Success, judged by both read-backs:** `uncertain` if the fader is not at the target; `applied` if the dB change is within 0.05 dB of Δ; otherwise `applied_off_target`, a known write with its observed state, which sets the client's conversion block (rebuilt from the log) but not the write guard.
  - **Kept:** duplicate replay and conflict, the pending journal, the uncertain boundary and the write guard.
  - **Restore:** `calibration-restore --start-log` restores from the calibration log's start while writing to another log.
- **Checks (simulated):** 303 bridge test cases, 67 of them new and written first; the full suite (5406 passed, 4 skipped); scoped ruff check and format are clean. FL Studio's Python 3.12.1 computes the same L1 target, 0.7257362319041692.
- **Live dB trial pre-registered** (design section 9), not run:
  - L1: −1 dB to 0.7257362319;
  - L2: the duplicate, expecting a replay;
  - L3: the conflict;
  - L4: −2 dB to ≈ 0.6585855514;
  - L5: −3 dB, refused locally as out of range;
  - L6: restore (`restore-2`) to the exact start;
  - L7: inspect.
- **Not done.** Nothing was installed (the installed bridge is the calibration version) and FL Studio was not touched. Stopped for review; left uncommitted.


## 2026-11-18 — Codex live set_gain_db trial

Owner-authorized technical feasibility trial under ADR-009; FR-14 stays withdrawn. Codex ran the pre-registered sequence and inspected the saved log: −1 dB measured −0.9995951652526855 dB, −2 dB measured −1.9992120265960693 dB; replay, conflict refusal and local range refusal passed. Restore and final inspect exactly matched the initial gain. Detailed evidence and procedural differences (log location and ID prefix) are recorded in [the conversion design](fl-studio-db-conversion-design.md#live-db-trial-result-2026-11-18-125613-utc). Log SHA-256: `14f4a7958ca8b5a8560209778905f8b45edbfd1e7818921eee82310e6057d3b7`. Updated the bridge status to verified live in its calibrated scope. Documentation-only update; no code/tests changed or test suite rerun. No save/export was issued; no requirement status changed. Coordinator integration and exported-audio verification remain pending.


## 2026-11-18 — Codex DAW gain coordinates

- Baseline: HEAD `033b76dcbf1855f6e65bac646b4f6d8422e3d762`, clean working tree. Scope: approved `2026-11-18-daw-gain-coordinates.md` plan, the first preparatory slice of the approved FL action-adapter design. No live calls or installed-script changes.
- Implemented four frozen records in `core.records.daw` and the pure `resolve_daw_gain` in `core.admission.daw`. Existing actions, fixed-input processing state and rendering contracts are unchanged. Architecture inventories add the exact module edges and five public names; existing behavior assertions are unchanged.
- Red/green: new constructor tests failed collection with `ModuleNotFoundError` for `core.records.daw`, then 66 passed. Added resolver tests failed collection for `core.admission.daw`, then 103 passed. Five additional large-integer regressions failed with `OverflowError`, then passed after local containment; final focused total 108.
- Ruling: reuse existing `require_finite` and `require_finite_result`, rather than adding duplicate private numeric validators, because `require_finite` already rejects bool. A derived integer outside float representability leaks `OverflowError` from the shared result helper's finiteness check; catch it locally in the two new modules without changing existing helpers. This preserves exact integer arithmetic and the promised `ValueError` boundary. Risk if wrong: an uncontained numeric error would violate the contract; five regressions and a mutation probe cover it.
- Ruling: preserve the approved in-place, uncommitted review workflow. No new worktree, branch, stage, commit or push. The starting tree was clean. The plan's coordinate slice adds no runtime architectural boundary, so the proposed adoption ADR remains a prerequisite of later FL runtime integration.
- Mutation probes on formatted source, each restored byte-identically: relative target instead of baseline absolute target (8 failures), accept stale reading (3), omit revision checks (2), remove local integer-overflow containment (5). All caught.
- Final verification through `uv run --locked`: focused plus architecture/public contracts 359 passed with warnings as errors; full suite 5514 passed, 4 platform skips. Ruff check, format check of src/tests, CLI help and `uv lock --check` passed. Baseline architecture/public-contract set was 251 passed. An earlier full run before the five extra regressions was 5509 passed, 4 skipped; the final run is the evidence for the final source tree.
- Independent read-only review: no actionable findings. Reviewer read all new code/tests and approved plan/spec; did not rerun tests, and could not independently inspect git diff because of filesystem permissions. Primary session verified the inventory diffs are additions only.
- Overview updated with truthful limits. No policy permission is granted by resolution; zero/increase deltas are mappings only. No FL transport adapter, calibrated capability gate, dispatch, recovery, export continuation, candidate-ready evidence or coordinator integration is implemented. No requirement status changed.


## 2026-11-18 — DAW inspect/apply contract and calibrated capability gate (Claude Code)
- **Baseline.** HEAD `033b76d`, with the uncommitted DAW-coordinate slice preserved (its final verification was 5,514 passed, 4 skipped). The plan `docs/superpowers/plans/2026-11-18-daw-control-contract.md` was approved by the owner with five amendments:
  1. reference checks in `daw_gain_bounds`;
  2. self-validating `DawApplyRequest`;
  3. full-precision calibration endpoints;
  4. `commanded_normalized` documented as an adapter claim;
  5. simulated-controller evidence labelled as intended contract only.
- **Implemented, in core only, without I/O:**
  - `core.records.daw_control`: calibrated `DawControlProfile`, inspect request and inspection, self-validating `DawApplyRequest`, gate results, and four fader-only apply outcomes;
  - `core.ports.daw`: `DawParameterController`, with structural response validators;
  - `core.admission.daw`: `daw_gain_bounds` and `gate_daw_apply`, beside `resolve_daw_gain`.

  The offline rendering contracts are unchanged. `ExecutionStatus` is unchanged, and DAW outcomes carry no candidate fields.
- **Evidence:**
  - 136 new tests, written first; the red run failed at collection on the missing module;
  - full-precision range endpoints taken from the reviewed conversion function (test-only fixture), with `math.nextafter` cases beyond each;
  - five mutation probes, each caught by a permanent test;
  - locked full suite: 5,651 passed, 4 skipped. Ruff check and format are clean, and the lock is consistent.
- **Decision recorded.** `PROFILE_SCOPE` is checked before inspection wiring, because an out-of-scope `DawInspectRequest` cannot be constructed.
- **Proposed, not adopted:** ADR-030 (DAW parameter-control boundary) and requirement and scope decision D14. FR-14 stays withdrawn; the `.flp` exclusion, ADR-009 and requirement statuses are unchanged.
- **Remaining gaps:**
  - the FL transport adapter, which must derive the profile's dB range at full precision, recompute the commanded position before dispatch, and repeat the pending, replay, conflict, timeout and reload checks against the real bridge;
  - exact-target recovery;
  - pending-export continuation;
  - coordinator integration, including where unresolved-operation and conversion-block state lives.

  Identity still rests on the metadata title and operator confirmation. Left uncommitted for Codex review.

## 2026-11-18 — DAW control contract: review fixes (Claude Code)
- **Source.** Codex review of the DAW inspect/apply contract (three findings). Codex independently verified 496 focused and architecture tests, additive changes to existing tests, and unchanged offline contracts.
- **P2, advertised bounds the gate refused.** With fader baseline −4 dB and application baseline 0, `daw_gain_bounds` advertised an upper gain of −0.1 dB. That resolves to a 0.09999999999999964 dB cut, which the gate refused.
  - **Fix:** one records-level rule, `daw_change_rejection`, serves both the gate and the bounds, and the baseline mapping is written once. Endpoints are checked with the gate's arithmetic and moved inward by float steps only (at most 64), so the cut range is never widened.
  - **Tests:** end-to-end regressions over seven baselines, including the reviewed one, the live start, nonzero application baselines and both calibrated range edges. Both endpoints are gate-permitted; they lie within the naive bounds; any moved endpoint is tight, with the next float outward refused.
  - The earlier near-floor expectation, which pinned the naive −3.6, now pins the inward endpoint −3.6000000000000005.
- **P2, decision ID.** D14 was already the resolved approval-recording decision of 2026-10-15, which is kept. The DAW adoption decision is now **D15** in the requirements, ADR-030, the overview and the plan. *Correction to the entry above, which says D14 and stays as written.*
- **P3, replay wording.** The port's obligations previously required `replayed=True` for every identical retry, but refused and uncertain outcomes have no such field. Clarified in the port, the records, ADR-030 and the plan: written outcomes are replayed with the flag, and refused and uncertain outcomes are returned unchanged, never with another write. New simulated-controller tests replay an uncertain outcome (with and without a preceding write) and a refusal.
- **Checks.**
  - 154 tests in `test_daw_control_contract.py`.
  - Mutation probes for naive endpoints and outward shift, each caught and reverted byte-identically.
  - Locked: focused suites (`-W error`) 514 passed; full suite 5,669 passed, 4 skipped; ruff check and format clean; CLI help runs; lock consistent.
  - No live calls and no installs. Left uncommitted for review.

## 2026-11-18 — DAW control contract: endpoint search across zero (Claude Code)
- **Finding (P2, second Codex review).** With baseline application gain +0.1 dB at fader −4 dB and policy [−10, +10] dB, `daw_gain_bounds` returned `None`, yet an absolute action of −0.9 dB passes the gate as a −1 dB cut. The naive upper endpoint is 0.0, and the 64-step float walk stayed in the subnormal range near zero; raising the limit would not have helped. Codex also verified the D15 and replay corrections (514 focused tests passed).
- **Fix** (`core.admission.daw`): the walk is replaced by a bisection on the floats' ordered bit patterns, at most 64 halvings, from a permitted anchor: the window's midpoint, else a permitted endpoint.
  - **Why it is valid:** every float operation of the mapping is monotone, so the gate's predicate is monotone along the gain axis and its permitted values form one contiguous run. The search finds that run's exact edge, including across zero.
  - **Kept:** endpoints still only move inward and are tight.
  - **Conservative case:** `None` only if neither endpoint nor the midpoint is permitted, which is possible only when the window is within float rounding of being empty.
- **Regressions** (red before the fix, three failing):
  - the reviewed case, with −0.9 dB advertised and the new upper endpoint just below zero, plus two further zero-crossing baselines in the end-to-end, inward-only and tightness checks;
  - single-value policy windows, kept when permitted and `None` when refused.

  Two mutation probes (reinstating the step walk; returning the refused side) were each caught and reverted byte-identically.
- **Checks:** 164 tests in `test_daw_control_contract.py`. Locked: focused suites (`-W error`) 524 passed; full suite 5,679 passed, 4 skipped; ruff check and format clean; CLI help runs; lock consistent. No live calls and no installs. Left uncommitted for review.


## 2026-11-18 — Codex FL Studio runtime adapter (unintegrated)

- Owner approved `2026-11-18-fl-studio-transport-adapter.md`; implementation stayed within its non-live scope. Baseline HEAD `033b76dcbf1855f6e65bac646b4f6d8422e3d762` included earlier uncommitted DAW coordinate/control work, preserved. The initial DAW/coordinate/frozen-bridge baseline set passed 575 tests.
- Added runtime protocol/profile, controlled request/reply exchange, lazy WinMM transport, strict canonical request/outcome serialization, SQLite dispatch journal and `FlStudioParameterController`. No runtime research-script imports, cross-adapter imports or core contract edits. Shared architecture change adds only the new package to completeness; a new architecture file pins all exact edges/import isolation.
- Tests first: protocol/profile, exchange/transport, journal/serialization and controller test files each failed collection for their missing implementation module, then passed. The new package first failed the existing completeness check; its exact package addition fixed it. A mistaken focused test selector ran no tests and was corrected. A shell-quoted inventory-edit attempt wrote nothing and was replaced by a file-based edit.
- Additional native flag regression failed before fixing receive requeue to preserve MHDR_PREPARED. A test for invalid inspect responses was made genuinely malformed instead of substituting an open failure. These changes are in owned new tests, not relaxed existing behavior assertions.
- Ruling: keep frozen research scripts byte-identical and copy the codec into runtime ownership. The historical duplication is explicit, with parity/hash tests; no compatibility alias or import from scripts. Their existing live trial claims remain historical and do not validate this runtime extraction.
- Ruling: a SQLite DELETE/EXTRA committed transaction is the pending-intent boundary, with an exclusive authoritative journal per configured session. This is not an acceptance journal. Power-loss/hardware durability remains an assumption about the SQLite VFS/storage stack; subprocess exits test process-crash persistence only. No new dependency was added.
- Ruling: inspect does not clear unresolved writes or conversion blocks. Local replay is journal-backed across reopen. Ambiguous outcome commits poison the active controller; a subsequent reopen can replay intact committed evidence without resending. Unpersisted storage-failure fallbacks have memory-only replay, explicitly qualified in ADR-031.
- Independent review found partial-constructor cleanup could leave native handles without poisoning the controller; it also raised inspect-ID reuse. Five new tests failed first. Added TransportCleanupError carrying retained resources, poisoning on factory cleanup failure, and persistent inspection-ID reservation. Follow-up P3 retryability review produced two failing tests; permanent journal/cleanup/ID failures now report nonretryable. Reviewer rechecked and confirmed all original findings resolved (read-only, no suite rerun).
- Ruling: preserve known native resource ownership rather than release buffers after a cooperative timeout. Retain failed cleanup objects until successfully released/process exit; no new dispatch on that controller. This error-only retention can retain memory/resources and is documented, not silently treated as a healthy close.
- Six mutation probes on final formatted source, each restored byte-identically: send before pending commit (33 failures), accept foreign ID (1), resend pending intent (1), clear conversion block on inspect (1), skip core validator (1), confirm despite failed outcome commit (2). All caught; outcome-commit and constructor-cleanup fault tests are permanent.
- Final locked verification: 630 focused adapter/DAW/architecture/public-contract tests passed with warnings as errors; full suite 5785 passed, 4 platform skips. Ruff check/format, CLI help and lock check passed. An earlier pre-review full run was 5778 passed, 4 skipped; it is not the final-tree evidence. Final adapter-specific additions: 106 tests including ten architecture cases.
- Proposed ADR-031/index, overview and layout updated; implementation-plan checkboxes completed with this outcome. ADR-030 remains Proposed and D15 open; no requirement status changed. No installed scripts, FL Studio state, audio files, dependency files, initializers outside the new package or existing offline contracts changed. No staging, commit or push.
- Remaining: owner scope/adoption decision, separately authorized runtime live testing, exact-target recovery/reconciliation, pending-export continuation and coordinator integration. Confirmed fader control alone is not candidate-ready audio or a mixing research result.


## 2026-11-18 — DAW exact-target recovery and explicit reconciliation (Claude Code)
- **Baseline.** HEAD `033b76d`, with the coordinate, control and transport slices uncommitted (5,785 passed, 4 skipped). The plan was approved by the owner as revision 2, after review of revision 1 (six points), with Amendment R: resolution evidence is subject-specific and the latest relevant.
- **Implemented, unintegrated, tests first.**
  - **Core:** `core.records.daw_recovery`; port `DawRecoveryController` with its validators; `gate_daw_restore`.
  - **Adapter:**
    - runtime protocol v2 with the additive `restore_gain` (sha256 `68fb70dd…`; research protocol still `03637001…`);
    - restore serialization;
    - journal schema v2 with one append-only ledger: reservations, charges, reconciliations, resolutions; v1 migration with unchanged field contents;
    - controller methods `control_state`, `restore_target`, `reconcile`, `restore` and `resolve`.
  - **Device:** script v2 in `device/fl_studio/thesis_bridge_v2/`, outside the package, derived from the frozen v1 script by explicit substitutions, with a byte-identical protocol copy.
- **Rules realized:**
  - exact confirmation on both readings;
  - targets recomputed from the journal under the basis rule;
  - lineage and agreement checked by the gate and, authoritatively, the journal;
  - the recovery charge committed with the reservation before sending, once per ID, never refunded;
  - reconciliation classified from the reading's two matches and never clearing;
  - resolution only with subject-specific, latest evidence and no later reservation;
  - conversion blocks never cleared.

  The installed v1 device script refuses `restore_gain` before any FL call, which is recorded as `UNSUPPORTED`, charged and still blocking.
- **Deliberate test change:** the runtime protocol's byte-identity assertion was replaced by a research-hash pin, a v2 snapshot pin and a parity corpus.
- **Mutation evidence:** eleven probes, all caught. "Re-reserve on an identical retry" first survived (the cache masked it); a restart-replay regression was added.
- **Checks:** focused 739 passed; full 5,894 passed, 4 skipped; ruff and format clean; CLI help runs; lock consistent; `git diff --check` clean; research hashes unchanged.
- **Evidence status.** All behaviour is shown through device v2 on a fake host. That is not live FL evidence. Installation of v2 and live recovery trials need separate authorization.
- **Remaining gaps:** coordinator integration (recovery budgeting from journal charges, authorization authority, gate inputs); a validated recalibration clearance; export continuation; D15 and adoption decisions.

  Restoring a fader proves only its readings. Left uncommitted for Codex review.

## 2026-11-18 — DAW recovery journal: review fixes (Claude Code)
- **Source.** The second Codex review found three defects, reproduced with disposable databases and fake hosts. Codex independently verified 739 focused tests and accepted the protocol snapshot change.
- **Findings and fixes (`adapters.fl_studio.journal`), each with regressions written first and failing before the fix:**
  1. **Freshness ignored the rest of the lineage.** An older root finding could resolve the lineage despite a newer `NEITHER` about its restoration. Freshness is now judged across the root and all its restorations.
  2. **Consumed resolution authorization IDs escaped the shared namespace.** A new apply could reuse one. Each consumed authorization is now registered as a `RESOLUTION_AUTHORIZED` ledger entry, and its ID is refused for every other operation.
  3. **A command without a reservation silently counted as a local refusal**, so deleting a pending reservation unblocked writes. Now:
     - every command needs exactly one marker: `RESERVED`, or an explicit `LOCAL_REFUSAL` for a refused apply recorded locally;
     - every reserved restoration needs exactly one recovery charge;
     - inconsistency fails closed on open.
- **ADR-032** (Proposed) is revised in place to state the lineage-wide freshness rule and the marker and namespace invariants.
- **Checks.** Five new mutation probes, all caught. Locked: focused 746 passed; full 5,901 passed, 4 skipped; ruff, format, CLI, lock and `git diff --check` clean; protocol hashes unchanged. No live calls and no installs. Left uncommitted for review.

## 2026-11-18 — DAW pending-export handoff and verified import (Claude Code)
- **Source.** The owner approved plan revision 2 with three continuity amendments (revision 3):
  - coherent snapshots captured under the controller lock;
  - the complete journaled binding and profile instead of references;
  - anchor and continuity rules living in records.

  Preparation is described as recording journal-backed source evidence only.
- **Implemented (ADR-033, Proposed; unintegrated):**
  - `core.records.daw_export`, `core.ports.daw_export` and `core.admission.daw_export.assess_daw_import`;
  - `DawRecoveryController.state_anchor` and `continuity_snapshot`, with their FL journal and controller implementations;
  - `adapters.rendering.export_handoff.FileExportHandoff` as a new listed `audio_io` client.
- **What it establishes.** A pending export is a waiting state, never a render success. Candidate evidence comes only from the pure assessment of verified files plus two coherent continuity snapshots. Continuity is observed agreement only, not proof that nothing moved during the export. The timeline is declared, with physical alignment unverified. Stereo exports stay stereo.
- **Evidence:**
  - 144 new tests: 96 contract, 15 FL anchor and snapshot against device v2 on a fake host, 33 adapter on real temporary directories with synthetic unit-test WAVs;
  - eighteen mutation probes, all caught. One survived at first, the request-file handle identity, and was caught after a test that replaces the file between its `lstat` and its `open` was added.
  - None of this is live FL evidence.
- **Open.** Whether a device-refused write should keep an anchor current; currently it supersedes the anchor (fail closed). Baseline export settings. A predeclared timing method for any physical alignment claim. Capture of routing declarations.
- **Not done.** No coordinator integration, saving, exporting, installation or live calls. Requirement statuses are unchanged. Left uncommitted for review.

## 2026-11-18 — DAW export import: in-place change review fix (Claude Code)
- **Source.** Codex reproduced the defect with a disposable WAV: a one-byte in-place change made immediately after verification passed. The import returned `DawFilesVerified`, and `assess_daw_import` built `DawImportVerified` with the old hash. Codex independently verified 408 tests.
- **Fix (`adapters.rendering.export_handoff`).**
  - Each file's identity, size, modification and change timestamps, link count, mode and attributes are compared after its read with what was observed before it.
  - All files, the request file included, are re-checked before returning, so a change to an earlier file during a later read is caught.
  - Any difference is `WORKSPACE_CHANGED`.
  - Still not race-free: it depends on timestamp granularity and on writers not resetting timestamps, and a change after the final re-check is not detected.
- **ADR-033** (Proposed) is revised in place to state this.
- **Evidence.**
  - Three regressions, failing before the fix. Their timestamps are backdated so the result does not depend on clock granularity.
  - Four new mutation probes, all caught. One survived at first and was caught after a fail-fast assertion was added. All 22 probes of the slice are caught.
- **Kept.** The conservative anchor rule: any later reservation supersedes an anchor. The owner accepted it for this slice.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-18 — D15 decided: bounded, operator-assisted FL Studio integration (Claude Code)
- **Owner decision.** D15 is adopted for bounded, operator-assisted FL Studio runtime integration, initially limited to gain changes and verified manual exports.
  - **Option A:** explicit DAW parameter state inside `ProjectState`, separate from `TrackGainState`.
  - **Rollback claims:** fader restoration is distinguished from complete project rollback.
  - **Authorization:** scope documentation only. No implementation, installation or live calls.
- **Recorded:**
  - **ADR-034** (Proposed) supersedes in part the FL Studio scheduling clause of ADR-009, whose file is unchanged. ADR-001, ADR-004 and ADR-010 are unchanged, and ADR-030 to 033 stay Proposed.
  - **`requirements.md` v1.2:** FR-19 and FR-20, both Planned; the system context and exclusions updated; D15 marked decided.
  - **Scope and roadmap:** the project-scope core boundaries, and roadmap priority 4.
  - **The coordinator-integration plan:** Increment 0 completed as documentation; G4 and G6 resolved by the decision.
- **Rollback claims, kept apart:**
  - fader restoration proves one fader's readings;
  - selected-state rollback: retained accepted audio plus the fader restored exactly;
  - complete project rollback (routing, plugins, automation, saved file, fresh exports) is never claimed.
- **Open.** Whether DAW-path results enter the main evaluation and under which comparison conditions.

## 2026-11-19 — Resolution is not rollback (owner amendment; Claude Code)
- **Amendment.** A resolution may clear uncertainty, but must not establish verified selected-state rollback. That rollback requires:
  - retained-audio integrity;
  - exact equality of both fader readings to the saved target, supported by recorded evidence.
- **Defect it closes.** Revision 2 of the coordinator-integration plan let a `NOT_APPLIED` resolution count toward VERIFIED rollback. It also labelled an `AT_RECORDED_START` attempt "not executed", although such a finding matches only within tolerance. Both are withdrawn.
- **Evidence now accepted:** `EXACT_RESTORE` (a journaled `DawRestoreConfirmed` to the saved target) or `EXACT_OBSERVATION` (a recorded reading exactly equal in both coordinates, after the lineage's last reservation).
- **Regression specified, written first in Increments 1 and 4:**
  - a reconciliation matches within tolerance but differs from the exact target;
  - the resolution succeeds;
  - verified rollback is refused when the exact restoration is unavailable, and granted in the control case after an exact restoration.

  Record-level ulp cases and three mutation probes accompany it.
- **Updated:** ADR-034 (Proposed, revised in place with a note), FR-19 text and verification, and plan revision 3. Documentation only: no code, installation or live calls.

## 2026-11-19 — Coordinator DAW path, Increment 1: contracts (Claude Code)
- **Source.** The owner approved plan revision 3 and Increment 1, tests-first, with one condition: exact-reading evidence is bound to the same fader and saved target, and ordered after the latest relevant write reservation. **ADR-035** (Proposed) records the contracts.
- **Implemented (records and pure rules; no loop behaviour):**
  - **State:** Option A DAW parameter state in `ProjectState`, refused by the offline preflight and the offline derivation.
  - **Correction:** `DawCorrectionPlan` beside `RenderPlan`, and `RunRequest.daw_session`.
  - **Receipt and candidate:** the DAW receipt and candidate derivation (`core.loop.daw_transitions`). Supersession is exactly the import's replacements, and groups of the target are refused.
  - **Rollback:** a rollback scope with typed fader evidence.
  - **Run records:** the suspension checkpoint and `RunSuspended`, six trace kinds, the `DAW_WRITE` budget (which needs a free recovery slot), five termination reasons, and `RunState.AWAITING_OPERATOR_EXPORT`.
  - **Module move:** `DawFaderReading` and `DawTrackBinding` move to `core.records.daw_binding`, to avoid an import cycle.
- **Rollback rule.**
  - **Exact fader evidence:** verified selected-state rollback needs retained-audio integrity plus exact fader evidence (`EXACT_RESTORE` or `EXACT_OBSERVATION`). That evidence must be bound to the complete binding and to the saved target, and must follow the latest write reservation by ledger position.
  - **Resolution:** a resolution is refused as evidence.
  - **Project rollback:** no receipt can claim complete project rollback for a DAW-controlled state.
- **Evidence.**
  - **New tests:** 59, including the owner's four regressions (resolution only, one-ULP mismatch, exact reading, failed integrity).
  - **Mutation probes:** 20, all caught.
  - **Pins updated explicitly** for the added enum members and trailing fields.
  - **Suite:** 6,138 passed, 4 skipped.
- **Consequence noted.** FL restoration identities now include `daw_writes: 0`. No runtime FL journal has been persisted, and an older one would fail safe with a conflict.
- **Not done.** No coordinator integration, installation or live calls. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path, Increment 1: review fixes (Claude Code)
- **Source.** Codex review of Increment 1 found two P2 defects, both reproduced with synthetic records. Codex independently ran 315 contract and architecture tests.
- **Findings and fixes, with regressions written first:**
  1. **The DAW candidate could record a gain other than the executed action's.** A substituted −99 dB action on the same track produced a receipt, and the candidate recorded −99 dB.
     - The receipt and candidate derivation now take the journaled `DawApplyRequest`.
     - `daw_apply_export_problem` binds it to the export's anchor, execution, binding, profile, before state, track and resolved target.
     - The apply must have been resolved from the selected state.
     - The suspension checkpoint now carries the apply request.
  2. **The suspension checkpoint ignored the timeline, format and render spec.** They are now compared, with one regression per field.
- **ADR-035** (Proposed) is revised in place to state both rules.
- **Checks.**
  - **Mutation probes:** nine new, all caught; one survived at first and was caught after an added regression. The 20 original probes are all still caught.
  - **Contract tests:** 71.
  - **Locked checks:** focused suites with warnings as errors, 1,592 passed; full suite 6,150 passed, 4 skipped; ruff, format, CLI help, lock and `git diff --check` clean.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path, Increment 1: exact apply identity (Claude Code)
- **Source.** Codex's re-review found one remaining P2: `daw_apply_export_problem` identified the apply request through the success tolerance. A substitute with the same command ID and 0.99 dB instead of 1.00 dB was accepted. Codex independently ran 327 tests.
- **Fix, with regressions written first:**
  - the journal-backed `DawStateAnchor` now carries the exact journaled `DawApplyRequest` of a confirmed write;
  - the FL adapter rebuilds it from the stored text and requires an exact re-serialization;
  - identity is exact agreement, and the success-tolerance check stays separate;
  - the redundant command and execution comparisons were removed as implied by the anchor and request invariants.
- **ADR-035** (Proposed) is revised in place.
- **Checks.** 33 mutation probes, all caught; one new probe survived at first and was caught after an added regression. Locked: focused suites with warnings as errors, 1,596 passed; full suite 6,154 passed, 4 skipped; ruff, format, CLI help, lock and `git diff --check` clean.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path, Increment 2: write path to the export suspension (Claude Code)
- **Source.** The owner approved Increment 2, tests-first, and asked that the interim termination of off-target, uncertain and post-write failures be stated before coding. It is in the plan's "Increment 2 design note", and **ADR-036** (Proposed) records it.
- **Implemented:** `run_daw` drives the calibrated capability view, admission, the DAW preflight, the journal control state, a fresh inspection, the capability gate, and one stable-ID write.
  - **Nothing written:** gate rejection, no-write and pre-write refusal are separate outcomes, and the loop continues.
  - **Confirmed write:** the journal-backed anchor, the export handoff, the complete checkpoint, then `RunSuspended`. There is no receipt, analysis or acceptance.
  - **Off-target, uncertain and post-write failures:** the run ends at once. There is no recovery and no rollback claim; the FL journal's blocks are preserved, and the final state is `UNKNOWN`.
- **Evidence.**
  - **Tests:** 15 coordinator tests, using the real FL adapter against device v2 on a fake host and the real export handoff on temporary files.
  - **Mutation probes:** 11 new, all caught; two survived first and were fixed. The 33 earlier probes are still caught.
  - None of this is live FL evidence.
- **Locked checks.** Focused suites with warnings as errors, 1,796 passed; full suite 6,169 passed, 4 skipped; ruff, format, CLI help, lock and `git diff --check` clean.
- **Not done.** No continuation, recovery routing, durable journals, CLI, installation or live calls. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path, Increment 2: phase-aware exception handling (Claude Code)
- **Source.** Codex reproduced the defect on a simulated host. After a confirmed write, an `OSError` in export preparation made the terminal record `RUNTIME_CONTRACT_FAILED`, losing `REQUIRED_RECOVERY_NOT_PERFORMED`. Codex independently ran 414 tests.
- **Fix.**
  - `RuntimeProgress.pending_effect` tracks the reason an unexpected exception must keep: uncertain from just before the apply, blocked after off-target, recovery-required after confirmation, cleared after a pre-write refusal.
  - `_run`'s best-effort terminal recording uses it, names the exception, re-raises the original, restores nothing and clears nothing.
  - Offline behaviour is unchanged.
  - **ADR-036** (Proposed) is revised in place.
- **Evidence.**
  - **Regressions:** four, written first. Two failed before the fix; the two controls passed before and after.
  - **Mutation probes:** four new, all caught. All earlier probe sets are still caught.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path, Increment 2: classify the reply before recording it (Claude Code)
- **Source.** Codex found that the phase marker was set after `observed()`. A confirmed write whose observation append raised was reported as `DAW_COMMAND_UNRESOLVED`.
- **Fix.** The validated reply is classified before it is recorded:
  - confirmed: recovery required;
  - off-target: conversion blocked;
  - refused: marker cleared and verified reference re-established;
  - uncertain or invalid: unresolved retained.
- **ADR-036** (Proposed) is revised in place.
- **Evidence.**
  - **Regressions:** three, written first, all failing before the fix: an exception while recording a confirmed, an off-target and a refused reply.
  - **Mutation probes:** five marker probes, all caught, and all earlier sets still caught.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path, Increment 3: continuation to acceptance (Claude Code)
- **Source.** The owner approved Increment 3 with amendment A, plus two constraints: accepted authority is selected before promotion, and one shared lock authority per run. **ADR-037** (Proposed) records it.
- **Implemented:** `resume_daw` takes the run's exclusive ownership, then admits or refuses duplicates using explicit completion evidence.
  - **The continuation:** coherent snapshots before and after the verified import; assessment; the DAW receipt and candidate; one candidate analysis with the real level analyzer on native stereo; the `ATTEMPT` verification; DAW acceptance.
  - **Acceptance:** the authority is unknown during the commit; a committed or found reference is selected before promotion; confirmed-absent is never a restoration.
  - **Unaccepted candidates** stop with "recovery not attempted": an `UNCERTAIN` DAW-scope receipt, `UNKNOWN` final state, nothing restored or cleared.
  - **Pause:** recorded and never charged (clock segments).
  - **Channels:** native export channels with exact baseline equality; the mono masking profile unchanged.
- **Contract found during implementation:** the export handoff was bound to one before state; it now takes a driver-supplied state inventory.
- **Evidence.**
  - **Tests:** 27 continuation tests and 2 handoff tests, using real adapters on a fake FL host and synthetic WAVs.
  - **Mutation probes:** 14 new, all caught; one survived first and was fixed. Earlier sets are still caught.
  - None of this is live FL evidence.
- **Locked checks.** Focused suites with warnings as errors, 1,871 passed; full suite 6,208 passed, 4 skipped; ruff, format, CLI help, lock and `git diff --check` clean.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path, Increment 3: review fixes (Claude Code)
- **Findings (Codex) and fixes, with regressions written first that failed before the fix:**
  1. **A found acceptance was established only after its observation was recorded.** An append exception then reported unknown authority while the journal held the acceptance. The answer is now validated and established, or its absent marker set, before recording.
  2. **`resume_daw` compared only the run ID and initial state with the journal.** A changed budget reached the commit. Admission now requires exact equality with the recorded `RunRequest` (`REQUEST_MISMATCH`) before any append or dispatch.
- **ADR-037** (Proposed) is revised in place.
- **Checks.**
  - **Mutation probes:** two new, both caught; all earlier sets still caught.
  - **Locked checks:** `uv run --locked pytest -q -W error` on the focused DAW, coordinator, loop, run-record and architecture suites, 1,876 passed. The full suite: 6,213 passed, 4 skipped. `ruff check .` and `ruff format --check src tests` clean, CLI help runs, `uv lock --check` and `git diff --check` clean.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-19 — Coordinator DAW path: Increment 4 plan proposed (Claude Code)
- **Plan:** the Increment 4 recovery-routing plan is in the coordinator-integration plan, for review. Nothing is implemented.
- **What it replaces:** the interim "recovery not attempted" stops, with one recovery routine.
- **What it uses:** the existing journal-backed targets, recovery gate, recovery charges, reconciliation and resolution.
- **Rollback rule:** VERIFIED rollback only with exact, bound and ordered fader evidence from a final coherent snapshot, plus retained-audio integrity.
- **Continuation rule:** only a rejected candidate with a VERIFIED rollback continues; everything else terminates by an explicit precedence.
- **Findings from inspection, recorded as conflicts or decisions (D1–D6):**
  - the restore target is the journaled start, which may differ from the saved target within the start tolerance;
  - a restoration that is not confirmed stays unresolved in the FL journal, which amends the earlier expectation for a refused restoration;
  - a DAW write reserves one recovery slot, but a rollback needs two;
  - cancellation and the elapsed limit block recovery;
  - no record carries a rollback receipt before a candidate exists.
- No code, no installation and no live calls.

## 2026-11-19 — Coordinator DAW path: Increment 4 plan, revision 1 (Claude Code)
- **Review gaps (Codex), each confirmed in the code, corrected in the plan in place:**
  1. **An off-target root cannot be anchored.** `state_anchor` refuses it as `not_confirmed`. Replaced, for recovery, by a new journal-backed recovery-lineage query and a coherent recovery snapshot (R7). Export-anchor semantics are unchanged.
  2. **Two recovery slots are not enough.** The authority query after an unknown commit is charged as a `RECOVERY_OPERATION`, so D2 now reserves three slots (query, restoration, integrity). A minimum-budget test is planned.
  3. **The `EXACT_RESTORE` evidence used the historical restoration reading.** The final snapshot's fresh reading must now equal both that reading and the saved target exactly. A test with the fader moved after the restoration is planned.
- **Owner decisions:**
  - **Agreed:** D1, D3, D5 and the standalone rollback receipt.
  - **Revised:** D2 and D6.
  - **D4:** the reuse of render reasons is kept and explicitly documented.
- No code, no installation and no live calls. Not yet approved.

## 2026-11-19 — Coordinator DAW path, Increment 4: authorized recovery routing (Claude Code)
- **Implemented** tests-first per the approved plan (revision 1, D1–D6), recorded in ADR-038 (Proposed).
- **What changed:**
  - **Interim stops replaced.** Off-target and uncertain writes, preparation failures, rejected imports and unaccepted candidates now go through authorized recovery.
  - **Recovery lineage.** A new journal-backed recovery-lineage query and snapshot serve recovery, including off-target roots. Export anchors are unchanged.
  - **Three recovery slots.** A DAW write reserves query, restoration and integrity. It is pinned at the minimum budget.
  - **Fresh evidence.** VERIFIED rollback needs the final fresh reading to equal the saved target and the confirmed restoration's reading exactly, plus retained-audio integrity. A fader moved after the restoration is pinned.
- **Findings recorded as deviations:**
  - an off-target write with a lost restoration reply ends `DAW_CONVERSION_BLOCKED`, not `DAW_COMMAND_UNRESOLVED`, because the restoration is reconciled and resolved;
  - `AMBIGUOUS` cannot be produced by an admissible write under the calibrated profile;
  - replay charge reuse is not reachable in-process.
- **Checks:**
  - **Mutation probes:** 17 new, all caught; four earlier probes superseded.
  - **Focused suites, warnings as errors:** 1,936 passed.
  - **Full suite:** 6,273 passed, 4 skipped.
  - **Remaining checks:** ruff, format, CLI, lock and diff checks clean.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-20 — Coordinator DAW path, Increment 4: review fixes (Claude Code)
- **Findings (Codex), each with regressions written first that failed before the fix:**
  1. **Foreign history after the lineage check could still be overwritten.**
     - **Fix:** the own-lineage rule is now enforced atomically when the FL journal reserves the restoration (`DawRestoreRequest.own_lineage_only`). The refusal writes and charges nothing.
     - **Unchanged:** export anchors and ADR-032 behaviour without the flag.
  2. **Resolving a restoration left a stale exception marker.**
     - **Fix:** every validated resolution now settles the remaining facts and the marker before it is recorded.
- **ADR-038** (Proposed) is revised in place.
- **Checks:**
  - **Mutation probes:** four new, all caught; earlier sets still caught.
  - **Focused suites, warnings as errors:** 1,939 passed.
  - **Full suite:** 6,276 passed, 4 skipped.
  - **Remaining checks:** ruff, format, CLI, lock and diff checks clean.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-20 — Coordinator DAW path: Increment 5 plan and ADR-039 proposed (Claude Code)
- **Plan:** the Increment 5 plan is in the coordinator-integration plan, with ADR-039 (Proposed). It is for review, and nothing is implemented.
- **Storage:** one SQLite file per run for the trace and the acceptance authority. Fingerprinted, append-only rows, written through an allowlisted canonical codec with a mandatory exact round-trip check.
- **Ownership:** exclusive across processes, by the SQLite `EXCLUSIVE` lock that the operating system releases when the process dies.
- **Restart:** a recorded suspension is rebuilt and resumed through the unchanged Increment 3 admission. Budgets, elapsed segments, tokens and charges are reconstructed exactly.
- **Interrupted states:** every other interrupted state is classified (crashes around the write, suspension, continuation, acceptance commit and recovery) and refused for explicit operator recovery.
- **Orphans:** a new run-start check refuses unexplained FL state, using a new read-only `latest_anchor()`. Nothing is adopted or restored automatically.
- **Evidence planned:** subprocess crash tests only, with no power-loss claim.
- **Decisions for review:** E1–E7.

## 2026-11-20 — Coordinator DAW path: Increment 5 plan, amendment A (Claude Code)
- **Decisions:** the owner accepted E1–E7 and asked for three amendments before implementation. All three are written into the plan and into ADR-039 (Proposed, revised in place with dated notes).
  1. **Failed-commit cleanup:** `ROLLBACK`, close and verified reopen. No read is ever answered on a connection that had a failed transaction, so an uncommitted acceptance is never reported found. If reopening fails, the instance is unavailable. Tests cover the failure before `COMMIT` takes effect, after success with the acknowledgement lost, and a refused reopen.
  2. **Classification:** a first-match precedence in which the committed acceptance head is always authoritative and an unrecorded commit comes first. Specific effects come before the generic continuation interruption. New codes cover crashes before the first write intent and between rounds after a continuation. A trace-prefix coverage test pins that no state is unclassified.
  3. **Durability provenance:** `StoreDurability` travels in `RunJournalSnapshot` into reports and reloaded suspensions. In-memory results keep `"non_durable"`. It is independent of event acknowledgement.
- **Storage:** network and synced storage stay explicitly unsupported; tests use local temporary storage only.
- Nothing is implemented.

## 2026-11-20 — Coordinator DAW path, Increment 5: durable run store and restart (Claude Code)
- **Implemented** tests-first per the approved plan with amendment A and the clarification that a recorded `AcceptanceFound` is trace evidence of acceptance. Recorded in ADR-039 (Proposed, with implementation notes).
- **What exists now:**
  - **A per-run SQLite store** for the trace and the acceptance authority:
    - an exact canonical codec with a mandatory round-trip check;
    - fingerprints re-checked on every read;
    - exclusive ownership across processes;
    - failed commits cleaned up by rollback, close and verified reopen, so an uncommitted acceptance is never reported found.
  - **Restart:** a recorded suspension resumes after a process restart. Every other interrupted state is classified with the agreed precedence and refused for operator recovery.
  - **Run start:** a check refuses unexplained FL state before any decision, adopting nothing.
  - **Durability provenance:** reaches reports and reloaded suspensions, independent of acknowledgement.
- **Deviations** (named in ADR-039):
  - the port property is `store_durability`;
  - the resumable and not-resumable records were folded into `RunSuspended` and `RunInterrupted`;
  - no new continuation refusal codes.
- **A budget consequence noted:** after a found acceptance, the next write needs four configured recovery slots.
- **Checks:**
  - **Tests:** 50 new (18 subprocess).
  - **Mutation probes:** 13 new, all caught; the Increment 4 set still caught.
  - **Focused suites, warnings as errors:** 2,048 passed.
  - **Full suite:** 6,329 passed, 4 skipped.
  - **Remaining checks:** ruff, format, CLI, lock and diff checks clean.
- Process-crash evidence only; no power-loss claim. No CLI, no installs, no live calls. Left uncommitted for review.

## 2026-11-20 — Coordinator DAW path, Increment 5: review fix (Claude Code)
- **Finding (Codex):** a non-SQLite exception inside a durable write transaction escaped without cleanup, and a later query reported an uncommitted acceptance as found.
- **Fix:**
  - every exception after transaction entry, for appends and commits, now triggers the rollback, close and verified reopen;
  - storage failures stay "unknown";
  - other exceptions propagate after the cleanup.
- **Regressions** (written first; the before-commit cases failed before the fix): before `COMMIT` and after a successful `COMMIT` with the acknowledgement lost, for acceptances and trace appends, at store and coordinator level.
- **ADR-039** (Proposed) is revised in place.
- **Checks:**
  - **Mutation probes:** two new, both caught; the Increment 5 set (15) all caught.
  - **Focused suites, warnings as errors:** 2,055 passed.
  - **Full suite:** 6,336 passed, 4 skipped.
  - **Remaining checks:** ruff, format, CLI, lock and diff checks clean.
- Left uncommitted for review.

## 2026-11-20 — Coordinator DAW path: Increment 6 plan and ADR-040 proposed (Claude Code)
- **Plan:** the operator CLI plan is in the coordinator-integration plan, with ADR-040 (Proposed). It is for review, and nothing is implemented.
- **Commands:** `daw start`, `daw continue`, `daw status` (read-only by default, through new read-only store opens and no MIDI transport) and a two-phase `daw recover`.
- **Recovery:**
  - phase 1 shows the interrupted state, the proposed target and the permitted operations with a state fingerprint;
  - phase 2 performs exactly one fingerprint-bound, operator-authorized operation, recorded in the trace;
  - nothing is ever adopted or restored automatically.
- **Wiring:** a validated configuration, one composition function, process-unique UUID identities and FL inspection IDs, and a system clock with Ctrl+C cancellation.
- **Gap found in inspection:** no production decision maker or diagnosis source exists yet. Proposed (H1): wire only implemented adapters, so `start` and `continue` refuse until `decision_agent` exists, and tests use labelled doubles through the same composition function.
- **Decisions for review:** H1–H9.
- **Unchanged:** saving, exporting and script installation stay manual, and live trials stay separately authorized.

## 2026-11-20 — Coordinator DAW path, Increment 6: operator CLI (Claude Code)
- **Status:** operator tooling is ready; autonomous runs are unavailable.
- **Owner decision H1:** wire existing adapters and refuse unavailable capabilities explicitly.
- **What was implemented:**
  - the production clock (Ctrl+C cancels);
  - process-unique UUID identities and FL inspection IDs;
  - a validated configuration for operator tooling;
  - read-only opens of both SQLite stores;
  - read-only `daw status`;
  - a two-phase `daw recover`: phase 1 shows the interrupted state, the proposed and saved targets and the permitted options with a fingerprint; phase 2 performs exactly one fingerprint-bound, recorded operation, and never adopts or restores anything automatically.
- **The run commands:** `daw start` and `daw continue` refuse before opening any store or MIDI connection, naming the missing `DecisionMaker` and `DiagnosisSource`.
- **Not built:** no decision-file adapter, and labelled doubles stay in tests.
- **Deviations** are recorded in ADR-040:
  - narrowed configuration scope;
  - simplified exit codes;
  - `close` always records `UNKNOWN`;
  - orphan resolution only through a confirmed restoration.
- **Docs:** the roadmap's DAW status line is updated (superseding "not implemented in the coordinator").
- **Checks:**
  - **Tests:** 15 CLI tests with simulated FL Studio and temporary files.
  - **Mutation probes:** 10 new, all caught.
  - **Full suite:** 6,351 passed, 4 skipped.
  - **Focused suites:** 2,070 passed.
  - **Remaining checks:** clean.
- No live calls and no installs. Left uncommitted for review.

## 2026-11-20 — Coordinator DAW path, Increment 6: review fixes (Claude Code)
- **Findings (Codex) and fixes, with regressions written first:**
  1. **Operator recovery could restore over a committed acceptance.**
     - **Fix:** accepted executions are excluded from restoration options and refused again at execution.
     - **Regression:** a post-commit crash leads to no restoration dispatch.
  2. **Confirmed and off-target orphans were invisible.**
     - **Fix:** a read-only `apply_roots` port method lists every root that may have written; roots recorded by any run store are explained; an unreadable store refuses orphan analysis.
     - **Regressions:** one per state, plus explained-root and fail-closed tests.
- **ADR-040** (Proposed) is revised in place.
- **Checks:**
  - **Mutation probes:** five new, all caught.
  - **Full suite:** 6,356 passed, 4 skipped.
  - **Focused suites:** 2,083 passed.
  - **Remaining checks:** clean.
- **Status unchanged:** operator tooling ready; autonomous runs unavailable.
- Uncommitted, together with the earlier requirements update.

## 2026-11-20 — R0 P1 method draft (Codex)
- The owner approved the staged diagnosis/provider/composition plan and authorized drafting R0; no implementation was authorized by this documentation step.
- New specification: `docs/superpowers/specs/2026-11-20-p1-diagnosis-method.md`.
- Defines mono 44.1 kHz PCM_16 inputs, ordered directions, declared alignment provenance, fixed initial support, quiet-floor treatment, scalar summaries and a limited candidate-rule form.
- Proposed first frequency-specific diagnosis excludes model band 0 because its reproduced mapping includes high-frequency bins; all bands remain descriptive evidence.
- Numerical deadbands, low-energy qualification and sufficiency thresholds remain blocked pending a registered development calibration; no values or results were fabricated.
- A read-only builder check led to an explicit temporal-persistence scalar and separate support preparation before immutable run construction. Preparation cost is recorded separately; there is no existing counted analysis budget.
- Source provenance: reused the existing thesis equation trace; a fresh readable thesis PDF was unavailable through the browser. The withdrawn related arXiv submission is not used as validation.
- Planning checks only: documentation whitespace and scope. No implementation tests, experiments, provider calls, installs or live FL Studio actions.
- The staged plan is marked owner-approved; R0 remains a proposed scientific specification, uncommitted for review.

## 2026-11-20 — R1 P1 descriptive directional measurements (Claude Code)
- **Scope:** implements the R1 handoff (`docs/superpowers/plans/2026-11-20-p1-r1-claude-handoff.md`) against the R0 method specification. Descriptive measurements and support preparation only; no calibration value, qualified support S0, diagnosis, provider call, coordinator wiring, CLI change, install or live FL Studio action.
- **New code:**
  - `core/records/masking_measurement.py`: the ordered pair, alignment provenance, band region (bands 1-20; band 0 refused), preparation request and job, prepared geometric support with recomputed digest, preparation timing, prepared plan and measurement plan. Qualification is only `UNCALIBRATED` and the support kind only `GEOMETRIC`, so no qualified plan can be constructed.
  - `adapters/dsp_analysis/masking_preparation.py`: verified reads, complete-window geometry and a canonical, content-addressed manifest written atomically. Reload refuses missing, altered, non-canonical, unsupported-schema or self-inconsistent manifests and never regenerates support. Cancellation and time are checked before each read; no budget is charged.
  - `adapters/dsp_analysis/directional_analysis.py`: whole-clip front end from call 0, the reviewed margin kernel and Q from the qthr table through the existing band mapping.
    - `p1.raw.*@1` summaries have denominator |U|; the qualified `p1.*@1` IDs are always `Unavailable` (uncalibrated policy).
    - Raw evidence (all calls, all 21 bands, null for undefined margins, silence and quiet-floor flags) is persisted before success.
  - `adapters/dsp_analysis/analysis_router.py`: dispatch by declared analyzer identity with no relabeling. The merged response is validated against the original request, with no partial success.
- **Architecture:** `wav_input.read_dist10_member` (dated note in ADR-029, Proposed) lets the new modules read without any new `audio_io` edge. Inventories are updated in `test_core_records.py` and `test_adapters.py`. No new ADR: no new architecture decision beyond that note.
- **Evidence:**
  - Q equals probe B `thm_quiet` exactly.
  - The quiet-floor flags equal probe B's `thm == thm_quiet`.
  - Capture-replay arithmetic agrees to below 1e-9 dB.
  - The unchanged `compare_band_margins.py` reports a largest full-chain margin difference of 5.552e-03 dB with no sign change. This is a finite-corpus observation, not a tolerance.
- **Proposed deviations** are recorded in the specification's new R1 section:
  - preparation computes U without DSP;
  - integral boundaries are equality with the declared frame time;
  - "known" alignment means a configured set of documented methods;
  - quiet-floor comparison is exact equality;
  - evidence is linked by observation ID in memory, and durable linkage is left to R5.
- **Checks:**
  - **Focused tests** (`-W error`): 203 passed across the five R1 test files, and 264 with the level-analyzer tests added.
  - **Architecture:** 261 passed.
  - **Full suite:** 6,507 passed, 4 skipped.
  - **Remaining checks:** the fixture verifier, ruff check and format, `uv lock --check`, `git diff --check` and CLI help are all clean.
  - **Mutation probes:** 18 of 19 caught. The survivor (`k >= 2` lower bound removed) is equivalent, because full-window containment with start >= 0 already implies `k >= 2`. Every file was restored byte-identically.
- Uncommitted for Codex review.

## 2026-11-20 — R1 P1 measurements: review fixes (Claude Code)
- **Findings (Codex, P2) and fixes, with regressions written first:**
  1. **The specification identity was not bound to the prepared support.**
     - **Fix:** `bound_specification` places the prepared-plan digest in the specification version, and `MaskingMeasurementPlan` refuses an unbound specification or one bound to another digest.
  2. **The router validated only the merged response.**
     - **Fix:** each subresponse is validated against its subrequest first. An invalid one is an `INVALID_RESPONSE` attributed to that analyzer, and later analyzers are not called.
  3. **Preparation did not check cancellation or the time limit at completion.**
     - **Fix:** the completion reading is checked like the per-read checks, and nothing is written on failure.
- **Not addressed:** the fourth P2 finding was not visible in the review summary.
- **Checks:**
  - **Full suite:** 6,515 passed, 4 skipped.
  - **Architecture:** 261 passed.
  - **Mutation probes:** 21 of 22 caught. The survivor is the known equivalent mutant (`k >= 2` bound), and every file was restored byte-identically.
  - **Remaining checks:** ruff check and format are clean.
- Uncommitted for review.

## 2026-11-22 — R1 P1 measurements: fourth review fix (Claude Code)
- **Finding (Codex, P2):** preparation could save and report success for a manifest that `load_prepared_plan` then rejects as too large.
- **Fix:** the plan is encoded once, and a payload longer than `MAX_MANIFEST_BYTES` returns `UNAVAILABLE` (not retryable) before anything is written.
- **Regressions, written first:**
  - an oversized preparation fails and leaves the store empty;
  - the inclusive boundary: exactly the limit succeeds and reloads, one byte less fails, and the loader agrees at the boundary;
  - every successful preparation in the tests now reloads under the active limit.
- **Checks:**
  - **Full suite:** 6,517 passed, 4 skipped.
  - **Architecture:** 261 passed.
  - **Mutation probes:** 23 of 24 caught. The two new probes are caught; the known equivalent `k >= 2` mutant survives. Every file was restored byte-identically.
  - **Remaining checks:** ruff check and format, `uv lock --check` and `git diff --check` are clean.
- Uncommitted for review.

## 2026-11-22 — Proposed P1 calibration registration (Codex)
- Owner authorized using the calibration handoff to draft the protocol; documentation only.
- New: `docs/superpowers/specs/2026-11-22-p1-calibration-registration.md`, revision 1, Proposed, pinned to R1 commit `0242c99dba54abcb59398833cf74b16c0b2fd0e6`.
- Separates numerical reproduction, quantization qualification, development rule selection and later held-out evaluation. Proposes 36 qualification-gate pairs and 18 sufficiency-rule configurations with fixed caps, score, tie rule, stopping and a no-policy outcome. Values are proposals, not calibration results.
- Documents corpus gaps: the existing trap pilot is stereo/already development, source-sample rights are not established by its reports, and six development/nine held-out projects remain planning targets without verified manifests. No dataset rows or rights conclusions were invented.
- Proposes three deciding listeners for a six-project, two-source development pilot; annotation and reference data remain outside runtime roots. Protocol, execution and policy-freeze approvals are separate.
- Read-only builder review resolved waveform-recipe, musical-domain confirmation and panel-voting ambiguities. Self-review distinguished penalized selection rates from actual diagnoses and future generated-input hashes from preregistered recipes.
- Checks: local document links, whitespace and declared search/item counts; source check of the primary publisher abstract. Thesis-page verification remains blocked. No audio loaded, generated or auditioned; no numerical experiment, model/DAW call, code/test change, install or commit.
- Left uncommitted for scientific/Codex review; no registration lock, calibrated threshold or diagnosis readiness is claimed.

## 2026-11-22 — Checkpoint correction 1: dataset and engineering dependencies (Codex)
- Owner clarified that the FL Studio dataset is under development as planned and asked to address the checkpoint corrections step by step.
- Corrected the overly broad implication that a finished calibration corpus must precede all further implementation. R3 packet/parser/audit and R4 provider engineering can be scheduled with labelled test fixtures; R2 mechanics may report incomplete evidence until a calibrated policy exists.
- Updated the staged plan's execution order and factual R0/R1 status. The proposed calibration protocol is revision 2 for dependency clarification only; its scientific values and workload remain unapproved.
- Dataset-dependent calibration, qualified S0, actionable diagnosis and evaluation remain gated on real evidence. No fabricated diagnoses, live-call authorization or CLI enablement is introduced.
- Documentation only; no code, tests, dataset files, experiments or live services changed. Broader workload review, remaining stale status documents and the separate offline acceptance issue are not marked resolved by this first correction.

## 2026-11-22 — Checkpoint correction 2: agent-thesis focus and feasible workload (Codex)
- Owner confirmed that correct mixing decisions and a correct system are required, with agent/tool/loop behavior as the main thesis topics, and stated that paid professional listeners are unavailable.
- Updated the staged plan with this priority and separated software correctness, mixing relevance and agent evaluation. Numerical trustworthiness and honest scientific claims remain required.
- Calibration registration revision 3 marks the assistant-proposed six-project/three-listener/36-and-18-grid study as optional and not adopted. Those counts are not prerequisites for implementation or the core contribution. The original handoff carries the superseding clarification.
- Volunteer listening may supplement a feasible study; owner assessment is producer-intent evidence, not independent perceptual validation. No paid panel or fixed panel size is assumed.
- No substitute policy/threshold, diagnosis sufficiency, scientific result or live run was approved by this scope correction. A smaller operational-policy proposal still needs explicit review.
- Documentation only; accepted requirements and ADRs, implementation, dataset and experiments are unchanged. Left uncommitted.

## 2026-11-22 — Checkpoint correction 3: stale implementation status (Codex)
- Owner authorized correcting stale status documents after the dataset-dependency and thesis-focus clarifications.
- Requirements: updated only the status cells of FR-03 through FR-13 and FR-19/FR-20. Requirement text, priority, verification criteria and traceability fields are preserved exactly; no requirement adoption or scope change. Relevant statuses remain Partial with named limitations.
- Roadmap: added a current dated checkpoint, kept the original calendar and historical M0 evidence, and distinguished live research bridge/dB trials from the unperformed live integrated agent run. No new milestone dates or completion claims were invented.
- P1 specification: corrected the no-implementation/uncommitted-review wording to the reviewed R1 commit `0242c99`; qualified S0, calibration and production diagnosis remain absent. The staged plan's old inventory is explicitly historical.
- The missing provider/diagnosis components, disabled CLI start/continue, growing FL Studio dataset and optional/unapproved extended listening study are stated consistently. Accepted ADRs and source/evaluation data are unchanged.
- Checks: status-cell-only comparison, cited test-file existence, document whitespace/local links and git diff check. Documentation only; no implementation tests or experiments rerun. Earlier independent 344-test focused review and implementer-reported full-suite checks are distinguished.
- The separately documented offline acceptance-commit exception issue remains open; this documentation correction does not fix code. Left uncommitted.

## 2026-11-22 — Checkpoint correction 5: offline acceptance-authority exceptions (Codex)
- Owner authorized proceeding to the separate offline commit-exception correction after the status-document update. The four R1 findings (checkpoint item 4) were already fixed/reviewed/committed; no R1 code was reopened.
- Wrote nine labelled coordinator regressions first: seven failed against the previous implementation, with two noncommit controls already passing. They cover exceptions before/after a real commit, failed promotion, failed recording of unknown/found/absent/refused answers, pre-dispatch failure and a found response with changed event contents.
- Fix: mark acceptance authority unknown before dispatch; preserve `ACCEPTANCE_COMMIT_UNCERTAIN` through unexpected errors; establish validated committed/found authority before fallible work; clear the marker on confirmed noncommit; verify full found-event identity. Original exception objects propagate after best-effort finalization. No speculative retry/recovery is introduced.
- Changed `core/loop/acceptance_flow.py`, `core/loop/recovery.py`, shared finalizer wording in `core/loop/coordinator.py`, and pending-effect documentation/validation wording in `core/records/coordinator_progress.py`. No record fields or enum values changed. DAW execution/recovery modules and adapters are untouched.
- Four isolated in-memory mutation probes were caught by the permanent tests; source files were not mutated by those probes. Read-only independent review found no actionable findings.
- Locked verification: 101 offline tests, 475 DAW/restart/reconciliation/architecture tests with warnings as errors; full suite 6,526 passed, 4 skipped in 113.20 s. Ruff check, format (267 files), CLI help, lock consistency and diff check passed.
- Requirements FR-10 status and the coordinator plan now record this follow-up as fixed; requirement definitions and accepted ADRs remain unchanged. Previous checkpoint entries are historical and remain intact.
- No audio/provider/FL Studio call, install, commit or push. All changes are uncommitted, alongside the preserved documentation corrections.
- Additional correction-3 follow-through during source reading: README, CLAUDE.md and the architecture overview also carried obsolete no-control-loop/M0-only summaries. Updated those current summaries and linked the owning plan/roadmap; the legacy analyze-command behavior and accepted architecture rules are unchanged. Documentation only; no further test rerun needed after these edits.

## 2026-11-22 — R3 decision packet, strict parser and exchange audit (Claude Code)
- **Scope:** implements `docs/superpowers/plans/2026-11-22-r3-decision-packet-audit-claude-handoff.md` tests-first. No provider call, SDK, network, coordinator injection, CLI enablement, DAW action or experiment. The owner's uncommitted changes are preserved and nothing is committed.
- **Records and port:** `core/records/decision_exchange.py` and `core/ports/decision_audit.py`.
  - Call key `(run_id, usage.decision_calls)`.
  - Outbound packet text and its hash are kept separate from the local binding and alias map.
  - Three append-only exchange phases bound by call, exchange ID and request fingerprint.
  - Completion categories: valid decision (with local `DecisionId`/`ActionId`), invalid response, provider failure, recording failure; no synthetic abstention.
  - `permits_dispatch` is true only for a newly recorded pending request.
- **Projection:** `adapters/decision_agent/request.py` is an explicit allowlist with schema `decision_packet@1`.
  - **Opaque aliases:** run-scoped and SHA-256-derived, stable across calls, history growth and restart.
  - **Projected:** complete criteria and guard semantics, roles with provenance (unknown kept null), protection, producer text as data, current observations and unavailable reasons, unchanged diagnosis statements, absolute application-gain coordinates (never fader values), budgets, and the complete history with historical evidence marked non-current.
  - **Withheld:** paths, IDs, names, hashes, condition-bearing references and free technical text.
  - **Size:** an oversize packet is refused, never truncated.
- **Parser:** `adapters/decision_agent/response.py` (`decision_response@1`).
  - Bounded strict UTF-8 holding exactly one JSON object; duplicate keys, extra keys, non-finite and boolean numbers are refused.
  - Exactly one `set_track_gain`; typed alias resolution refuses unknown, duplicate, wrong-kind and historical references.
  - Local bindings and identities, then `validate_decision_response`. Invalid responses are non-retryable `INVALID_RESPONSE`; a refusal is not an abstention.
- **Store:** `adapters/journal/decision_exchange.py` is a separate SQLite store per run, schema 1, append-only and fingerprinted, with symmetric byte bounds.
  - Identical replays are idempotent; conflicts are refused.
  - Commit-unknown leads to a verified reopen; a pending exchange after a child-process crash is not resent.
- **Evidence:**
  - **Tests:** 119 new, including sentinel hidden paths and labels checked in the actual outbound JSON, and exact replay of recorded identities.
  - **Architecture:** inventories and edges updated; 264 passed.
  - **Full suite:** 6,648 passed, 4 skipped.
  - **Remaining checks:** ruff check and format clean.
  - **Mutation probes:** 13 of 13 caught.
- **Limits:**
  - Fixtures are labelled contract data, not model answers.
  - Aliases are pseudonyms, not secrets.
  - Producer text is passed verbatim, so secrets placed there are not detected.
  - Subprocess-crash durability only.
  - No claim about model performance, diagnosis quality or mixing quality.

## 2026-11-22 — R3 review fixes (Claude Code)
- **Findings (Codex, four P2) and fixes, with regressions written first:**
  1. **Path leak:** observation unavailable reasons and diagnosis coverage explanations were copied verbatim.
     - **Fix:** the packet now carries structured status only, and the text is retained in the local binding's new `withheld` field.
  2. **Parser crash:** wrongly typed `type`, `reason` or `operation` values raised `TypeError`.
     - **Fix:** types are checked first, and these cases are now non-retryable `INVALID_RESPONSE`.
  3. **Binding by ID only:** the binding covered identifiers, not contents.
     - **Fix:** the parser re-projects the situation and requires an exact payload and binding match, so changed thresholds or measurements behind unchanged IDs are refused.
  4. **Foreign responses accepted:** a response from another exchange or request was accepted.
     - **Fix:** the parser takes the recorded request and checks call, exchange ID and full request fingerprint before interpretation.
- **Checks:**
  - **Decision tests:** 133 passed (warnings as errors).
  - **Architecture:** 264 passed.
  - **Full suite:** 6,662 passed, 4 skipped.
  - **Remaining checks:** ruff check and format, `uv lock --check` and `git diff --check` are clean.
  - **Mutation probes:** 19 of 19 caught, including one per fix. An initially surviving binding probe led to a binding-only regression test. Every file was restored byte-identically.
- No provider or FL Studio calls. Uncommitted for review.

## 2026-11-22 — R3 second review fix (Claude Code)
- **Finding (Codex, P2):** bounded responses could still crash JSON decoding:
  - 1,200 nested arrays in 2,478 bytes raised `RecursionError`;
  - a 5,000-digit gain in 5,523 bytes raised `ValueError`.
- **Fix, with regressions written first:**
  - Both are now non-retryable `INVALID_RESPONSE`. Only decoding errors around `json.loads` are converted.
  - A regression confirms that programming errors still propagate and that no global limit is raised.
- **Documentation:** the verbatim fields are listed as designated public content in `request.py` and the plan, with no claim of general secret or path sanitization.
- **Checks:**
  - **Decision tests:** 138 passed (warnings as errors).
  - **Architecture:** 264 passed.
  - **Full suite:** 6,667 passed, 4 skipped.
  - **Remaining checks:** ruff check and format, `uv lock --check` and `git diff --check` are clean.
  - **Mutation probes:** 21 of 21 caught, two of them new. Every file was restored byte-identically.
- No provider or FL Studio calls. Uncommitted for review.

## 2026-11-22 — R4 audited Claude provider adapter (Codex; uncommitted for review)

- Implemented the approved R4 handoff tests-first. New adapter modules: `config.py`, `prompt.py`, `transport.py`, `claude.py`; new unit suites: `test_claude_config.py`, `test_claude_transport.py`, `test_claude_decision_maker.py`. Exact architecture inventories and SDK-optional import/CLI checks are extended. Existing decision/audit/core records and coordinator code are unchanged.
- Explicit provider model/API profile, generation parameters, limits and prompt/schema versions. No default production model or credentials in configuration/audit serialization. The actual canonical JSON request body is sent unchanged through the locked SDK's public `post(content=...)` API and pinned by its request fingerprint.
- Locked Anthropic 1.13.0 / HTTPX2 transport is tested with mock HTTP. SDK retries and transport retries are disabled, redirects are not followed, proxy environment settings are not used, and final headers are allowlisted so SDK environment headers cannot override the injected key/profile. Optional agent packages were installed into the local virtual environment from the existing lockfile for these tests; no dependency/lockfile edit, system/device installation or live call occurred.
- Bodies, including HTTP error bodies, are bounded before SDK buffering. Compressed entities are refused without decoding. Exact bounded raw HTTP entity bytes/hash remain in response metadata; selected decision-text bytes remain the R3 parser body. Oversize evidence is a limit-plus-one prefix marked incomplete. These are HTTP entity bytes, not a TLS/packet capture.
- Ruling: structural envelope extraction precedes response persistence to preserve the reviewed R3 text-body contract. No decision parser or decision/action identity assignment runs before response acknowledgement. A crash during extraction can leave only the pending request; it cannot authorize resending. No core audit-schema extension was added.
- One new matching pending request is the only dispatch authorization. Response/completion acknowledgements must match the exact exchange. A completed exchange replays the stored decision/failure and identities with zero calls; changed content/configuration conflicts, and pending/response-only exchanges never resend automatically.
- Transient network/rate/server failures preserve retryability only after audit completion; provider refusal, truncation, malformed output and recording failures never become synthetic model abstention. The coordinator retains retry/budget authority; no retries, repair or model fallback occur inside `decide`.
- Red/green evidence: each new suite first failed at collection because its module did not exist. Further regressions exposed SDK environment credential override, premature decompression, a swallowed identity-source error, and incorrectly marking complete HTTP error bodies as partial; all failed before their corrections.
- Fresh whole-change review found two P2s. Seven new cases failed first: a closed/pre-capture SDK programming error was being classified as a retryable outage, and envelopes with missing/non-assistant roles could release decisions. Non-network causes now propagate as the original exception; only explicit assistant-message envelopes qualify.
- Deferred P3: an enormous integer used as a float configuration field can raise `OverflowError` instead of `ValueError`. It is refused before dispatch. No request/retry is enabled by this validation detail.
- Engineering limits: timeout bounds blocking I/O operations, with a monotonic deadline checked between chunks; no total wall-clock interrupt guarantee. Provider-compatible schema transformation is explicit and fingerprinted, while R3 remains the strict local validator. Live server/model compatibility is not established by source/mock tests, and deterministic audit replay does not guarantee identical future model output.
- Final locked checks (`uv run --locked --extra agent`): 87 new unit cases; decision + architecture suites with `-W error`: **498 passed**; full suite: **6,763 passed, 4 skipped**. All **11/11** mutation probes caught; each source restored byte-identically. Ruff check/format, CLI help, `uv lock --check` and `git diff --check` pass.
- Production diagnosis/calibration and R5 coordinator/audit-reference composition remain unimplemented. CLI start/continue remain unavailable. Dataset creation continues independently; no model performance, mixing quality or perceptual masking result is claimed. No provider or FL Studio call, original-audio change, script installation or commit.

## 2026-11-22 — R2A deterministic diagnosis readiness (Codex; uncommitted for review)

- Implemented the approved R2A handoff tests-first. New immutable records in `core/records/masking_diagnosis.py`, pure rule in `core/diagnosis/masking.py`, and standalone `ConfiguredDiagnosisSource` in `drivers/diagnosis_runtime.py`. Existing diagnosis ports, requests, DSP kernels, measurement formats, qualification enum, provider adapter and coordinator remain unchanged.
- Exact signatures: `MaskingDiagnosisJob(support, measurements)`; `MaskingDiagnosisPolicy(method, measurement_plan, jobs)`; `diagnose_masking(request, *, policy, identities) -> DiagnosisReport`; `ConfiguredDiagnosisSource(*, policy, identities).diagnose(request) -> PortResult[DiagnosisReport]`. No thresholds, qualification switch, default production policy or confidence value.
- Jobs bind the full prepared support and exact qualified metric catalogue: `p1.support_cells@1` / cells, `p1.robust_exceedance_cells@1` / cells, `p1.longest_robust_run_seconds@1` / s. Pair, interval, region/support provenance, bound specification, analyzer, declared alignment, ordered source requirements and native profile geometry must agree. Changed provenance is rejected even when the cell digest is unchanged.
- Evidence readiness is input-sensitive: source requirements resolve to exactly one current checkpoint member over all seven declared fields; neither first nor latest revision is inferred. Ordered observation artifact IDs must match the resolved subjects. Changed current IDs/hashes and retained older production revisions alone do not invalidate a compatible current member. Missing, ambiguous, mismatched, unavailable and present observations remain distinct. Unavailable has no unit; scalar units alone are checked.
- Every valid R2A report has one P1 row INCOMPLETE, unsupported P2/P3 rows UNAVAILABLE, and zero candidates, even with finite qualified-named scalars. The explanation names the uncalibrated/S0 gap and each job's readiness. No raw summary is promoted to qualified evidence, and no placeholder candidate or all-clear is emitted.
- The configured source validates the pure report against the actual request and refuses coverage IDs reused by its instance. Pure core has no I/O, arrays, producer preference, provider dependency or unrelated stage import. A small source predicate mirrors R1 because importing adapter/verification-stage logic is forbidden; parity tests pin every declared source field.
- Preparation records do not authenticate manifest bytes or PCM subtype independently, and observations do not independently establish physical alignment. Verified preparation/input remains the R1 boundary. R2B still requires approved numerical/qualification policy and a reviewed R1 extension producing genuine S0 and qualified metrics. Candidate generation, R5 composition and autonomous CLI enablement remain pending.
- Red/green evidence: each new suite first failed at collection because its production module/stage did not exist. A test-builder typo used `sha256` instead of the existing artifact `content_hash`; corrected in the test helper without changing production contracts. The configuration, pure rule and wrapper then passed their intended tests.
- Tests include real R1 preparation, directional/level analyzers and router over temporary native mono 44.1 kHz PCM_16 WAVs, both silence and nonzero, in both directions. Signals and finite-scalar fixtures are unit-test inputs, not calibration/evaluation data or detector performance evidence.
- Fresh read-only whole-change review found no actionable correctness or minor findings; it did not independently rerun tests. No additional scientific thresholds, listener requirements or dataset workload were adopted.
- Verification (`uv run --locked --extra agent`): **68 new unit tests**; final focused unit + architecture suites with `-W error`: **344 passed**; final full suite: **6,834 passed, 4 skipped**. **14/14 mutation probes caught**, including raw substitution, digest-only support matching, direction/profile/geometry/settings omissions, current-source/ID omissions, first-match ambiguity, finite-scalar qualification, placeholder candidate, wrapper validation and reused IDs. Each file was restored byte-identically; the restored source passed the final suites. Ruff check/format, CLI help, `uv lock --check` and `git diff --check` pass.
- Documentation marks R2A readiness only, not full R2 or a scientifically qualified detector. No provider/FL Studio call, original-audio edit, installation, coordinator/CLI wiring or commit. Existing feature workspace retained for owner review; scratch verification logs are locally ignored.

## 2026-11-22 — HT01 development readiness inventory (Codex; uncommitted)

- Read the owner-specified pre-extension HT01 README/manifest, latest pasted owner context and thesis source-of-truth DOCX without editing them. The latest instruction explicitly requests decoded levels/comparisons and confirms Minimal House, 124 BPM, development/calibration allocation, corrected bass-up history, ducking-off extension and informal listening. Producer statements remain separate from measured facts and unknown settings. No extra recovery render requested.
- New report: `docs/research/ht01-development-readiness.md`. Private evidence is under `C:/uni/Bachelor-Thesis/test/ht01-development-readiness/`: inventory, provenance, independent numerical-check JSON, byte-identical context copies and a local reproduction script. No evidence is registered as runtime/controller input.
- Inventoried **63 originals**: 51 WAVs and 12 FLPs, comprising 30 selected WAVs/5 selected projects, 18 historical WAVs/3 historical projects, 4 backup projects and 3 source samples. All selected WAVs are stereo PCM_16, 44,100 Hz, 1,365,677 frames. The reference-repeat FLP exists. Historical v001 groups have 1,707,097 frames and remain separate development history; the explicitly selected ducking-off v001 suffix does not make it an old v001 gain case.
- Recomputed every identity: **31/31 hashes in the old manifest match current artifacts**. The current corrected bass-up is selected; the overwritten earlier processing-confounded export is not an unresolved current defect. All 63 original and four source-context hashes still match after the audit/report. Original files were never written.
- Recomputed gain fits: Bass-up **+3.075623908 dB**, residual ratio **2.4967254e-8**; Kick-up **+2.954614907 dB**, **4.5307664e-9**. Other instrument stems are sample-identical to reference. Ducking-off Bass RMS **+1.260710391 dB**, gain fit **+0.699589861 dB**, residual **0.121204252**: a processing extension, not a simple gain injection or demonstrated gain-only recovery. No plugin/controller parameters were decoded from FLP.
- Reference repeat reproduces all five instrument stems exactly; Master differs by at most one PCM16 count. Master versus summed instrument stems differs by at most two counts in each selected condition; this remains descriptive, not a runtime summation assumption. Chords are exactly silent in all selected conditions. No selected sample reaches magnitude 32767/32768 or higher; true peak was not measured.
- New measured input fact: **Kick and Bass have identical L/R samples in every selected condition**; Hi Hat and Master do not. A separately reviewed exact-dual-mono-to-mono preparation task could retain int16 counts without averaging/resampling/requantization and preserve original stereo assets, with explicit provenance/current-state binding. No copy/conversion/profile extension was performed; R1 still rejects these stereo containers directly. No additional musical render is needed to finish dataset documentation.
- Source evidence: Kick CC0 label visible via retrieved Freesound page (tool labels crawl six months old); Clap/Cymbal CC0 remain producer-confirmed with independent retrieval unavailable. Correct cymbal account is jsa.dj. Download dates/archived pages and complete render/fader/controller settings remain unknown, not invented. This is provenance reporting, not a rights warranty.
- Two complete inventory runs gave identical JSON SHA-256 **783adb405ae2bbf97b05648bcfd410cf000e7166877699e7b97b462f256b1b3e**. Independent integer-square-sum RMS checks over all 30 selected WAVs agree within **3.55e-15 dB**. Report gain/RMS/peak fields were checked against the JSON. No new product behavior, so no product full-suite rerun is claimed for this audit; the uncommitted R2A work is preserved.
- No provider/FL Studio call, raw-audio upload, new WAV, original edit, threshold fitting, calibration, qualified diagnosis, R2B/R5 activation or commit. References, injection facts and listening labels remain private development/evaluation material, not a runtime success oracle. Optional large-corpus/listener/grid registration stays unadopted.

## 2026-11-22 — Exact dual-mono extension planned; existing boundary preferred (Codex)

- Owner clarified the architectural requirement: extend the existing component for the same responsibility, prefer clean structure and avoid overbuilding. Recorded in engineering conventions. This supersedes the D1 suggestion of a separate adapter/derived analysis WAVs; the D1 measured inventory remains unchanged.
- Plan: `docs/superpowers/plans/2026-11-22-exact-dual-mono-input-extension.md`. Modify existing WAV/preparation/analyzer/R2A checks; preserve original stereo metadata/hash and pass unchanged one-channel int16 counts to DSP only when the entire two-channel input is exactly equal. No copied audio or new adapter/port/record hierarchy.
- Compatibility proposal uses the existing profile field: keep native-mono v1 strict; add one explicit v2 profile for mono/exact dual mono, with reader opt-in derived from that persisted value. Canonical DSP geometry/digests remain unchanged; the full prepared profile/manifest/specification identity distinguishes admission. Old manifest format/bytes and legacy evidence stay valid; extended evidence records source/analysis channel counts and mapping explicitly.
- Fresh read-only builder check found no blocker. Added explicit frame-and-channel shape agreement, pre-read analyzer admission, and checks of every R2A definition's source channels. Current-file verification cannot be replaced by a baseline equality assertion.
- Planning only: no implementation, input conversion, source/audio edit, HT01 analysis, provider/FL call or commit. No qualification, calibrated thresholds or scientific claim adopted. Existing R2A/D1 uncommitted work preserved.


## 2026-11-22 — Exact dual-mono extension of the existing P1 input boundary (uncommitted)

- Implemented the approved extension tests-first in the existing WAV boundary, preparation, directional analyzer and R2A metadata gate. The owner chose extending existing responsibilities; this supersedes the earlier separate-adapter/derived-mono-WAV suggestion. No new adapter, port, package, public record hierarchy or audio copy.
- `pcm16_counts`, `read_dist10_pcm16` and `read_dist10_member` add keyword-only `allow_exact_dual_mono: bool = False`. Default mono behavior remains strict. Opt-in accepts mono or exactly equal two-channel 44,100 Hz PCM_16 only. Whole decoded shape, both channels' range/integrality and exact full-clip equality are checked before channel 0 selection, including samples outside a selected interval. Original verified artifact/hash/channel metadata and actual two-channel read limits are retained. Empty decoded arrays remain supported; empty WAVs retain the shared verifier's refusal.
- The existing prepared-profile field admits `p1.dist10_mono_pcm16_44100@2`; preparation/analysis derive opt-in from it. Manifest schema/layout and old v1 bytes are unchanged. The canonical mono support-cell digest stays under v1; the full prepared digest and bound specification distinguish ingress. V1 analyzer and R2A definitions reject stereo before reading. A current unequal source is refused even after successful baseline preparation.
- V2 raw evidence is schema 2, retaining original source count/hash, analysis count 1, fixed mapping (`mono_identity@1` or `exact_dual_mono_first_channel@1`), actual ingress profile and canonical analysis profile. Legacy evidence is byte-identical to its pre-change fixture. Two checked-in pre-change golden fixtures pin legacy manifest and evidence identities. The numerical kernels, metric IDs, call order/eligibility/history and exact-silence rules are unchanged.
- Tests: 53 additional cases relative to the preserved R2A baseline. Final focused suites with warnings as errors: 610 passed. Full suite: 6,887 passed, 4 skipped. DSP fixture verifier, Ruff check/format, CLI help, lock consistency and diff checks pass. Twelve faithful mutations (tolerance, right-channel range/integrality, partial comparison, skipped current equality, false source metadata, undercharged stereo, loosened default, missing legacy gates, ignored preparation profile, changed legacy evidence) were all caught; every edited source restored byte-identically. Fresh read-only final review found no functional findings.
- One feature integration test module reuses the existing World helper, with no second fixture framework. Existing R2A/D1/conventions work is preserved. Front-end contract, P1 method, architecture overview and still-Proposed ADR-029 are updated in place.
- No project media was read or converted, no HT01 analysis, provider/FL call, installation or commit. Genuinely different stereo (including HT01 Hat/Master) stays unsupported by P1. R2A remains INCOMPLETE with zero candidates and qualified metrics unavailable; this extension does not establish calibration, perceptual masking or audible improvement.


## 2026-11-22 — Owner-authorized HT01 descriptive Kick/Bass run

- Ran existing profile-v2 preparer, analyzer/router and reviewed kernels on the five audited conditions in both directions. Whole exported file-relative interval, bands 1–20, 2,371 complete-history calls with 2,369 eligible calls / 47,380 support cells. No new product behavior, audio copies, activity gate, deadband, qualification values, candidate or agent run.
- Two runs agree exactly in numerical/semantic content excluding fresh timestamps and UUID observation IDs; raw evidence is not byte-identical. Reference-repeat numerical grids match reference exactly in both directions. Independent scalar arithmetic differs by at most 2.842171e-14 dB and confirms stored raw summaries/geometry/flags. All 63 D1 original hashes agree before/after each run. Ten raw evidence files per run and five verified manifests are retained privately in `test/ht01-p1-descriptive`; actual source/script/settings/evidence hashes are recorded.
- Main limitation: reference target-silent cells account for 72.1% of positive Bass→Kick cells and 87.7% in reverse. Quiet-floor cells are also frequent. Bass→Kick whole-support median is identical across conditions, so it is not a sufficient diagnosis or acceptance statistic. Descriptive responses do not establish audibility, calibrated risk or a correct action.
- New report: `docs/research/ht01-p1-descriptive-measurements.md`; appended D1 status note supersedes its historical mono-copy proposal/current-profile gap. Original audit findings remain unchanged. No provider/FL call, installation, audio output, software-suite rerun or commit. R2A remains INCOMPLETE; R2B and R5 remain gated.


## 2026-11-22 — Minimum P1 qualification proposal, documentation only

- Owner agreed to the next qualification-policy step after the HT01 descriptive run. Wrote `docs/research/p1-minimum-qualification-proposal.md`, extending accepted P1 sections 3–8 and retaining the agent/tool/feedback thesis focus. No new code, thresholds, qualified support, measurements or experiments.
- Proposed initial hard exclusions: outside fixed geometry/bands, exact-silent windows, no elevation above quiet; missing invalid prerequisites remain unavailable and overlapping reasons stay explicit. Nonzero alone is insufficient. Low-energy gates, quiet-elevation allowance, margin deadband and sufficiency values stay unset pending a small predeclared numerical-control recipe and results.
- Fixed initial support comes from the actual runtime starting mix, never a clean reference. Candidate assessment keeps exact cell identity/denominator; target muting or an untested low-energy regime makes comparison unavailable. A quiet/silent masker reduction needs a separately verified control, not cell deletion.
- Flagged existing evidence gap: qualification needs masker energy E_A, already returned by the front end but not stored in one-direction raw evidence. Later implementation must retain that value with provenance; no reverse-job dependency, new DSP or adapter is proposed.
- The optional six-project/three-listener/grids remain unadopted. No numeric value from prior descriptive errors or noise groups is activated. Recommended next deliverable is a small reviewed control recipe; control generation, policy activation, R2B and R5 are not authorized by this note. Existing uncommitted work preserved; no FL/provider call, installation or commit.


## 2026-11-22 — Structural qualification approved; small control plan proposed

- Owner approved the minimum qualification structure and preparation of a small numerical-control plan. Updated the proposal status without approving numerical values or activation.
- Wrote `docs/superpowers/plans/2026-11-22-p1-small-numerical-controls.md`: reuse existing independent captures; fixed sustained/decay PCM16 perturbations (120 direction-cases), zero/tail-zero controls (10), bounded near-zero search (at most 68), plus existing boundary checks. New control amplitudes/phases/rounding/search are proposed explicitly; no inputs/hashes/results generated.
- Plan keeps independent reference reproduction separate from internal sensitivity, fixes source roles and stopping/resource guards, preserves startup/history and exact-zero metadata, and uses only existing DSP plus at most one bounded research script/tests. It does not adopt the optional music/listener/grid study or a production threshold. No new adapter, agent wiring, corpus requirement, provider/FL call, install or commit.
- Current step is documentation only, with links/status/count/whitespace checks. Implementation, recipe execution and policy activation remain separate gates. Existing uncommitted code and media unchanged.


## 2026-11-22 — Small P1 numerical checker implemented, registered run pending

- Owner approved the finite numerical-control recipe for tests-first implementation. Added only `scripts/research/check_p1_numerical_controls.py` and `tests/unit/test_p1_numerical_controls.py`; existing production source hashes match the pre-task snapshot. All earlier uncommitted R2A/D1/dual-mono/report work is preserved.
- `prepare` freezes exact little-endian count bytes, recipe/source/environment fingerprints and boundary configuration. `run` verifies all prepared files before DSP, stores shared full-call/full-band source grids, separate captured-reference E/T/dB-margin residuals and internal sensitivity cases, pending boundary input hashes before calculation, original-count silence and fixed nominal diagnostic C0. C0 is explicitly not qualified support. The noise evidence includes per-bin, all-513-bin partition and band references. No new adapter, port, domain record, qualification value or coordinator wiring.
- Resource guards bound input/output bytes and time/cancellation; a pending completion file is published only after final checks. One registered run and one repeat are allowed; numerical file hashes are verified before claiming reproduction. Failures keep incomplete evidence and cannot publish success. Existing fixture comparison/verifier and tested noise-reference functions are reused; new controls never acquire an independent-reference label.
- Tests first: missing checker RED, then 11 missing comparison cases RED; three reproduced guard gaps (prepare cancellation, metadata flag and completion publication) and two additional evidence cases (dB residual units and noise-array provenance) were fixed with regressions. Final focused suite: 34 passed with warnings as errors. Full locked suite after restored mutations: 6,921 passed, 4 skipped. Ruff check/format, fixture verifier, research/product CLI help, lock and diff checks pass.
- Ten faithful mutations are caught; every file restored byte-identically. Three initially survived weak assertions around changed perturbation bytes, actual reversed values and persisted C0; strengthened permanent tests now catch them. One fresh read-only final review found no actionable defects. No equivalent survivor is claimed as caught.
- Unit tests use temporary numerical data, existing numerical captures and explicitly labelled reduced end-to-end injections; there is no CLI subset/test mode. The private registered study directory does not exist. Task 3 remains unapproved/unexecuted; no study result, threshold, qualified S0, positive diagnosis, HT01 reanalysis, provider/FL call, installation or commit. The updated plan records implementation status and the separate execution gate.


## 2026-11-22 — Authorized small P1 numerical controls completed twice

- Owner authorized the registered run following implementation. Prepared the frozen exact-count manifest `ee4040658de096e0f5661c3ad58a543d34a9e5544c6c1179b6407b06041c0761`, then ran once and repeated once. All 198 new direction-cases were exercised; all 338 numerical-file hashes per run match exactly and were independently rehashed afterward. Process elapsed times 4.657 s / 16.109 s, recorded output 8,993,975 bytes per run; no memory or statistical performance claim.
- Existing independent reference data: 92 calls / nine sources, 1,460 eligible supported E/T rows, 1,600 eligible supported directional rows. Largest relative E/T residuals 0.001279350428 / 0.001051880645; largest margin difference remains 0.005552104558 dB with no sign change. These are the old capture domain, not a new general tolerance.
- New controls are internal sensitivity evidence: 96 perturbed direction-cases × 200 geometric cells = 19,200 dependent comparisons. Maximum absolute M change 18.997459625 dB in a weak masker band near the diagnostic noise reference; 167 signs changed. This is changed-input sensitivity, not a 19 dB backend error or audible effect. Exact-zero controls preserve 200 C0 cells despite target/masker muting; all margins remain finite, so original silence flags matter.
- Both bounded boundary searches reached adjacent amplitudes 4127/4128 at call 6/band 6; nearest absolute M 0.000577645 / 0.000506329 dB. No independent captures for these new inputs, so neither their signs nor the old maximum defines a robust boundary or qualification value.
- New `docs/research/p1-small-numerical-controls-results.md`; full raw grids, intent/transcripts, manifests, results and verification retained under `test/p1-small-numerical-controls/`. Marked Task 3 completed and appended the later execution status; earlier implementation-only records remain historical. Recommended next review is a bounded independent capture plan for existing frozen controls, with no new music or adapter.
- No threshold, qualified S0, positive diagnosis, R2B/R5 activation, HT01 analysis, provider/FL call, install or commit. Source/capture hashes still match the frozen fingerprint; no music read or modified. No software-suite rerun claimed for this data-only task.


## 2026-11-23 — Selected P1 independent C captures and comparison

- Continued owner-authorized comparison: froze 10 pairs / 20 directions before C capture (four boundary endpoint pairs, nominal/perturbed pair behind the global sustained maximum, and each decay's nominal/maximum pair). Outcome-informed development selection, not blind/held-out or representative validation of all 198 cases. Selection SHA-256 `e2a140a564a58c32fb60f557ad25c11b70432152b9af98bb69805e1dfb926f83`; no new signal generation or selection after C results.
- Found and verified original local Probe H binary (`cffe8ec22a74d886c19143c83ba1ef7550177d10347f9180c31bad30cc2ffb24`) and pinned GCC image. Started existing Docker Desktop (left running); no pull, download or install. Two offline capture sets, each sentinel then selected phase; read-only backend/input mounts, no network, one CPU / 512 MiB. Both exactly reproduce all old base fields on 92 sentinel calls. All phase outputs repeat byte-identically.
- Preserved first sentinel output through two wrapper-check corrections: original documented stdout status-line filter was initially missing, and stored source-text table annotations were initially compared as though C emitted them. Exact actual table arrays/base fields then pass; no source, tolerance, control selection or C output changed and selected capture had not started. Errata and wrapper versions retained privately.
- Frozen Python margin arrays are exactly recovered by the reviewed cancellation-safe kernel; the same kernel computes margins from C arrays. 11 selected source streams (two old anchors), 132 source calls, 2,772 source call-band rows per E/T, 5,040 directional rows / 4,000 supported cells. Mapping/metadata checks pass. New max absolute M disagreement 0.006586305084 dB, no supported sign disagreements; sampled near-zero points differ by at most 3.76e-7 dB. Finite maxima are not universal tolerances.
- C reproduces the previously largest changed-input effect: +18.997980612 dB versus Python +18.997459625 dB. Across 1,200 selected nominal/perturbed supported comparisons both identify 11 input-driven sign changes, with no classification disagreement. This is model/input sensitivity, not a 19 dB backend error or audible defect.
- Report: `docs/research/p1-independent-reference-results.md`; raw commands/captures, frozen sources/selection, per-cell residuals, scalar cross-check and primary reviewed-kernel evidence retained in `test/p1-independent-capture/`. All original numerical input/source/capture fingerprints are unchanged. No product code/tests changed or suite rerun claimed; no music read/mounted, provider/FL call, installation or commit.
- Data support drafting a limited experimental qualification proposal, not activating its values. No energy-domain gate, numerical allowance, evidence-sufficiency value, qualified S0, R2B or R5 enabled. The prior result report gets an appended follow-up link; original findings remain.


## 2026-11-23 — Experimental qualification pilot and feasible evaluation proposed

- Owner requested the small policy proposal and asked whether more dataset creation would improve scientific foundation. Wrote `docs/research/p1-experimental-policy-pilot.md`, documentation only, with one explicit unapproved numerical candidate: both band energies ≥40 dB over diagnostic noise; quiet elevation ≥0.02 dB; robust M>0.02 dB; minimum 100 frozen cells; ≥25% robust fraction; four-call persistence. These are proposed engineering/operational choices, not calibrated/literature auditory thresholds or owner-approved values. No candidate was evaluated, selected or activated.
- Proposed a single read-only test against all frozen numerical controls before any production qualification. Report empty/insufficient domain, per-band coverage and in-screen sensitivity; do not lower gates or enlarge the deadband until HT01 preference wins. Backend error, quantization sensitivity, sufficient evidence and correction acceptance remain separate. No proof of an energy domain is inferred from a written gate.
- Scientific priorities: independent projects and frozen split/configuration; fair no-action/deterministic/one-pass/iterative comparisons; recorded actual calls/guards/recovery/feedback and cost; non-circular listening/goal assessment with transparent limitations. Preserve HT01 and inspected trap material as development; propose one new reserved independent project, optional another if feasible. No mandatory 6/9-project corpus or paid/expert listener panel. One held-out project remains a case study, not broad generalization.
- Consulted AES Hafezi/Reiss primary publication for objective/perceived-masking limitations and ITU subjective-test guidance; none supplies the proposed cutoffs or validates a small preference test. Linked primary sources in the proposal. Added a clearly proposed feasible-pilot note to the existing dataset plan; no requirement or split status changed.
- No code, measurements, controls, music, provider/FL calls, installed software or commits in this step. Existing uncommitted work preserved; R2A remains INCOMPLETE and R2B/R5 gated. Proposal/document link and whitespace checks only, no software-suite rerun claimed.


## 2026-11-23 — Current-value engineering direction, pilot and writing handoff

- Owner requested proceeding with the current thresholds to build the system despite uncertain mixing suitability, and asked whether completed work is ready for thesis reporting in another chat. Recorded this as provisional engineering direction, not scientific calibration or blanket live-run authority.
- Evaluated the single unchanged candidate on all frozen numerical cases: 198 direction-case rows and 94 declared initial support rows. Initial sizes are 0/2/40; none reaches 100 cells, so no hypothetical candidate. Most empty cells and sparse band coverage preclude claiming the gate validated merely because no retained perturbation event exceeds the allowance. Short-control insufficiency does not prove the same result on long music. No parameter search, relaxation, new DSP or music analysis.
- Private pilot preserves the initial configuration and a corrected-reader freeze. One field-name error (`nominal` versus actual `nominal_id`) stopped before the first policy score; original script/config and reader correction retained. No numeric setting/data selection changed. Report: `docs/research/p1-current-policy-pilot-results.md`.
- Appended the minimal engineering continuation to the existing diagnosis/decision plan: explicit experimental fixed support/metric identity, real deterministic experimental candidates when sufficient evidence exists, and audited existing-coordinator composition. Legacy evidence/qualified meanings, no-fabricated-diagnosis rule, budgets/recovery/hidden references and separate live/model authorization stay intact. No core/adapter implementation changed in this step; exact new contracts remain the next reviewable code-design slice.
- Created `docs/research/thesis-writing-handoff.md` for a separate writing chat: architecture/method/implementation and engineering results are draftable now; final agent comparisons, generalization and musical conclusions are pending. Summarize selected results in main text, retain exhaustive traces/hashes/test history in appendices. No final thesis manuscript or new chat was created.
- No new dataset collection, policy activation, provider/FL call, installation or commit. Existing uncommitted source work preserved. Documentation links/counts and diff checks are the relevant checks; no product-suite rerun claimed for a read-only pilot/documentation step.


## 2026-11-23 — Experimental fixed-support measurement implemented (uncommitted)

Owner-authorized engineering continuation with current explicit experimental parameters unchanged. Added optional policy/frozen-support records in the existing measurement module, baseline full-clip screening and canonical schema2 persistence in preparation, and separate p1.experimental.*@1 current measurements over exactly the persisted cells in the existing analyzer. Kept qualification uncalibrated and geometric U unchanged. Insufficient support and unusable current evidence remain unavailable; the exactly silent masker at exact Q has its stated exception. No positive diagnosis, provider call, loop composition, installation or live FL action.

Promoted the reviewed noise/quiet helpers to preparation and retained compatible research imports. A golden captured from the pre-change helper pins all numerical noise values including Nyquist. Native-mono legacy manifest/evidence bytes remain pinned. Experimental schema3 evidence records E_A, policy/noise/baseline/current identities and current flags. No historical study outputs or original audio were regenerated or edited.

One fresh read-only final review found distinct current artifacts could alias under the same pair/time, and inclusive screen thresholds could misclassify boundary floats. Tests failed first; grouping now includes both artifact IDs and comparisons use power thresholds, including quiet-elevation neighbors. A further zero-allowance test pins initial exact-Q exclusion. Twelve faithful mutation probes were all caught and each file restored byte-identically. Only the three planned production source files differ from the task-start source hashes; prior uncommitted work is preserved.

Checks: 43 experimental tests; full suite 6,964 passed, 4 skipped. Fixture verifier, repository lint, source/test/wrapper formatting, CLI help and dependency lock checks pass. These are implementation/numerical-contract results on disposable signals, not scientific calibration or musical quality evidence. Deterministic experimental diagnosis and existing-loop composition remain later increments.

Final restored-source focused check: 511 passed with warnings treated as errors; git diff --check is clean.

## 2026-11-23 — Experimental fixed-support diagnosis (Claude Code)
- **Start:** HEAD `62133c3`. The tree was clean apart from the untracked handoff `2026-11-23-experimental-masking-diagnosis-handoff.md`, which is preserved.
- **Scope:** extends the existing records (`masking_diagnosis`), pure rule (`core.diagnosis.masking`) and configured source (`drivers.diagnosis_runtime`). No new adapter, port or coordinator stage; no provider, FL Studio, CLI or dataset work.
- **Thresholds:** unchanged owner-approved development values, read only from the plan's `ExperimentalMaskingPolicy`. Labelled boundary configurations are used only in tests.
- **Rule:**
  - exact source and selector binding;
  - integral and consistent counts, with the run reconstructed exactly on the 576/44100 grid and bounded by the robust count and the frozen cells' longest same-band run;
  - minimum frozen support, otherwise INCOMPLETE;
  - one uncalibrated candidate iff robust/frozen >= 0.25 and run >= 4 calls, both inclusive.
  - The ordinary positive fraction is never used.
- **Method identity:** `p1.experimental.diagnosis@1+prepared.sha256.<manifest digest>`.
- **Tests, written first:**
  - The new rule and record tests and the runtime tests were red before implementation.
  - The legacy readiness suites stayed green throughout.
  - The engineering-integration test uses real preparation and the analyzer on disposable numerical WAVs with the current values. It finds a candidate, matching the independently recomputed predicate; a labelled small-support configuration gives INCOMPLETE. This is not validation data.
  - The fixtures' run durations initially used `k * (576/44100)`, which is not bit-identical to the analyzer's `k * 576 / 44100`; the exact check correctly refused them. The fixtures now use the analyzer's expression.
- **Checks:**
  - **Full suite** (`uv run --locked --extra agent pytest -q`): 7,025 passed, 4 skipped.
  - **Architecture:** 276 passed.
  - **Remaining checks:** ruff check and format, CLI help, `uv lock --check` and `git diff --check` are clean.
  - **Mutation probes:** 11 of 11 caught. They cover positive count substituted for robust count, `>=` to `>` for fraction and persistence, minimum support removed, source identity skipped, specification/analyzer binding skipped, another support/policy accepted, method not bound, Unavailable treated as zero, a candidate leaked across directions, and support count not compared with the frozen cells. Every file was restored byte-identically.
- **Limits:**
  - Candidates are uncalibrated model-threshold exceedance hypotheses, not perceptual or mixing claims.
  - No scientific calibration was performed.
  - R5 composition, CLI enablement and live agent trials remain separate next work.
- Uncommitted for Codex review.

## 2026-11-23 — Experimental diagnosis review fixes (Claude Code)
- **Findings (Codex, two P2) and fixes, with regressions written first:**
  1. **Metric order changed the result:** values were read by definition position, although the records accept any order. Reversing valid definitions turned two candidates into zero, with incomplete coverage.
     - **Fix:** observations are resolved by metric identity and returned in catalogue order.
     - **Regression:** all six permutations give the same outcome.
  2. **Large durations crashed:** a valid finite duration such as `1e308` overflowed when converted to calls.
     - **Fix:** a duration beyond the frozen cells' longest same-band run is INCOMPLETE before that arithmetic, and the exact grid check still applies to every accepted value.
     - **Regression:** `1e308`, the largest float, `1e20` and 11 calls are all INCOMPLETE with no candidate.
- **Checks:**
  - **Full suite** (`--extra agent`): 7,035 passed, 4 skipped.
  - **Architecture:** 276 passed.
  - **Remaining checks:** ruff check and format, CLI help, `uv lock --check` and `git diff --check` are clean.
  - **Mutation probes:** 13 of 13 caught, two of them new. Every file was restored byte-identically.
- Uncommitted for re-review. No provider, FL Studio or coordinator changes.


## 2026-11-23 — R5 composition planned, no implementation

Owner requested planning after the experimental diagnosis review. Inspected the existing decision round, R3/R4 audit/adapter, analyzer evidence associations, durable stores, runtime/CLI and calibrated FL profile. Proposed three separately reviewable increments in docs/superpowers/plans/2026-11-23-r5-agent-composition.md: A durable observation evidence and mandatory exact provider-exchange validation before use, B real-component programmatic composition under labelled external transports, C validated operator config/start/continue. No second loop, renderer or agent framework.

The plan preserves uncalibrated current values, initial verification, native-channel guards, exact-dual-mono restrictions, acceptance/recovery authority and the hidden-reference boundary. It does not extend calibration beyond the tested FL build/title/Bass insert. New record shapes use explicit run-store schema v2 with old v1 stores refused read-only as unsupported, never migrated silently. The separate exchange store keeps its schema only if its actual record shapes remain compatible. No cross-store atomicity or live/model/musical result is claimed.

One fresh read-only builder check found no material unanswered questions for this staged design. The R5C configuration syntax is deliberately a later review gate. Only documentation changed; no implementation tests, provider/FL operations, installs or study runs. R5A implementation awaits owner approval, and R5B/C remain separate gates.

## 2026-11-23 — R5A provenance and decision-use gate implemented (Claude Code)
- **Scope:** R5A of `2026-11-23-r5-agent-composition.md`, with ADR-041 (Proposed).
  - **Implemented:**
    - durable P1 evidence references in `AnalysisResponse`, preserved by the router;
    - analyzer re-verification without DSP;
    - immutable `ProviderRunBinding` and the narrow `DecisionEvidenceSource` port with the driver verifier;
    - a coordinator gate recording matched audit evidence before use or retry;
    - continuation provenance verification;
    - run-store schema 2, with schema 1 refused and no migration.
  - **Not done:** no R5B composition, CLI activation, provider call, FL operation, install, threshold change or music study.
- **Earlier verification in this increment:**
  - The first full suite gave 7,055 passed and 4 skipped, with 2 failures from intentionally changed public-shape pins, which were then updated.
  - Extended contract checks: 177 passed.
  - Four process-crash tests passed.
- **Independent read-only review:** interrupted by a usage limit before completion. Its three reported findings were fixed, each with a regression that failed first:
  1. core checks the proof's provider, prompt and schema against the frozen binding;
  2. checkpoint observation caches must exactly equal the recorded analysis, values and alignment included;
  3. status does not claim provider-run resumability and reports `provider_evidence_unavailable`.
- **Author review:** a correctly hashed evidence file still needed semantic comparison with its manifest. Seven regressions failed first; geometry, policy, frozen cells, noise reference and baseline identities are now compared.
- **Continuation in this session:**
  - The last focused run of the five `test_r5a_*.py` files had completed (49 passed), and a rerun confirmed it.
  - A completeness pass against plan 4.1–4.4 added regressions that passed on arrival, so they record covered behaviour rather than defects: changed intent, threshold, capability or history behind unchanged IDs; a local oversized request leaving no exchange; a recording failure staying pending and unverified; the exchange schema-1 shape pin with a round trip; and continuation verification of recorded P1 evidence.
  - Fifteen faithful mutation probes were then run. Three first survived, exposing missing permanent tests:
    - core accepting a proof for a foreign input or result;
    - continuation ignoring a failed `verify_run`;
    - verification ignoring current-state source hashes and missing evidence associations.
  - Five regressions were added for those gaps; they pass on the current code, so they record behaviour rather than fix defects.
- **Final checks:**
  - **R5A tests:** 62 passed (warnings as errors).
  - **Wider focused set:** 437 passed.
  - **Architecture:** 276 passed.
  - **Full suite** (`uv run --locked --extra agent pytest -q`): 7,097 passed, 4 skipped.
  - **Mutation probes:** 15 of 15 caught, rerun after formatting; every file restored byte-identically.
  - **Remaining checks:** the fixture verifier, ruff check and format, CLI help, `uv lock --check` and `git diff --check` are clean.
- **Deviation:** unverifiable provider continuation raises `ValueError`, failing closed before admission, rather than returning a typed refusal.
- **Limits:**
  - Provenance is an adapter-checked local claim, not authentication of the remote provider.
  - There is no cross-store atomicity.
  - Only process-crash durability is tested.
- Uncommitted for Codex review.


## 2026-11-24 — Phase 1 offline gain feedback engineering verification

The task explicitly authorizes synthetic integration fixtures for engineering checks only, superseding the earlier
unit-only restriction for this narrowly scoped test. Audited revision: 32d49be5f362ca83fe5d6bdfa56720aceebf7b2f;
existing dirty R5A work preserved. Verified the DOUBLE/PCM_16 mismatch, reused the existing coordinator and real
file-backed level/render/integrity components, added an opt-in P1 ingress profile and recorded quantization
provenance. Repeated-run equality also exposed libsndfile's PEAK wall-clock timestamp; the writer now canonicalizes
that field to zero before sample-exact verification. No numerical DSP/model/provider changes or paid calls.

Engineering tests use fixed synthetic sine stems, labelled diagnosis/proposals and explicit numerical level criteria.
Real P1 descriptors are measured before and after; their numerical change is not claimed to improve masking.
Guard/target rejection, safe retained-state recovery, iteration, abstention, admission refusal, budgets and injected
render/analysis faults are exercised. Request packets and round-trippable reports retain evidence and source hashes.
An initial relevant baseline suite passed 396 tests. Broad restricted-filesystem runs exposed hard-link permission
failures, distinguished from product defects; final verification evidence accompanies the delivered run.
See the [owning architecture section](../architecture/overview.md#offline-gain-only-closed-loop-engineering-verification-2026-11-24)
for contracts, commands, fixture values and limitations. No scientific hypothesis is confirmed by this integration.

Final isolated-snapshot verification (2026-11-24): full `python -m pytest -q -p no:cacheprovider` executed with native Windows filesystem access: **7124 passed, 4 skipped**; `ruff check .`: **all checks passed**. The two hard-link failures from the restricted run pass with that access. Source/record inventories and simulated Claude/request/parser tests are included in the full suite. This is engineering evidence only.


## 2026-11-24 — System checkpoint review and next-work plan

Owner requested a review of the current work and a next-step plan. Read the actual tree/commits, R5A completion ledger, latest offline engineering changes/tests and architecture/roadmap/research records. HEAD32d49be; R5A and the newer offline profile/feedback work remain uncommitted and overlap in files. No source was changed in this review.

Fresh focused verification of all R5A tests plus float-ingress/offline-feedback cases: 89 passed with warnings as errors. The previous session's isolated native-filesystem full-suite result (7124 passed,4 skipped) is recorded above, not independently rerun here. The offline case uses real files/DSP/render/verification but labelled diagnosis/proposals. It is not the missing real diagnosis/provider composition or musical validation.

Saved docs/research/2026-11-24-system-checkpoint-and-next-steps.md and appended a roadmap status correction without changing its historical timetable or research scope. Order: stabilize/review a coherent checkpoint; R5B real-component programmatic composition; R5C operator configuration/start/continue; separately authorized eligible live development; then frozen fair agent comparisons and bounded musical assessment. Existing calibration/profile limits and current experimental thresholds remain explicit. More music is useful in parallel but is not an implementation prerequisite; no paid listener panel or new correction framework is assumed. No provider/FL operation, installation, study execution, threshold or requirement change.


## 2026-11-24 — Authorized checkpoint review before commit

Owner selected step1: review, verify and commit a coherent current checkpoint. Starting HEAD32d49be, preserving the completed R5A and later offline/float-ingress work. Shared evidence/interface files make a combined checkpoint appropriate; no attempt was made to split them into partially valid snapshots. A fresh read-only reviewer completed the combined review and reported two P2 findings, with no further blocking findings identified.

Five new regressions failed before correction: schema4 accepted missing/invalid analysis transform or count hash under a rehashed evidence file, and continuation could trust a configured analyzer's different plan despite frozen provider binding. Reopen now validates schema4 provenance metadata; continuation checks required associations against its exact frozen plan first. A prior positive test fixture was corrected from its placeholder plan to its actual measured plan. Both faithful fix-removal probes are caught; each source was restored byte-identically. The first probe script stopped before writing due to a CRLF anchor mismatch; the corrected probes use the actual line endings.

Fresh pre-fix full suite:7124 passed,4 skipped. Focused post-fix source/evidence/offline tests:52 passed with warnings as errors. Four pre-existing formatting issues and two import-order issues in new regressions were corrected. Fixture verification, dependency lock and CLI loading pass. No provider/FL call, installation, music-study execution or threshold change. Final corrected-source full-suite result follows before commit.


Final checkpoint verification after the two fixes and formatting (2026-11-24): native-filesystem `uv run --locked --extra agent python -m pytest -q -p no:cacheprovider` — **7,129 passed, 4 skipped**. `ruff check .`, `ruff format --check src tests` (307 files), fixture verifier, CLI help, dependency lock and diff checks pass. The combined R5A/offline checkpoint is authorized for commit; R5B/C remain unimplemented and live operations remain separately gated.


## 2026-11-24 — R5B real-component programmatic composition

Owner authorized continuing R5B after checkpoint5528b61. Implemented drivers.agent_runtime.DawAgentRuntime tests-first, with additive DawAgentBinding, real preparation/manifest/evidence, P1/level router, experimental diagnosis, audited Claude adapter, durable run/acceptance store, integrity inspector, FL controller/journal and existing export handoff/coordinator. Typed request factory keeps producer roles, criteria, permissions and budgets explicit; only external provider/device transports and clock/IDs are replaced in numerical integration. No new adapter, loop, dependency registry, JSON run language or musical acceptance default.

The runtime owns per-run stores/resources, refuses overwrites, closes on failure, and retains diagnostic artifacts instead of deleting/repreparing. Reopen checks exact stored local/provider settings, frozen manifest and evidence, then existing suspension classification without resend. Current checkpoint inventory supports a second accepted-state export. Credentials stay separate and tests check local physical paths remain outside public packets. The base provider record fields/run schema2/exchange schema1 remain unchanged; the additional binding uses a distinct codec tag.

Fresh read-only final review found one P2: incompatible native export timing/render metadata reached provider dispatch before later admission refusal. Four regressions failed before correction; creation now compares frame count, start, rate and render spec before external construction. No other confirmed P1/P2 was reported. Additional integration covers genuine incomplete/below-threshold abstention, initial inconclusive/satisfied gates, malformed/refused/timeout provider replies, denied action, rejected guard followed by exact recovery and revised feedback, missing evidence/manifest, local/provider configuration drift, partial-construction cleanup, intermediate acceptance/second suspension, lost apply reply and lost acceptance acknowledgement. Accepted authority is retained; unsupported nonidentical stereo candidate recovers without fold-down. These are software engineering results on synthetic files and labelled external doubles, not real-model/FL/music validation.

Eight faithful mutations are caught, each restored byte-identically. Two initially survived because tests did not isolate local MIDI-settings comparison or manifest refusal before external construction; the permanent tests now do. Fixture mistakes (missing json import, wrong content_hash field and escaped Windows path assertion) were corrected without changing production behavior. Preparation/diagnosis tests observed missing-module/import RED before implementation; the review regression observed four RED failures before its fix.

Final verification: `uv run --locked --extra agent pytest -q` — **7162 passed,4 skipped** (213.34s). Composition33 plus architecture276: **309 passed with warnings as errors**. Ruff check, format check (310 files), frozen dist10 fixture verification, CLI/daw help, dependency lock and diff checks pass. Proposed ADR-042, index, plan outcome, architecture and roadmap updated; requirement status and accepted ADRs untouched. Everything is uncommitted for review. No provider/FL call, installation, save/export operation or threshold change. CLI start/continue still refuse; R5C schema/operator activation remains next, live trials separately authorized.


## 2026-11-24 — R5C operator configuration/CLI plan (planning only)

Owner requested an R5C plan without implementation. Read the uncommitted R5B tree, the R5 plan, ADR-040/042, the CLI, the DAW runtime/commands, the codec, restart/continuation and the export handoff. Saved docs/superpowers/plans/2026-11-24-r5c-operator-cli.md (Proposed).

The plan proposes a separate allowlisted run file (schema 1) of codec-encoded core records. Every preparation-derived field (analysis specification/digest, diagnosis jobs, DAW profile, binding, limits) is absent from the file, which removes the digest cycle; a provisional request validates structure before any write. Further proposals:
- first-session confirmation repeats both fader coordinates against a fresh inspection;
- `continue` rebuilds nothing from flags and requires an export ID and an operator;
- exit codes stay 0/2/4;
- status changes are additive only.

The plan also records these findings:
- no existing environment-variable credential mechanism;
- conflicting ADR-040/H9 proposals;
- R5B preflight after preparation writes;
- untyped runtime refusals;
- no production constant for the reviewed experimental policy.

An example run file was generated in memory from unit-test fixture records with the real codec. Its values are illustrative, not thresholds or defaults.

No source code, requirement status, threshold or ADR changed. No provider or FL operation, audio change or test run took place.

Review corrections to the R5C plan (2026-11-24, planning only). These are applied in place in the plan's §5.0, §6.1, §7.1, §8, §10–§14:
1. **Outcome wording.** Keywords name the termination only. A recorded-state block is printed: DAW writes, acceptances, authoritative and verified state, and uncertainty. Exit 4 separates refusal before effects from STOPPED with effects possible, so "ABSTAINED" no longer implies that nothing was written.
2. **File safety before hashing.** The manifest builder reuses the importer's workspace, link/reparse, listing and identity checks through one new `FileExportHandoff` method, before any output file is opened.
3. **Strict, bounded run-file parsing.** It adds a size bound with a bounded read, refusals for duplicate keys, non-finite numbers and over-long integers, and a nesting pre-scan. Every refusal exits 2 before any resource is created.

D3 (level-only acceptance) is relabelled as a scope choice, not a scientific requirement or masking-improvement evidence. The reviewer recommends starting with C1 only. The example run file's measured nesting depth is 14. No source code, tests or ADRs changed.

## 2026-11-24 — R5C increment C1: run configuration, factory and pre-write check (implementation)

The owner approved C1 only. C1 was implemented tests-first (ADR-043 Proposed; plan outcome in `2026-11-24-r5c-operator-cli.md`).

**What changed:**
- `drivers.daw_runtime`:
  - `read_strict_json`: a regular unlinked file; at most 4 MiB through a bounded read; strict UTF-8 without a byte-order mark; nesting depth at most 64 by a pre-scan; no duplicate keys or non-finite numbers; integers of at most 20 digits;
  - the allowlisted schema 1 run envelope of codec records, in which derived fields cannot be declared;
  - a provisional request validated before any write;
  - the prepared request factory;
  - a pinned reviewed experimental policy and level-only declared jobs (a scope choice).
- `drivers.agent_runtime`: `RuntimeRefusal`, the pre-write `DawAgentRuntime.check`, and an explicit preflight ingress profile.
- CLI `start`/`continue` still refuse; C2–C4 are not started.

**Review fixes (two defects, regressions written first):**
1. On reopen, a missing, altered or unreadable stored preparation manifest (or one decoding to another plan) raised `PreparationStoreError` or a raw `OSError`. It is now a `RuntimeRefusal` and is never regenerated.
2. An `OSError` during `fstat` or `read` of a run file escaped unchanged. It is now `ConfigError`, with the descriptor still closed; programming errors propagate unchanged.

Five regressions failed before the fixes, for the intended reasons. One survivor of the fix-removal probes (the unreachable-by-file-damage "differs from the run" comparison) received a loader-substitution regression.

**Process note:** one full-suite run was started while mutation probes were temporarily rewriting sources. It stalled in a restart-subprocess test, was stopped and is **not** counted. Probes and the full suite were then run strictly in sequence.

**Final evidence (sources restored byte-identically, SHA-256 checked):**
- **Mutation probes:** 15 of 15 for C1 guards and 4 of 4 for the review fixes.
- **Clean full suite:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,258 passed, 4 skipped** (172.81 s). An earlier pre-fix C1 run gave 7,251 passed, 4 skipped.
- **Focused C1/R5B/CLI/architecture with `-W error`:** 425 passed. The C1 file passed alone after its final formatting-only change (96 passed).
- **Other checks:** `ruff check` and `ruff format --check` (312 files), fixture verifier, `uv lock --check`, `git diff --check` and `daw --help` pass.

No provider/FL operation, installation, audio change, threshold or requirement-status change. Everything is uncommitted pending the R5B+C1 checkpoint review.


## 2026-11-24 — Combined R5B + R5C C1 checkpoint review

Owner requested review and a combined checkpoint commit. Reviewed the composition/configuration boundary and both prior C1 fixes; no further blocking implementation finding identified. C2 specification is recorded for later review only; CLI, daw_commands and core admission are unchanged by this checkpoint, so start/continue remain unavailable. ADR-042/043 implementation-review status updated while both remain Proposed.

Independent fresh verification on the final source, run alone without mutations: `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7258 passed,4 skipped**, 197.84s. Ruff check and format (312 files), frozen fixture verification, dependency lock, daw help and diff checks pass. The earlier implementation evidence (19 C1/fix probes, byte restoration and 425 focused tests) is recorded above and was not rerun as mutation work during this review. The checkpoint includes the reviewed R5B composition, C1 configuration/factory/preflight, tests and corresponding documentation/planning artifacts; it includes no C2 implementation, live provider/FL action, script installation, threshold change or scientific-quality claim. Approved for the requested combined commit.

## 2026-11-24 — R5C increment C2: `daw start` activation (implementation)

The owner approved C2 only, from checkpoint `1e681c5`, with five clarifications. All five are recorded in plan §C2.9:
1. the run file is loaded once;
2. native-export metadata is a configuration error (exit 2);
3. numeric arguments are tested through the real parser;
4. failure reporting is protected throughout the lifecycle;
5. output is factual.

**Implementation:**
- `daw start` composes the existing `DawAgentRuntime`, in this order:
  1. arguments, the plain-decimal fader grammar, and the run ID;
  2. the tool file, then the run file, each loaded once;
  3. `ANTHROPIC_API_KEY`;
  4. no existing artifacts;
  5. the provisional request and the pre-write check;
  6. the existing `daw_start_check` on the FL journal, one fresh inspection and the exact first-session confirmation;
  7. `create`, `start` and `close`.
- `exact_fader` is extracted in `core.admission.daw`.
- The output reports the termination keyword, recorded usage, acceptances, authoritative and verified state and uncertainty. Suspensions add manual export instructions from the saved checkpoint, with the continuation command labelled as requiring C3.
- Exceptions from S6 onward are reported by type only. A cleanup failure after an outcome keeps the outcome and exits 4.
- No new loop, adapter, port, production test switch or decision-file substitute. No threshold, calibration scope, requirement status or accepted ADR changed.

**Tests:** `tests/unit/test_daw_cli_start.py` (55 tests) runs through `main`. Only the MIDI transport (the simulated FL host behind the reviewed v2 device script) and the provider transport (labelled replies) are replaced; real preparation, measurement, diagnosis, audit, admission, verification, stores and journal run underneath. Coverage:
- exponent and negative-exponent literals are accepted through the real parser; non-finite and unsupported literals exit 2;
- the credential is read after configuration validation;
- invalid native-export metadata exits 2;
- unresolved, blocked, anchor-mismatch, live-drift and identity refusals exit 4 and create no run;
- first-session phases one and two;
- an anchored journal with and without the flag;
- suspension instructions checked against the stored checkpoint;
- no-change-needed and abstention blocks;
- type-only `STOPPED` reports after a fader write and after provider dispatch;
- credential sentinels during provider construction, dispatch and cleanup, absent from output and every file under the test directory.

**Observations:**
- **RED:** 37 of 53 failed before implementation. Four test-fixture errors were corrected:
  - `-1.1527416706085206` rounds to the real reading, so `nextafter` is used instead;
  - a negative normalized value is invalid input (exit 2);
  - the device message type is `set_gain_db`;
  - a test with filler assertions was removed.
- **Masked probe:** the first probe run caught 13 of 16. Two probes had anchor mismatches in the probe script. The `matches_binding` probe survived because the simulated device omits the reading on identity mismatch, so a later guard refused. The test was strengthened to require the identity refusal.
- **Final probes:** 16 of 16 caught (M6–M10, M14, M21–M29, M31), run sequentially with no concurrent suite; sources restored byte-identically (SHA-256 checked).
- Start-only accept-then-abstain is unreachable and moves to C3.

**Remaining limits:**
- The coordinator's existing terminal explanation embeds exception text when a DAW effect is pending. It is stored and never printed by `start`; it is unchanged by instruction.
- The `status`/`recover` wording for suspended non-provider runs still names an unavailable decision maker, unchanged under the status boundary.
- Windows MIDI only.
- argparse's private negative-number attribute is pinned by tests.

**Verification on the final source, run alone after all probes were restored:**
- **Full suite:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,312 passed, 4 skipped** (224.87 s).
- **Focused CLI/start/run-config/runtime/coordinator/recovery/architecture with `-W error`:** 545 passed. After the last test strengthening, CLI/start/architecture with `-W error` gave 350 passed.
- **Other checks:** `ruff check`, `ruff format --check` (313 files), fixture verifier, `uv lock --check`, `git diff --check` and `daw start --help` pass.

Nothing is committed (for Codex review). No live provider/FL operation, installation, saving, exporting, audio change or musical claim.

## 2026-11-24 — R5C C2 review fix: unreleased pre-check MIDI transport

**Finding.** The reviewer reproduced it: a simulated transport whose first close failed blocked only the pre-check controller. `daw start` then built a fresh runtime controller and continued, returning 0/SUSPENDED after one provider call, two inspections and one gain write.

**Fix, tests first:**
- a public read-only `FlStudioParameterController.blocked` property over the existing in-memory block;
- `daw_precheck` checks it right after the inspection, keeps the blocked controller (and its retained transport) referenced for the process lifetime, and refuses with exit 4 before runtime creation.

Two regressions failed first, for the intended reasons: exit 0, and a timeout-only refusal. They now assert:
- no provider construction or call;
- a single MIDI transport, closed exactly once;
- one inspection and no gain write;
- no run store;
- retained ownership of the controller and its transport.

**Verification:**
- **Fix-removal probes:** 3 of 3 caught (check removed, ownership dropped, property forced false), run sequentially, with sources restored byte-identically.
- **Clean full suite, run alone afterwards:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,314 passed, 4 skipped** (191.73 s).
- **Focused start/CLI/FL controller/runtime/architecture with `-W error`:** 445 passed.
- **Other checks:** ruff check and format (313 files), fixture verifier, lock, diff and `daw start --help` pass.

**Limit:** the block is process-local and not journaled. A new process uses a fresh controller, and the operator is told to check the MIDI connection.

Uncommitted for review. No live provider/FL operation.

## 2026-11-24 — R5C C2 review fix 2: later starts in a blocked process

**Finding.** The reviewer reproduced that a second `daw start` in the same process ignored the retained blocked pre-check controller and reached 0/SUSPENDED with one provider call and one gain write.

**Fix, tests first.** `start` refuses (exit 4) as its first action while `_UNRELEASED_CONTROLLERS` is non-empty, before any store, MIDI transport, runtime or provider. This extends only the existing process-local ownership list: no persistence, retries, reset flag or new recovery framework.

**Regression.** Same and different run ID, against the existing close-fails-once transport. Both invocations return 4, with:
- one transport opened and its close attempted once;
- only the original inspection;
- no provider construction or call, gain write, run store or runtime directory;
- the original controller and transport retained.

A healthy-process control still suspends. The retry regression failed first (exit 0 for both IDs).

**Verification:**
- **Fix-removal probes:** 5 of 5 caught (guard removed; guard bypassed by a new run ID; retention cleared; blocked check removed; `blocked` forced false), run sequentially, with sources restored byte-identically.
- **Clean full suite, run alone afterwards:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,317 passed, 4 skipped** (308.18 s).
- **Focused start/CLI/FL controller/runtime/architecture with `-W error`:** 433 passed.
- **Other checks:** ruff check and format (313 files), fixture verifier, lock, diff and `daw start --help` pass.

Uncommitted. No live provider/FL operation, installation, audio change, or C3/C4 work.

## 2026-11-24 — R5C C3 plan: `daw continue` (planning only)

The owner requested a C3-only plan from checkpoint `0d61fc4`. I read `reopen`/`_assemble`, `continue_export`/`resume_daw`/`admit_continuation`, the restart classification, the importer's private checks, `provider_identity` and the C2 command code, and saved the specification as plan section "C3 specification" (Proposed). The design reuses `reopen` and `continue_export`, with:
- an inverse of `provider_identity` that validates every field;
- one `FileExportHandoff.attestation_digests` method that reuses the importer's workspace, request, listing, link and physical-file checks before any bounded, handle-checked hashing;
- the C2 process-local MIDI block checked first;
- factual reused output;
- a 0/2/4 exit mapping independent of the run outcome.

**Recorded code facts:**
- `reopen` constructs (but does not use) the provider transport before verifying evidence and classifying.
- Its not-resumable refusal embeds the full record repr.
- Store-busy and legacy errors are unwrapped.
- An importer rejection ends the run.
- A runtime controller blocked during `start` is not retained (a shared C2 gap).
- C2's next-command wording says C3 is unavailable.

**Decisions D-C3-1 to D-C3-7 await review:**
- construction before classification;
- import rejection consuming the suspension;
- exit 0 for a recorded import failure;
- retaining blocked runtime controllers for `start` and `continue`;
- the attestation identity string;
- recover support for interrupted continuations;
- the stale status wording.

No source or test changed. No provider/FL operation, installation, audio change or threshold change.

## 2026-11-24 — R5C increment C3: `daw continue` (implementation)

The owner approved C3 with D-C3-1 to D-C3-5, from checkpoint `0d61fc4`.

**Implementation (tests first):**
- `config_from_identity`;
- `reopen(provider_config=None)` with wrapped store errors and a code-only not-resumable message;
- `FileExportHandoff.attestation_digests`, which reuses the importer's checks before bounded, handle-checked hashing;
- `continue_run` (process block → artifacts → reopen → export ID → safe digests → manifest → `continue_export` → retain-if-blocked → close);
- CLI `continue` with the 0/2/4 mapping;
- the "next, after exporting" wording;
- shared retention of blocked runtime controllers for `start` and `continue` (D-C3-4).

**Tests.** `test_daw_cli_continue.py` has 51 tests through `main`. Only MIDI and provider transports are simulated; real preparation, measurement, diagnosis, audit, admission, verification, recovery, stores and journal run underneath. Coverage:
- input errors; the process block; missing, busy and drifted runs; an unusable manifest; a wrong export ID with no output opened;
- manifest safety: stray, hard-link, symlink, replaced workspace (copied files, and the same files renamed), altered request, oversized output with a bounded read, a swap before open, a change during read. The suspension stays resumable after each;
- outcomes: accepted; guard-rejected then restored then suspended again; intermediate acceptance with a stale export ID refused; accept-then-abstain and accept-then-limit with earlier writes and acceptances shown; finished runs refused; import rejection after a valid manifest recorded as an outcome; lost acceptance acknowledgement keeping authority;
- recorded non-default provider settings used exactly;
- admission refusal (`CONTINUATION_IN_PROGRESS`, through labelled ownership fault injection);
- credential sentinels at reopen construction, dispatch and cleanup;
- blocked runtime controllers in `start` and `continue` blocking later commands;
- a new process continuing with one fader write in total and no further provider call.

**Observations:**
- **RED:** 27 failed and 3 errored before implementation. The 17 that passed early were the identity unit tests plus input tests that then passed only because `continue` still exited 2.
- **Fixture corrections:** a change-during-read hook first fired on the request file, before the output's `lstat`; it now targets the output's descriptor. The expected recovery count (2, not 1) is read from the record. The labelled provider double needed the run's provider configuration.
- **Two coverage gaps found while writing probes:** nothing tested that the recorded identity overrides defaults, and nothing reached an admission refusal. Two tests were added before the probes.
- **Probes:** the first pass caught 15 of 18. Three were masked by later guards with the same outcome: the request-file identity masked the workspace-directory check; the final re-check masked the opened-handle check; the value check masked the type check for `True`. Three tests were strengthened: a workspace replaced around the same physical files, the exact "changed before it was opened" message, and `sdk_retries=False`. The re-run of those three caught all of them, so 18 of 18 are caught, run sequentially with sources restored byte-identically.

**Remaining limits:**
- `CONTINUATION_INTERRUPTED` is not reproducible through the CLI; it is covered in core.
- There is no CLI test for a legacy schema 1 store.
- The process block is process-local.
- D-C3-6 and D-C3-7 are open.
- `CLAUDE.md`'s state section still says start/continue refuse (not edited).

**Verification on the final source, run alone after all probes were restored:**
- **Full suite:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,368 passed, 4 skipped** (391.58 s).
- **Focused continue/start/CLI/run-config/runtime/export-handoff/Claude-config/architecture with `-W error`:** 584 passed.
- **Other checks:** `ruff check`, `ruff format --check` (315 files), fixture verifier, `uv lock --check`, `git diff --check` and `daw continue --help` pass.

Uncommitted for review. No live provider/FL operation, installation, saving, exporting, audio change, threshold change or musical claim.

## 2026-11-24 — R5C C3 review fix: per-output fail-fast hashing; interrupted continuation; P11 correction

**Corrections to the C3 entry above:**
- It stated that `CONTINUATION_INTERRUPTED` is not reproducible through the CLI. **That is superseded:** an abrupt process end right after the continuation marker commits is reproducible, and is now a permanent regression.
- It counted P11 as a type-check detection. **That is corrected:** the counted P11 removed both the type check and the round trip. With the round trip kept, removing only the type check is an equivalent mutant that still refuses `False`.

**Fix 1 — per-output fail-fast (tests first).** The reviewer showed that a change to `01-stem.wav` during hashing still let `02-master.wav` be read before refusal. `attestation_digests` now re-checks each output's read handle and path immediately after reading it, before opening the next. The final whole-workspace check is retained. The regression failed first (the later output was opened). A second regression changes an earlier output while a later one is read, so the final check alone must refuse.

**Fix 2 — interrupted continuation through the CLI.** A labelled `os._exit(77)` crash point in the child helper fires right after the committed continuation marker. Then:
- the next `continue` returns 4 with `continuation_interrupted`;
- the read-only recover view returns 0 with that classification;
- no further provider call is made and no fader write is resent.

The test passed on first run, pinning existing behaviour. Performing recovery operations on such a run was not exercised (D-C3-6 is partly answered).

**Probes**, run sequentially with sources restored byte-identically (SHA-256 checked):
- per-output check removed: caught;
- final re-check removed: caught;
- workspace check, object checks, pre-read handle identity and bounded read, each removed: caught;
- SDK-retry type check removed alone: survived (equivalent).

One probe-script anchor first matched both the hashing and import code paths. The script stopped before mutating anything, both sources verified unchanged, and the anchor was lengthened.

**Verification on the final source, run alone afterwards:**
- **Full suite:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,371 passed, 4 skipped** (364.65 s).
- **Focused continue/start/CLI/export-handoff/architecture with `-W error`:** 447 passed.
- **Other checks:** ruff check and format (315 files), fixture verifier, lock, diff and `daw continue --help` pass.

Uncommitted. No live provider/FL operation.


## 2026-11-24 — C3 checkpoint review and independent verification

Owner requested a C3 checkpoint commit after review. The previously reproduced per-output hashing gap is fixed: handle/path metadata are rechecked before the next output opens, while the final workspace check catches earlier files changed during later reads. The child-process hard-exit regression now pins continuation_interrupted refusal and the read-only recovery view without another provider call or fader write. Performing recovery itself is not claimed. The SDK retry type-only mutation is correctly recorded as equivalent under exact identity round-tripping. No further blocking finding identified in this review; C4 remains outside this checkpoint.

Independent final-source verification, without concurrent suites or mutations: `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7371 passed,4 skipped**, 400.59s. Ruff check and formatting (315 files), frozen fixture verification, dependency lock, continue help and staged whitespace checks pass. Earlier independent CLI review passed130 tests before the final three regression additions; the full final run above includes them. All production transports used by tests remain simulated; no live provider/FL action, installation, export/save automation, threshold change or requirement-status change was performed. The reviewed C3 implementation and its documentation are approved for the requested checkpoint commit.

## 2026-11-24 — R5C increment C4: read-only provider status and corrected guidance (implementation)

The owner approved C4 only, from checkpoint `6d25978` (C3 committed).

**Implementation.** Extended `_status_of` for provider-bound runs:
- the classification stays `provider_evidence_unavailable` (exit 4), with an explanation that status does not verify provenance;
- new `recorded_state {verified: false, …}` from the existing classifier over read-only FL facts;
- a new `provider` block from the stored binding: identity, parameters, prompt/schema, diagnosis method and prepared digest, plus a runtime-settings SHA-256 only for `DawAgentBinding`;
- authority, usage/limits, FL facts and the awaiting export.

The plain status output lists the same information. The stale "unavailable decision maker" guidance in status and the recovery view is replaced by pointers to the manual-export/`daw continue` and `daw recover` flows. `CLAUDE.md`'s State section is updated only there: the CLI is active; all integrated evidence is simulated; no live mixing validation exists.

**Tests:** 9 new, through real stores from synthetic fixtures. 7 failed first for the intended reasons; 2 pin existing behaviour (store problems, and recovery options independent of the binding under equal FL facts). Forbidden-open guards fail the test on any MIDI, provider, writable store or journal, audit-store, evidence or manifest open, and run without a credential. Store and journal files are byte-identical before and after. A base `ProviderRunBinding` was recorded into a real second store by re-appending the same events with the base binding.

**Probes:** 11 of 11 caught, run sequentially with sources restored byte-identically (SHA-256 checked).

**Verification on the final source, run alone afterwards:**
- **Full suite:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,380 passed, 4 skipped** (302.12 s).
- **Focused status/CLI/start/continue/R5A/architecture with `-W error`:** 425 passed.
- **Other checks:** ruff check and format (316 files), fixture verifier, lock, diff and `daw status --help` pass.

**Limits:**
- Status does not verify provenance.
- Recovery operations on interrupted continuations were not exercised.

Uncommitted for review. No live provider/FL operation, installation, saving, exporting, automatic recovery, threshold, schema or requirement-status change.

## 2026-11-24 — R5C C4 review fix: failed snapshot after a successful read-only open

**Finding.** The reviewer reproduced that a store becoming busy after `daw status` opened it read-only made `snapshot()` return a `PortFailure`, which `_status_of` dereferenced (`AttributeError`).

**Fix, tests first.** `_status_of` validates the snapshot result and otherwise raises the existing `RecoveryRefused`, shown as `unavailable` (exit 4), with:
- the reader closed;
- no FL journal, classifier, provider block, transport, audit or evidence access;
- no retry and no write.

There is no new type, and recovery behaviour is unchanged.

**Regressions.** Two through `main` with real disposable SQLite stores: exclusive ownership taken by a second connection between open and snapshot (then released, after which status is normal again), and a returned unavailable snapshot without reliance on message text. Both failed first with `AttributeError`.

**Probes:** 3 of 3 caught, run sequentially with the source restored byte-identically.

**Verification on the final source, run alone afterwards:**
- **Full suite:** `uv run --locked --extra agent pytest -q -p no:cacheprovider` — **7,382 passed, 4 skipped** (349.09 s).
- **Focused status/CLI/R5A/architecture with `-W error`:** 313 passed.
- **Other checks:** ruff check and format (316 files), fixture verifier, lock and diff pass.

Uncommitted. No live operation.

## 2026-11-24 — R6 readiness assessment and trial plan (planning only)

The owner requested an R6 readiness assessment and a plan for one operator-assisted `daw start` → manual export → `daw continue` run. The C4 checkpoint `7c0b781` was confirmed committed, with a clean tree. Saved:
- `docs/superpowers/plans/2026-11-24-r6-readiness-and-trial-plan.md` (Proposed);
- the non-loadable review draft `2026-11-24-r6-draft-run-config.json` (`kind …DRAFT`, `MISSING` markers; strict reader parses it, the run envelope refuses it).

**Read-only measurements** (no file written, no MIDI, FL, provider, calibration or installation action):
- **HT01 v002** bass-up/kick-up/reference Kick and Bass are exact dual-mono PCM_16 44.1 kHz, 1,365,677 frames. Hi Hat and Master are L≠R. The hashes agree with the frozen private inventory (`783adb40…`).
- **Calibrated project.** `bass-bridge-test.flp` (`71a6c6a9…`) is the only calibrated scope: title "Thesis Bass Bridge Test", insert 2 "Bass", build 5654 / API 45, normalized 0.62–0.86. It is a copy of `trap-baseline.flp`, whose Kick, Bass and Master exports are L≠R stereo (302,400 frames), so they are outside every P1 input profile.
- **Device script.** The installed "Thesis Bridge" device files hash to the reviewed v1 calibration script (`54fb39aa…`/`0220b3e9…`), not the runtime v2 (`859d8376…`/`68fb70dd…`).

**Finding:** R6 is blocked. No available project meets both the calibrated FL scope and the P1 input profile. Further gaps:
- the native baseline must be freshly exported from a calibrated session;
- device script v2 is not installed;
- the runtime tool configuration, MIDI ports, provider model, criteria values and diagnosis window are missing;
- trap sample licensing is undocumented;
- HT01 Clap and Hi Hat licences are producer-confirmed only.

**Two owner routes** are documented without choosing:
- **A:** a separately authorized HT01-copy calibration plus a reviewed profile code change, without relabelling the existing profile;
- **B:** the trap copy with a declared mono export representation and licensing.

The plan also records the open question that level-only criteria cannot measure "kick space" (R6-D3), and lists decisions R6-D1 to R6-D10.

No source, test, threshold, calibration, requirement or ADR change. No trial was executed.


## 2026-11-25 — HT01 read-only preparation and calibration readiness

Owner supplied the fuller HT01 context, chose preparation of the corrected bass-up v002 House development case, and confirmed the Bass insert as index5, exact name Bass; each instrument has its own insert. This is producer confirmation, not a live device reading, and it does not establish routing/controller dependencies.

Read the prior private dataset README/manifest first, then inventoried the actual current files using SHA-256 and decoded PCM16 geometry/levels/comparisons. New private planning/evaluation inventory: docs/research/ht01-readiness-inventory-2026-11-25.json. All35 selected artifacts exist, including reference-repeat FLP. All24 listed in the older manifest still match it; no mismatch was found. The ducking-off extension is recorded separately and does not create another independent musical case. Bass gain +3.07562390774684 dB / residual2.4967254196682453e-8, kick-up's unchanged Bass, ducking-off residual0.12120425177974996 and repeat comparisons reproduce the supplied record. All selected originals were hashed again after the reads and remained unchanged. The three source-sample files were found and hashed; licence statuses were not newly independently verified. Existing synced dataset documentation was only read.

Saved docs/superpowers/plans/2026-11-25-ht01-calibration-preparation.md; updated the existing R6 readiness document and deliberately invalid draft configuration, preserving their unknown live fields. The proposed copy/title are HT01-live-calibration-v001.flp / HT01 Live Calibration v001; no copy or project edit was made. Owner-confirmed insert5/Bass replaces the earlier unknown; actual fader, live build and dependencies remain unknown. The old0.62–0.86 operating range cannot be assumed to contain the HT01 start.

The code-impact map identifies pinned probe/conversion scope in runtime protocol/device copy, old research client/evaluator, production profile, controller and driver profile construction. HT01 calibration cannot be obtained by merely changing a profile reference: a separately reviewed calibration-only adaptation is needed before new-scope probe writes, with production support only after accepted evidence. Generic inspect can supply the missing starting reading without pretending the old production calibration covers HT01, but no MIDI inspection was performed. Installed files remain the v1 research pair54fb39aa…/0220b3e9…; v2-named files are absent there. Repository runtime/device protocols are byte-identical. These are on-disk observations, not claims about scripts loaded in FL memory.

Corrected the plan: P1 channel restrictions apply to the analyzed pair, not a requirement to fold down the native master; acceptance needs nonempty targets and improvements, not guards alone; application-gain permissions must be mapped to physical fader bounds; and a cost ceiling must include input as well as output tokens. No hidden injection becomes a runtime target, and declarations must not simply be overwritten to pass a starting-state gate.

Preparation only. No production code, original audio/project/source sample, frozen research script, installed script, calibration, provider request, MIDI connection or runtime input root was changed/created. No musical recovery render requested. The new documents and inventory are uncommitted for review. The next gated phase is operator Save As plus an inspect-only session, before any calibration-write approval.


## 2026-11-25 — HT01 copy inspected; calibration-only code implemented for review

After operator Save As/title/routing changes, the authorized generic inspect ht01_inspect_20261125_03 returned ok at 10:17:07 UTC: HT01 Live Calibration v001, insert5/Bass, API45, Producer Edition26.1.7 build5654; normalized0.9056249996647239 / +2.982499599456787dB. Evidence remains outside the repository in test/HT01-live-calibration-v001/inspect-20261125-03.jsonl. Earlier client requests timed out; separate FL script output reported project-title mismatch for01 and ok for02. The routing adjustments preceded the successful03 but do not isolate the cause conclusively. Only reads were requested, no fader writes.

Owner approved the new calibration design and calibration-only implementation. Added HT01 plan ht01-mixer-cal-v1 (digest c7bcbf4aae3196d6235ffec995c8e0da7481ec9ace9ce8cdc1b31a6838358b39): nine primary points in proposed0.78–0.92 operating range, each approached from staging0.76 and0.94, 36 targets plus exact return to the captured start. Staging does not widen the range. Runtime protocol/device copy are byte-identical, SHA-256 e4b8cf81dfb6171fe29d091a8985f981ab8724acd32a00e3893721d796e45d96. HT01 production conversion/restore scope is still refused. Old command parity and frozen research hashes remain pinned; the additive runtime snapshot pin and architecture inventory were updated.

New adapter-local calibration runner exclusively creates a JSONL log and flushes/fsyncs pending intent before each dispatch. It chains actual read-backs, stops unknown effects without retries or speculative restore, and records terminal decisions. Its whole-stream evaluator validates scope/build, IDs, order, pending records, exact chains and restore before numerical criteria; it conservatively refuses duplicate/replayed rows because this runner is one-shot. The separate operator module supports run/evaluate and retains failed MIDI cleanup ownership, blocking another run in that process. This extends the existing responsibility without a new port/registry/ADR.

Tests first: new protocol/device tests failed for missing plan functionality; runner/evaluator and helper tests failed at their missing-module boundary before implementation. Additional adversarial regressions failed for malformed/unrelated replies and missing persisted run decisions, then passed after correction. Independent read-only review found a device uncertainty gap: an uncertain attempted step left the prior progression intact. Two new regressions failed first; the device now latches uncertainty before its setter and advances only after a validated applied reply. The reviewer confirmed the fix. An editing script stopped on a formatted-anchor mismatch before writing; it was corrected at exact anchors. One initial fixture deadline of10ms expired under host overhead; successful fake-host runs use5s and timeout tests deterministic clocks. No global limits or live services were changed.

Evidence: calibration tests65 passed with warnings as errors; full architecture-plus-focused checkpoint360 passed before the later added regressions; eleven sequential mutation checks all caught and source SHA-256 restoration verified. Clean full suite run alone after restoration: uv run --locked --extra agent pytest -q -p no:cacheprovider — 7,448 passed,4 skipped in289.49s. Ruff check, format check323 files, fixture verifier, uv lock --check, helper/existing CLI help and git diff --check pass. Frozen FL research files match HEAD checkout bytes with Git line-ending filters applied; direct blob comparison initially differed solely because checkout uses CRLF.

Implementation remains uncommitted. No script installation/reload, calibration write, provider call, production-profile adoption or new audio export occurred during implementation. Recovery of an unknown calibration outcome remains a separately reviewed procedure, not a reload/retry shortcut. Code review, that procedure, installation and explicit live-run authorization precede a live calibration. This is engineering control evidence only, not masking calibration or musical improvement.

## 2026-11-25 — HT01 calibration: second review fixes and persistent restart guard (uncommitted)

A second independent read-only review of the uncommitted HT01 calibration-only code reported three actionable findings; the owner directed fixes before installation. No installation, script reload, MIDI, calibration write, provider call or commit occurred. All evidence uses the real device handler with a fake host and simulated transports.

1. Replayed replies were treated as fresh writes. Reusing a run ID with a new log after a lost restore reply produced `completed` (exit 0) from 37 device replays and zero writes; the evaluator already rejected that log. The runner now stops as `replayed_reply` on any write reply whose `replayed` is not exactly false, in the probe loop and at the restore, with no further command.
2. The evaluator compared records with Python equality, so `false`/`0`, `true`/`1` and `5.0`/`5` were interchangeable and `diagnostics` was unchecked. It now validates each logged command and compares header, pending, command, reading-chain, restore and terminal records type-strictly (canonical JSON); `diagnostics` must be a list of strings.
3. The cleanup-failure block was process-local and the device's uncertainty latch is lost on script reload, so nothing on the host recorded an unresolved run. The owner approved a persistent restart guard with two amendments: one fixed guard for the whole HT01 calibration scope, independent of the plan digest (which is stored inside it), and manual clearance that authorizes a new attempt without proving what happened before. The interrupted run stays incomplete. Clearance requires that the owning process has exited, guard and log are preserved with hashes, and the owner's decision is recorded here before the guard is moved, not deleted, into the evidence folder.

Guard behaviour as implemented in `drivers/ht01_calibration.py`. Location: `%LOCALAPPDATA%/autonomous-mixing-system/ht01/ht01-calibration.guard.json`; `run` refuses if `LOCALAPPDATA` is unset. Any existing guard, including empty, unparseable, foreign-digest or a directory, refuses `run` before MIDI opens. The guard is created exclusively and fsynced after MIDI opens and before the log or any command; failure to arm closes MIDI and refuses. Release happens only after clean MIDI cleanup and only for this process's unchanged guard, and only in two cases:
- a terminated log whose `completed`, exact-restore result evaluates to `H_accepted` or `H_rejected`;
- a terminated log containing no pending write.

Everything else stays blocked: crashes and exceptions, failed cleanup, unknown, uncertain or replayed outcomes, refusals after applied writes, invalid evidence, and a guard replaced by another owner. No override, recovery writer or general recovery framework was added.

The design document also clarifies the digest's scope. `HT01_PLAN_DIGEST` binds the declared hypothesis version and restore rule as labels. The pinned protocol SHA-256 separately pins their implementation (`h_db`) and the starting value `HT01_START`.

Tests first: 11 new runner/evaluator regressions failed before fixes 1–2. One draft case was dropped because it changed the value, not only the type. 15 new guard regressions failed before the guard existed. They cover a changed run ID and log, a new process, a changed digest, crash, malformed or foreign guards, cleanup failure, invalid evidence, refusal after writes, a replaced guard, an unavailable location and failed arming. Two release-path tests passed vacuously at that point and became meaningful after implementation.

Sequential mutation probes, each followed by a SHA-256-verified source restore:
- Caught (calibration helper): remove the probe-loop replay check, remove the restore replay check, loosen strict equality (also caught by validating the logged command), remove the diagnostics check.
- Not caught alone: dropping validation of the logged command. Strict comparison rejects the same inputs, so that check is defence-in-depth.
- Caught (guard): remove the pre-MIDI guard check, release despite cleanup failure, release unconditionally, skip the verdict check, skip the owner check, ignore pending writes.

Evidence: HT01 calibration and architecture tests 370 passed with warnings as errors. Ruff format and check for `src`, `tests` and `device`: 323 files already formatted, all checks pass. The frozen `scripts/fl_studio/` files are unchanged. Both protocol copies keep SHA-256 `e4b8cf81dfb6171fe29d091a8985f981ab8724acd32a00e3893721d796e45d96`. Clean full suite run alone after all mutations were restored: `uv run --locked --extra agent pytest -q -p no:cacheprovider` — 7,476 passed, 4 skipped in 360.13s.

The unknown-outcome recovery procedure remains a draft for owner approval. An FL console line or a current fader reading alone cannot establish a pending command's outcome. An identical retry is a possible write. Script reload clears only device-session state, never host-side uncertainty. Installation, reload and live calibration still need separate authorization.

## 2026-11-25 — HT01 restart guard: arming order and release-evidence regressions (uncommitted)

The owner requested regressions proving three things: failed guard creation opens no MIDI, a damaged or shortened log cannot release the guard, and a valid pre-write stop still releases it after successful cleanup. No installation, script reload, MIDI, calibration write, provider call or commit occurred. Evidence uses the real device handler with a fake host and simulated transports only.

Tests first. Six new regressions failed against the previous implementation and exposed two real gaps:
- The helper opened MIDI before creating the guard, so a failed creation still opened MIDI.
- The pre-write release rule ("no `pending` record") released for three bad logs: one with the initial inspect removed, one whose header named another run, and logs from a run that had written but whose write records were stripped or reshaped into a pre-write stop.

A seventh failure was a test defect: the fake host reads the project title from a closure, so the identity-mismatch case was rewritten to override the host method.

Changes:
- `drivers/ht01_calibration.py` now creates and fsyncs the guard before opening MIDI. A failed or partial creation refuses without opening MIDI, and a partial guard stays blocking. If MIDI cannot be opened after arming, the process removes its own unchanged guard, because no transport existed and the runner never ran.
- Release now uses `calibration.release_evidence`, which binds the read-back log to this run ID and to the runner's in-memory result. Only two shapes qualify:
  - a completed, exact-restore run whose evaluator verdict is `H_accepted` or `H_rejected`;
  - a stop at the initial inspect whose log is exactly the header, that one inspect exchange and the matching decision.
- An existing guard test that patched the driver's evaluator name was repointed at the calibration module, so it keeps testing real behaviour.

Regressions now cover:
- failed creation (parent is a file; fsync failure);
- unavailable MIDI after arming;
- ten file-level damages, each applied to both a completed run and a pre-write stop: dropped terminal row, mid-line cut, header only, corrupt JSON, invalid UTF-8, appended row, dropped initial exchange, another run's header, empty file, deleted file;
- two forgeries of a run that wrote;
- six row-level damages of a pre-write log;
- three valid pre-write stops (changed start, identity mismatch, no reply), each released only after successful cleanup, kept on failed cleanup, and still held while MIDI is being closed.

Sequential mutation probes, each followed by a SHA-256-verified source restore. All eight are caught: ignore arming failure, no release on MIDI-open failure, no header binding, no result binding, no length check, no inspect-command check, no terminal check, accept any three-row pre-write log. The last three first survived. Six row-level regressions were added and all three are now caught.

The design document's arming rule and release case (b) are amended in place, with the superseded wording named. Evidence: CLI helper tests 54 passed with warnings as errors. Ruff format and check for `src`, `tests` and `device`: 323 files already formatted, all checks pass. Clean full suite run alone after restoration: `uv run --locked --extra agent pytest -q -p no:cacheprovider` — 7,509 passed, 4 skipped in 437.66s. The frozen `scripts/fl_studio/` files are unchanged, and both protocol copies keep SHA-256 `e4b8cf81…`. Recovery remains a draft. Installation, reload and live calibration need separate authorization.

## 2026-11-26 — HT01 restart guard: construction-cleanup failure and inspect-evidence validation (uncommitted)

A further owner review reported two guard defects, both confirmed in code. No installation, script reload, MIDI, calibration write, provider call or commit occurred. Evidence uses the real device handler with a fake host and simulated transports only.

1. `TransportCleanupError` (an `OSError` subclass raised when partial WinMM construction cannot release what it opened) was caught as an ordinary open failure, so the guard was removed while native resources might still be held. The helper now handles it first: it retains the partial transport in `_HELD`, keeps the guard, and refuses. Later runs are blocked in the same process by `_HELD` and in new processes by the guard.
2. Pre-write release evidence checked the inspect row's command and diagnostics but not its exchange status or reply. A three-row log with `status="not_a_status"` and `reply=[]` released the guard. The inspect exchange must now be a shape the runner writes, and it must justify the stop:
   - With no reply (`timeout`, `invalid_reply`, or `unknown` after a transport error), the recorded reply is null.
   - With `replied`, the reply must belong to this command, be structurally valid and consistent with it, and fail the start check.
   - An exact-start ok reply contradicts the stop.

Tests first: 11 new regressions failed before the fix. They cover a retained partial construction, and malformed or contradictory inspect evidence: an unknown status with a list reply, a list or null reply for `replied`, another command's ID, a malformed reply, an inconsistent status, an exact-start reply, and a timeout, invalid reply or unknown exchange that still carries a reply. Two further cases were added after two mutation probes survived: an unknown status with a valid reply, and a valid ok reply for another project, which the exchange would have rejected. The pre-write release test now also covers invalid-reply and failed-send stops alongside changed start, identity mismatch and no reply. All five still release only after successful cleanup.

Sequential mutation probes, each followed by a SHA-256-verified source restore. All eight are caught: treat the cleanup error as an ordinary failure, drop the retained transport, accept a reply on a no-reply status, accept any exchange status, skip the reply-ID check, skip reply validation, skip the consistency check, skip the stop justification. The status and consistency probes were caught only after the two added cases.

Verification note. An earlier full-suite run, started 2026-11-25, took 17 hours of wall-clock time (the host was presumably suspended) and reported 2 failed, 7,522 passed, 4 skipped. Only its summary line was kept, so the failing tests are unidentified. A rerun was started before it ended and briefly overlapped it, against the no-concurrent-tests rule; that rerun was stopped without being used. Clean full suite run alone afterwards: `uv run --locked --extra agent pytest -q -p no:cacheprovider -rf` — 7,524 passed, 4 skipped in 409.37s, with no failures listed. The only other Python processes on the host belong to an unrelated project started the previous day. The two earlier failures were not reproduced and remain unexplained.

Ruff format and check for `src`, `tests` and `device`: 323 files already formatted, all checks pass. The frozen `scripts/fl_studio/` files are unchanged, and both protocol copies keep SHA-256 `e4b8cf81…`. The design document's crash/cleanup bullet and release case (b) are extended in place. Recovery remains a draft. Installation, reload and live calibration need separate authorization.


## 2026-11-26 — committed HT01 checkpoint; proposed operator stop procedure

Confirmed clean working tree at f55111c (feat: add guarded HT01 calibration runner and evidence validation) after the owner's commit. Wrote docs/superpowers/plans/2026-11-26-ht01-calibration-operator-procedure.md and linked it from the design. Documentation only: no installation/reload, MIDI, calibration write, provider call or project/audio change.

The proposed minimum procedure stops uncertain runs without a recovery writer: preserve the guard, original log/hash, process/cleanup facts and Script output; classify fresh replies versus unknown without inferring non-execution; settle transport ownership before a separately authorized fresh inspect. Exact current readings cannot establish historical effects. Any exceptional restoration or manual guard clearance needs a new owner decision, preserved evidence and a prior log entry. The interrupted run stays incomplete. Reload/project reopen and v1 gain commands are not recovery shortcuts.

Next decision is procedure review, then installation/reload plus read-only inspection only; the pinned live calibration remains separately authorized. No software tests rerun for documentation-only edits. Local links and git diff --check were checked. Latest full-suite result is owner-reported7,524 passed/4 skipped; independently observed focused141 passed. Earlier unidentified full-suite failures remain unexplained, not erased by later success.


## 2026-11-26 — authorized v2 installation; operator reload pending

Owner authorized installation/reload and read-only inspection only, not calibration writes. Installed the committed f55111c device pair into the previously absent Hardware/Thesis Bridge v2 folder. Verified source bytes against HEAD checkout and protocol copy against runtime. Installed SHA-256: device_thesis_bridge.py f03cf509d311b2d275a2a0f1044ae3cfafbb5792d36e645ca3aca96791df2407; thesis_bridge_protocol.py e4b8cf81dfb6171fe29d091a8985f981ab8724acd32a00e3893721d796e45d96.

Backups and installation.json are outside FL script folders at C:/uni/Bachelor-Thesis/test/HT01-live-calibration-v001/installation-20261126-e75af2c2/. Existing v1 files remain unchanged (54fb39aa1178… /0220b3e9c560…), as does the gain-trial script (93879cf1e545…). No overwrite of v1, script reload, MIDI connection, provider call or fader write was performed. Operator must select/reload v2 on Cmd input before the authorized fresh read-only inspect; on-disk installation alone does not prove the loaded script.


## 2026-11-26 — operator-loaded v2; authorized fresh inspect succeeded

Operator supplied v2 Script output header (API45, input20, output linked1, duplicate history empty), then disabled the old Thesis Bridge input after the screenshot showed both inputs enabled. Authorized read-only inspect ht01_v2_inspect_20261126_01 returned ok at10:41:38UTC: HT01 Live Calibration v001,5/Bass, Producer Edition26.1.7 build5654/API45, normalized0.9056249996647239 / dB2.982499599456787. Both coordinates exactly match the pinned initial reading. No stray or malformed replies. Log: C:/uni/Bachelor-Thesis/test/HT01-live-calibration-v001/inspect-v2-20261126-01.jsonl; SHA-256 dc18de1693224738ae1a0924fdf244e45cafe7d566c42a0bf942fec793638e19. Scope-wide calibration guard exists: False. No gain/probe/restore command, provider call or export was sent. The pinned36 probes plus planned exact restoration still await explicit live-run authorization.


## Live HT01 calibration result — 2026-11-26

Owner explicitly authorized the pinned36 probes and planned exact restoration after v2 installation, operator reload/routing and the successful fresh inspect. Ran ht01_live_20261126_01 through the committed helper with a fresh log and the pinned plan digest. The helper exited0/completed/restored_exact true. No provider, save/export or production-profile change was requested.

Evidence outside the repository: C:/uni/Bachelor-Thesis/test/HT01-live-calibration-v001/calibration-live-20261126-01.jsonl (78 records, SHA-256 8c6280c9504a514728b2d80471aac113c52cce0100b66e9d1ee6fb18c408bb84); separate calibration-live-20261126-01-evaluation.json records the reproduced evaluator result, installed hashes and observed final guard state. All37 pending writes precede their outcomes; all36 probes plus the restore have fresh applied replies (replayed false).

Evaluator verdict H_accepted, no record problems. Maximum primary H error1.8734624829264135e-6dB (limit0.01), repeat difference0dB (limit1e-6), maximum stored-target error4.0978198612151573e-10 normalized (limit1e-6). Restore and final inspect exactly equal initial normalized0.9056249996647239 / dB2.982499599456787. Guard absent after successful evidence validation and clean MIDI closure. Installed v2 pair hashes still match installation evidence (f03cf509… /e4b8cf81…). The script console output was not captured during the run; claims above are from recorded requests/replies and the helper result.

Accepted scope is only HT01 Live Calibration v001,5/Bass, Producer Edition26.1.7 build5654/API45, proposed normalized range0.78–0.92. Staging0.76/0.94 does not widen it. This establishes fader conversion/repeatability evidence, not masking validity or better mixing. No uncertain outcome or recovery procedure was exercised live. HT01 production set_gain_db/restore_gain remain unsupported until a separately reviewed profile increment. State-matched native baseline exports, acceptance objective and first integrated agent trial remain future work.

## 2026-11-26 — HT01 production profile implemented tests-first (uncommitted)

The owner approved the [HT01 production-profile plan](../superpowers/plans/2026-11-26-ht01-production-profile-plan.md) (D1–D5, and D6 with an enforced check) with three amendments: enforced journal scope before MIDI, explicit stored-run compatibility, and boundary tests that separate range eligibility from admissible cuts with exact HT01 bounds. Decision recorded as [ADR-044](../decisions/0044-explicit-calibrated-daw-profile-selection.md) (Proposed). No installation, MIDI, provider call, export, commit or live write occurred.

**Evidence re-evaluated before planning.** The live log `calibration-live-20261126-01.jsonl` (SHA-256 `8c6280c9…`) was checked two ways. The committed evaluator, run read-only, returned `H_accepted`. A separate `json`/`math`-only recomputation confirmed:
- complete pending-before-exchange order and exact `before` chaining;
- fresh applied replies throughout;
- maximum stored error 4.1e-10 normalized;
- maximum |H − read-back| at the primaries 1.873e-6 dB;
- repeat difference 0 dB;
- exact restoration to 0.9056249996647239 / 2.982499599456787.

Limits remain explicit: one session and one run, no drift or perceptual estimate, and values between primaries rest on H.

**What now exists, for `HT01 Live Calibration v001`, insert 5 `Bass`, build 5654 / API 45:**
- `set_gain_db` and `restore_gain` with conversion `fl-mixer-h125-ht01-v1`;
- normalized range [0.78, 0.92], compared exactly, with the existing 0.1–3 dB cuts and tolerances;
- an API-45 device check;
- explicit tool-configuration selection (schema 2 `daw_profile`; schema 1 means the existing profile);
- an incompatible FL journal scope refused before any transport;
- a stored run refused under another selection before provider or MIDI construction.

The existing scope's behaviour, rounding and command bytes are unchanged, and the frozen research files are untouched. Staging points 0.76/0.94 and the calibration start grant nothing. A start at 0.78 admits no cut.

**Tests first.**
- 61 of 65 new tests failed before implementation (the 4 passing were existing-scope regressions), and the selection/stored-run module failed at collection.
- Two test-harness defects were fixed before implementation was judged: a replay rebuilt from the moved fader, and a restore binding rebuilt from the current reading.
- The calibration-stage test asserting that HT01 production stays disabled was replaced, as approved, by one limiting production to the approved scope.
- 13 sequential mutation probes are all caught, with a SHA-256-verified restore after each. One (journal scope compared by title only) survived at first and was caught after six same-title altered-scope journal regressions were added.

**Results.** Clean full suite run alone: 7,609 passed, 4 skipped in 440.30s. Ruff format and check on `src`, `tests` and `device` pass (325 files). The new device pair hashes are:
- `device_thesis_bridge.py`: `b4b816b4dcfc668b96e509d400a36bf50e9869ffe91bf6c47b9f04bf0a3b5ff8`
- `thesis_bridge_protocol.py`: `7d5ddd6f540474157340dd713f0d618af33b7a5ee1fd4cbdb85544460ca96d9e`

**Not established.** Live HT01 production control is not established. Installation of the new device pair, reload and a fresh read-only HT01 inspect are separate authorizations. Baseline export preparation and agent-run criteria are the next task. The hidden reference and the known injection never become runtime targets.


## 2026-11-26 — authorized HT01 production-profile device update; reload pending

Verified clean committed checkpoint61f7c49 (feat: enable calibrated HT01 gain control and exact recovery). Owner authorized installing the reviewed device update and a subsequent read-only inspect, not production gain writes. Backed up the installed calibration pair outside FL Hardware, then installed the committed v2 pair. New SHA-256: device_thesis_bridge.py b4b816b4dcfc668b96e509d400a36bf50e9869ffe91bf6c47b9f04bf0a3b5ff8; thesis_bridge_protocol.py 7d5ddd6f540474157340dd713f0d618af33b7a5ee1fd4cbdb85544460ca96d9e, byte-identical to runtime protocol. Source bytes verified against HEAD checkout. Old v1 and gain-trial files unchanged.

Installation manifest/backups: C:/uni/Bachelor-Thesis/test/HT01-live-calibration-v001/production-installation-20261126-7915e18b/. Previous installed pair f03cf509…/e4b8cf81… is preserved. Operator reload is pending; on-disk installation does not identify the loaded in-memory version. No MIDI, provider call, fader write or export occurred during this update. Fresh read-only inspection follows operator reload confirmation.


## 2026-11-26 — fresh inspect after HT01 production-profile device reload

Owner supplied the reloaded v2 header (input20/output linked1/API45). Authorized generic inspect ht01_prod_inspect_20261126_01 returned ok at12:03:15UTC, no stray/malformed replies: HT01 Live Calibration v001,5/Bass, Producer Edition26.1.7 build5654/API45; normalized0.9056249996647239 / dB2.982499599456787, exactly unchanged from the calibrated start. Evidence: C:/uni/Bachelor-Thesis/test/HT01-live-calibration-v001/inspect-production-20261126-01.jsonl, SHA-256 a54d51340d6feac19a6a230631c1221fb0ab7ed0376e2d7252cf83914e0c6268. Inspection confirms reported identity/readings, not execution of the new production-write branch or file-path authenticity. No production gain/restore write, provider call, save or export was sent. Next preparation is state-matched baseline exports and producer-approved agent-run criteria.


## 2026-11-26 — owner-exported HT01 baseline technical inventory

Owner reported completing a fresh manual baseline export from HT01 Live Calibration v001. Read C:/uni/Bachelor-Thesis/test/HT01-live-calibration-v001/baseline-export-001/ without modifying files; saved separate baseline-export-001-inventory-20261126.json in its parent. Six named WAVs (Bass,Chords,Clap,Hi Hat,Kick,Master) are WAV/PCM16, stereo,44100Hz,1365677 frames (30.967732426303854s), finite. Bass and Kick are exact dual mono and meet that P1 input-format requirement. Chords are exactly silent; Hat and Master have nonidentical channels and remain native stereo. No decoded sample equals the PCM16 rails; this does not establish true-peak headroom or absence of clipping inside plugins. Master sample peak is -1.6460879591875672dBFS, whole-clip RMS -17.521867328184946dBFS; Bass RMS -22.909727517251447dBFS and Kick RMS -19.150822738457514dBFS. These descriptive measurements are not acceptance targets or diagnoses.

An additional baseline-export-001.flp is present and was hashed, not opened. Preserve it; a future audio-only runtime root must exclude project files and this inventory. All seven files were hashed again after inspection and unchanged. Same frame count alone does not establish physical alignment, export origin, routing or render switches; export-dialog/settings and the operator's same-session/no-solo/processing declaration remain needed. No screenshot of the actual render settings was supplied before export. No MIDI/provider call, normalization, conversion or original-file change was performed. Run criteria and limits are still not selected.


## 2026-11-26 — first HT01 engineering-run configuration and actual offline preflight

Owner approved clearer Kick/retained Bass weight intent, Bass-only cuts up to1dB, one adjustment with abstention, and declared engineering checks (Bass RMS minimum0.25dB drop, max1dB change, Kick RMS delta0.1dB, Master sample peak<=-1dBFS). Owner confirmed Bass feeds only Master and asked for model lookup. Prepared C:/uni/Bachelor-Thesis/test/HT01-engineering-trial-001/: tool schema2 selects exact HT01 profile; typed run file and six hash-identical neutral WAV copies; no original or hidden-reference file changed or copied into inputs. Private source mapping remains outside inputs. Application gain baseline0 is a coordinate relative to current fader, not the private injection. Stores/journal/exports remain empty.

Strict run parser, tool parser, provisional typed request and DawAgentRuntime.check passed. Real MaskingPreparer, level/directional analyzers and configured diagnosis ran locally with unchanged experimental values40/0.02/0.02/100/0.25/4, full exported clip/bands1–20, Bass masker->Kick target.1931 frozen cells,448 robust=23.200414293112376% below25%;7-call run exceeds4-call minimum. P1 ASSESSED with zero candidates; P2/P3 UNAVAILABLE. No threshold/window adjustment follows this observation. Baseline levels reproduce inventory. Offline manifest/analysis/diagnosis and hashes are saved under offline-check/. A scratch-only post-check referenced nonexistent relative_path; hashing was corrected to use the saved source map, with all originals/copies unchanged. No production code modified.

Official Anthropic model docs checked: Sonnet5.5 rejects temperature while this adapter sends it. Draft uses active-legacy claude-sonnet-4-6 (API2023-06-01,temp0,max2048,60s,no retries); no provider credential read, access/billing not tested. URLs/cost limits are recorded in the review note. A bounded output limit is not a total cost cap. No provider/MIDI call or fader write occurred.

Identified a live-verification limit: existing exact-coverage handoff refreshes Bass and Master for the declared routing, not Kick. The Kick guard therefore reads a retained baseline, not a fresh live export. Do not misdescribe it as a fresh Kick-stability check or fabricate dependency. Corrective-trial approval needs a separately reviewed operator check or genuine coverage support. The no-candidate/abstention trial can be reviewed without changing thresholds or adding infrastructure to force a correction.

Prepared docs/superpowers/plans/2026-11-26-ht01-first-agent-trial-preparation.md and external offline-check/README.md. Tool SHA35d199f4a35d3997897d842c5792a1a7ffd8ac997eed26c90f5e47e7064fdbfc; run SHA85a3cbe3da22fde97653d9a2d2d72334ca0fd9dad71adc3c80c5a6686a784288. Configuration review and explicit live-call authorization remain; no integrated agent trial was launched.


## 2026-11-26 — zero-write launch configuration for first provider trial

Owner accepted configuration review and requested launch instructions after setting the API key. Prepared a separate run-readonly.json under C:/uni/Bachelor-Thesis/test/HT01-engineering-trial-001/, changing only max_daw_writes from1 to0; max_decision_calls remains1. Original run.json remains unchanged. Read-only config SHA-256 ee03561725e91e05503d91b4a2af97b9d987dcd4544a6e5a4a93ea89a0c236cf. Strict parse, typed request and existing no-transport preflight passed for proposed run ID ht01-observe-001. No provider credential read, provider/MIDI transport, run store or FL journal created.

Launch instructions use the user's own PowerShell process, with ANTHROPIC_API_KEY entered through a hidden prompt and not pasted into chat/history. Model is selected by the prepared run file; there is no GUI model chooser. The supplied exact first-session confirmation is the last inspected reading, not authority to move the fader or silently replace the declaration. A mismatch or existing-run refusal stops for review. This preparation did not launch the system; no live call or fader write occurred.


## 2026-11-26 — first live provider trial rejected by response validation (ht01-observe-001)

Owner launched the supplied zero-write command locally using uv --env-file .env. Terminal reported decision_failed/invalid_response, decision calls1/1, attempts0/1, recovery0/3, DAW writes0/0, acceptances0; authoritative initial-001 sequence0, verified initial-001, final project state unchanged. This is a completed failed first live trial, not a successful mixing result or an accepted abstention.

Inspected the saved decisions.sqlite read-only, checking record fingerprints and decoding request/response/completion. Provider returned HTTP200, model claude-sonnet-4-6,4091 input/1015 output tokens, end_turn; no transport error. Request had zero diagnosis candidates and six current observation aliases. Response type propose_action, unaccepted gain-0.5dB. Its evidence array contained prose appended to real aliases, a coverage alias plus prose, and non-alias narrative entries. The first real alias obs-6182118eb6a6 exists, but the full returned string does not: mapping is intact, response violates the contract. Its candidates array also invents action alternatives instead of citing supplied diagnosis candidates. Parser stopped at the first invalid evidence item; completion records INVALID_RESPONSE with no parsed decision. Do not reinterpret this proposal as accepted or repair the recorded response.

Verified the FL command journal has zero command rows. Audit file hash unchanged by review. Request SHA c697b76f2cf59f3d299e667dd4776edb9a890c8a679464e651bfa42b16916b10; response SHA87d04fd69aa63c410efd2d08191cde5c8c9d3767b87941553706b0176919125d; audit SHA c3709e0a828e36fa3286cc465ae61e507004653594439a1252c2bbf9e58c478a. Separate review report: C:/uni/Bachelor-Thesis/test/HT01-engineering-trial-001/reviews/ht01-observe-001.json. Original run and response remain untouched.

No provider retry, MIDI operation, write, parser relaxation, threshold adjustment or source-code change was performed during review. Next proposal is a narrow versioned prompt/schema-description clarification: bare aliases only, candidate means supplied diagnosis candidate rather than considered action, and evidence-insufficient/no-candidate handling. Preserve strict validation and old audit evidence; tests first against the captured failure before any newly authorized run. One live failed exchange establishes reachability/auditing/this refusal path, not general provider reliability or mixing quality.


## 2026-11-26 — decision interface v2 implemented with failing-first regression tests after ht01-observe-001 (uncommitted)

Owner approved policy A for this increment (a proposal requires a supplied diagnosis problem candidate), per-call provider schemas, a model-text-only regression fixture, no v1 parser, and a short Proposed ADR; amendments: explain capability versus permission including a zero-write budget, never emit empty enums, report abstentions while a candidate exists by reason rather than as over-abstention, and keep historical records readable and version-labelled without presenting them as revalidated. Objective-driven actions (policy B) remain a separate design decision; they can be legitimate if represented as their own justification basis.

Implemented in adapters.decision_agent only (ADR-045, Proposed): packet/prompt/response schema version 2; `problem_candidates`, `addressed_problem_candidates`, `evidence_refs`; a `decision_options` block (proposal basis, factual unavailability reasons, exhausted execution limits, always-available no_change/abstain with reason meanings); glossary entries for references, capability versus permission and criteria versus problems; per-call schemas restricted to the packet's aliases with `propose_action` omitted when unavailable and no empty enum; categorized invalid-response messages; the v2 parser and the Claude adapter refuse to reinterpret or replay v1-labelled requests; the existing runtime binding check refuses to reopen v1-bound runs. Core records, admission, verification, thresholds and provenance gating are unchanged.

Evidence (deterministic regression only): 25 new tests in tests/unit/test_decision_interface_v2.py, including the verbatim captured model text (tests/fixtures/ht01_observe_001_model_text_v1.json, SHA-256 87d04fd69aa63c410efd2d08191cde5c8c9d3767b87941553706b0176919125d, copied read-only from the audit; no credentials, audio or local bindings), the derived alias-plus-prose shape, the HT01-shaped empty diagnosis, zero-write and exhausted budgets, no observations/no candidates abstention, invalid and wrong-kind references and version refusal. The new tests fail at collection against HEAD source (checked in a temporary detached worktree, since removed). Full suite 7634 passed, 4 skipped; ruff clean. Existing tests changed only for the renamed fields and the new version labels. Audit file hash after work unchanged (c3709e0a828e36fa3286cc465ae61e507004653594439a1252c2bbf9e58c478a).

Not established: whether the provider accepts the per-call schema shape live, and whether invalid-response rates fall; both need separately authorized live calls. No provider call, MIDI operation, write, threshold change or commit was made.


## 2026-11-26 — exact-empty evidence schema when no current observation exists (uncommitted)

Owner requested that, with no valid evidence aliases, `evidence_refs` be constrained to exactly [] with a provider-supported representation, preserved through the provider-schema conversion, failing regression first. The provider's structured-outputs documentation (checked 2026-11-26) supports only scalar enum/const, minItems 0 or 1, anyOf, required and additionalProperties false; maxItems, array-valued const/enum, `not`, conflicting allOf and empty enums are unsupported. Hence the only documented-keyword construction is an unsatisfiable item schema: an object with additionalProperties false and one required key it cannot contain, so the array admits exactly [].

Regression first: two tests in tests/unit/test_decision_interface_v2.py validate the provider schema actually sent (after conversion) with a minimal in-test validator for that keyword subset and an allowlist of provider keywords. The empty case failed before the change (the schema admitted ["obs-000000000000"]) and passes after; with observations, only exact aliases are admitted. Valid abstention and no_change with [] still parse, and strict local parsing is unchanged. ADR-045 (Proposed) amended in place. Whether the provider's grammar compiler accepts this combination is untested live; no provider call, MIDI operation or commit was made.


## 2026-11-26 — contextual omission of evidence_refs replaces the exact-empty item schema (uncommitted)

Owner reviewed the exact-empty construction from the previous entry and asked to replace it before any commit: logically valid JSON Schema built from documented keywords does not establish that the provider's grammar compiler accepts the combination, and forcing exactly [] at the provider boundary was not worth that risk. This supersedes the previous entry's construction; that entry stays as written.

Implemented (ADR-045, Proposed, amended in place; response schema version 2 has not been committed or used live): without a current observation alias, `evidence_refs` is omitted from every per-call variant, and the parser requires its absence and constructs an empty evidence tuple. With observations, `evidence_refs` stays required and restricted to the exact aliases. An `evidence_refs` field in the no-observation context (even []), unexpected fields and invalid references are refused as before. The unsatisfiable item object is removed, and an empty alias set now raises rather than being represented. The provider conversion keeps documented `minItems` values 0 and 1 (proposal candidates and evidence keep `minItems: 1`) instead of stripping them. Prompt, packet glossary and schema descriptions state the omission. v1 audit records are untouched and still refused for replay.

Evidence: the new tests in tests/unit/test_decision_interface_v2.py failed first (on the old item object, on parser shape, and on stripped minItems) and pass now. The keyword allowlist and the minimal in-test validator check local semantics against the documented subset only; they do not establish provider compatibility, which needs a separately authorized live call. No provider call, MIDI operation or commit was made.


## Live zero-write trial 002 — 2026-11-26

After owner approval, verified clean committed v2 checkpoint b36a831 and unchanged zero-write configuration (max decision calls1, DAW writes0). Launched new run ht01-observe-002 with .env passed to uv; credentials were not displayed. Existing failed run ht01-observe-001 was preserved.

Outcome: exit0, ABSTAINED/no_justified_action; one decision call, zero attempts/recovery/writes/acceptances; authoritative and verified initial-001, final state unchanged. Provider HTTP200, claude-sonnet-4-6,4688 input and225 output tokens. Packet/prompt/response schema@2. The actual per-call schema offered only no_change/abstain because there were no supplied diagnosis candidates. Exact returned observation references validated. This exercises the observations-present/no-candidates schema, not the no-observations omission shape or the proposal variant.

Saved console and review under C:/uni/Bachelor-Thesis/test/HT01-engineering-trial-001/reviews/ht01-observe-002-console.txt and ht01-observe-002.json. Request SHA4fb73ffc41c5d2100aba4e566edc070e3e198a2da77d995ed4fbf167a5446983; response SHAc1f97abc246d0b841decabfad442a71fa75f69eae26cf7c2e2d7526d9d54172f; audit SHA72d7ac3370c7a0adb2be4974401cd10c886fd2bb7eebab09e125df49b97ad5a1. Audit phase fingerprints verified read-only. FL journal contains zero command rows. Original exported and copied WAV hashes unchanged; original failed-run audit still c3709e0a…. No provider retry or extra MIDI operation was performed during evidence review.

Semantic limitation: although the structured outcome is a valid abstention, the rationale also says no_change is appropriate and conflates exhausted execution budget with proposal unavailability. These are recorded explanatory-quality weaknesses, not silently normalized. No candidate is not an all-clear, and the unmet engineering objective remains unmet. One valid live exchange demonstrates this interface/abstention path, not broad provider reliability, correction, manual export continuation, recovery or musical improvement. No source changes or additional tests were needed for recording the trial.


## 2026-11-26 — objective-driven proposals, Increment 1 core (uncommitted)

The owner approved the revised objective-path plan with five amendments (complete-assessment binding; explicit start/continuation/restart; a singular addressed objective; the direction check as a limited assumption; precise approval provenance) and asked for Increment 1 tests-first. ADR-046 (Proposed), the FR-06 wording, the driver freezing/reload and the v3 decision interface belong to Increment 2 and are not written yet.

Plan correction found during implementation: `Situation` is persisted in run stores (both HT01 trial stores contain `decision.Situation` records, and the codec requires exact field sets), so the objective evidence does not travel in `Situation`. It is a separate argument to structural validation and the gate; `Situation`, `ProposeAction`, `RunRequest` and `MusicalContext` are unchanged, which a regression test pins.

Implemented in core only: records `ApprovedObjective` (one track; exact metric, scope, operator, threshold and unit; direction consistent with the operator; `declared_by` is a recorded declaration, not authenticated proof), `ObjectiveEvidence`, `ObjectiveApprovalSet`, the outcome `ProposeObjectiveAction` (a singular `objective_id`) and the gate result `ObjectiveNotEstablished` with six reason codes. The gate binds the recorded `VerificationAssessment` to the decision's exact state, criteria and observation records (not IDs) and requires a FAIL target check whose evidence the proposal cites, the approved track, and a gain that moves in the approved direction (a limited assumption; the export and verification decide). The loop selects the latest recorded assessment of the exact current authoritative state and uses it only if recomputing its result reproduces the recorded one. `run`, `run_daw` and `resume_daw` handle approvals: they are validated against the criteria before any operation, recorded once as `ObjectiveApprovalSet` right after the start check, and reloaded from the trace by a continuation or durable restart; older traces mean none. Approval membership is checked by the mandatory gate and the attempt charge; admission's later re-checks (`approvals=None`) assess references, controller and track only. Admission, budgets, fader control, export continuation, verification and recovery are reused unchanged; no target becomes a diagnosis candidate and no threshold changed.

Evidence (deterministic, simulated FL host and synthetic WAVs only): tests/unit/test_objective_proposals.py (records, validation, gate, same-ID substitution, stale state and criteria, codec round trip) and tests/unit/test_objective_daw_loop.py (written, exported and accepted; a non-meeting export rejected and the fader restored; a wrong-direction proposal blocked with no write; no approval gives an invalid response; a zero-write budget writes nothing; mismatched approvals refused at the start; durable restart reloads approvals without a second write; an accepted intermediate state is assessed by its ATTEMPT result). Both failed at collection before implementation. Deliberate-extension baselines updated, each limited to the new names: public contracts (outcome union, `validate_decision_response` signature), architecture registries (records module `objectives` and its planned imports, `loop.objectives`, `run(objectives=...)`), the gate's route union and validator doubles, the decision outcome union, and one error-message pattern. HT01 trial store hashes unchanged. No provider call, MIDI device, live run or commit.


## 2026-11-27 — objective-driven proposals, Increment 1 review corrections (uncommitted)

Owner review of Increment 1 (19 objective tests passed independently) held Increment 2 for two corrections. This supersedes two statements in the previous Increment 1 entry: that admission's re-checks use `approvals=None`, and that a non-reproducing recorded result is treated as an unassessed objective.

1. Strict by default. `validate_decision_response(request, response, approvals=())` now rejects every objective-driven proposal unless the caller passes the run's approvals; there is no skip value. Admission (and its preflight and DAW-correction reruns) uses the explicitly named `validate_gated_decision_response`, which checks references, controller, candidates and track but not approval, because it runs only after the mandatory gate. The adapter parser and the attempt charge use the strict validator.
2. Integrity before the decision call. The loop now distinguishes missing evidence (no recorded assessment of the exact current state: the objective is unassessed and the gate refuses) from contradictory recorded evidence (an assessment without its result, two different results under one ID, a result that does not reproduce from its assessment, or a result without the approved target's check). Contradiction raises `ObjectiveEvidenceContradiction` and the round stops with `runtime_contract_failed` at its start, before diagnosis and before any decision call.

Evidence: new failing-first tests for the strict default, admission's named helper, the missing/contradictory distinction (three contradiction shapes) and a DAW-loop regression in which a mismatched assessment/result pair ends the run with no decision call and no write. The loop regression failed before the change (the run went to the provider double and ended as insufficient evidence). Contract and architecture baselines updated for the strict default, the helper and the exception's location in `core.records.objectives`. No provider call, MIDI device, live run or commit.


## 2026-11-27 — objective-driven proposals, Increment 2: driver and decision interface v3 (uncommitted)

Implemented the owner-approved Increment 2 (ADR-046, Proposed; the FR-06 amendment is proposed inside the ADR, and `requirements.md` is unedited). Driver: run-file schema 2 requires an explicit `objective_approvals` list (schema 1 refuses the key). `DawAgentRuntime.create` checks eligibility (single-stem `audio.sample_rms_dbfs@1` or `audio.sample_peak_dbfs@1`, measured on the track's own stem; declared no later than run creation; exact target of the criteria) and freezes the approvals before the run store exists as a content-addressed file whose digest only an approvals run records in its binding. `reopen` reloads them automatically and refuses before any provider or MIDI construction on a missing, altered, extra or trace-mismatched file, or approval artifacts without a digest. Interface v3: the packet lists approved objectives with their recorded status (reported, not decided), `decision_options` lists both bases and the objective option's availability, the per-call schema offers `propose_objective_action` with a singular `addressed_objective` only when eligible, and the parser stays strict. The decision and evidence ports take the call's objective evidence as an optional argument; provenance re-verification recomputes it from the trace prefix. The CLI labels objective-driven outcomes as engineering actions, not masking corrections or perceptual improvements.

Evidence (deterministic, simulated transports, synthetic WAVs): tests/unit/test_objective_interface.py and tests/unit/test_objective_runtime.py, both failing before implementation (the runtime file's no-approvals baseline test passed throughout), plus a continuation-after-reopen test reaching a labelled `candidate_criteria_met` without resending the decision. Baselines updated only for the deliberate extensions: v3 version labels, the packet key set, the response family's variants, `proposal_bases`, the `decide` signature, the request module's records edge, and the test decision double's optional argument. Not established: provider acceptance of the v3 schema and appropriate model use; both need separately authorized live calls. No provider call, MIDI device, live run or commit.


## 2026-11-29 — objective approvals: exactly one recorded set required on reopen (uncommitted)

Owner review correction to Increment 2. A run whose binding records an approval digest could reach `_assemble` (which constructs the provider transport) without any recorded `ObjectiveApprovalSet`: the reload check compared the record only when one existed, and the run was refused only later by the provider-evidence check. `_frozen_objectives` now requires exactly one set equal to the frozen approvals before `_assemble`. This corrects the previous entry's statement that a trace mismatch was refused before any provider or MIDI construction: that did not hold for a missing record.

Evidence: a regression on genuine durable suspended runs whose start was made to record no set, a mismatched set or two sets. The missing case failed before the fix; the mismatched and duplicate cases already refused and now pin that. Each asserts that neither transport factory ran and nothing was assembled. A suspended run without approvals still reopens with none. Only simulated transports and synthetic WAVs; no provider call, MIDI device, live run or commit.


## 2026-11-29 — HT01 objective trial 003 prepared; contradictory v3 wording found offline and corrected (uncommitted)

Prepared `run-objective-readonly-003.json` (schema 2, SHA-256 d398d40a5e3025f60505c87ae3761cadc818d5a3b9c107d15681864a9f751374) in the HT01 trial package for the new run ID `ht01-objective-003`. It equals trial 002's configuration field by field except for schema 2 and one Bass approval copied from the existing target; one decision call, zero DAW writes, zero retries, thresholds unchanged. The approval's statement was drafted by the assistant and its declaration time was set during preparation; owner confirmation is pending. Not launched.

An offline rehearsal of that file (real inputs read-only, throwaway stores and journal, scripted provider replies, a MIDI factory that refuses) showed that v3 still carried v2 sentences contradicting the objective option: "If decision_options says propose_action is unavailable, choose no_change or abstain", "An unmet target is not a diagnosed problem and is not a proposal basis", and a `no_justified_action` meaning naming only problem candidates. The reference rules omitted `addressed_objective`, the options glossary described only `propose_action`, and one prompt sentence let `propose_action` carry an objective. The earlier v3 tests checked that new phrases were present, not that the text was consistent. Corrected in the prompt and packet glossary; the labels stay @3 because version 3 has not been committed or used live. The text states that availability is not a recommendation and keeps abstention a normal outcome.

Evidence: four new tests in tests/unit/test_objective_interface.py read the complete text of a built request; all failed before the correction. The rehearsal was repeated after it: a scripted abstention ended normally, and a scripted -0.5 dB proposal passed reference validation, the objective gate and admission, then stopped because no MIDI transport was allowed. The scripted replies are labelled doubles and say nothing about provider acceptance or model behavior. No provider call, MIDI operation, write, export, commit or threshold change; both earlier trials and the FL journal are unchanged.


## 2026-11-29 — HT01 objective approval confirmed; declaration time corrected before commit and launch

The owner reviewed and approved the drafted Bass objective statement unchanged. This corrects the previous entry: its file carried the assistant's drafting time (2026-11-29T13:26:53Z) as the producer declaration time, which was not a confirmation. The confirmation was recorded when the owner's approval was processed, 2026-11-29T13:54:59Z, and `run-objective-readonly-003.json` was regenerated; its SHA-256 is now 9e1e3e3fec45254f12d3fbe3e153dfd9e03f084bf6cde333ce385b7752a32a7e. A line comparison shows the declaration time as the only difference from the superseded, never-launched draft (d398d40a…). The time remains a recorded declaration, not authenticated proof. Full suite before this documentation-only change: 7690 passed, 4 skipped. Run `ht01-objective-003` is not launched; it needs the owner's separate go-ahead.


## 2026-11-29 — ht01-objective-003: first launch refused at the read-only FL inspection, no provider call

The owner opened FL Studio and authorized the live run. From the clean commit 9f74562, with the run file (9e1e3e3f…) and tool file hashes reverified and the run ID unused, the reviewed command was executed once at 2026-11-29T14:02:44Z. Exit 4: "REFUSED: the fresh inspection failed: inspect timed out (no provider call or fader write was made by this command)". No run store, runtime folder or audit was created, so `ht01-objective-003` remains unused and the decision call unspent. The FL journal gained one inspection ID (now 3 inspections, 0 commands, 0 ledger entries; SHA-256 be125cba…). Trials 001 and 002 are byte-identical. The console is preserved as `reviews/ht01-objective-003-launch1-refused-console.txt`. Not retried.

Local facts checked afterwards without MIDI: FL64 is running with the HT01-live-calibration-v001 project, loopMIDI is running and its three Thesis Bridge ports report OK, and the bridge v2 script is installed. Why the script did not answer within 5 s is not established. This says nothing about v3 acceptance or the objective gate.


## 2026-11-29 — ht01-objective-003: second launch refused on project identity, no provider call

After the owner disabled FL Studio's `Thesis Bridge Cmd` output (two outputs had shared port 20), the same command was executed once at 2026-11-29T14:15:25Z. The bridge answered, which is consistent with that port setting having caused the earlier timeout but does not prove it. Exit 4: the inspection matched the build (5654, API 45) and insert 5 `Bass`, but reported an empty project title, so the calibrated-identity check refused before runtime creation. No store, audit, provider call or fader write; the FL journal gained one more inspection ID and still has no commands. Trials 001 and 002 are byte-identical. Console: `reviews/ht01-objective-003-launch2-console.txt`. Not retried; the identity check was not relaxed.

Disclosure: a local filename search during this diagnosis was too broad and listed some file and shortcut names from the HT01 reference and variant material. No such file was opened and no name entered the run configuration, packet or prompt.

Follow-up to this refusal (read-only file checks): the project opened today is the HT01 live-calibration copy. The calibrated title is absent from that saved file (2026-11-25 11:11) and present in all three later autosaves, each 66 bytes larger. This fits a title entered after that save and kept only in sessions; it does not show that the title is the only unsaved difference. A further diagnosis disclosure: reading older log entries here showed the assistant private HT01 dataset evaluation details. The run file was final before this, is unchanged, and contains none of them.


## 2026-11-29 — ht01-objective-003: v3 accepted live; an objective proposal passed the gate and stopped at the zero-write budget

After the owner re-entered the project title and said to launch, the reviewed command was executed at 2026-11-29T14:18:20Z from commit 9f74562 (only this log differed; run file 9e1e3e3f… reverified). It was the third launch and the first and only provider call. Exit 0, `daw_write_limit`: decision calls 1/1, attempts 1/1, recovery 0/3, DAW writes 0/0, acceptances 0, final project state unchanged.

Provider: HTTP 200, claude-sonnet-4-6, end_turn, 6086 input and 877 output tokens, about 26 s. Packet, prompt and response schema @3. The sent per-call schema offered `propose_objective_action`, `no_change` and `abstain`; with zero diagnosis candidates `propose_action` was absent. The response was a valid `propose_objective_action`: Bass, absolute -0.25 dB, the single eligible objective alias, and exactly the one check observation. Review from copies: the request rebuilds byte-identically from the recorded situation and recomputed objective evidence, the target check reproduces as FAIL (-22.909727517251447 against -23.159727517251447 dBFS), and the gate recomputes to the recorded `ReadyForAdmission`. Admission and the DAW capability gate passed; `BudgetBlock daw_write_limit` then stopped the run before any apply intent. The FL journal holds 6 inspections, 0 commands and 0 ledger entries. No export, recovery or retry. Trials 001 and 002 and all input WAVs are byte-identical.

The model kept budget exhaustion separate from availability and labelled the action as objective-driven. Limitations: the proposal sits exactly on both the target and the 0.25 dB minimum improvement, so export rounding could fail either; the target had been configured as measured minus 0.25 dB; nothing was written, exported or verified. This shows one live v3 exchange and the intended gate-and-budget path. It does not show provider reliability, the other schema shapes, correction, or mixing quality. Request de43d74c…, response 09a534da…, audit 8c3020d1…, run store a9809d6a…; request, response, schema, review and console copies are in the trial package's reviews folder.


## 2026-11-30 — Control stems for DAW exports implemented (ADR-047 Proposed, uncommitted); no live operation

Finding (code trace and test): a guard on a stem that is neither the target nor a declared dependent compared the retained baseline file with itself, so HT01's Kick guard could not fail. The owner approved a small extension: a control stem is re-exported and measured by the existing guard, stays protected from edits and is never labelled a dependent. Implemented as `DawControlledRoutingDeclaration` with one shared `daw_required_outputs` calculation; verification rules, thresholds, the decision interface and the device script are unchanged. Details and limits: ADR-047.

Evidence: `tests/unit/test_daw_control_stems.py`, 42 tests, on simulated FL and provider transports and synthetic WAVs. With only the record and helpers present, 23 failed; one of those was the test's own fault, because it compared generated identifiers and list order in two decision packets, and it failed in the first full run too before being corrected. A +/-0.2 dB control change fails the 0.1 dB guard and the fader is restored; +/-0.05 dB and unchanged files pass; restart, duplicate continuation and later rounds are covered. Three source mutations in a throwaway copy made tests fail. All recorded run and audit records of trials 001 to 003 decode from copies and re-encode byte-identically; the original stores, FL journal, run file and tool file keep their hashes.

Correction of the trial 003 entry: "export rounding could fail either" was imprecise. The 16-bit effect at this level was estimated at about 7e-8 dB; the 0.05 dB write-success tolerance is larger and more relevant. The 1/8000 fader grid mentioned in planning is a hypothesis from earlier readings, not a calibration result. For the first engineering trial the existing target and minimum improvement stay; a boundary proposal may legitimately fail and be restored. Two identical exports would show repeatability for those exports only, and a saved and re-exported project is an operator-declared baseline, not an authenticated one.

Not done: no run file declares a control yet, and no provider call, MIDI, export, saving, threshold change or commit was made.


## 2026-11-30 — HT01 diagnosis conclusion, and coverage facts for the decision packet (ADR-048 Increment 1, uncommitted)

Conclusion recorded from the review of public evidence: it is insufficient to diagnose an HT01 Bass level imbalance, and the masking rule's no-candidate result stands (448 of 1931 cells, 0.232, against an uncalibrated 0.25 minimum). A bounded objective-driven trial remains legitimate. No threshold was changed. HT01 is a development engineering case, not detection evidence.

Finding: the packet called masking `assessed` without saying what was assessed. Trial 003's frozen cells lie in bands 1 to 9 of a configured region 1 to 20; band 0 is never assessed. The owner approved Increment 1: coverage facts bound to the frozen diagnosis policy, the model mapping described exactly (band 0 is FFT bins 0 to 3, bin 4 at weight 0.056, and bins 465 to 512), and coverage kept apart from diagnosis. Implemented by configuring existing adapters; core ports, stored records, thresholds, candidates and the response schema are unchanged. Packet and prompt are @4.

Correction of planning statements: "band 0 is roughly 0 to 190 Hz" was inaccurate. Thresholds include spreading between partitions, so masker energy in band 0 can influence thresholds in configured bands; the earlier statement that the rule leaves that energy out applies to tested cells only. The energy shares stated in planning (99.6 % of Bass, 92.4 % of Kick) used all windows and unweighted model energies, and have not been recomputed independently by the owner.

Evidence: `tests/unit/test_decision_coverage.py`, written first (it failed at import before the implementation; seven of its tests then failed because of fixture errors and were corrected). A missing or mismatched policy refuses before any provider call, and a recorded request reproduces only under the frozen policy and the exact band mapping. A projection of trial 003's recorded situation from a copy, not a run, differs from v3 only in schema, semantics and diagnosis. That projection showed bands 10 to 20 listed as assessed with zero tested cells; the field was renamed under a test that failed first. In the first full run 17 tests failed: one import-isolation rule (the band description moved to `masking_preparation`), the renamed-field test above, one hard-coded prompt version, and 14 R5A provenance tests whose fixtures used the real rule without configuring its policy and were refused as intended; those fixtures now configure it. Five source mutations in a throwaway copy each made a test fail.

The unfrozen HT01 before/after comparison specification (draft, uncommitted) now states the band 0 limitation. It is not yet approved or frozen. No provider call, MIDI, export, commit or live operation was made; Increment 2 (energy shares) is not started.

## 2026-11-30 — Opt-in offline interaction-hypothesis prototype (ADR-049, uncommitted)

Implemented tests-first after the owner chose experimental hypotheses with unchanged safety guards. The existing 25% screened rule remains the default. The explicit prototype uses the same frozen support, validity checks, minimum support and persistence; its fraction cutoff is informational. It has a distinct prepared-digest-bound method. No existing record fields changed. Production bindings and provider packet construction refuse this offline policy/report. No provider, MIDI, reference-audio access or live operation was made.

The new test module failed collection before implementation. A subsequent provider-barrier regression failed because no refusal occurred, then passed after the guard. Focused and architecture verification passed (420 tests before final formatting; the final prototype module has 30 passing tests). Saved neutral HT02 records replay the default reports exactly; all three cases receive a provisional hypothesis under the prototype, including the balanced control. This is broader screening, not improved fault detection, scientific calibration or perceptual evidence. Dataset-side results are under evaluation/hypothesis-prototype-v001. Full-suite verification is recorded separately when completed.

Final verification for ADR-049 prototype: one isolated full run, after source formatting, passed **7,796 tests, 4 skipped**, in 272.87 s (`uv run --locked --extra agent pytest -q -p no:cacheprovider --tb=short`). No concurrent test or mutation run was started. Lock consistency and `git diff --check` passed. All implementation and documentation remain uncommitted for review.

## 2026-11-30 — Review fixes to the offline hypothesis prototype (ADR-049, uncommitted)

An independent read-only review found no blocking defect and five lesser ones, fixed on owner request with tests written first. (1) The stored hypothesis policy did not name its own method, so a later rule version would have reinterpreted it; the method is now a stored, validated field. (2) The prototype's limitations omitted "not proven audible masking"; restored. (3) Coverage rows reused the screened rule's wording; they now state a provisional hypothesis. (4) ADR-049 and the previous entry were imprecise: v001 hashed four source files and its runner, not its inputs; and "offline" is enforced for provider paths only, since custom coordinator wiring without a provider binding could admit a hypothesis-based proposal. (5) The default rule's report wording is now pinned literally. Public request-construction, decision-maker, parser and provider-bound-run barriers are tested. The emission rule, method version and thresholds are unchanged.

Evidence: the new tests failed before the implementation (identity first, then nine wording cases). The pinned default-wording tests are characterization tests that passed before and after; three wording mutants in a throwaway copy made them fail, as did mutants of persistence, method validation and the three provider barriers. The default rule equals the committed rule on 327 scalar combinations, byte for byte. The saved HT02 default reports replay exactly and v002 repeats v001's one hypothesis per case: broader screening, not fault discrimination or perceptual evidence. v001 hashes were verified unchanged; its policy files no longer decode (missing method) and were never committed. No provider call, MIDI, reference audio or private record was used.

Final verification of these fixes: one isolated full run after the last source and test edit passed **7,825 tests, 4 skipped**, in 263.30 s (`uv run --locked --extra agent pytest -q -p no:cacheprovider --tb=short`). Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-11-30 — Hypothesis agent-integration planning only

Inspected committed checkpoint 1a77437, provider binding, packet/schema construction, coverage refusal and core decision gate. Added draft plan `docs/superpowers/plans/2026-11-30-hypothesis-agent-integration.md`. Recommends informational hypotheses first, a core barrier against using them as diagnosis-based action authority, additive frozen provenance, then explicit runtime composition and a separately authorized provider-only observation trial. The measurements do not establish fault, track attribution or gain direction; objectives remain an independent engineering basis. No implementation, tests, provider/MIDI call or dataset access was performed. Draft and this entry remain uncommitted.

## 2026-11-30 — Hypothesis interface Increment A (ADR-050, uncommitted)

Implemented informational hypothesis projection under explicit context, packet/prompt v5, an additive hypothesis binding, schema exclusion and parser/core-gate barriers. Objective proposals remain independently gated; no default threshold or measurement changed. Initial tests reproduced direct custom-wiring admission and missing context/binding names. Cross-family provenance was then reproduced with a failing refusal test and fixed. Additional compatibility/control tests were not all written before implementation; only the recorded failing tests are claimed as red/green. The first broader focused run passed 1,098 tests with two deliberate packet-key/version baseline failures; the corrected interface set then passed 45 tests. Two earlier parser-test failures were fixture key errors, corrected before testing the parser behavior. Full suite pending at entry time. No provider, MIDI, dataset access, export, install or commit occurred.

## 2026-12-01 — Increment A verification after interruption

The full run started on 30 November completed with 7,840 passed, 4 skipped and two subprocess timeouts, in 54,228.98 seconds (15:03:48). Failures: `test_a_crash_during_or_after_a_continuation_is_refused[intermediate-after_second_write_observed-RunInterruptionCode.INTERRUPTED_BEFORE_SUSPENSION]` and `test_a_crash_at_the_commit_step_is_decided_by_the_committed_rows_only[commit_after-True]`, both in `test_run_restart_subprocess.py`. The elapsed time is abnormal; sleep is a possible cause, not established. After confirming the original process had exited, an isolated warnings-as-errors rerun of that whole file passed all 18 tests in 24.72 seconds, without source changes. The original failures remain recorded and are not claimed to be explained. A fresh isolated full suite was then started, with complete output retained in a local temporary log.

Final Increment A verification (2026-12-01): fresh isolated full suite **7,842 passed, 4 skipped**, in 249.38 s. The two timeouts from the earlier 15-hour run did not reproduce; their cause remains unestablished. The affected subprocess file separately passed 18 tests with warnings as errors. Ruff lint and formatting (337 files), lock consistency, CLI help and whitespace checks passed. Seventeen new interface cases were added; no mutation-probe campaign was performed for this increment. All changes remain uncommitted.

## 2026-12-01 — Increment A review fixes (ADR-050, uncommitted)

An independent read-only review found no path from a hypothesis to an executed action and six lesser defects, fixed on owner request. (1) A run bound with the uncomposed hypothesis binding was accepted and then failed with an `AttributeError` after analysis; `RunRequest` now refuses it. (2) Under a hypothesis policy, a non-masking row of an unvalidated method became an action basis, contrary to ADR-050; it is now refused. (3) Model-facing text carried a stale "offline prototype only" sentence, listed hypothesis predicates as candidate requirements and did not explain the insufficiency flag or that strength is not confidence. (4) A blocked hypothesis was recorded as lacking evidence. (5) Two tests did not exercise what they named (one passed on a record constructor, one called only the gate); they now test the projection and a whole coordinator run. (6) The plan's mapping pin was missing and its "before charging" order was not built; the mapping is now pinned and the order is recorded as a deviation.

Evidence: nine of the new or rewritten tests failed before the fixes for the intended reasons (one more failed on a fixture error, corrected); the remaining additions are controls that passed from the start. Ten source mutants in a throwaway copy each made a test fail. A mixed hypothesis/diagnosed packet rests on a deliberate bypass in tests, not on a real diagnosis. No threshold, measurement, dataset file, provider or MIDI call; no runtime activation; Increment B is not started.

Final verification of these fixes: one isolated full run after the last source and test edit passed **7,857 tests, 4 skipped**, in 265.03 s. Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — Increment B runtime-composition plan (documentation only)

Inspected clean committed Increment A (`955b3ba`), the generic hypothesis binding/request refusal, runtime create/reopen/assembly, loop analysis/diagnosis provenance, evidence replay and status consumers. Added `docs/superpowers/plans/2026-12-01-hypothesis-runtime-composition.md`. Recommends one additive owned hypothesis binding with runtime settings, retaining refusal of the generic binding; explicit schema-3 mode with old schemas remaining screened; coordinated consumer/status support before CLI exposure; simulated restart/authority/action-barrier checks; no changes to thresholds or action authority. Underlying source-policy access must not replace the outer method when validating diagnosis. No implementation, tests, provider/MIDI calls or dataset access occurred. Plan and this entry remain uncommitted.

## 2026-12-01 — Increment B1: owned hypothesis runtime composition (ADR-051, uncommitted)

Implemented tests-first on owner request from the composition plan: an owned hypothesis binding, closed request admission, the separation of measurement policy and outer method, all runtime consumers, reopen and read-only status. Run-file and CLI selection (B2) are untouched. Existing binding bytes are pinned by digests computed at `955b3ba` before the change.

Evidence, in stages. Before any implementation the new tests failed on the missing names. With only the records, admission and create in place they failed at each consumer, and then passed consumer by consumer: assembly, loop provenance, evidence replay, reopen recognition, reopen order and status. Four screened cases failed before the order change because the provider transport was constructed before evidence verification. Tests that passed from the start are controls, not failing-first evidence. The targeted set passed 913 tests.

Fixture faults found and corrected in the new tests, not in the product. (1) Two tests altered evidence through a constructor that already refuses it. (2) A core-gate test could silently skip its assertion; it now asserts the actual refusal. (3) The new-process test was intermittent: the parent rewrote the input WAVs after the run had started, and a DOUBLE WAV header holds a timestamp, so the hash changed when the second changed. The runtime refused the altered input and restored the fader, as intended. The fixture now writes inputs before the run; eight repetitions then passed.

Mutation probes, one at a time in a complete throwaway copy: 16 distinct guards (request admission, settings, outer method, other-family rows, mode validation, mapping, owned types, evidence verification, classification, plan digests in loop and replay, policy identity, transport order, status digest) each made a test fail. One probe was first not applied because of line endings and was repeated; the policy-identity probe is caught by Increment A's test file, not the new one.

No provider call, MIDI device, installation, dataset access or live operation. No threshold, budget, acceptance or recovery change. Contract behavior only: no fault discrimination or perceptual evidence.

Final verification of Increment B1: one isolated full run after the last source and test edit passed **7,945 tests, 4 skipped**, no failures, in 364.26 s (`uv run --locked --extra agent pytest -q -p no:cacheprovider --tb=short -rf`, output retained in a local temporary log). Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — Increment B1 review fixes (ADR-051, uncommitted)

A self-review by the implementing assistant, not an independent one, probed 57 damaged run stores per mode, 17 damaged reopen states, ownership, duplicates, transport failure and the recovery view. No repeated call or write and no lost acceptance authority was found. Three issues were fixed tests-first on owner request: (1) deeply nested stored data escaped as `RecursionError`, so one damaged store crashed the whole `daw status` listing and a failed owned open kept its lock; (2) unusable recorded settings, audit stores and FL journals were refused with raw exception types, shown by the CLI without a reason; (3) a refused reopen could create a missing FL journal or change an empty audit store. Issue (1) and the order behind (3) predate B1. Remaining known limits are listed in ADR-051.

Evidence: all 39 new tests failed before the fixes. Ten guard mutants, one at a time in a complete throwaway copy: nine failed a test at once; the FL-journal error conversion survived because an earlier check caught the fixture's damage, and is now covered by a well-formed journal of another session (two further test cases, which passed on the fixed code and fail under that mutant). Targeted set: 891 passed. Simulated transports and synthetic files only.

Final verification of these fixes: one isolated full run after the last source and test edit passed **7,986 tests, 4 skipped**, no failures, in 328.49 s. Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — Codex review of Increment B1: deeply nested FL journal rows (uncommitted)

The independent Codex review reproduced a defect the self-review had left untested: the FL command journal parses its rows with its own decoders, so a fingerprint-consistent deeply nested ledger record raised `RecursionError`, crashed `daw status` and reopen, and both constructors missed closing the database. Fixed tests-first for ledger records, command requests, wire commands, outcomes and grants; both constructors now release the connection on any failure. A refused open leaves the journal bytes unchanged, and a reopen builds no external transport.

Evidence: 27 new test cases failed first for these reasons, including a held database; six further errors were unusable parameter names, corrected. The new `tests/unit/test_deeply_nested_stores.py` gives 24 failures and one control pass on plain `955b3ba`, and 25 passes there with only the codec and FL journal changes, so this part can be committed separately from B1. Eight guard mutants in a throwaway copy each made a test fail. Targeted set: 1,185 passed. ADR-051 now separates unchanged successful screened semantics from intentionally changed refusals. Two status-consistency issues (copied and stripped stores) remain open before B2. Simulated transports and synthetic files only.

Final verification: one isolated full run after the last source and test edit passed **8,020 tests, 4 skipped**, no failures, in 374.88 s. Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — Pre-B2 read-only status identity consistency (uncommitted)

From clean checkpoint c529592, wrote ten parameterized regressions over disposable simulated runs. All ten failed before implementation: copied stores reported the original ID, stripped-binding stores returned suspended_resumable/exit 0, and copied rows obscured the original in ID-keyed listings. Added two status-only local checks after closing the run reader and before FL access: requested/stored ID equality, and provider evidence requiring a provider binding. Contradictions return unavailable under the requested ID; valid runs remain listed. No continuation/recovery change, audit/manifest access, transport construction, dataset access, provider/MIDI call, installation or B2 implementation. These checks do not authenticate data or infer provider origin if the binding and all provider evidence are removed. Tests assert byte-identical files, no downstream FL access and read-only guards. Verification pending at entry time.

Verification (2026-12-01): 318 focused status/CLI/architecture tests passed with warnings as errors; the subsequent isolated full suite passed **8,030 tests, 4 skipped**, in 417.76 s. Ruff lint and formatting (341 files), lock consistency and `git diff --check` passed. No source mutations or concurrent test suites were run. All changes remain uncommitted for review.

Status review corrections (2026-12-01, uncommitted): 14 new regression cases failed first for ordinary Windows copy filenames aborting listing and rejected provider evidence bypassing the missing-binding check. Listing now reports invalid discovered names individually as unavailable while valid runs remain shown; explicit invalid run IDs still give configuration errors, pinned by two controls. Both verified and rejected evidence require a binding. Read-only guards, JSON/plain output, no FL access for binding contradictions and byte-identical files are asserted. The first corrected status set passed 35 tests with warnings as errors, before the two controls were added. Exact case-sensitive identity comparison is documented. Copied/stripped-store recovery is a separate open issue to fix before live recovery; this status-only work changes no recovery authorization or behavior. Verification pending.

Status review-fix verification (2026-12-01): 37 focused status tests passed with warnings as errors; the subsequent isolated full suite passed **8,046 tests, 4 skipped**, in 432.05 s. Lint, formatting (341 files), lock consistency and whitespace checks passed. Fourteen regressions failed first; two explicit-input controls passed on the fixed source. No mutation campaign or overlapping suite was run. Changes remain uncommitted; copied-store recovery remains separately open.

## 2026-12-01 — Recovery identity consistency (ADR-051, uncommitted)

Tests-first on owner request, on top of the uncommitted status fixes, which were preserved. `tests/unit/test_daw_recovery_identity.py` (40 cases) uses disposable stores of real crashed child processes and simulated FL hosts. Before the change 37 cases failed and 3 were controls. The failures included an actual simulated restoration executed through a copied store with the original's fingerprint, previews and executions that reached FL access for copied, binding-stripped and rejected-evidence stores, an `AttributeError` on an unavailable snapshot, and an FL journal left held after a later failure (also in `status` and in refused orphan views).

Both recovery phases and status now share one check, applied before any FL access; every opened store is closed on refusal. The original run keeps its view, its fingerprint and its single authorized restoration after a refused attempt through a copy. Ten guard mutants, one at a time in a complete throwaway copy, each made a test fail. Targeted sets with warnings as errors: 66 and 872 passed. No live recovery, MIDI, provider call, dataset access or B2 work; no change to options, fingerprints, charges, budgets or accepted-edit protection.

Final verification: one isolated full run after the last source and test edit passed **8,086 tests, 4 skipped**, no failures, in 382.80 s. Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — Increment B2: run-file diagnosis mode (ADR-051, uncommitted)

After committing the reviewed status and recovery fixes (`0960b11`), implemented B2 tests-first. `tests/unit/test_hypothesis_cli.py` runs both modes through `main` with simulated external transports: schema 3 and older schemas, 18 invalid files refused with exit 2 before any store, journal, MIDI or provider construction, start in both modes, abstention, no change, a forged hypothesis action, objective acceptance, rejection with restoration, duplicate and new-process continuation, continuation with the run file kept, removed or changed to the other mode, and output labels.

Evidence: 38 of the 46 new tests failed before the change; 8 were controls. Three of those 38 also held a wrong expectation of my helper (it returns an exit code instead of raising) and one later failed only because its temporary path contained its own name; both corrected. Two B1 tests needed the updates named in the plan; one of them failed in the focused run because the new label contains the word it forbade. Eleven guard mutants, one at a time in a complete throwaway copy: nine failed a test at once; two survived because the strict envelope refuses the same files with a less helpful message, and fail now that the messages are pinned. Focused set before that correction: 873 passed, 1 failed as described; after it, 618 passed with warnings as errors.

No provider call, live MIDI, installation, dataset access or live trial. Contract behavior only; no fault discrimination or perceptual evidence.

Final verification: one isolated full run after the last source and test edit passed **8,132 tests, 4 skipped**, no failures (pytest exit 0), in 750.65 s. That is about twice the previous runs (328 to 433 s); the cause was not investigated, no other suite ran, and the run was moved to the background by a 600 s tool limit without being restarted. Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — B2 committed; provider observation prepared, dispatch blocked

Committed the reviewed B2 files as 7b1b2bb. Prepared a separate create-only HT01-provider-observation-004 package from the previous trial 003 run store read-only, retaining its already-approved objective and zero-write budget. Regenerated the informational hypothesis from saved observations, constructed the current v5 request and froze request/source/package hashes. No reference, condition mapping, audio or .env file was read by the preparation code. It is an observation of saved development evidence, not fresh measurements or mixing evaluation.

The requested one-call launch via uv --env-file .env was rejected by automatic approval review before process creation: explicit consent was required for this exact trial-derived payload to api.anthropic.com. No provider call, audit database, MIDI connection or fader write occurred and no retry was attempted. The prepared request and a consent brief are retained outside the repository at test/HT01-provider-observation-004. Existing trial 003's store hash remained unchanged. This log entry remains uncommitted.

## 2026-12-01 — Authorized HT01 provider observation 004 completed

After explicit user consent to the exact prepared 28,271-byte request and Anthropic destination, ran one provider-only call, claude-sonnet-4-6, maximum 2,048 output tokens, 60-second timeout, SDK retries 0. HTTP 200; 8,619 input / 1,161 output tokens. One audited decision call (three audit phases). Valid ProposeObjectiveAction: absolute Bass gain -0.25 dB toward the existing approved target; objective gate ReadyForAdmission. The model separated the informational hypothesis from action authority and recognized the exhausted write budget. The driver has no DAW collaborators: no admission/dispatch, MIDI connection, fader write or export. No new target was invented.

Request evidence verified; response reparsed exactly with recorded IDs and gate recomputation matched. The old trial 003 source store hash stayed unchanged. Results/hashes are in test/HT01-provider-observation-004/RESULT.md, verification.json and result-manifest.json. The pre-consent rejection record and frozen preparation manifest were preserved.

Reasoning limitation: the response overclaims that a Bass cut cannot increase the combined peak and that guards are respected before export. Component attenuation can reduce cancellation, so this is not a valid general guarantee; the claimed other-track peak dominance is also an assumption, not measured evidence. Record this as an explanation weakness and retain the existing fresh-export verification, not a new restriction. The -0.25 dB proposal sits exactly on both target/improvement boundaries. A measurement-derived engineering target, reused saved development evidence and one call establish neither independent fault detection, reliability nor perceptual/mixing improvement. No hidden reference, condition mapping, audio or .env file contents were read by the preparation/trial code; uv supplied the credential to the process without displaying it. Log changes remain uncommitted.

## 2026-12-01 — Exploratory mixing/evaluation policy plan (documentation only)

Owner challenged over-restrictive harness behavior and approved planning a simpler exploratory path. Inspected proposal/gate records, mandatory target/improvement criteria, verification/initial stopping and cut-only DAW profile/gate contracts. Added `docs/superpowers/plans/2026-12-01-exploratory-mixing-evaluation.md`. Recommends one explicit exploratory outcome, guard-only technical verification without dummy targets, either-direction choices, same action space for neutral conditions and private-reference scoring after decisions are frozen. Identifies the old 1 dB Bass-change guard and initial-success routing as additional couplings; a single widened gain number is insufficient. New control support and HT02 binding remain separate from reasoning freedom. No source changes, tests, provider calls, MIDI, dataset edits or live authorization. Prior trial log entries remain intact; this plan/log entry are uncommitted.

## 2026-12-01 — Exploratory proposals E1 (ADR-052, uncommitted)

Implemented E1 of the exploratory plan tests-first; the earlier uncommitted entries above were preserved. An explicitly exploratory run lets the decision maker propose a reversible gain trial without a diagnosed fault or approved target; guard-only criteria decide technical retention and make no musical claim. Device protocol, profiles, detector thresholds, budgets, acceptance authority and recovery are unchanged.

Evidence, in order. The core tests could not be collected before the records existed, so they show no staged failures of their own; after the records, gate and routing all 63 passed at once, including real renders in both directions. The interface tests then gave 24 failures, 23 errors and 6 passes before the interface existed, and 51 passes and 2 failures after it; both failures were faults of the tests. A wider run showed 104 failures, all pinned versions, enum members or inventories (83 from shared fixtures naming response schema 3); each was updated deliberately. Then 1,817 affected tests passed.

Guard mutants, one at a time in a throwaway copy. The first copy lacked `uv.lock`, which a reused offline test reads, so its second batch proved nothing and was repeated with a clean baseline; two mutants were first not applied because of line breaks and were repeated. Of 23 distinct guards, 20 failed a test at once; three survived and showed test gaps (an unavailable cited observation beside an available uncited one, the verified-state and time-limit rules of the new outcome, and one refusal message). Tests were added and these fail now. Old criteria and result encodings are pinned by digests computed at `7b1b2bb`.

No provider call, live MIDI, installation, dataset change or live trial. Contract behavior only: no model judgement, reliability, fault detection or perceptual evidence, and no live boost support.

Final verification of E1: one isolated full run after the last source and test edit passed **8,250 tests, 4 skipped**, no failures (pytest exit 0), in 489.20 s. Lint, `src`/`tests` formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — E1 review correction: meaning of `no_justified_action`

Codex review (118 focused tests rerun and passed; full suite not rerun by the reviewer) found that the request still defined `no_justified_action` by problem candidates and approved objectives only, also when just the exploratory route was available. That overlooked the new route and could bias the decision maker towards abstaining; it was not tested, because the E1 tests checked selected prompt fragments. The meaning now covers every proposal route and says that availability does not require a proposal. Policy, gate and versions are unchanged: packet and prompt v6 were never sent to a provider.

A regression over the complete built request (system text, packet and output schema, with no candidate, no hypothesis and no objective) failed first on the old sentence. It also listed the trial's own description, which says the trial needs neither basis; that sentence is correct and is excluded by name. Afterwards 1,583 affected unit and architecture tests passed, with lint, formatting, lock and `git diff --check`. The full suite was not rerun after this wording change. The four design choices reported for E1 were accepted in review.

## 2026-12-01 — E2 HT02 proposal-only observation specification (draft)

From clean E1 checkpoint 1ed68f9, inspected the parent plan, neutral offline analysis runner and public context/budget contracts. Added `docs/superpowers/plans/2026-12-01-e2-ht02-provider-observation.md`: three neutral HT02 cases, identical direction-neutral intent, hypothetical +/-3 dB Bass proposal range, guard-only criteria, no objective/minimum improvement, one proposed provider call per case and no executor or MIDI. Prospective attempt/render budget representation is explicitly distinguished from live capability to avoid the exhausted-budget confound. Exact requests must be frozen before separately authorized dispatch; private labels/reference scoring occurs only after responses are frozen. No private condition/reference files, audio, credentials or evaluation key were read; no preparation code, tests, provider calls, MIDI or dataset edits occurred. Plan/log entry remain uncommitted.

## 2026-12-01 — E2 HT02 exact requests prepared (no dispatch)

After owner approval of preparation settings, created only evaluation/e2-ht02-proposals-v001 under the house study. Frozen requests for case-001/002/003 are 29,514 / 29,513 / 29,517 bytes respectively. Same direction-neutral context, hypothetical Bass [-3,+3] dB choices, guard-only criteria (Master peak -1 dBFS ceiling and Kick delta 0.1 dBFS), no targets/improvements/objectives, prospective attempt/render budgets and independent empty histories. Provider proposed: claude-sonnet-4-6, temperature 0, at most 2048 output tokens and 60 s per call, no retry. Calls authorized/performed now: zero.

Decoded/validated the saved neutral analysis records; reloaded prepared manifests and verified raw evidence through DirectionalMaskingAnalyzer.verify_evidence, and verified all 18 original input hashes. Regenerated the current hypothesis report without changing its rule/thresholds. Exact reconstruction of all three requests passed. Context, criteria, limits and gain choices are identical across cases, apart from legitimate state/data/provenance/identity differences. A check run patched provider transport, MIDI/controller, audit creation and new analysis entry points to fail if reached; none was reached. Preparation has no dispatch/executor path. No private condition/reference file, audio decoding, .env or credential was read; no current FL inspection, provider call or original-data change occurred.

Source commit 1ed68f9 and source/runner/protocol/input/evidence/request hashes are frozen in manifest.json; preparation-checks.json and README.md provide the exact payload review. Separate user approval of these three outbound payloads to Anthropic is required before any call. No production code change or full-suite rerun was needed for this experiment-only preparation. Plan and research-log changes remain uncommitted.

## 2026-12-01 — E2 HT02 observation completed; uniform cuts did not discriminate conditions

After explicit user approval of the three exact frozen request bodies to Anthropic, made one call per case, claude-sonnet-4-6, temperature 0, maximum 2048 output tokens, 60 s timeout, retries 0. Three HTTP 200 responses, three valid ProposeExploratoryAction results: t02 additional gain -1.5 dB in every case. Each core gate was ReadyForAdmission and each hypothetical bounds/protection check passed; no real admission or execution occurred. Total usage 25,972 input / 2,986 output tokens. No MIDI, render, write, export or acceptance.

The dispatcher checks the exact authorized request hash and refuses a second send; its thin guard was exercised locally with a labelled non-network sink. All source/neutral-input/raw-evidence hashes verified before and after the batch. Request evidence verified and all three responses reparsed exactly with their recorded IDs; all gate results recomputed exactly. Nine audit phases describe three unique calls. Frozen outcome hashes were verified before a separate stdlib-only private metadata evaluation. No reference audio was read. The provider runner imports/reads neither the evaluation key nor the evaluation script.

Private post-response comparison: case-001 is the nominal Bass-down condition and the cut goes opposite to restoring the preparation; case-002 is the unchanged control and receives a change; case-003 is the nominal Bass-up condition and the cut is in the restorative direction. Descriptive direction count 1 of 2 perturbed conditions, with a change on the one control. This is not a general accuracy estimate or proof of audio improvement/harm. The three cases are variants of one development composition, the investigator knows its history, and no candidate was rendered. Original metadata records actual exported changes differing from nominal +/-3 dB; no physical fader ground truth is invented.

Reasoning: the model repeatedly treats the one-direction Bass->Kick hypothesis and clear-Kick intent as reasons to cut, even while acknowledging low Bass RMS. Case-001 calls 1.5 dB the smallest likely measurable step without supporting evidence. Several assertions predict guard safety before an export exists. The behavior warrants investigating a directional heuristic, not attributing cause from three calls, changing thresholds to match labels, or adding more gates. Preserve the negative result before further experiments. Results: evaluation/e2-ht02-proposals-v001/RESULT.md and postcall-verification.json; private comparison: private/evaluations/e2-ht02-proposals-v001/RESULT.md. No production code change; plan/log entries remain uncommitted.

## 2026-12-01 — E2 comparison without the interaction hypothesis prepared (no dispatch)

Prepared the three HT02 requests again without the Bass-to-Kick interaction hypothesis, to see later whether it contributed to the three identical -1.5 dB proposals. Create-only folder: evaluation/e2-ht02-no-hypothesis-v001 under the house study. Production code unchanged (source hash equals E2's). Provider calls, MIDI, renders and writes: zero. The 55 original experiment files are unchanged byte for byte.

Each request keeps the state, measurements and their order, intent, permissions, criteria, budgets, options, empty history, response schema and model settings. Twelve content differences per case remain, plus aliases of a new run ID: the omitted hypothesis and its wording; a coverage row that keeps its limitations but states no diagnosis result (`unavailable`) and names the configured source method; and a distinct packet label. The screened rule was not run instead, because its result would be a substitute diagnosis. The hypothesis wording is constant in production and cannot be omitted there; the preparation overrides it in its own process under its own version labels.

Labelled scripted replies through the existing decision maker, parser, audit, evidence check and gate: -3, -1.5, +1.5 and +3 dB ready for admission, no change keeps the state, abstention declines, in all three cases. This is contract behavior only.

Interpretation fixed beforehand in the folder's README.md: a changed proposal suggests sensitivity to the removed bundle (hypothesis, wording, coverage row); an unchanged one does not establish irrelevance, since the measurements, the stated direction and the intent remain. One call per case cannot separate sources of model variability. The three calls need separate approval.

No private mapping, reference audio or evaluation label file was opened. The preparer had read this log, which states the case mapping and the E2 outcomes, so the preparation is not blind; nothing case-specific was chosen. Changes remain uncommitted.

## 2026-12-01 — E2 comparison corrected after review: v002 (no dispatch)

Codex review of the prepared comparison recommended two corrections; its offline checks passed and the other choices were accepted. Both change the payloads, so they are in a new create-only folder, evaluation/e2-ht02-no-hypothesis-v002; v001 stays unchanged and was never dispatched.

First, v001 had presented the 0.25 fraction under `candidate_requires_all`, a requirement of a rule that did not run and a possible push towards no change. v002 keeps `informational_screened_fraction_cutoff` exactly as in E2 and states no requirement of that rule. Second, the model saw only `unavailable`; v002 states in the glossary beside the empty list that interaction diagnosis was deliberately not supplied and that measurements and coverage limitations remain available. That statement is part of the treatment and may itself influence the model.

Ten content differences per case remain, plus aliases. The requests rebuild exactly; a second standard-library check passes; scripted replies at -3, -1.5, +1.5 and +3 dB, no change and abstention give the expected gate results in all three cases. The 55 original files and v001 are unchanged byte for byte, and production code is unchanged. Provider calls, MIDI, renders and writes: zero. Dispatch needs separate approval of the three new hashes. Changes remain uncommitted.

## 2026-12-01 — E2 comparison v002: dispatch script written for review (not run)

On the owner's request, wrote dispatch.py in evaluation/e2-ht02-no-hypothesis-v002, derived from the E2 script: it runs inside the comparison interface and starts only with the three approved request hashes as arguments. One addition beyond the documented procedure: the E2 script continued after a cut-off body with HTTP 200; this one stops, as the procedure requires, and also when request evidence is not verified.

Checked offline in a throwaway copy of the neutral inputs and saved evidence, with a labelled scripted transport, a dummy credential and the network blocked (dispatch_offline_check.py). Ten runs: three answers give three exact sends; a rerun, missing or reordered hashes and a changed file are refused without a send; an invalid answer counts and the next case proceeds; timeout, HTTP 529 and a cut-off body stop the batch. This is contract behavior only. No provider call, MIDI, render or write; nothing was dispatched, and the original files are unchanged. Dispatch still needs explicit approval.

## 2026-12-01 — E2 comparison v002: credential check corrected after review (no dispatch)

Codex review accepted the dispatcher, its check order, stop rule, exception handling and consent wording, and found the offline credential check and its report wrong. Reproduced: rerun from the folder, the first check reported a leak in all ten rows, because the saved script contains its own fixed dummy text. Its earlier negative result also established nothing, because the scripted transport never used the credential. The first report's statement that the credential appears in no written file is withdrawn.

dispatch_offline_check_v2.py replaces it: a random credential per scenario is really sent by the existing transport class to a non-network stand-in; it appears in no file of the copy and no output, as plain, base64 or hexadecimal text; and a planted copy is found. Eleven scenarios and one rerun are now asserted, including a token-limited answer and a refusal, which count; all pass. dispatch-review-v2.json corrects the report. dispatch.py, payloads, production code and original files are unchanged. No provider call, MIDI, render or write. Post-call verification is written after the responses are frozen, with the comparison rules already fixed.

## 2026-12-01 — E2 comparison v002 completed: two of three proposals changed direction

After explicit owner authorization of the three exact v002 payloads, made one call per case (claude-sonnet-4-6, temperature 0, no retry): three HTTP 200 responses, 23,363 input and 2,581 output tokens, three valid ProposeExploratoryAction results on t02, gate ReadyForAdmission. With the hypothesis (E2) all three proposals were -1.5 dB. With it withheld: case-001 +1.5 dB, case-002 -1.5 dB, case-003 +1.5 dB. No MIDI, render, write, export or acceptance; the private key was not read.

By the rules fixed beforehand this is "some change": suggestive at most of sensitivity to the removed bundle (hypothesis, wording, coverage row, withheld statement), not proof of cause and not evidence that either choice is better. One call per condition cannot separate it from model variability; the cases are variants of one composition. The unchanged case-002 still argues from the retained Bass-to-Kick measurements; the other two cite only RMS and peak.

Reasoning weaknesses: case-003 says raising Bass brings it closer to Kick, although it starts above Kick; it also bounds the combined peak without basis, and other answers expect guard safety before an export; case-001 treats an RMS gap as imbalance without a norm. Amount (1.5 dB) was the same in all six answers and none chose no change; nothing here explains that.

Offline verification: frozen hashes, exact rebuild, reparse with recorded IDs and gate recomputation agree; nine audit phases; 55 original files unchanged; no file contains the credential. The first verification run failed because the check supplied one recorded ID where two are needed; it was corrected without touching responses. Results: evaluation/e2-ht02-no-hypothesis-v002/RESULT.md and postcall-verification.json. Production code unchanged; changes remain uncommitted.

Open questions: whether the direction change repeats under repeated calls in both conditions, and why the proposed amount never varies.

## 2026-12-01 — Checked reasoning instructions, prompt v7 (ADR-053, uncommitted)

After the E2 observations the owner approved exact wording for two edits of the system prompt. It now asks for measurement, assumption and judgement to be kept apart, for the direction of claimed numerical relationships to be checked, for the amount to be explained without an unsupplied minimum step, and for guard outcomes to be treated as predictions; no change and abstention stay normal. No rejection rule, threshold, response field, preferred direction, HT02 example or second agent. Packet, glossary and response schema are unchanged; runs under prompt v6 stay readable and are not continued, and results must not be pooled.

Tests first: the four pinned versions and a new test over the complete built request failed (5 failures), then passed; the implemented text equals the approved wording exactly. Afterwards 1,584 affected unit and architecture tests passed. No provider call, live MIDI or dataset change. The earlier experiment records were not touched; the scripts that pin the v6 source stop on this one and need a checkout of 1ed68f9. The instructions are sent; whether the model follows them is not established.

Final verification of prompt v7: one full run passed 8,252 tests, 4 skipped, no failures (exit 0), in 515.16 s; documentation was edited while it ran. Afterwards only a comment in one new test line was removed for the formatter, and that file passed again (55 tests). Lint, formatting, lock consistency and `git diff --check` passed. Everything remains uncommitted.

## 2026-12-01 — E2 comparison of prompt 7 reasoning instructions prepared (no dispatch)

At HEAD 53cabfd, prepared the three hypothesis-withheld HT02 requests of e2-ht02-no-hypothesis-v002 again under the prompt 7 passages, in the create-only folder evaluation/e2-ht02-prompt7-v001. Production code unchanged. Provider calls, MIDI, renders and writes: zero; no dispatcher was written.

Per case exactly one content field differs from v002, the system text, and only by the two approved passages (826 bytes); 79 alias strings differ with new run IDs, with the same order and identity of every reference. The local prompt label is e2.ht02.claude_prompt@7-variant-2; the packet label and all other content are those of v002. Requests rebuild exactly, a standard-library check agrees, and scripted replies in both directions, no change and abstention give the expected gate results. All earlier experiment files (55, 28 and 58) are unchanged; their source-pinned checks were not modified or called and need the E2 source.

Four descriptive review items and their categories are fixed in the folder's README.md before any call. Limits stated there: one call per case, related variants, and passages and rules written after reading earlier answers to the same cases, so this is no independent test and not blind. No private mapping, reference audio or evaluation label was opened. Payloads await review; changes remain uncommitted.

## 2026-12-01 — E2 prompt 7 dispatcher written for review (not run)

On the owner's request, derived dispatch.py in evaluation/e2-ht02-prompt7-v001 from the reviewed v002 dispatcher (hash verified first). Apart from comments, only the source of the interface, situations and coverage helper differs; one call per case, separate audits, exact-hash single send, no retries and the stop rule are unchanged. It starts only with the three request hashes. The asserted offline check, also derived from v002, passes eleven scenarios and one rerun with the real transport class over a non-network stand-in. No provider call, MIDI, render or write; earlier experiment files are unchanged. Dispatch needs separate authorization.

## 2026-12-01 — E2 prompt 7 comparison: rules clarified, v002 ratings frozen (no dispatch)

Review accepted the v002 import, the rules with a clarification (qualifying a statement does not excuse arithmetic that contradicts supplied values; an explicitly uncertain musical judgement is not automatically an error) and the limitation wording, and asked for the v002 ratings before dispatch. rules-clarification.md holds both and the reading conventions. The three v002 responses are rated in baseline-ratings.json, with excerpts checked as exact quotes of the recorded responses and ambiguities listed, and frozen in baseline-frozen.json.

Issue present: numerical consistency in case-003 only; separation in all three; direction and amount in none, each with a thin explanation of 1.5 dB noted as an ambiguity; guard predictions in all three, each with qualified wording elsewhere. These are descriptive and not blind: the rater knows all earlier answers, and the prompt passages were written from them. No provider call, MIDI, render or write; payloads, dispatcher and earlier files are unchanged.

## 2026-12-01 — E2 prompt 7 comparison completed: no improvement established

After explicit owner authorization of the three exact payloads, the reviewed dispatcher made one call per case (claude-sonnet-4-6, no retry): three HTTP 200 responses, 23,787 input and 2,736 output tokens, three ProposeExploratoryAction results of +1.5 dB on t02, gate ReadyForAdmission. Against v002, case-002 changed from -1.5 to +1.5 dB; the other two are unchanged. No MIDI, render, write, export or acceptance; the private key was not read.

Ratings under the frozen conventions, with the v002 baseline unrevised: numerical consistency issue in case-002 (new: 1.5 dB of a 2.3 dB gap called halving) and case-003 (as in v002); separation issue in case-002 and case-003, none observed in case-001 (v002: all three); direction and amount none in either set, where the lenient convention could not show a change; guard predictions issue in case-001 and case-003, none observed in case-002 (v002: all three). Ambiguities and excerpts are recorded. case-003 says the gain narrows the gap and, in the same sentence, that Bass is already louder.

The answers now name the amount as a judgement and the peak guard as a prediction, but still contradict values and claim guard safety in places. No improvement is established and no difference can be attributed to the wording: one call per case, different times, related variants, one informed rater, and passages written from these same cases. All nine E2 answers so far use 1.5 dB.

Offline verification: exact rebuild, reparse, gate recomputation, nine audit phases, unchanged earlier files, no credential in any file, all excerpts exact quotes. Results: evaluation/e2-ht02-prompt7-v001/RESULT.md. Production code unchanged; log entries remain uncommitted.

Open questions: why the amount never varies, whether the direction under one condition is stable over repeated calls, and whether any instruction makes the model check a relationship it states.

## 2026-12-01 — HT01 engineering trial 005 drafted (planning only)

Committed the prompt 7 comparison log as eb8373f. Inspected project, calibration, baseline, export and recovery requirements read-only and drafted docs/superpowers/plans/2026-12-01-ht01-engineering-trial-005.md: one prescribed Bass cut of exactly 0.5 dB on the only calibrated scope, the trial 003 criteria with a fresh Kick control export, one provider call, one write, three recovery operations, and separate authorization gates.

Findings: the installed device pair equals the repository pair; the saved trial project holds the calibrated title; the five stems of three baseline exports are byte-identical and Master differs by at most 1 LSB in 8 to 10 samples with equal peak; the FL journal has no commands. At -0.25 dB the projected Bass RMS equals the existing target exactly, so a correct write could fail within its 0.05 dB tolerance; -0.5 dB leaves 0.25 dB. A scratch run file passed the parser and preflight in memory. The export instructions and the R6 plan conflict with FL's split-export file names; the draft proposes staging and copying. After acceptance the journal records the new fader, so an unsaved project would later be refused as drift; the draft asks the owner to choose.

No code, device or calibration change is needed. Missing: owner decisions, an operator baseline declaration, a run package and an offline rehearsal. No provider call, MIDI, installation, save, export, write, reference file or private map was used. The preparer is not blind to HT01's history. Plan and log entry remain uncommitted.

Review correction of the HT01 trial 005 draft (same day): the first draft said that every import refusal leaves the run awaiting corrected files. That holds only for the preliminary file checks of `daw continue`; an import rejected after continuation began ends the attempt and enters automatic recovery (code and ADR-037/038 checked). It also mixed authorizations: the authorized trial includes the coordinator's existing automatic recovery in `start` and `continue`, which may have run before the operator sees a stop, while manual `daw recover` operations stay separate. Both statements are corrected. No package was prepared: the owner's baseline export declaration and objective/action approval are still missing and were not invented.

## 2026-12-01 — HT01 trial 005: earlier confirmations reviewed; baseline declaration settled

On the owner's request, reviewed the research log, the Claude transcripts of this project and the owner's turns in the local Codex transcripts of 26 to 30 November instead of asking again. Section 12 of the trial 005 plan separates owner statements (routing, full song, dialog screenshot, trial copy and both exports, identical settings, dithering disabled, objective and guards) from file evidence (byte-identical stems in three exports, Master equal to the stem sum within -98.9 dBFS, dates, last reading). No baseline detail has to be repeated. The current FL state cannot be settled from records and is checked at the read-only inspection. Three owner decisions remain open: the exact -0.5 dB as an engineering demonstration, reuse of the recorded objective and guards, and the export and Save As steps.

Disclosure: a keyword filter excluded messages with private terms, but two owner messages about how HT01 was prepared were still displayed to the assistant. They are not reproduced, entered no file or configuration, and were not used for the action. No private folder, reference audio or map was opened, and no live operation was made.

## 2026-12-01 — HT01 trial 005 package prepared and rehearsed offline (gate A)

The owner approved, for offline preparation and rehearsal only: exactly -0.5 dB or no action, the existing objective and guards with their recorded approval time, and the staging, copy, hash and Save As procedure. Recorded here at 2026-12-01T21:14:50Z; no earlier time is claimed. Created test/HT01-engineering-trial-005 (create-only): neutral copies of baseline-a, a tool file with the existing FL journal, and a run file that differs from trial 003 only in the approved points, the Kick control stem, one write and one added producer statement. A first attempt stopped in the package's own check, which read the retry policy from the wrong record; it was moved aside and repeated.

Rehearsed exactly that run file through the CLI with simulated FL, scripted provider replies, computed exports and a copy of the FL journal: 23 scenarios with asserted results, covering acceptance, five rejections with exact restoration, eight answers without a write, preliminary file refusal and correction, write failures, and prechecks. Two findings: the draft plan wrongly said that any off-target write blocks the conversion (only a missed dB change does; a misplaced write is uncertain and is resolved by restoration), and a rejected candidate prints a limit keyword, so the recorded lines must be read. Both are documented; no code changed.

The outbound request of the rehearsal contains no path, file name, projection or private term. Simulated contract behavior only: no live control, rendering or model evidence. No provider call, MIDI, save, export or write; the real FL journal is unchanged. Plan, package and log await review; nothing is committed.

## 2026-12-01 — HT01 trial 005: review corrections to the package (no live step)

Codex review found that the package check did not compare the recorded source, lock and device hashes, and that the plan overclaimed that Master matching the stem sum rules out a mute or solo. Added verify.py: before-gate-b compares package, source, uv.lock, repository and installed device files, project and FL journal, and runs the parser and preflight; immutable is for after gate B, when the journal has an expected new row and is recorded separately. Seven altered pins and a missing installed folder were each detected. The plan now says only that the exported files are consistent with each other; the same overclaim had also been stated to the owner in chat. rehearse.py no longer rewrites the frozen example request. The producer statement's provenance and the meaning of captured_at are documented. run.json, tool.json, inputs and prepare.py are unchanged, and the rehearsal passed again (23 scenarios). Simulated only; no provider call, MIDI, save, export or write. Nothing is committed.

## 2026-12-01 — HT01 trial 005 gate B: inspection timed out, stopped

After explicit owner authorization of gate B only, ran `daw start` once without confirmation (21:56:46Z, commit fc3ac96, run ID ht01-engineering-005) with a placeholder credential. verify.py before-gate-b had passed. Result: exit 4, "the fresh inspection failed: inspect timed out". No reading was obtained, so title, insert, build and fader are not checked. No provider call or fader write was made; no run store was created and the run ID is unused. The FL journal gained one inspection ID (6 to 7; 0 commands, 0 ledger entries; 5c8f81c2 to 3d48a7ca). Not retried.

Local facts without MIDI: FL64 is running with an empty window title, loopMIDI is running, the Thesis Bridge ports report OK (each listed twice), and the installed script files match. Which project, script and port settings are active is unknown; the cause is not established. An earlier timeout was consistent with a port-number conflict, which is not evidence about this one. Records: test/HT01-engineering-trial-005/gate-b. verify.py immutable passes. Gate C is not reached; another inspection needs new authorization.

## 2026-12-02 — HT01 trial 005 gate B, second attempt: exact starting reading

After the timeout, the owner opened HT01-engineering-trial-004.flp, sent a screenshot of the MIDI settings (output Thesis Bridge Reply and input Thesis Bridge Cmd, both v2 on port 20, no other enabled entry) and the v2 script header, and separately authorized one new inspection. From fc3ac96 with verify.py immutable passing and the journal at its recorded post-timeout hash, `daw start` ran once without confirmation and with a placeholder credential. Exit 4, the expected first-session refusal: title, insert and build were accepted, and the fresh reading is normalized 0.9056249996647239, dB 2.982499599456787, exactly the declared start. No provider call, fader write or run store; run ID ht01-engineering-005 still unused. The FL journal gained one more inspection ID (7 to 8, no commands). Records: test/HT01-engineering-trial-005/gate-b-2. Which earlier setting caused the first timeout is not established. Gate C is not authorized.

## 2026-12-02 — HT01 trial 005 gate C: proposal admitted, pre-write inspection timed out, no write

After explicit owner authorization of gate C, ran `daw start` once with the exact confirmation (commit fc3ac96, verify.py immutable passing, journal at its post-gate-B hash, credential from .env, not displayed). Outcome: exit 0, FAILED: execution_preparation_failed, final project state unchanged. The pre-check inspection read the exact start. One provider call (claude-sonnet-4-6, prompt 7, HTTP 200, 8,561 input and 1,073 output tokens, 28.1 s) returned a valid ProposeObjectiveAction of Bass -0.5 dB; the gate, admission and DAW plan passed. The inspection immediately before the write was dispatched at 08:35:03.777Z and timed out after 5 s, so the run ended before any write. Usage: decision calls 1/1, attempts 1/1, recovery 0/3, DAW writes 0/1. The FL journal has 10 inspection IDs and still 0 commands and 0 ledger entries. The run is terminal and its ID is spent.

Reasoning note: the expected effect says the -0.5 dB change gives "a shift of exactly 0.25 dB which matches the required delta", while its reasoning states the correct shift of about 0.5 dB; guard outcomes were called predictions.

Two of four bridge inspections since 2026-12-01 timed out (gate B first attempt, and this pre-write one about 29 s after a successful one); the cause is not established. The outbound request contained no path, file name or private term. Records: test/HT01-engineering-trial-005/gate-c. No retry. A further attempt needs a new run ID, a new run file and separate authorization.

## 2026-12-02 — FL bridge timeouts: the device answered; read-only probe written (not run)

The owner pasted FL Studio's script output: the inspection that timed out before the gate C write (inspect_6a0bd1...) is logged by the device script with status ok, as are the two inspections that succeeded. The script therefore received the command and answered, but the reply did not reach the runtime within its 5 s timeout. Successful replies in all saved logs arrived in about 16 ms. Whether the reply arrived late or was lost on the virtual MIDI port is not established; FL's log has no timestamps. A reading of the transport code (fresh connection per inspection, input started before the send) found no obvious fault.

On the owner's request, wrote test/HT01-bridge-probe-001/probe.py, outside production code: rounds of 30 s idle with no port open, a fresh connection, one inspect, then listening for 30 s and recording every arriving message with its time after the send. It sends only inspect, makes no write or provider call, uses no run store or FL journal (inspect IDs are logged), writes a create-only log and starts only with an explicit authorization flag. An offline check with simulated replies (on time, after 7 s, never, after 29 s, and a stray message) passed, as did refusals of out-of-range settings without opening a port. Running it against FL Studio needs separate authorization; ten rounds take about ten minutes.

## 2026-12-02 — FL bridge probe: 2 of 10 inspections got no reply, none late

After owner authorization, ran test/HT01-bridge-probe-001/probe.py once (08:52:24 to 09:02:24Z; hash checked; 10 rounds of 30 s idle, fresh connection, one inspect, 30 s listening). Eight replies arrived immediately, each with the exact start reading (fader unchanged). Rounds 3 and 5 received nothing within 30 s; no message arrived late and no stray message appeared. A longer timeout would therefore not have helped. Whether the command or the reply was lost depends on whether FL's script output logs those two IDs; that is not yet checked. No write, provider call, run store or FL journal use. Log: probe-run-1.jsonl.

## 2026-12-02 — FL bridge: the device sent every reply; probe 2 written (not run)

The owner pasted FL's script output after the probe: all ten probe IDs, including the two that received nothing, are logged with status ok. The device script prints that line only after its midiOutSysex call returns, so FL received each command and sent each reply; two replies were lost between FL's output and the runtime's input on the loopMIDI port. Not established: why. Candidates: a race between opening a fresh input connection and FL's reply within milliseconds; native buffers returned with zero bytes, which the transport skips without a record; or a loss in loopMIDI or Windows.

Wrote probe2.py beside probe.py (unchanged): rounds alternate between sending immediately and after a 0.5 s settle time, and its transport subclass also counts zero-byte buffers; otherwise the same read-only limits. Default 30 rounds with 10 s idle and 10 s listening, about 10 minutes. Offline test with a simulated racy port and empty buffers passed. Not run; needs authorization.

## 2026-12-02 — FL bridge probe 2: one lost reply without settle time, none with 0.5 s; inconclusive

After owner authorization, ran probe2.py once (hash checked; 30 rounds alternating 0 and 0.5 s settle time, 10 s idle and listening; ended 09:18:02Z). Settle 0: 14 of 15 replied, one lost (round 11, probe2_ee61afb1d19c46f0a31acc9b37bd66f7). Settle 0.5 s: 15 of 15. No late reply, no stray message, no zero-byte buffer, no error. Together with probe 1 (2 of 10 lost, all without settle time): 3 of 25 lost without settle time and 0 of 15 with it. If the three losses were spread at random over the 40 rounds, all would fall into the 25 immediate rounds with probability 0.23, so this does not establish the opening race; it is consistent with it. Zero-byte buffers are unlikely as the cause. No write, provider call, run store or FL journal use.

## 2026-12-02 — FL bridge probe 2, run 2: 40 of 40 replies with a 0.5 s settle time

After owner authorization, ran probe2.py again with only a 0.5 s settle time, 40 rounds (hash checked; ended 09:32:29Z). All 40 replies arrived immediately; no loss, late reply, stray message, zero-byte buffer or error. Over both probe-2 runs, 55 of 55 rounds with the settle time replied, against 22 of 25 without it (probe 1 and probe 2 run 1). If each immediate send had the observed loss rate of 3 in 25, 55 clean rounds would occur by chance with probability about 0.001. This is strong evidence that waiting 0.5 s after opening the connection avoids the lost replies, consistent with a race between opening the input and FL's immediate reply; the mechanism inside loopMIDI or Windows is not established. No write, provider call, run store or FL journal use. Proposed next: a tests-first settle time in the production transport, with review, before any further gate C.

Wording correction to the three probe entries above (same day, after review): they do not prove an opening race and do not show that a settle time guarantees prevention. The rounds ran one after another, not interleaved at random within one condition, and the quoted probabilities assume a fixed loss rate and independent trials. "A longer timeout would not have helped" should read: no late replies were observed. The supported conclusion is narrower: 3 of 25 immediate rounds lost their reply, none of 55 rounds with a 0.5 s settle time did, which supports a small practical mitigation.

## 2026-12-02 — MIDI transport startup settle time (ADR-054, uncommitted)

On the owner's approval after the probes, implemented tests first: WinMMTransport now waits 0.5 s once per connection, after the input has started and before the first send, inside the construction cleanup boundary. Inspection, gain writes and restoration all use it. The exchange timeout starts afterwards and is unchanged; the run's elapsed time includes the wait. No retry, device, protocol or timeout change. Recorded as an empirical startup-delay mitigation, not a proven mechanism or guarantee.

Five new transport tests failed before the change and pass after it; a labelled fake WinMM library loses a reply sent too soon after opening without the wait and delivers it with it. The new early-loss test first crashed the test process because the fake kept buffers of an already closed connection; the double was corrected. Four mutants in a throwaway copy were caught. 2,983 affected unit and architecture tests passed; lint and formatting pass. No live call or write. The failed trial 005 stays preserved; a further attempt needs a new run ID after a separately authorized read-only check.

Final verification of ADR-054: one full run passed 8,258 tests, 4 skipped, no failures (exit 0), in 805.46 s, against 515 s for the last full run; the cause of the longer time is not established (only the transport tests construct the real transport over a fake library). The ADR, index and this log were written while it ran. Lint, formatting and `git diff --check` pass. Everything remains uncommitted.

## 2026-12-02 — ADR-054 review and committed text

Correction to the entry above: the ADR-054 file was in fact empty (0 bytes), and only its index row existed. After Codex review, which accepted the wait placement, the fixed 0.5 s value, the calibration helper also waiting, the corrected test double, and no repeat full run solely because of the longer time, the ADR was written. It covers the probe evidence and its limits, timing and cleanup consequences, and describes the simulated opening race as a hypothesis, not an observed mechanism. The unexplained 805 s versus 515 s suite time is kept as an observation. No code changed in this step; no live call or write. Next: a separately authorized read-only live check before any new write trial, with a new run ID.

## 2026-12-02 — Read-only bridge check through the settle-time transport: replied, exact start

After separate owner authorization of one read-only inspection through commit df8e3d9, wrote test/HT01-bridge-check-001/check.py (outside production code; 7 offline tests with a fake transport passed). It uses the production WinMMTransport and exchange with the 5 s timeout, sends exactly one inspect, uses no FL journal or run store, refuses without its flag or on any source other than clean df8e3d9 with a 0.5 s settle time, and writes a create-only result. Ran it once (10:09:44Z; hashes checked). Outcome: reply ok on the first and only send. Title, insert 5 Bass, build 5654 and API 45 match; the reading is normalized 0.9056249996647239, dB 2.982499599456787, exactly the declared start of trial 005. Timing: opening including the settle time 0.641 s, send to reply 0.016 s, total 0.657 s. No provider call, fader write or retry; the FL journal hash is unchanged since gate C (2b988f0e...). One successful inspection shows the transport works live with the wait; it says nothing about the loss rate. Stopped here; any write trial needs a new run ID, a new run file and separate authorization. Records and hashes: test/HT01-bridge-check-001.

## 2026-12-02 — HT01 trial 006 prepared offline from trial 005; rehearsal passed (not started)

On the owner's request, prepared test/HT01-engineering-trial-006 (run ID ht01-engineering-006) from the reviewed trial 005 package, which stays untouched (all 43 files re-hashed before and after). run.json (958704ce...) and the six inputs are byte-identical copies, so the exact -0.5 dB Bass action, producer statement, criteria, guards, objective approval, provider settings, budgets, Kick control stem and every recorded time are unchanged. The checkpoint label baseline-a-005 and the producer statement time (2026-12-01T21:14:50Z, when the approval was recorded for trial 005) therefore remain; no declaration is new or re-dated. tool.json changes only the store, inputs and exports paths; verify.py is identical; rehearse.py changes only the run ID and later-run labels. The new prepare.py checks trial 005's manifest and files and reruns its reviewed verify against the new folder and run ID; a temporary file in the new exports folder made it fail, confirming the redirection. New pins: HEAD e1f8d95 (with the ADR-054 settle time), source 37cec61b..., uv.lock and device unchanged, project unchanged, FL journal 2b988f0e... (10 inspections, 0 commands, 0 ledger entries). prepare check and verify.py before-gate-b pass.

Rehearsal (simulated FL host behind the reviewed device script, scripted provider, simulated exports, a copy of the FL journal, sockets blocked): all 23 scenarios passed with the same outcomes as for trial 005; the real FL journal, stores and exports were untouched. The frozen request (29,314 bytes) equals trial 005's apart from re-drawn aliases, an evidence hash, list order and the simulated elapsed time; it contains no path, file name or project name. This is contract behavior, not evidence about the live bridge, FL rendering or the model. Plan: docs/superpowers/plans/2026-12-02-ht01-engineering-trial-006.md (changes only what it names in the trial 005 plan). No provider call, MIDI, write, save or export. Awaiting review; every live gate B to F needs its own authorization.

## 2026-12-02 — HT01 trial 006 gate B: exact starting reading

After explicit owner authorization of gate B only, ran `daw start` once without confirmation (10:49:56Z, run ID ht01-engineering-006) with a placeholder credential. HEAD was 5c446eb, a docs-only commit after the pinned e1f8d95; verify.py before-gate-b passed (source, uv.lock, device, project, package) and the FL journal matched its pin 2b988f0e.... Exit 4, the expected first-session refusal: title, insert and build were accepted, and the fresh reading is normalized 0.9056249996647239, dB 2.982499599456787, exactly the declared start. The inspection replied on its only attempt, through the transport with the 0.5 s settle time; the whole command took 3.3 s including start-up. No provider call, fader write, retry or run store; stores and exports stay empty and run ID ht01-engineering-006 is unused. The FL journal gained one inspection ID (10 to 11; 0 commands, 0 ledger entries; now 52599f7c...). verify.py immutable passes and the package hashes are unchanged. Records: test/HT01-engineering-trial-006/gate-b. Stopped before gate C, which needs separate authorization.

## 2026-12-02 — HT01 trial 006 gate C: -0.5 dB admitted and written; suspended awaiting export

After explicit owner authorization of gate C (one provider call, one Bass write only for exactly -0.5 dB, the reviewed automatic recovery, no retries, stop at suspension; no export, continue or save), ran `daw start` once with the exact confirmation (10:52:00Z; HEAD 5c446eb; verify.py immutable passing; FL journal at its post-gate-B hash; credential from .env, not displayed). Outcome: exit 0, SUSPENDED: awaiting manual export. The pre-check inspection read the exact start. One provider call (claude-sonnet-4-6, prompt 7, HTTP 200, 8,578 input and 1,011 output tokens, 25.7 s) returned a valid ProposeObjectiveAction of Bass -0.5 dB, which was admitted. The write was confirmed: commanded normalized 0.8877268, read back 0.8877499997615814 / 2.4831485748291016 dB from 0.9056249996647239 / 2.982499599456787 dB, an achieved change of -0.4994 dB, not replayed. Automatic recovery was not invoked. Usage: decision calls 1/1, attempts 1/1, recovery 0/3, DAW writes 1/1, 28.5 s of 600 s. The FL journal now has 13 inspection IDs, 1 command and 1 ledger entry. This is the first live write by the runtime; every inspection replied.

Reasoning note: the arithmetic is consistent this time (-22.91 to about -23.41 dBFS against the -23.16 target), and guard outcomes are called predictions. One assumption overstates: reducing the Bass gain "can only lower or maintain" the combined peak, although a mix peak can rise when one component is reduced; the peak guard decides after export. The outbound request (29,314 bytes) contained no path, file name or project name; Bass appears only in the approved objective and producer statements. Records: test/HT01-engineering-trial-006/gate-c (request, raw response, console, journal copies, result.json). Stopped at suspension: the fader stays at the written position, the project is unsaved, and no export or continue was made. Export (gate D) and continue (gate E) each need separate authorization; FL Studio must stay open without saving or moving the fader until then.

## 2026-12-02 — HT01 trial 006 gate D: export staged and copied; pinned project file was overwritten by a save

The owner exported the split tracks into test/HT01-engineering-trial-006/staging-gate-d and placed the three required files in the workspace; Claude checked them read-only. The workspace holds export-request.json plus 01-stem.wav, 02-stem.wav and 03-master.wav, byte-identical to trial006-after_Bass, _Kick and _Master in staging; all are PCM_16, 44,100 Hz, stereo, 1,365,677 frames. Against the baseline inputs: Bass differs, with RMS -23.409 against -22.910 dBFS (-0.499 dB, median sample ratio -0.4993 dB, consistent with the journaled -0.4994 dB); Kick, Clap, Hi Hat and Chords are byte-identical (expected; identical Kick does not prove a fresh export); Master differs and equals the baseline Master plus the Bass difference within 1 LSB, with sample peak -1.708 dBFS. These levels are informational; gate E decides.

Finding: the pinned project HT01-engineering-trial-004.flp was overwritten by a save at 11:50Z (now c5f9561a...), and staging also holds a project copy saved a minute later (5c3bdfa2...). The original bytes (f504b8ed..., the pin) survive in FL's backup "(overwritten on 02-12-2026 at 12h50)". Project contents were not read. verify.py immutable now fails on "project" only; package files are unchanged. The FL journal equals its gate C copy and the run store is unchanged in size, which shows no further recorded operation, not the live fader. The runtime does not read the project file; gate E inspects the live fader. Nothing was restored or deleted. Records: gate-d/result.json. Awaiting the owner's decision on the project file and authorization of gate E.

## 2026-12-02 — HT01 trial 006 gate E: accepted; first complete live run of the loop

After the owner acknowledged the project-save deviation and authorized gate E once, ran `daw continue` once (12:00:20Z; HEAD 5c446eb; workspace and FL journal unchanged since the gate D record; operator recorded as "owner", attestation naming the export settings, copying, hash check and the deviation). Outcome: exit 0, ACCEPTED: the latest candidate met the declared criteria; final project state accepted_edits_retained. Checks (criteria ht01-engineering-level-checks v1): Bass target -23.409 <= -23.160 dBFS pass; improvement 0.499 >= 0.25 dB pass; Bass change guard 0.499 <= 1.0 dB pass; Kick stability 0.0 <= 0.1 dB pass; Master headroom -1.708 <= -1.0 dBFS pass. The control stem t01 was byte-identical to the file it replaces, which the runtime itself reports as compatible with, but not proof of, a fresh export. Usage: decision calls 1/1, attempts 1/1, recovery 0/3, DAW writes 1/1, 33.1 s of 600 s. No provider call, write, recovery or retry in this gate; the FL journal gained two inspection IDs (15, 1 command, 1 ledger entry) and the run store went from 30 to 49 events with one acceptance.

This is the first live run through decision, admission, write, manual export, verified import, measurement, guards and acceptance. It is one engineering trial with a prescribed amount: it shows the loop working end to end on this build, project and insert, not musical judgement, diagnosis or perceptual improvement, and is not pooled with E2. Deviation: the pinned project file was saved over before gate E (see gate D); the runtime does not read it. The journal now records -0.5 dB as the latest state; the live project is unsaved since that earlier save, and which saved file holds the accepted fader is not established. Records: test/HT01-engineering-trial-006/gate-e. Stopped: no save, reopen, project restoration, export or retry.

## 2026-12-02 — HT02 exploratory end-to-end trial: readiness and staged plan (draft)

On the owner's request, inspected read-only the FL adapter (protocol, profiles, calibration, controller), core DAW admission and records, the run-file loader and the public HT02 study records (study, runtime and evaluation READMEs, offline-analysis-v001, public E2 results). An attempt to list the study's private folder was blocked by the session permission check before any output; nothing private was opened, listed or used. Added docs/superpowers/plans/2026-12-02-ht02-exploratory-trial-plan.md.

Findings: the exploratory route (ADR-052, run-file schema 4) and prompt 7 are ready, and the provider request carries no fader reading. HT02 has no calibrated scope; HT01's conversion is bound to its title, insert and range and does not transfer. Boosts are refused in the profile record, core admission, protocol and device script, and exact restoration does not establish boost capability. ADR-044 allows exactly two profiles and refuses a journal of another scope, so HT02 needs a new calibration, profile (new ADR) and journal. The HT02 project, insert, routing and fader start are unknown and the case-to-project mapping is private. In all three E2 prompt-7 observations the model proposed a +1.5 dB boost, so a cut-only trial would probably not test free choice.

Proposed stages, each reviewed and each live step separately authorized: S0 owner-prepared neutral-titled project copy, insert and routing declaration, one read-only inspection; S1 HT02 calibration in both directions around the start with the HT01 procedure; S2 one bidirectional HT02 profile increment with a live boost and cut check with exact restoration; S3 fresh baseline compared with the packaged inputs and a schema-4 package with rehearsal; S4 gates B to F. First-run settings reuse the E2 intent, the guards (Master peak -1.0 dBFS, Kick 0.1 dB, no Bass guard) and the +/-3 dB space, plus trial 006 budgets and provider settings. Recommended starting case: case-001, by lexical order of the public neutral IDs, chosen without labels, measurements or earlier answers. Development case with a non-blind owner, not independent validation. No code change, provider call, MIDI, installation, calibration, save, export or write; plan and log entry uncommitted.

## 2026-12-02 — HT02: two-way writes decided; S0 read-only inspection prepared (not run)

The owner decided that S2 includes two-way writes, so the agent can choose a boost, cut, no change or abstention. The reason is the direction-neutral trial design, not the earlier E2 answers, which do not show that a boost is correct; the previous entry's remark about those answers was context, not the rationale. Scope: both directions for the new HT02 profile only, existing profiles unchanged; the range is approved only after calibration, +/-3 dB is a proposal and every target stays inside the verified range; tests cover boosts, cuts, boundaries, uncertain replies and exact restoration; reference information and labels stay outside runtime inputs. This approves the design direction only, not implementation, calibration or live writes. The plan records the decision.

S0 preparation: the installed v2 device script's inspect is generic, reading the open project's title, version, API and named insert, and the fader only when title and insert match, so no code change is needed. Wrote test/HT02-s0-inspect-001/inspect_ht02.py, outside production code: one inspect through the production transport and exchange, no write, provider call, run store or FL journal; it refuses without its flag, on the HT01 or bridge-test titles, on uncommitted source, device or lock changes, or when the installed device files differ from the repository; mismatches and timeouts are recorded once, never retried. Ten offline tests with the real v2 device handler behind a fake host passed; the source check passes on this machine (cceb944, installed device equals repository). Not run: it needs the owner's neutral project title, Bass insert index and name, a routing declaration, and separate authorization. The recorded start reading may reflect the private preparation and stays out of runtime inputs.


## 2026-12-02 — HT02 tooling relocated under the study root

At the owner's request, moved the unrun `test/HT02-s0-inspect-001` folder to `test/house-mixing-study-v001/live/HT02/s0-inspect-001`. Only repository discovery in its script and test changed to accommodate the deeper path. Original hashes are retained in hashes-before-relocation.txt and relocation.json; current script/test hashes are in hashes.txt. All 10 simulated inspection tests pass; no actual device or provider was contacted. Added study-local live-folder guidance and updated the draft HT02 plan. Existing audio, FL projects, completed HT01 runs, live journals and their paths were not changed. The open FL Studio session was untouched. Future HT02 projects belong under the study's existing private/projects/HT02 branch; exact neutral audio-input roots stay separate. Documentation changes are uncommitted.


## 2026-12-02 — Consolidated development data under one root

At the owner's explicit request, consolidated all 22 research folders from `C:/uni/Bachelor-Thesis/test` under `test/development-data`, preserving folder names and all 1,924 original files byte-for-byte, including the root run-record.json. Twenty-one directories moved on the same volume; Windows refused to move HT01-engineering-trial-004 (open handle or permissions), so its data remains at the hidden original path and the consolidated entry links to it. No application was closed; the exception is documented for later physical completion. Other legacy paths are hidden junctions to the relocated directories, not duplicates; the old/new FL journal paths identify the same physical file. A hidden repository compatibility junction preserves common historical fixed-depth repository discovery. Existing stored paths, scripts, hashes and record content were not rewritten.

The development-data README, inventory.csv and consolidation-manifest.json record purposes, old/new locations, all original hashes, verification and the exception. These materials remain development cases and engineering evidence, not independent held-out validation; synthetic controls and variants are not independent songs. The study's private/reference and neutral runtime-input boundaries are unchanged. Only opaque file hashing was used for private material; no reference audio was decoded or condition map interpreted.

Post-move verification: every original hash matched; all old/new folder identities matched; all 10 relocated HT02 S0 offline tests passed; the standard-library prompt-7 comparison checks verified the three payloads and all 141 earlier E2 files. No provider, MIDI, rendering, fader write or project save occurred. New HT02 paths are under `test/development-data/house-mixing-study-v001`; draft plan updated. Old links preserve file lookup, not a guarantee of historical script/source compatibility or live continuation. Future runtime configurations must use canonical paths and the existing authoritative journal where applicable. Repository documentation remains uncommitted.

## 2026-12-02 — HT02 S0 inspection: timed out, not retried

Before the run, found that the test data had been consolidated under test/development-data (old paths are compatibility links). The S0 script now lives at test/development-data/house-mixing-study-v001/live/HT02/s0-inspect-001 with a relocation record. Only its repository lookup was changed, and both files were checked: putting back the original lookup line reproduces the reviewed hashes exactly. The 10 offline tests pass there, and the source check passes (cceb944; installed device equals repository).

After owner authorization of one inspection (title "HT02 Live Calibration v001", insert 5 "Bass"), ran it once at 14:08:28Z. Outcome: no reply within the 5 s timeout (command ht02s0_32ced119733e483a8ac832798c9a64f8; opening including the settle time 0.594 s). No identity, insert or fader reading was obtained. No write, provider call, retry, run store or FL journal use. FL Studio is running under a new process since trial 006, so which project, script and MIDI port settings are active is unknown, as is whether the device received the command; the cause is not established. Records: result.json and console.txt in that folder. Stopped. A further inspection needs new authorization after the owner checks FL Studio's script output for this ID and the MIDI settings.

## 2026-12-02 — HT02 S0 inspection, second attempt: timed out again

After the owner reported updated MIDI settings and asked to try again, ran the same inspection once more (14:11:20Z, command ht02s0_d7b92c821f5d486681688868a06c4e26, opening including the settle time 0.656 s, result-2.json). No reply within 5 s; no identity or reading; no write, provider call, retry, run store or FL journal use. Two consecutive timeouts in the new FL process, after trial 006's inspections all replied, point to the FL-side setup (script loaded, port pairing, project) rather than the earlier occasional lost reply, but the cause is not established. Whether FL's script output shows either ID is not yet known. Stopped; no further attempt without the owner's check and new authorization.

## 2026-12-02 — HT02 S0 timeouts: MIDI ports swapped in FL Studio (probable cause)

The owner sent a screenshot of the MIDI settings and the script output. FL Studio had input "Thesis Bridge Reply" and output "Thesis Bridge Cmd" enabled as Thesis Bridge v2 on port 20, the reverse of the working pairing recorded for trial 005 (input Cmd, output Reply). The script output shows only its startup lines and neither S0 command ID, consistent with the commands never reaching the script. Probable cause of both S0 timeouts; confirmed only if a correctly paired inspection replies. The owner was asked to swap the ports; a third inspection needs authorization.

## 2026-12-02 — HT02 S0 inspection, third attempt: reply received; open project is not the neutral copy

After the owner swapped the MIDI ports and authorized a third attempt, ran the same inspection once (14:15:07Z, command ht02s0_863bfe19926e4f7fb370ff1b799c1224, result-3.json). The reply arrived at once, which confirms the swapped ports as the cause of the two timeouts. Status: identity_mismatch on project_title, so no fader was read. Observed: build 5654, API 45, insert 5 named "Bass". The open project's title is not the neutral "HT02 Live Calibration v001". It is a working project title that names a preparation condition, so Claude now knows that label, although not which case it belongs to. The title is deliberately not repeated here. It appears only in result-3.json and console-3.txt in the S0 folder. Those two files must stay out of runtime inputs, committed documents and provider requests, and whether they move to private storage is the owner's decision. No write, provider call, retry, run store or FL journal use. Stopped. The neutral-titled copy must be opened before another authorized inspection.

## 2026-12-02 — HT02 S0 inspection, fourth attempt: same title mismatch

After the owner opened the copy and authorized a fourth attempt, ran the inspection once (14:17:09Z, command ht02s0_a2fef9e17aea43cbb64069703388394c, result-4.json). The reply was prompt (0.016 s after the send), with identity_mismatch on project_title and the same working title as the third attempt; insert 5 "Bass", build 5654, API 45; no fader read. Likely the copy kept the project title stored in the file (FL reports the project-info title, not the file name); not established. The title is again recorded only in result-4.json and console-4.txt. No write, provider call, retry, run store or FL journal use. Stopped.

## 2026-12-02 — HT02 S0 inspection, fifth attempt: identity matched, start reading recorded

After the owner set the copy's project-info title and saved the copy, and authorized a fifth attempt, ran the inspection once (14:19:08Z, command ht02s0_1cbabb7cf55c45f8ab878e94a721a4b7, result-5.json). Status ok. Title "HT02 Live Calibration v001", insert 5 "Bass", Producer Edition v26.1.7 build 5654, API 45. Fader normalized 0.9074999997392297, dB 3.03476881980896. Curve H at that position differs from the read-back by -1.2e-6 dB; this is one reading, not a calibration. Consequence for the range: the fader maximum (+5.590 dB) leaves at most +2.555 dB of boost from this start, so a symmetric +/-3 dB space does not fit. A -3 dB cut would target about 0.801 normalized, a +2.5 dB boost about 0.998. The start reading may reflect the private preparation and stays in the S0 records only. No write, provider call, retry, run store or FL journal use. S0 is complete except the owner's routing declaration.

## 2026-12-02 — HT02 S1 calibration specification drafted; routing not yet declared

The owner declared S0 complete and asked to record the routing confirmation. No routing facts have been stated in the conversation: whether Bass feeds only Master, and whether any send or sidechain makes Kick or another export depend on the Bass fader. So nothing is recorded as confirmed, and the routing declaration stays an open item needed before S3. Calibration does not depend on it.

Added docs/superpowers/plans/2026-12-02-ht02-calibration-spec.md (draft; no code change, installation or run). From the S0 start (0.9074999997392297 / 3.03476881980896 dB) it proposes the operating range normalized [0.80, 0.995]: -3.035 to +2.418 dB from the start. The fader maximum 1.0 (+2.555 dB) is kept as the upper staging point so that every primary is approached from both sides; using 1.0 as the end instead is an owner choice. Twelve primary points 0.80 to 0.995, staging 0.78 and 1.00, blocks [0.78, p, 1.00, p]: 48 writes plus exact restoration to the start and a final inspection. HT01's acceptance criteria apply unchanged (0.01 dB H error, 1e-6 repeatability and stored target, exact initial and final readings, no tuning or fallback). The range is approved only after evaluated calibration evidence. Calibration does not establish the production boost path (S2). The specification describes a plan-generalized runner with HT01 byte-identical, HT02 probes only for the exact scope, a separate restart guard and tests first. Owner decisions: upper end, points, whether to pin the start in committed source, and routing. Preparation-revealing records stay in the study's live/HT02 folder, never in runtime/cases. Plan, specification and log entries remain uncommitted.

## 2026-12-02 — HT02 S1 specification: owner decisions and routing recorded

The owner stated the routing: Bass is routed to Master only, and a Peak Controller driven by Kick modulates the Bass EQ. This is recorded as the owner's declaration, not a measurement; neither it nor a later control export proves that no other signal can change an export. With playback stopped, the Peak Controller does not affect fader writes or read-backs. For S3, the Bass fader has no declared dependents besides Master, Kick stays the control stem, and the routing notes must record that the Bass sound depends on Kick.

Decisions recorded in the S1 specification: upper end 0.995 (about +2.42 dB from the start); the 12 points and 48-write sequence; the start pinned in source as calibration provenance, kept out of provider inputs and included in the new plan's digest (unlike HT01, whose digest excluded it); one persistent HT02 calibration-scope guard, independent of plan version, digest, run ID and log path, so a revised plan cannot bypass an unresolved attempt, with HT01's guard unchanged and the two independent. Claim limit: calibration tests the sampled points and their repeat visits in one session; values between points rely on the curve hypothesis, and continuous-range accuracy and long-term stability are not measured. These approve the specification only, not implementation, installation or a calibration run. Documents remain uncommitted.

## 2026-12-02 — HT02 S1 calibration plan implemented (uncommitted; not installed or run)

After owner approval, implemented the S1 specification tests first: HT02 plan ht02-mixer-cal-v1 (digest 4df14477..., start included) beside HT01 in one table of digest-bound plans used by the probe check, the device session, the runner and the evaluator. HT01's plan, digest, wire bytes, entry points, outputs and guard are unchanged. The operator helper gained --plan (default ht01) and one fixed HT02 scope guard, independent of plan version, digest, run ID and log path. HT02 has no production conversion. 33 new tests (32 failing before); the existing HT01 calibration tests pass unchanged. Seven mutants in a throwaway copy were all caught. The pinned runtime protocol snapshot was repinned (3f6ae1b4...). Lint and formatting pass.

Process error, recorded: a formatting command ran on the whole project instead of three files because of an empty file list, and reformatted seven unrelated files (six older plan documents and scripts/generate_test_audio.py; formatting only, no content). Restoring them with git was blocked by the session permission check and is left to the owner. No live operation, installation, provider call or MIDI. The repository device pair now differs from the installed one, so the S0 script will refuse until installation, which needs separate authorization.

## 2026-12-02 — HT02 S1 review fix: malformed plan values

Codex review found a regression in the uncommitted S1 change: a probe whose plan field is a list or object reached a dictionary lookup and raised an uncaught TypeError in the device handler, where HEAD returned invalid_command (no host access or write in either). Added ten test cases first (four failed: [] and {} for HT01 and HT02 probes), then one helper that accepts only a text plan ID, used by the protocol checks, the device and the runner; no broad exception handler. The device protocol copy is byte-identical again. Snapshot repinned (69affcec...). 214 focused tests pass; lint, formatting and git diff --check pass. The review also reports the seven unrelated formatting changes restored; two still show as modified only through line-ending normalization, with no content difference. S1 stays uncommitted for review; nothing installed or run live.


## 2026-12-02 — Installed HT02 calibration-only device pair from c5dafb4

After the owner reported committing S1 and asked to proceed, verified clean commit c5dafb44bd8dd92f5afa78f5dcc57a193e6d9124 and identical protocol copies. Backed up the installed device pair in `test/development-data/house-mixing-study-v001/live/HT02/device-installation-001/before/`, verified backup hashes, then copied only device_thesis_bridge.py and thesis_bridge_protocol.py from the committed device folder into the existing Thesis Bridge v2 installation. Both installed hashes match the committed source; installation.json records before/after hashes and times. New device SHA-256 a18180f7cd677e529f596db28847684563aa288b2af91e810335bcf08015fd74; protocol 69affceca9419a16ac9f68e0cdb8639c013757acc3023536354811ab9e266baf.

Only disk installation was performed. No script reload, MIDI command, provider call, project save or calibration run occurred. The loaded device version is not established by matching disk files. Owner reload and a separately authorized fresh read-only inspection remain next; calibration writes and production HT02 control are not authorized.


## 2026-12-02 — Fresh read-only HT02 inspection after S1 installation and reload

After the owner reported reloading Thesis Bridge v2 and explicitly authorized one inspection, ran the existing S0 inspector once through commit c5dafb44bd8dd92f5afa78f5dcc57a193e6d9124. Result identity matched HT02 Live Calibration v001, insert 5 Bass, Producer Edition v26.1.7 [build 5654], API 45. Reading normalized 0.9074999997392297 / 3.03476881980896 dB exactly equals HT02_START. Timing: open including settle 0.594 s; send-to-result 0.0 s at the available clock resolution; total 0.594 s. The reported zero does not establish zero transport latency. One inspection, no retry, provider call, fader write or run store. The inspector does not touch either FL journal.

Record: test/development-data/house-mixing-study-v001/live/HT02/s0-inspect-001/result-postinstall-001.json; SHA-256 657ef3f95eb081dbef6dba47c70bdc9df0be167ff865be26c417c162cc13b31f. Installed/repository device hashes matched in its source check. Matching inspection identity/readings alone does not distinguish the old device build from the new calibration-capable one; the inspected pair was installed and the owner reported reload. Calibration was not run and requires separate authorization.


## 2026-12-02 — HT02 S1 calibration completed, exact restoration, H_accepted

After the owner approved proceeding following the fresh post-install inspection, ran the reviewed ht02-mixer-cal-v1 sequence once at commit c5dafb44bd8dd92f5afa78f5dcc57a193e6d9124, digest 4df14477e9a5dc1f49bae8bd7eeb89d71d6f91076afe2722345965bad59d62a3. Verified clean source/device/lock, installed/repository hash agreement and absent HT02 guard before starting. Run ID ht02cal20261202a; evidence under test/development-data/house-mixing-study-v001/live/HT02/calibration-001/. One initial inspection, 48 pinned probes, one planned restoration, one final inspection; exit 0, completed and restored_exact true. No provider, retry, production runtime command, project save or export.

Repository evaluator returned H_accepted. A separate calculation over saved read-backs, using the explicit curve expression rather than evaluator computations, agreed: 12 primary points / 24 visits, maximum curve error 2.3941968638752087e-6 dB, maximum normalized target error 4.470348535789981e-10, repeat difference 0.0 dB. All 49 write replies were fresh, readings chained, and restoration/final inspect exactly matched normalized 0.9074999997392297 / 3.03476881980896 dB. The helper closed MIDI and released the guard; verification itself sent no further MIDI commands. Logs, console, execution metadata, evaluation and hashes are preserved.

This validates the sampled points and repeats in this session only. Values between points rely on the curve hypothesis; drift/other sessions were not assessed. The planned operating interval is [0.80, 0.995], excluding staging points. Owner range approval and S2 production-profile design remain separate; no HT02 set_gain_db or restore_gain path was enabled.


## 2026-12-02 — HT02 range approved; S2 production-profile plan drafted

Following the successful S1 result, the owner approved the normalized operating range [0.80, 0.995] and moving to S2 planning. Drafted docs/superpowers/plans/2026-12-02-ht02-production-profile-plan.md. The plan keeps old stored profile bytes and cut-only behaviour, proposes a closed HT02 two-way declaration with state-dependent signed bounds, and explicitly requests the minimal record/no-op design before implementation because the existing profile has positive cut-only fields and exact stored field sets. No arbitrary minimum musical step, configurable registry, prompt or detector change is proposed. Installation and live bidirectional checks remain later separately authorized operations. No code change or live operation occurred during planning; documentation is uncommitted.

## 2026-12-02 — HT02 S2 two-way profile: design proposed (not implemented)

At c5dafb4, inspected read-only the DAW profile, change rule, bounds, gate and no-write handling, capability and packet bounds, protocol and device dB path, adapter profile, controller, FL-journal serialization, run-store codec and runtime profile selection. Added a proposed design to docs/superpowers/plans/2026-12-02-ht02-production-profile-plan.md: a DawTwoWayControlProfile subtype with separate boost limits (old records keep fields, tag and meaning; exact-class equality keeps scopes apart); per-direction bound windows from the confirmed state, advertised as one hull; an exact 0.0 change stays DawNoWrite and 0 < |change| < 0.1 dB is refused before dispatch (new code change_below_minimum); the 0.1 dB minimum is justified as a verification limit (twice the 0.05 dB success tolerance, and at least 0.0035 normalized over the range), not a musical step. Also an HT02 conversion with a signed magnitude rule only in the protocol (device copy), with no device-script code change, and key-set dispatch in the FL-journal profile loader with no defaults. Trade-off for the owner: the single-interval packet cannot show the gap; recommended is the hull plus disclosure in the run's protocol statement, without an interface change. Range ends round-trip exactly (0.80, 0.995); an end-to-end endpoint test is specified. No code change, provider call, MIDI, installation or write; plan and log uncommitted.

## 2026-12-02 — HT02 S2 two-way profile implemented (ADR-055; uncommitted, not installed)

After owner approval of the S2 design with gap option (a), implemented it tests first:
- the DawTwoWayControlProfile subtype; the two-way change rule with the codes boost_out_of_bounds and change_below_minimum; per-direction bound windows advertised as their hull;
- the HT02 conversion fl-mixer-h125-ht02-v1 with signed magnitudes 0.1 to 3 dB for that conversion only, with no device-script code change;
- the third profile name ht02-live-calibration-v001; key-set dispatch in the FL-journal profile loader without defaults.
Cut-only profile encodings, cut-only bounds and existing command bytes were captured from the committed code before the change and pinned unchanged.

Evidence: 75 new tests, plus four existing tests revised deliberately (profile-name list, gate-code list, protocol snapshot 61d0dd01..., and S1's "no production conversion", which S2 supersedes). Seven broken copies were all caught; one further mutant (an unknown key set loaded as cut-only) was equivalent, because the record constructor already refuses extra keys, and a stronger variant was caught. The advertised maximum boost and cut from the calibration start pass gate, wire builder and device without narrowing the declared dB range. Lint and formatting pass. The exact 0.0 change stays DawNoWrite. A gap proposal is a refusal, not a choice, and the run's protocol statement must disclose the 0.1 dB minimum. Simulated contract evidence only; the installed device copy now differs from the repository until a separately authorized reinstallation. ADR-055 added (Proposed); plan and log uncommitted.

## 2026-12-02 — HT02 S2 review corrections: wording, boundary tests, reopen test

Codex review found three points, all addressed (uncommitted; nothing installed or run live).

1. Wording. The claim that 0.1 dB moves the fader "at least 0.0035 normalized" was slightly wrong: +0.1 dB from 0.80 moves 0.0034936. ADR-055 and the plan now say "approximately 0.0035 or more", safely above the device's 0.002 rule, without claiming an exact lower bound. The same wording in the earlier design entry above is corrected by this one.
2. Boundary tests. The reported boundary coverage was not fully substantiated, so explicit cases were added. Exactly +0.1, -0.1 and +3 dB from a fader at exactly 2.0 dB, and -3 dB from 4.0 dB, so that the resolved change is the boundary value, now pass gate, wire builder and device handler on a simulated host. Values 1e-9 dB outside each limit are refused at the gate.
3. Reopen test. The reopen test now closes the journal database and opens a new instance, so the two-way profile is decoded from persisted rows before the replay.

Now 83 tests. Three mutants confirm the new tests are effective: a wire maximum of 2.9 dB, a wire minimum of 0.11 dB, and a two-way journal row decoded as cut-only; all were caught. Lint and formatting pass.


## 2026-12-02 — S2 re-review: boundaries pass, full suite exposes missing inventory

Independently reviewed the three fixes: precise 0.1/3 dB path tests, actual close/reopen persistence test and corrected approximate movement wording. The 83 new-module tests passed in 7.89 s. Ran one full suite, with complete named failures retained and no source mutation during the run: 8,383 passed, 2 failed, 4 skipped, 1,020.88 s. A definite S2 omission is DawTwoWayControlProfile missing from tests/architecture/test_core_records.py INVENTORY[daw_control]. The other failure was test_run_restart_subprocess.py::test_a_second_process_cannot_open_the_store_until_the_holder_dies, RunStoreBusy when reopening after holder termination; its isolated rerun passed (1 test, 12.11 s). The reason for that full-run-only failure is not established; duration alone does not establish a timing cause. The full suite is not green and must not be reported as passed.

Evidence: test/development-data/house-mixing-study-v001/live/HT02/s2-review-001/full-suite.log and review-result.json. No source or tests changed during review, no installation/live MIDI/provider call performed. Architecture inventory correction and subsequent verification remain before commit.


## 2026-12-02 — S2 inventory fixed; architecture and clean full suite pass

At the owner's request, completed the one-line addition of DawTwoWayControlProfile to INVENTORY[daw_control] in tests/architecture/test_core_records.py. The interrupted earlier command had already applied the edit; verified that no prior test suite remained active, then ran architecture checks: 278 passed in 52.04 s. Ran exactly one subsequent full suite, retaining all test names and failures: 8,385 passed, 4 skipped, no failures, 628.33 s. Both previously failed tests passed, including the subprocess holder-death test. The previous full-run subprocess failure remains unexplained and its evidence stays preserved; this clean result does not retroactively erase that failure.

All source, tests and device Python-file hashes were identical before and after the full run. Evidence and full named output: test/development-data/house-mixing-study-v001/live/HT02/s2-review-002/before.json, full-suite.log and result.json. ADR-055 and the S2 plan have verification notes. No production code change, commit, installation, provider call or live MIDI operation occurred. S2 remains uncommitted.


## 2026-12-02 — Installed reviewed HT02 S2 production protocol

After the owner confirmed S2 committed and asked to proceed, verified clean commit 2da4eb9471b74b116c5919a0be5d62dc32139485 and exact source/test/device equality with the passing 8,385-test snapshot. Backed up both installed Thesis Bridge v2 files in test/development-data/house-mixing-study-v001/live/HT02/device-installation-002/before/, verified backup hashes, and replaced only the changed protocol file. The device script was already identical. Installed protocol SHA-256 61d0dd01b453cf644e5395fd6074c55ba7ed161007d4eb4fc3749eabd908603a; script a18180f7cd677e529f596db28847684563aa288b2af91e810335bcf08015fd74. installation.json records the old/new hashes. No reload, MIDI command, provider call, project save or live two-way check occurred. Owner reload and a separately authorized fresh inspection remain next; the live cut/boost check has not been authorized or performed.


## 2026-12-02 — Fresh read-only inspection after S2 protocol reload

After the owner reported reload and approved inspection, sent exactly one inspect through the S0 helper. Identity matched HT02 Live Calibration v001, insert 5 Bass, build 5654 / API 45. Start reading exactly matched normalized 0.9074999997392297 / 3.03476881980896 dB. Open including settle 0.625 s; send-to-result 0.016 s; total 0.641 s. No write, provider, retry, run store or FL journal operation. Result: test/development-data/house-mixing-study-v001/live/HT02/s0-inspect-001/result-post-s2-install-001.json, SHA-256 d499094c024eae296808f8185bad3efe09d03800d86e6019ea46d6d719d47526. The inspection checks identity and starting readings, not production signed-write behaviour. Live cut/boost checks remain unperformed and separately authorized.


## 2026-12-02 — HT02 S2 cut/restore/boost/restore helper prepared offline

Following the owner's approval to prepare the fixed production-path check, wrote external research tooling under test/development-data/house-mixing-study-v001/live/HT02/production-check-001/. Fixed actions -0.5 dB, exact journal-target restoration, +0.5 dB, exact restoration, each successful restoration followed by a fresh exact inspection. Uses existing admission gates, two-way profile, production controller, protocol and SQLite journal; no provider/coordinator/renderer. At most two direct writes and two planned restorations, no retries or speculative recovery on unknown results. Journal path live/HT02/journal/ht02-fl.sqlite and session ht02-live-session-001 are fixed, initially absent and not created during preparation. Existing history is refused rather than replayed as a new check. The helper requires separate explicit live authorization.

Tests written first failed collection on the missing helper; this does not establish behavioral red/green for every guard. Twelve final tests pass on the real device handler behind a simulated host and temporary journals, including each lost write reply, failed restoration, fresh post-restore drift, cleanup ownership, duplicate invocation and durable JSONL output. Only the two external helper files were formatted; their lint checks pass. Real source/device preflight passed without opening MIDI. The helper, test and procedure hashes are in review-hashes.json. No production code changes, live MIDI, provider, run store, project save or export. No new full-suite run because production code is unchanged. Review and separate live authorization remain outstanding.


## 2026-12-02 — HT02 production-check peer-review corrections

Preserved the peer-reviewed first helper/test/README and original hash list under production-check-001/review-v1/. Added the requested cleanup-failure-after-each-write and pre-restoration-drift cases, isolated the retained-controller list per test, and reproduced two misleading inspection stop reasons and the missing imported-source check (3 failing regressions). The helper now returns distinct inspection/identity/cleanup problems before evaluating actual drift, and preflight checks the imported protocol canonical path against reviewed src with both sides resolved. Removed unnecessary --extra agent from the offline/live command example. No change to signed action sizes, journal authority, stop/no-retry policy or the four-write sequence.

All 21 offline tests pass (1.62 s), plus lint and format of only the two external files. Real file-only preflight passes. Original version hashes and revised hashes verified; current files pinned by review-hashes-v2.json. No live result directory or HT02 journal exists. No production code, provider call, MIDI command, save or export. Research log remains uncommitted; live authorization outstanding.


## 2026-12-02 — HT02 exploratory trial preparation replaces standalone four-write demonstration

After discussing diminishing value of another prescribed fader demonstration, the owner agreed to proceed toward one real exploratory end-to-end trial. Recorded the change before any live control check: production-check-001 remains unrun, its original/revised code and hashes preserved; DEFERRED.md explains it is not live evidence. No HT02 journal exists yet. The future trial will be the first live production HT02 signed-write path use; calibration, simulation and read-only success are not relabelled as that evidence.

Created live/HT02/exploratory-trial-001/baseline-export/ and its preparation notes; drafted 2026-12-02-ht02-exploratory-run-001.md. Fresh baseline from the currently calibrated owner-selected project is required; do not assume it is old case-001 or substitute that audio. The neutral FLP filename was not found under the expected HT02 project branch, so actual saved-file path remains to be confirmed without reopening the session. Standard screened production mode is proposed, not the E2 monkeypatched no-hypothesis condition; no target or prescribed gain. No provider, MIDI, code change, save or export occurred. No run file was fabricated before baseline inspection. All documentation remains uncommitted.


### 2026-12-02T21:46:15.180499+00:00 — HT02 exploratory live trial 001 completed

Owner authorized the end-to-end run and continuation. Source 2da4eb9; fresh baseline and saved ht02-start.flp pinned locally. Six simulated scenarios passed (cut/boost retained, Kick/Master rejection restored, no-change, abstention), with no live operations. The first live start timed out before provider/write; FL log then showed one ok inspection followed by repeated invalid type messages, consistent with reply feedback. Owner corrected MIDI routing and reloaded. Resumed start made one Claude call and one admitted -1.5 dB Bass write, then suspended. Achieved fader change -1.500049 dB. Owner exported six candidate WAVs into baseline-export; they were copied to staging and exact workspace names without altering original baseline/project. Bass RMS change -1.500049 dB; fresh Kick RMS change approximately -1.33e-8 dB; Master peak -6.471598 dBFS. First continuation invocation omitted .env and refused for missing credential before verification. Corrected invocation exited 0, technically_accepted, accepted_edits_retained; total one decision, one attempt, one write, zero recovery, one acceptance. No extra model call. This establishes the engineering loop, not fault detection or musical/perceptual improvement. Evidence: study live/HT02/exploratory-trial-001, including immutable pins, export-check and completed evidence hashes. No commit/push or automatic project save.


### 2026-12-02T21:48:03.929917+00:00 — HT02 accepted project Save As recorded

Owner reports Save As complete. Found baseline-export/ht02-exploratory-001-accepted.flp (59482 bytes), SHA-256 206bdd0a4438a931042901ed31a745448586d10ac338ff567649675bb78dc8f2. Original ht02-start.flp still matches its pre-live pin. File presence/hash verified; saved parameters not independently decoded. Record: live/HT02/exploratory-trial-001/saved-project.json. No provider, MIDI, export, continuation or automatic save performed.


### 2026-12-02T21:50:23.018811+00:00 — HT02 trial 001 completion documentation

Added the completed engineering case report; updated run-specific status, parent-plan completion and package README. Original preparation.json and execution evidence remain historical and unchanged. Documentation explicitly records the failed start, MIDI correction, missing-credential refusal, export-location deviation, six actual simulated scenarios, technical acceptance and separate Save As. No claim of musical improvement, independent diagnosis, live boost verification or live failed-candidate recovery. No provider/MIDI/audio operation or source-code change. Reference/listening evaluation remains pending.


### 2026-12-02T21:54:06.876794+00:00 — HT02 informal owner listening feedback

Owner reports the accepted result sounds better and close to the reference because Bass is less loud, but remains slightly too loud. Recorded as non-blind subjective feedback, not a controlled comparison, measured reference match or independent perceptual validation. Added to the trial report and local owner-listening-feedback-001.json. No further live operation or parameter change.


### 2026-12-02T21:56:40.910729+00:00 — HT02 post-run descriptive reference comparison

Owner authorized offline comparison after reporting improvement. Read only the original reference WAVs and identifying project README, not the private case key. Bass positive whole-clip RMS gap reduced 3.127884576 to 1.627835959 dB (about 47.96% of absolute dB gap). This is a partial level correction towards the reference, not full recovery or measured perceptual improvement. Six-role values, method and hashes preserved in evaluation/ht02-exploratory-001-reference-v001. No normalization, new threshold, provider call, MIDI operation or input modification. The descriptive comparison is post-hoc on a known development case.


### 2026-12-02T22:03:13.998134+00:00 — HT02 follow-up specification and passive comparators

Owner requested Bass-down/unchanged tests and a simple comparator. Specified fixed order, unchanged agent settings/guards, descriptive reference metrics and no retries for unwanted answers. Created preparation-only trial002/003 folders. Current calibrated fader range may exclude Bass-down/unchanged starts; actual read-only inspection and supported explicit case/journal transition are prerequisites, not an excuse to change the mix or erase history. Added passive B0 no-change and B1 existing-screen plus fixed 0.5 dB cut; no invented balance norm or new detector threshold. Six unittest methods (eight exclusion subcases) pass on synthetic packets. B1 cannot boost. Both yield no change on trial001 archived public packet (no screened candidate), recorded as retrospective and unexecuted. Source unchanged; no provider, MIDI, render, calibration or live write. Policy/plan pins saved under evaluation/ht02-comparison-baselines-v001. Full parser/gate replay and executor integration of passive proposals remain unimplemented and are not claimed.


### 2026-12-02T22:08:12.295431+00:00 — HT02 Bass-down starting inspection

Owner opened a disposable project copy and set the neutral title. One approved read-only inspection matched HT02 Live Calibration v001, insert5 Bass, build5654/API45. Start normalized 0.6958750002086163, dB -3.035006284713745, outside existing HT02 operating range [0.80,0.995]. One send/reply, no provider/write or journal reset. Trial002 is not live-ready: calibration/profile extension and explicit supported case transition are required. The starting mix was not changed to fit the profile. Evidence: live/HT02/exploratory-trial-002/start-inspection-001.json and readiness.json.


### 2026-12-02T22:10:49.078874+00:00 — Proposed HT02 wider range and explicit case sessions

After the Bass-down inspection showed normalized0.695875 below the v001 range, drafted a new neutral v002 scope with proposed [0.58,0.995], 15 primary points/two directional visits each, 60 probes plus exact restoration. Same tolerances and single HT02 restart guard; no new live authorization. New scope identity preserves old conversion/profile/journal semantics. Proposed explicit per-saved-case session journals with prior-terminal/unresolved-history review, not resetting the existing accepted journal or adding a generic rebase tool. W1 calibration then accepted-evidence-gated W2 production extension. No code, installation, provider or MIDI operation performed. Specification: 2026-12-02-ht02-wide-range-calibration-and-case-sessions.md.


### 2026-12-03T09:55:23.480188+00:00 — HT02 W1: digest-bound v2 calibration plan (implemented, uncommitted)

Implemented W1 of 2026-12-02-ht02-wide-range-calibration-and-case-sessions.md tests first; uncommitted for review. Plan `ht02-mixer-cal-v2`: title HT02 Live Calibration v002, insert5 Bass, build5654/API45, start pinned to trial002's read-only reading (normalized 0.6958750002086163, dB -3.035006284713745), range [0.58,0.995], 15 primary points with `[0.56, p, 1.00, p]` visits (60 probes and one exact restoration), v1 tolerances and hypothesis. Digest 3e67adb14395dc696f3cce34f76ef75cfbc6e5e26f2470a202a8e715ee014570, reconstructed independently from the specification. Added as a third SCOPED_PLANS entry and as operator-helper choice `--plan ht02-v2` with its own digest; the default remains ht01. The choice uses the existing HT02_GUARD_PATH (record kind ht02_calibration_guard, naming the v2 plan); unresolved v1 blocks v2 and v2 blocks v1. The runner, evaluator and device script were already plan-generic and are unchanged. The v002 title has no conversion, so production dB writes and restorations stay refused there; W2 and the case sessions are not implemented. Source and device protocol copies are byte-identical; the snapshot pin moved deliberately from 61d0dd01... to 449dcf85.... Compatibility against HEAD: HT01 and HT02 v1 plan entries and digests are unchanged, and 90 existing command byte strings are identical. One refusal changes its error code: a v1 probe altered to name the now-known v2 plan ID fails as `plan` instead of `field`; it is still invalid. Tests: new test_ht02_v2_calibration.py, 49 tests. They cover malformed and near-miss plan values, cross-plan commands and projects, order, exact start, uncertainty, replay, lost replies, a spliced v1 reply, evaluation never under another plan, exact restoration, helper selection and digests, and guard sharing. Five mutants (separate guard, v1 digest, v1 start, v1 title, altered staging) were all caught. Affected suites and the architecture tests passed, 1111 in all. A first full-suite run was interrupted at 29% when its session ended, so its result is unrecoverable; its partial log is retained. One fresh isolated full suite: 8434 passed, 4 skipped (platform-only), exit 0. Limit: the device's in-memory uncertainty latch is per plan ID, so within one FL session only the persistent helper guard blocks v2 after an uncertain v1 write. Simulation only: no installation, reload, MIDI, provider call, project edit or live calibration. Installation, a fresh v002 inspection and the 61-write calibration each need separate authorization.


### 2026-12-03T10:10:39.496637+00:00 — Authorized W1 device protocol installation

Owner authorized installation after reviewed W1 commit 0ec7697ca353dbf4bea97e3244df3ed2a18ffe1f. Backed up installed device pair under live/HT02/device-installation-003/before; replaced only thesis_bridge_protocol.py. Installed pair matches repository, protocol SHA-256 449dcf85cf1a4f8ceba3c4e8e5fd613f15e570835d067278af82265f95765f72. Device script unchanged. Reload remains pending; disk hashes do not prove which code FL Studio has loaded. No provider, MIDI command, fader write or calibration performed.


### 2026-12-03T10:16:37.569557+00:00 — HT02 v002 exact-start inspection

After owner changed title/reloaded the installed W1 bridge, one read-only inspection matched HT02 Live Calibration v002, insert5 Bass, build5654/API45 and exact pinned start normalized0.6958750002086163 / -3.035006284713745 dB. No provider or fader write. Inspection evidence and saved-project/guard readiness are under live/HT02/exploratory-trial-002/. Live calibration still needs separate authorization.


### 2026-12-03T10:19:29.628738+00:00 — Authorized HT02 v2 calibration completed

One owner-authorized run ht02v2cal20261203a of ht02-mixer-cal-v2 completed: 60 probes, one planned restoration, initial/final inspections. Repository evaluator H_accepted; independent standard-library sequence/numerical check agrees. Maximum normalized stored error 4.470348535789981e-10; maximum primary curve error 2.3941968638752087e-6 dB; repeats identical; exact final start normalized0.6958750002086163 / -3.035006284713745 dB. Persistent HT02 guard released after valid evidence/clean cleanup. Evidence: live/HT02/calibration-v002-001, including script, log, both results and hashes. No provider, retry or production-profile change. Proposed range [0.58,0.995] remains awaiting owner adoption; sampled points in one session, interpolation by H assumed, not drift/perceptual validation. W2 remains unimplemented.


### 2026-12-03T10:20:24.143405+00:00 — Owner adopted HT02 v2 sampled range and authorized W2 implementation

Owner approved normalized [0.58,0.995] after accepted calibration ht02v2cal20261203a and independent recomputation, and authorized Claude to implement W2 for review. Sampling/interpolation limits remain. Approval does not authorize installation or any new live write/trial. Separate approval record: live/HT02/calibration-v002-001/owner-range-approval.json; earlier frozen calibration records remain unchanged.


### 2026-12-03T10:55:03.176492+00:00 — HT02 W2: v002 two-way calibrated profile and conversion (implemented, uncommitted)

Implemented W2 tests first from 2026-12-02-ht02-wide-range-calibration-and-case-sessions.md, after calibration ht02v2cal20261203a of plan ht02-mixer-cal-v2. The stored log's hash matches its record, and the repository evaluator, rerun here on that log, again gives H_accepted for [0.58,0.995] with max error 2.39e-6 dB and repeat difference 0.0 dB. The owner approved the range (study live/HT02/calibration-v002-001). Added the fourth wire conversion fl-mixer-h125-ht02-v2: exact v002 title, insert5 Bass, build5654/API45, range [0.58,0.995] compared exactly, two-way with the v1 magnitude limits 0.1–3 dB. Added the literal profile ht02-live-calibration-v002 (conversion ref fl-mixer-h125-ht02/v2), appended to PROFILE_NAMES and therefore selectable in tool schema 2. Limits, tolerances, no-op behaviour, the sub-minimum refusal and recovery are equal to HT02 v1's. Pins captured from 0ec7697 before the change show the HT02 v1 profile encodings, the v1 bounds and the v1 command bytes are unchanged; the earlier cut-only pins also pass. No prompt, decision-schema, threshold, guard or core-record change. The device script is unchanged; source and device protocol copies are identical, with the snapshot pin moved deliberately to 709bce6f.... Three tests were revised deliberately: S2 exactly-three-profiles, W1 v2-plan-grants-no-production-write, and the snapshot pin. New test_ht02_v2_two_way_profile.py has 76 tests: both directions, ±0.1 and ±3 dB through gate, wire and device, range ends, out-of-range starts and targets, exact restoration, a lost reply that blocks further writes, journal reopen and replay, journal/profile separation in both directions, and schema-2 selection. Five mutants were all caught. Affected suites plus architecture: 1642 passed. One isolated full suite: 8510 passed, 4 skipped (platform-only), exit 0; log at study live/HT02/w2-review-001/full-suite.txt. ADR-056 (Proposed). Simulation only; nothing was installed, reloaded or run live. The device protocol update, reload and the trial002 package each need separate authorization. Case-session journals are not implemented.


### 2026-12-03T11:04:16.431040+00:00 — Authorized W2 device protocol installation

Owner authorized installation after reviewed W2 commit d64c26dfa97c28eb65bff1a57e2b83e31ab5d9e3. Backed up installed device pair under live/HT02/device-installation-004/before; replaced only thesis_bridge_protocol.py. Installed pair matches repository, protocol SHA-256 709bce6f229a85343fc3c551ee6922dbd675d2c1399947e8ab83eae11d175ddf. Device script unchanged. Owner reload pending; disk hashes do not establish loaded code. No provider, MIDI command, fader write or live trial.


### 2026-12-03T11:20:19.377723+00:00 — HT02 trial002 exact offline package ready

Owner reported W2 reload and completed a separate saved neutral v002 project plus fresh split starting exports. Verified six PCM_16 stereo44100Hz/1365677-frame WAVs and FLP neutral-title bytes; original files preserved, neutral copies created. Master peak -6.747886469dBFS. Prepared schema4 run ht02-exploratory-002 with new literal profile ht02-live-calibration-v002; prompt/criteria/public context/provider/budgets unchanged from trial001, no target/direction/magnitude prescribed. Explicit separate saved-case authority ../journal/ht02-case-session-002.sqlite declared but not created. Prior terminal accepted trial001 and read-only controller state reviewed: no unresolved/blocked conversions; old journal/store hashes preserved. Ten exact-package simulations passed with fake FL/provider and blocked network, including both retained directions, two guard rejections/restoration, no change/abstention, subminimum and out-of-bounds refusal. Preview screened for preparation labels/paths; passive comparator previews are labelled simulated, not actual baseline executions. Source/device/project/input/config pins frozen; verify.py before-live passes at d64c26d. No provider, MIDI, live write, run store or new journal created during this preparation. Package: live/HT02/exploratory-trial-002. Live start and continuation still require authorization.


### 2026-12-03T11:22:47.254970+00:00 — Authorized HT02 exploratory trial002 live start

Exact package verify.py before-live passed. Owner authorized one live start with automatic recovery. Run ht02-exploratory-002 passed fresh checks, made one Claude call and admitted +1.5dB exploratory Bass gain. Confirmed fader before -3.035006284713745dB / normalized0.6958750002086163, after -1.5343387126922607dB / normalized0.7468750001862645 (achieved +1.5006675720214844dB). One attempt/write, zero recovery; suspended for manual export, not yet accepted. This is the first live HT02 v2 production boost. Exact request/packet, response record, selected events, consistent SQLite backups and passive comparator outputs preserved under live-start/. Prepared condition/filename markers absent from outbound request. No reference read and no second decision. Both comparator suggestions remain passive/unexecuted. Owner export and authorized continuation still required.


### 2026-12-03T11:24:37.358811+00:00 — HT02 trial002 candidate export check

Owner reports export complete. Six ht02-after WAVs found beside the start exports, copied without modifying originals into staging-after and Bass/Kick/Master exact workspace names; hashes and PCM_16 stereo44100Hz/1365677-frame format checked. Bass RMS change 1.5006591526387716 dB; Kick -1.5053643664941774e-08 dB; Master peak -6.747886468569758 dBFS. Informational measurements, not runtime acceptance. Prior immutable check passed. Evidence export-check.json. No provider/MIDI or continuation during check. Separate continuation approval pending.


### 2026-12-03T11:29:56.374422+00:00 — Authorized HT02 trial002 continuation accepted

Owner authorized continuation after export checks. Immutable verification passed. daw continue exited0, technically_accepted / accepted_edits_retained; one decision, one attempt/write, zero recovery, one acceptance,31.843s active time. Bass boost achieved +1.500668dB; exported Bass RMS +1.500659dB; Kick delta -1.5054e-8dB, Master peak -6.747886469dBFS; both guards passed. No additional Claude call. Final records, verification, consistent journal/store snapshots and hashes preserved; completed report 2026-12-03-ht02-exploratory-trial-002-results.md. Both passive exact-packet comparators proposed no change; neither executed. Separate accepted project Save As and post-run reference/listening evaluation pending. Opposite choices in the two development cases are not a reliability or perceptual validation claim.


### 2026-12-03T11:32:54.445114+00:00 — HT02 trial002 saved project and offline reference comparison

Owner saved separate accepted FLP, hash 7e3d5fe10a5efe5af613c8036f39ab11ac91c48146dbf55a21b83f0942712822; starting FLP unchanged. Frozen execution hashes still verify. Same original approved reference and whole-clip RMS formula as trial001: Bass signed gap -2.941873 to -1.441214dB, 51.01% reduction in absolute dB gap; still below reference. Both passive comparators chose no change, whose initial audio retains the starting error. This is descriptive level agreement on one known development condition, not perceptual validation or extra executed controller trials. Saved/evaluation records and report appended; no provider/MIDI/audio modification.


### 2026-12-03T11:39:58.262844+00:00 — HT02 trial003 saved copy and starting inspection

Owner reports saving the disposable unchanged-case copy. Located ht02-exploratory-003-start.flp, SHA-256 507a0bbfc81cba027fdc795416b254ac648851bf3448f7ee7a3a05d674035b9e, neutral v002 title bytes present. One read-only inspection matched title/insert5Bass/build5654/API45 and read normalized0.7967499997466803 / -0.09311787039041519dB, inside approved v2 range. No provider, write or journal reset. Fresh baseline export and offline package remain pending; live trial not authorized. Evidence under live/HT02/exploratory-trial-003.


### 2026-12-03T11:43:45.764831+00:00 — HT02 trial003 exact offline package ready

Owner exported the fresh unchanged-case baseline. Saved start FLP unchanged; six WAVs PCM_16 stereo44100Hz/1365677frames verified; Master peak -6.747886469dBFS. Prepared neutral input copies, schema4 configuration and explicit new saved-case journal declaration (not created). Both prior terminal snapshots/results and read-only controller states checked, no unresolved/blocked commands; histories pinned unchanged. Prompt/context/criteria/budgets/provider settings match trial002; no condition label or expected no-change answer inserted. Ten exact-package scripted/fake-host simulations passed; source/input/project/device pins frozen. Simulated request preview screened for preparation filenames/labels; passive comparator previews labelled simulation only. No provider, live write or new journal during preparation. Live start still needs authorization. Package live/HT02/exploratory-trial-003.


### 2026-12-03T11:48:47.690416+00:00 — Authorized HT02 trial003 live start: change on unchanged case

Exact before-live package check passed. Owner authorized one live start. Claude chose +1.5dB exploratory Bass gain on the unchanged development condition; valid/admitted production write confirmed. Fader -0.09311787039041519 to1.4076735973358154dB (achieved +1.5007914677262306dB). One decision/write, zero recovery; suspended for export, not yet accepted. This is a change on the unchanged condition and must be retained as a negative selectivity observation, not retried until no-change appears. No musical-improvement claim. Request/packet/raw response record/response JSON, snapshots, exact-packet passive policies and hashes saved under live-start/. Zero screened candidates; both passive policies propose no change. Owner candidate export and separate continuation authorization pending. No reference read during start.


### 2026-12-03T11:51:36.751516+00:00 — HT02 trial003 candidate export check

Owner reports export complete. Six candidate WAVs found under baseline-export, correct PCM_16 stereo44100Hz/1365677-frame format; originals preserved and exact Bass/Kick/Master copies prepared. Bass RMS change 1.5007860664575468dB, Kick -5.992522034148351e-09dB, Master peak -6.507970344010239dBFS. These informational levels do not establish technical acceptance or justify the action on the unchanged case. No provider/MIDI/continuation during check. Separate continuation approval pending; evidence export-check.json.


### 2026-12-03T11:54:32.582766+00:00 — Authorized HT02 trial003 continuation: technically retained edit on unchanged case

Immutable package check passed. Owner-authorized continuation exited0, technically_accepted / accepted_edits_retained; one decision, one attempt/write, zero recovery, one acceptance,38.578s active time. Bass +1.500786dB by exported RMS; fresh Kick delta -5.9925e-9dB; Master peak -6.507970344dBFS. Both guards passed. No extra Claude call. This is a change on the unchanged owner-designated case, a negative selectivity observation despite technical retention. The rationale sought to narrow a Kick/Bass RMS gap without an established ideal relation. Both exact-packet passive policies return no change, not separately executed baseline runs. Final verification, trace snapshots, database backups and hashes saved; completed report/RESULT.md written. Separate saved-result FLP and post-run reference/listening evaluation pending. No new threshold, retry or prompt change.


### 2026-12-03T11:58:16.549854+00:00 — HT02 trial003 saved result, default-setting preference and reference comparison

Owner saved separate result FLP (f1592767a195be1123b3e2981f3521741aa4d85f32358612460b9eefb8f73925); starting FLP unchanged. Owner prefers default Bass setting, recorded as informal non-blind feedback without assigning a numeric default or resetting live state. Post-run same-method reference check: start Bass RMS exactly matches reference at stored precision; retained candidate 1.500786dB above it. Absolute reference-level error worsens from0 to1.500786dB; percentage undefined from zero baseline. Both passive no-change outputs retain zero starting error. Evaluation and feedback records preserved; no provider/MIDI/audio modification.


### 2026-12-03T11:59:15.095453+00:00 — HT02 three-condition development summary

All three completed runs summarized without selecting away the negative unchanged-case result: actual gain decisions -1.5,+1.5,+1.5dB; technical guards all passed. Reference Bass RMS errors start/result: +3.127885/+1.627836, -2.941873/-1.441214,0/+1.500786dB. Both passive policies return no change on all packets; no fixed-cut action branch executed, and first comparator result retrospective. One composition/one call per condition; no accuracy/perceptual/reliability claims. Detailed table/limits and source hashes preserved in report and evaluation/ht02-three-condition-summary-v001. No live operations.


### 2026-12-03T12:07:27.605125+00:00 — HT02 three-trial documentation/evidence checkpoint

Owner approved checkpoint and Claude review. Verified all three frozen completed-execution hash manifests, created a study-local index of 239 files (hashes/sizes) and repository pointer 2026-12-03-ht02-evidence-checkpoint.json. Raw audio/projects/databases remain outside repository. Corrected summary wording from requests to recorded decisions; numeric results unchanged, original study summary preserved. Documentation checkpoint retains both favorable altered-case movements and negative unchanged-case intervention; no production code, provider/MIDI operation or prompt/rule change. Claude handoff is review-only.


### 2026-12-03T12:28:30.609193+00:00 — HT02 summary clarification and HT03 challenge-experiment draft

Appended a clarification to 2026-12-03-ht02-three-condition-summary.md after review. (1) A fixed 1.5 dB step towards Kick whole-clip RMS predicts all three live decisions, but it is an alternative description, not a demonstrated mechanism: across the nine earlier E2 proposal-only calls on the same three conditions plus the three live calls, it matches the direction in 7 of 12, and only the live batch fits 3 of 3. All 12 chose 1.5 dB and an action. The E2 packets were variants, and prompt-7 passages were written from answers to these cases. (2) The passive comparators returned no change on every packet, and no fixed-cut branch executed, so their scope is trivial. (3) Correction: trial003's stated mix-peak bound is invalid, because boosting one stem can raise the summed peak by more than the stem gain when cancellation changes. The earlier review note accepting it is withdrawn. The measured guard result (-6.51 dBFS) is unchanged. Drafted docs/superpowers/plans/2026-12-03-ht03-proposal-only-challenge-experiment.md for review: an HT02-informed challenge experiment, not independent validation. It has four proposal-only conditions (unchanged, Bass +3, Bass -3, and a 1.0 dB offset signed to separate the fixed-step and reference directions), the fixed trial003 prompt and rules, public and hashed private predictions frozen before calls, and responses frozen before reference scoring. Status is draft only. HT03 does not exist yet. No provider call, FL Studio operation or code change was made, and no request was built.


### 2026-12-03T12:36:57.039876+00:00 — HT03 challenge-experiment specification revision 2

Revised the draft docs/superpowers/plans/2026-12-03-ht03-proposal-only-challenge-experiment.md after owner review. (1) Honest proposal-only setup: the system prompt stays byte-identical to trial003's, but the packet no longer reproduces trial003's live DAW capability or a fader reading. It follows the E2 prompt-7 representation instead: offline_application_gain coordinate, zero DAW writes and recoveries, a hypothetical attempt and render, and the E2 proposal-only statement verbatim. This is documented as a deliberate difference from trial003. (2) Genuinely data-dependent fields (coverage, candidates, decision-option availability, time ranges, roles, aliases, provenance) follow HT03's inputs. The request check compares a fixed list of fields and lists every other difference. (3) Scoring uses measured exported Bass offsets alongside the nominal preparation values (HT02 start errors were +3.127885 and -2.941873 dB for nominal +/-3 dB). Whether the 1 dB condition produces the intended disagreement is checked from the measured exports before calls. Recorded owner decisions: reuse the direction-neutral intent core if it fits HT03, updating tempo, roles and provenance as context data; a 1.0 dB challenge offset, not a perceptual threshold; five calls including one exact repeat of the unchanged case's frozen request, reported as four conditions plus one repeat; build at the HEAD current at G2, with the commit and decision-source and dependency hashes checked against trial003's recorded source. Still a draft. No request prepared and no provider call or FL operation made.


### 2026-12-03T13:27:41.601528+00:00 — HT03 challenge-experiment specification revision 3: packet-derived response schemas

Corrected the draft HT03 specification: revision 2 wrongly required each output schema to be byte-identical to trial003's. Fixed: the /system text (byte-identical), response schema autonomous_mixing.decision_response@4, and its unchanged generator (response_schema_for, provider_schema; source hashes checked at G2). Each case's schema is generated from its own packet. The request check regenerates it independently and verifies that its evidence, problem-candidate, track and objective aliases match that packet exactly in both directions, and that the schema has no_change and abstain plus exactly the propose_* variants the packet lists as available. Schema hashes are recorded per case. The repeat must carry the same packet and schema hashes. A read-only spot check regenerated trial003's recorded provider schema from its packet's aliases and options and found it equal. Still a draft. No HT03 request prepared and no provider call or FL operation made.


### 2026-12-03T18:25:52.329352+00:00 — HT03 reference project and initial exports inventoried

Owner reports a richer six-fader mix with Kick-to-Bass Peak Controller EQ link, Kick wave shaper/soft clipper, Bass multiband compression, Snare reverb and Synth delay. Located HT03_reference_v001.flp and seven WAVs (six stems plus Master) beside it. Read-only technical check: PCM_16 stereo44100Hz,2856000frames/64.761904762s, finite samples; Kick/Bass exact dual-mono, Synth/FX/Master stereo differences. No gain, RMS-gap or case-key calculation. Inventory/source hashes saved privately as ht03-initial-inventory.json; project README updated from scaffold. Actual tempo/export bounds and sample-source registration remain pending; public intent remains unapproved. No project/audio modification, provider or MIDI.


### 2026-12-03T18:33:46.021271+00:00 — HT03 factual confirmation and latest reference archive

Owner confirms126BPM/full64.7619047619-second selection. While archiving, initial hash check found Synth/Master changed since initial inventory; FLP and other stems unchanged. No source was overwritten. Kept historical initial inventory and archived the latest complete set with fresh hashes/format/finite/channel checks; change cause not established. Latest archive is private/references/HT03/baseline-a, pins in ht03-reference-confirmation.json. Five unchanged files had been copied before mismatch was noticed; completed the archive with current matching files and verified all eight against current sources. This is not a new export/repeatability test. Draft public intent awaiting owner confirmation; original unused template retained. No variants, reference RMS gap, case key, provider request or FL operation.


### 2026-12-03T18:37:13.850470+00:00 — HT03 reference/intent owner approval and condition scaffolds

Owner approved latest archived reference and common direction-neutral intent,126BPM/full selection. Private approval record binds archive-manifest hash. Calculated private reference RMS gap only to apply the already specified small-offset sign rule; saved it and randomized case schedule under private metadata, not runtime input. Created private owner-export folders and neutral runtime/cases/HT03/case-001..004/inputs. Prepared unchanged condition by verified byte-copy of the approved original native export/project; not a new render. The other three conditions remain empty pending owner exports; measured offsets/disagreement check pending. No source audio/project modification, request preparation, provider, MIDI or agent write.


### 2026-12-03T18:55:40.257315+00:00 — HT03 native variants checked; request preparation not ready

Owner reports all three native Bass variants complete. Format/geometry/finite/dual-mono checks pass; intended offset signs confirmed, measured values and native-source hashes stored only in private preparation metadata. The smaller condition passes the predeclared measured direction-disagreement check. Preserved native FLPs/exports in planned private export folders, originals unchanged. All four current Masters exceed the existing -1dBFS initial guard, so no provider request/call prepared and altered neutral cases remain empty. Synth waveforms differ across renders despite near-identical RMS; cause not established, not proof of owner edits. Current data preserved; common-output-level re-preparation requires owner decision. No new guard, threshold, model call, MIDI or agent write.


### 2026-12-03T19:03:57.267181+00:00 — Owner authorized common HT03 output-trim re-preparation

Owner approved uniform-3dB Master output adjustment and new native reference/variant exports because all four old Masters fail the fixed-1dBFS guard. Created separate v002 export folders and private owner instructions. Original reference/cases, measured offsets and failed-guard evidence preserved. Each original project is to be opened independently and trimmed once; Bass/processing/arrangement unchanged. This is a declared input re-preparation before any model call, not a threshold/rule change. No FL control, project/audio edit, request preparation or provider call performed by assistant. Awaiting owner saves/exports.


### 2026-12-03T19:17:21.814834+00:00 — HT03 supplied v002 exports organized; Master trim not observed

Owner identified actual export location private/projects/HT03/baseline-v002 and authorized organization. Found all28 WAVs and four v002 saved projects. Copied hash-identically into intended reference/variant folders without deleting originals or altering audio/project contents. Geometry/finite/dual-mono checks pass. Master RMS changes from v001 are near zero, not the intended common-3dB; all four still exceed the unchanged-1dBFS guard. Detailed values/hashes remain private in ht03-v002-import-and-level-check.json. No neutral inputs replaced and no request/provider call. Official Image-Line manual distinguishes monitoring volume (not rendered) from Master Mixer fader; this is a possible control mismatch, not an established cause. Next check one project Master Mixer value before asking for another complete export batch.


### 2026-12-04 — HT03 neutral v003 requests prepared for review

Owner authorized offline preparation. Original randomization retained; 28 neutral copies staged in runtime/cases/HT03-v003. Four screened analyses and requests prepared in evaluation/ht03-challenge-v001; two packets contain screened candidates, retained unchanged. Four exact rebuilds and 24 scripted parser/gate checks pass. System text and source pins match trial003. Small offset is amount-only. Review manifest SHA-256: 797f1757ddd67ebe1e75a628d90317a0d9828818f314d80b74a0e3f24cb5537f. Private predictions SHA-256: fc0674b0be104edafd130fc3ee2a8247f3bd8d9576c8a9aa48647bb93c0cca5d. No calls, MIDI, audio modification or live operation. Independent alias inventory and inherited provenance wording remain review items before dispatch.


### 2026-12-04 — HT03 schema/provenance follow-up review

All four schemas independently checked for exact observation, action-track and candidate aliases and available variants. Corrected inherited E2 producer/protocol source labels in create-only evaluation/ht03-challenge-v002; earlier bundle remains hash-identical. Four rebuilds and 24 scripted checks pass. Reference predictions unchanged. Review hashes SHA-256: b7da5131abb7838036e6833c91d1a4f7d0a8d328cb1ca9c7a237baa05585396b. No provider/MIDI/live operation or production code change. Dispatcher and authorization still pending.


### 2026-12-04 — HT03 dispatcher prepared offline

Five-call dispatcher prepared in ht03-challenge-v002. Disposable scripted transport test passed five exact sends including repeat, request-evidence verification, malformed/reordered consent refusal and repeat-batch refusal. No real provider/MIDI use. Source/lock equality check and owner-declared repeat field then added; final offline rerun required below. Dispatcher SHA-256 47ae6a062a95a1754dd6f1892db6ab196912a3d35cd0c6a3be4bdf0728005484. Inherited failure branches and post-call tooling remain review items; no dispatch authorization.


HT03 dispatcher follow-up: final offline rerun passes after correcting test-only subprocess routing for the added Git check. Five scripted sends and exact repeat verified; no real calls. dispatch-review.json updated with final test hash.


### 2026-12-04 — HT03 dispatcher failure checks and post-call verifier

Disposable tests pass: timeout, HTTP 529 and truncated HTTP-200 body stop after one send; complete invalid answer and max_tokens outcome count and allow remaining calls (five total). No retries. Scripted five-success batch passes exact request rebuild, decision reparse and gate recomputation through postcall.py. Test-only Git environment routing was corrected after an inherited configuration error. No live call, MIDI or private scoring. Failure verification preserves recorded failures and rebuilds requests; it does not independently reproduce transport failures. Unexpected crash may leave per-call audits without batch summary; no automatic resend. Updated review record dispatch-review-v2.json SHA-256 0bb898e8d6f19f348c6465769239a2b8f6a192c44927b971a5d53fb853baafd3. Request payloads unchanged; no dispatch authorization.


### 2026-12-04 — Authorized HT03 five-call batch frozen before scoring

Owner explicitly authorized five calls, no retries or live control. All five HTTP-200 calls completed and request evidence verified; all gates ReadyForAdmission. Responses-frozen SHA-256 5433beb246501e62d3b411afbc3cce5d97a6e85ed8f1271ea5efa73f95e43ae4. Postcall verification SHA-256 5304bda0593bbeda5e345e702e782742bb45f704dd1d237ef4fca087f0cd4cc5. Original postcall.py used Windows default text decoding and failed equality on Unicode text; corrected create-only postcall-v2.py uses UTF-8 and reproduces all five decisions and gates exactly. Frozen files unchanged. No private scoring key read during verification. No MIDI, writes or renders.


HT03 scoring followed the recorded freeze: reference-consistent direction 1 of 4; H-step direction 2 of 4. Bass-down cut further, unchanged cut in both identical-request calls, small-offset zero-gain exploratory proposal. Sizes no longer uniformly 1.5 dB. No executed audio/quality claim. scoring.json SHA-256 35317d397a8877718c7b9fb71369ef1b71d04b5fdfc4bf0e4d233363acbde414. Full four-item reasoning ratings remain open.


HT03 four-item reasoning review completed in reasoning-ratings.json; exact excerpts checked against recorded response summaries. Unblinded descriptive categories, not summed. Case-001 numerical contradiction and invented minimum; case-003 unsupported mix-peak guarantee; zero-gain proposal retained as formal type. All frozen dispatch records remain unchanged.


### 2026-12-04 — Feedback driven gain experiment draft

Owner requested a specification after the HT03 proposal-only results. Drafted docs/superpowers/plans/2026-12-04-feedback-driven-gain-experiment.md. Proposed opt-in: two attempts, three decisions, absolute total bounds +/-3 dB; no hidden-reference coaching or promise of recovering 3 dB. Existing exploratory acceptance ends after one retained trial, so budget increases alone are insufficient. Reuse history and measured feedback; default semantics unchanged. Audio route remains a review decision: offline rendering must establish an honest Master recipe; HT03 has no calibrated live scope. No implementation, provider call, render, MIDI or live operation. Earlier evidence remains unchanged.


### 2026-12-04 — Project checkpoint against initial proposal and February deadline

Owner requested a checkpoint and comparison with the initial project plan; assignment date interpreted as submission on 1 February 2027. Read original nine-slide PDF and proposed source-of-truth DOCX without modifying synced references, and compared repository scope/requirements/roadmap and report chapters. Wrote 2026-12-04-project-checkpoint-and-february-plan.md and companion evidence-hash JSON. Updated owning roadmap deadline/current status while retaining original January timetable. Engineering gain path exists, but credible baselines, matched-context evaluation, exploratory feedback experiment, independent held-out evidence and thesis completion remain. No scope/requirement reduction silently adopted. Source/device/lock unchanged; no suite rerun, commit, push, provider, MIDI or audio operation. Checkpoint JSON SHA-256 93bc1c09ed5f29b3c7675e5b8a6198eb859df1b6da99dada1807fe03b348c90f.


### 2026-12-04 — Feedback route and implementation review

Read-only HT03 stem/Master reconstruction checks saved to evaluation/feedback-route-review-v001/reconstruction-check.json. Nominal -1.5 dB trimmed sum is close but not sample-exact (27-153 PCM16-unit maximum residuals); no fitted correction or acceptance threshold used. Native-Master reuse with current plain-sum renderer is not justified. Drafted feedback implementation brief: fieldless explicit opt-in proposed, F1 core then F2 configuration; both routing and acceptance stops must change consistently. Existing float64 ingress and history/budgets can be reused. Proposed offline recipe needs a separately declared baseline/approval; HT02 native is an alternative. No production edits, calls, audio writes, MIDI, installation or commit.


### 2026-12-04 — F1 exploratory feedback implementation

Owner authorized starting F1. Implemented fieldless ExploratoryFeedbackCriteria, opt-in routing/retention, exact current-gain no-op stop and terminal rejection after existing recovery. Existing histories/budgets reused. New no-op and rejection terminal reasons added; codec discovers the distinct record tag automatically. A minimal driver exact-type refusal prevents schema 4 silently activating F1, leaving F2 activation pending. Initial missing-record collection failure followed by 13 failed/10 passing staged cases; DAW-specific no-op regression caught an offline-coordinate mistake, now fixed. Test fixture mistakes were corrected separately. Thirty-seven new cases; combined focused and architecture run 439 passed. Real synthetic two-step WAV renders and in-process durable close/reopen covered. Lint/format clean. One isolated full suite running with named failures retained under the Codex checkpoint output/feedback-f1 folder. No provider call, MIDI, study audio render, installation, dataset mutation, prompt/profile change or commit. Parallel thesis chapter edits belong to the writer and were left alone.


### 2026-12-04 — F1 full suite completed and review evidence archived

Same single suite, no restart after turn interruption: 8,547 passed, 4 skipped, no failures/errors, exit 0. Recorded 3,758.66 s; long-duration cause not established. Named output/XML and exact F1 source/test hashes preserved under study evaluation/feedback-f1-review-v001, review.json SHA-256 4d229cb9413550d55c13df3869ec501fdb0866e2b636d80aeff8846820f7dd2a. F1 remains uncommitted for review. No source changes after full run; documentation updates only. F2 and model-facing activation unstarted. No provider, live MIDI, installation, study-audio mutation or frozen HT03 response change. Parallel thesis edits preserved.


### 2026-12-04 — F1 focused self-review

Reviewed continuation, no-op charge/admission, stored type compatibility and restoration. No blocking finding. Disposable simulated DAW probe rejected the second candidate, restored the first retained state, performed two applies/one restore and no third action. Initial probe had a Windows short/resolved temp-path fixture mismatch, corrected without source edits. Source/test hashes match the full-suite review snapshot. Review is by the implementer, not independent. No live operations. Evidence: study evaluation/feedback-f1-review-v001/followup-review.json. F2 remains pending.


### 2026-12-04 — F2 configuration and request wiring implemented

Owner authorized F2. Added exact schema-5 feedback criteria selection and feedback-only packet 7; ordinary packet 6 and pinned request bytes preserved, prompt 7/response 4 unchanged. Existing owned runtime/reopen uses stored criteria without new bindings/settings. CLI/status labels technical-only feedback and preserves existing unverified-provider exit behavior. Initial 20-case run: 12 failed, 8 passed; 25 new cases after additions. Two staged no-attempt rejection regressions exposed F1 feedback-record construction when an uncharged no-op is still refused; corrected to NOT_EXECUTED with original refusal retained. Static/evidence checks unchanged. Corrected test expectations for status exit/JSON shape. Focused 700 passed before formatting-only edits. One isolated full suite running with start-time source/test hashes retained in Codex output/feedback-f2. No real provider, MIDI, audio preparation, calibration, installation or commit; thesis writer files untouched.


### 2026-12-04 — F2 full suite complete and review evidence archived

One isolated full suite: 8,572 passed, 4 skipped, no failures/errors, exit 0 in 618.61 s. All src/tests files match their suite-start hashes. Logs and pins retained under study evaluation/feedback-f2-review-v001; review.json SHA-256 1c00666d4ca31661308492339aff07ec60f8a742d789e0d53b4559be4ec4a2e8. Earlier focused run 700 passed; final test assertion/format cleanup preceded the full suite (not only formatting); the full run covers the final tree. Lint/format checks pass. No code change after the full run, provider call, MIDI, installation, study-audio preparation or commit. F1/F2 remain uncommitted alongside independent thesis-writing changes. Actual audio route/package and model evaluation remain pending.


### 2026-12-05 — Independent feedback review corrections

Claude reported no blocking defect. Applied D1 schema-label binding check, D2 admission/advertised-control no-op wording and D3 schema-5 guidance. Nine new regressions failed first; two controls passed. Strengthened measured-feedback, refusal and no-op tests. Focused 73 passed; broad targeted 712 passed including architecture in 86.18 s. The previous full suite 8,572/4 skipped predates these corrections; no new full-suite result is claimed. ADR-058 and the experiment specification append R1 final-verified-state reporting rules, refusal-counting caveats and the unresolved matched post-rejection-policy choice. Review and logs preserved create-only in evaluation/feedback-review-corrections-v001. No model call, MIDI, audio preparation, live operation or commit. Concurrent report chapter edits preserved.

### 2026-12-07 — Masking feedback availability design review

Owner accepted narrow review. Read existing screening/current validity code and frozen HT02 margins/flags; no production change. Confirmed any invalid fixed cell makes legacy aggregate unavailable. Compared honest counts-only disclosure, partial completion ranges with unchanged denominator, changing-denominator statistics, action-envelope reserve support and energy-floor relaxation. Recommend an explicitly new partial-reporting prototype, preserving legacy exact aggregates/diagnosis and all existing action/guard behavior. Stored-data diagnostics: N3,685, valid3,593, unknown92, known robust639; count completion range639–731 (17.34%–19.84%), initial exact735 (19.95%). This proxy decline does not validate the cut, which worsened recorded-reference level error. Bounds are combinatorial completions, not confidence/perception. Exhaustive arithmetic checks:1,092 ternary patterns/5,460 binary completions, lengths1–6. Ideal reserve preview retains3,596 at1.5 dB/3,386 at3 dB, whereas native retained3,593; not a transform guarantee. Draft review saved in 2026-12-07-masking-feedback-availability-review.md; diagnostics under evaluation/masking-availability-review-v001. Concrete integration/versioning not yet specified; no new threshold, production code/test change, provider/MIDI/render/private access or commit.

### 2026-12-07 — Partial-masking feedback implementation brief drafted

Owner accepted writing a concrete brief. Inspected exact three-metric diagnosis records, analyzer/evidence verifier, owned assembly/factory and packet projection. Wrote P1 supplemental measurements/evidence then P2 explicit schema-6 reporting selection and selective packet8. Six new metric identities, unchanged original N and legacy diagnosis/guards; no Situation/RunRequest/provider-binding field changes proposed. P1 uses existing Observation and direct analysis requests; no runtime activation yet. P2 freezes selection in full supplemental analysis-definition set and derives it on reopen; legacy packet6/7 and old schemas stay unchanged, prompt7/response4 preserved. New evidence schema5 only for supplemental requests, with recomputation of new scalars from persisted inputs; no claim old verifier independently recomputes every scalar. Tests-first scopes, synthetic completion checks, byte pins, architecture responsibilities and one final full suite specified. Brief is draft/uncommitted; no implementation, new provider/MIDI/render/private access or commit.

### 2026-12-07 — Partial masking completion report P1 implemented (uncommitted)

The owner approved plan decisions D1–D6 with two review corrections: in B9, `schema_version` and the new observation entries are compared separately; B11/D3 claim internal consistency only, not authenticity. P1 is implemented tests-first. P2, drivers, packets, provider, MIDI, rendering and installation are untouched.

- Core changes are constants only (the report identity and six `p1.experimental.partial.*@1` metrics) and evidence version "5" in `AnalysisEvidenceReference`.
- A new NumPy-only helper, `partial_masking`, does the classification.
- `directional_analysis` supplies explicit supplemental observations, writes schema 5 per group and verifies schema 5 by recomputation.
- New tests: 16 helper cases (exhaustive check of 1,092 patterns and 5,460 completions) and 32 analyzer/evidence cases.

**Failing first.** Both new modules failed at collection (ImportError) before implementation. The three legacy byte/record-encoding pins were captured on the unmodified tree, so they passed by construction.

**Results.**
- Helper alone: 16 passed after the helper existed.
- Final focused P1 set and architecture: 603 passed. Other analyzer/runtime consumer modules: 953 passed.
- Ruff check and format were clean on changed files; `git diff --check` was clean.

**Deliberate faults, each reverted with hash checks:**
- dividing by valid cells: 4 failures;
- unknown counted as not robust: 5;
- dropping the quiet-floor exception: 1;
- an inclusive deadband: 3;
- the verifier trusting the stored block: 7.

**Fixture mistakes vs product defects.** No product defect was found. One fixture issue: the first version of the scope-limit test contradicted its own docstring and was rewritten before the first run. Separately, the fault script's first multi-line anchor did not match CRLF working-tree files; the script was rewritten with single-line anchors and the product files were restored byte for byte.

**Compatibility.** Legacy-only evidence and records are byte-identical under the pins. Diagnosis is unchanged with extra observations present.

No full suite was run (the brief defers it until after P2). The work is engineering reporting only, not calibration or evidence of a better balance. ADR-059 is Proposed.

### 2026-12-07 — P1 partial reporting: two verifier error-handling fixes (uncommitted)

The Codex review found two schema-5 verifier paths in which malformed stored data raised an exception other than the documented `ValueError`:
- a `partial` block that is not a JSON object raised `AttributeError`;
- a JSON integer beyond binary64 range in a stored grid raised `OverflowError` from float conversion.

Six regression cases were added: a list, string or null block, and an oversized integer in each of three grids. All six failed first with those exceptions.

The fixes, without broadening the verifier's catch-all:
- the block type is checked before it is read;
- stored-grid conversion maps `OverflowError`, `TypeError` and `ValueError` to `ValueError`;
- stored grids must be finite. Canonical evidence cannot contain non-finite values, so this refuses nothing valid.

After the fixes: 6 passed. The focused P1 set and architecture: 609 passed. Lint, format and whitespace are clean. Classification, legacy bytes and diagnosis are unchanged. P2 has not started; there was no provider call, MIDI, rendering or commit.

### 2026-12-07 — P2 partial masking reporting activation implemented (ADR-060, Proposed)

Implemented P2 tests-first from the reviewed plan (`docs/superpowers/plans/2026-12-07-partial-masking-p2-implementation-plan.md`; D1–D6 approved; B7 timing, nonnegative integer counts and reporting wording amended before implementation). Run-file schema 6 adds the exact `masking_reporting: "partial_completion_v1"` with ExploratoryFeedbackCriteria. The selection is frozen only as six stored definitions per frozen job, derived from the job's first diagnosis definition by changing metric and unit. `partial_reporting_of` recovers it on create and reopen and refuses incomplete or mismatched definitions by full contents. The coverage context's `partial_report` option selects packet @8, which is @7 plus a `partial_completion_report` section of copied values with exact current aliases. `SEMANTICS`, prompt @7, response schema @4 and diagnosis are unchanged. The `daw start`/`status` label is derived from the stored request. No threshold, action restriction or admission rule was added.

Failing-first: config and packet modules 35 failed, 1 passed (the pin control); the runtime module failed at collection (missing `partial_reporting_of`). All failures were missing features.

Fixture mistakes, not product defects, found while going green:
- the planned byte pins for legacy create requests could not be stable: the request embeds the preparation digest and artifact content hashes, which depend on the temporary root (the earlier capture's apparent determinism did not hold). They were replaced by structural pins (paths normalized, every 64-hex digest replaced by its first-appearance index), captured with the HEAD driver modules and identical on the P2 tree: screened `6d3560d11484111e168834fd105a70a718d0f33d075536e3ea0f17db7142fc2c`, interaction hypotheses `92c6aa8f44742d9420fa3a43e54d03a41ecf3258fd647b493419c875abc0f209`. Limitation: they do not pin the content behind a digest;
- cross-root comparisons of definitions, policy and the diagnosis section needed the same digest and alias normalization;
- one test borrowed criteria from a situation with another scope; one read `unavailable` from the wrong key; one regex was written with literal backspace characters;
- review found that the "five of six" mismatch case was skipped because the core RunRequest refused it first, so a subset-acceptance fault would have passed; the fixture now also removes the metric id, and the case reaches `partial_reporting_of`. "Wrong specification" stays a genuine core refusal (skip).

Deliberate faults, each restored with its file hash checked: (a) version by observation presence, (b) N from the valid count, (c) reopen not from stored definitions, (d) SEMANTICS text added, (e) subset accepted silently: all caught. New P2 tests: 57 passed, 1 skipped. The focused consumer run was stopped at about 38% with no failures, before final formatting; the full suite supersedes it. Lint, format (only changed lines in previously formatted modules), `git diff --check` and whitespace are clean.

One isolated full suite (2026-12-07 12:35:56Z–13:00:44Z): 8695 passed, 5 skipped, exit 0; start and end source hashes identical. Records are kept untracked in `.superpowers/sdd/partial-masking-p2-review-v001/` (the planned `evaluation/` folder has no root in this repository): `full-suite.txt` SHA-256 f158ac1cd9d48636e24cecc72c1ba9defef30bfa35bc194b4b9d201563b5bdf7, source hashes 5230fff33e19310badfa35390d674c9d428d79008277a7c545aefd65e4699f11.

Status: P1 and P2 are engineering reporting changes, not scientific calibration; no live provider has accepted packet @8. No provider call, MIDI, rendering, installation, private-reference access or commit; thesis chapters and existing experiment files untouched.

### 2026-12-07 — P2 review follow-up: explicit selection must match stored definitions

Codex review found that a custom request factory could add all six partial definitions while `masking_reporting` was omitted, so `create` activated reporting implicitly, contrary to the plan's requirement that the recovered selection match the explicit option. Fixed tests-first:
- after attaching the provider binding, `create` compares `partial_reporting_of(request)` with the requested selection and refuses a mismatch (`ValueError`) before constructing external transports;
- `daw status` and the start/continue label now show mismatched stored definitions as mode `unavailable` ("masking reporting unavailable: …") instead of `None`;
- `daw start --run-config` help names schemas 1 to 6 (previously 1 to 4); the existing help test's assertion was updated accordingly.

Failing-first: the factory regression did not raise, the label test saw mode `None`, and the help test did not find "schemas 1 to 6"; all were missing behaviour. After the fix: P2, hypothesis CLI, agent runtime, run config, DAW CLI, feedback runtime and architecture suites 663 passed, 1 skipped (the core-refused "wrong specification" shape). Deliberate fault (f), removing the new guard, was caught and the file restored to its hash. Lint, format and `git diff --check` are clean. The full suite was not repeated; the earlier isolated run (8695 passed, 5 skipped) predates this follow-up. ADR-060 (Proposed) and the brief's deviation list were updated in place. No provider call, MIDI, rendering, installation, private-reference access or commit.

### 2026-12-07 - Bounded EQ and parallel dataset specification drafted

After the P1/P2 checkpoint commit 1778816, owner asked to proceed with a richer action and parallel academic/data work. Read action/capability/rendering boundaries and project scope; no EQ action exists, and the offline renderer and native bridge are gain-specific. Drafted docs/superpowers/plans/2026-12-07-bounded-eq-and-dataset-specification.md: one bell filter, causal cookbook biquad/SciPy implementation proposal, explicit action-state integration, descriptive spectral measurements before any detector claim, balanced project preparation in parallel, private reference/injection separation, unchanged controls and B0/B1/B2/B3 evaluation. Tool bounds and measurement/scoring choices remain review items; no live EQ is promised. Existing study root reused without opening private contents. Calendar preserves the 18 December-4 January inclusive break and 1 February working deadline. No source/test/chapter/experiment change, data injection, provider, MIDI, rendering or commit.
