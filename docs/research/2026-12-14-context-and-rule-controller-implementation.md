# Context and shared-tool implementation checkpoint

14 December 2026. Development implementation; no new model experiment.

## Using the shared model route

Use the existing `OfflineAgentRuntime.create(...).start()` library API and a `RunRequest` with:

1. Both the existing bell-EQ rule and ducking rule in `processing_spec`.
2. Explicit gain/EQ/ducking permissions and renderer capabilities. One fixed ducking pair/profile remains the supported scope. Empty action lists remain empty; musical context grants no authority.
3. Public `MusicalContext.track_roles` and `ContextPreference` descriptions, including genre, tempo and intended anchor when known. Preserve unknowns. Do not insert private reference labels or preparation facts into these fields.
4. Current-pair definitions from `adapters.dsp_analysis.file_ducking.current_pair_definitions_for(...)`, in the analysis definitions and specification. Do not reuse D1 fixed-control metric identities for this new meaning.

Selection is recovered from the stored request on reopen. The output schema accepts only offered operations/tracks/pairs, with strict fields and bounds. Gain, bell and ducking settings survive subsequent operations on the other slots. The model receives fresh measurements and history through the same coordinator.

The ducking render control remains the fixed input. Current-pair measurements follow current audio on both tracks and are explicitly labelled as descriptive, not the applied envelope. Render order remains fixed input, retained bell EQ, fixed-control band ducking, absolute gain, sum.

## Using the deterministic comparator

`adapters.baselines.context_rules` exports `ContextRule`, `ContextRulePolicy` and `ContextRuleDecisionMaker`. `drivers.context_rules_runtime` exports `run_context_rules` and `inspect_context_rules`.

Define the public intent string and role names exactly. Each rule requires a supported metric/version, ordered observation roles, comparison, threshold with unit, target role, operation and amount. Time and frequency scope must match an observation exactly; omitted time means the run scope. Bell rules also require centre frequency and Q; ducking requires a control role.

Set `request.configuration.controller = policy.identity` using a new frozen configuration, and leave the provider binding empty. Then call:

```python
report = run_context_rules(
    request=request, roots=roots, directory=new_run_directory,
    policy=policy, limits=processing_limits, clock=clock, identities=identities,
)
snapshot = inspect_context_rules(new_run_directory)
```

The directory is create-only. No API key or provider transport is accepted. Processing uses the model route's component builder and normal coordinator. The stored policy includes `public-context-rules@1`; its canonical content identifies the controller. Inspection reproduces recorded decisions, refuses a changed binding and never resumes or renders. Inspection alone does not freshly verify audio or prove database authenticity.

Gain rule amounts mean a step from current gain, converted into an absolute action. Bell gain and duck depth are absolute slot settings. Different active actions produce abstention rather than a hidden priority ordering. Missing/ambiguous roles, absent or unavailable exact measurements and wrong units also produce abstention. No active trigger means no-change under this policy, not an all-clear diagnosis of the mix. A rejected candidate stops further rule proposals.

## Scientific boundary and next development use

The engine is implemented; a calibrated musical policy is not bundled. Numerical fixtures exercise non-midpoint amounts but are not musical presets. Thresholds, action menus and context-specific rules must be justified on development material and frozen before final evaluation. Do not use the final reference or its case key to construct runtime rules.

The model's shared choice and the comparator can now be integrated by request preparation instead of adding another processing path. Native FL functionality is unchanged. No provider, MIDI, installation, study-audio modification, commit or push was performed for this implementation.


## Approved WP0–WP5 mapping and implemented contracts — 14 December 2026

The owner approved this mapping outside the repository and supplied the complete targeted amendments in chat. This section records that decision in the existing implementation documentation; it does not create another planning framework.

Authoritative proposal: **C:/uni/Thesis Proposal – AI Mixing Agents.pdf**, nine slides, SHA-256 `c4d7c42d50397b6bade2794913f125db01bf8885992de43b0d3b10d01167c5bd`. The earlier review cited the older singular-title project mirror; that authority attribution is superseded. The plural title does not require multiple agents. P1, P2, P3 and FL Studio remain research scope. Historical offline-primary/P1-only contingency wording cannot silently narrow this mandate.

| Approved package | Implementation responsibility |
|---|---|
| WP0 | Authoritative proposal, before-state source/docs hashes, full dirty-tree inventory, historical record byte contracts |
| WP1 | Optional typed context, repeated roles and layer candidates, scoped priorities/goals, stable intent IDs, unknown/conflicting assertions and provenance |
| WP2 | Explicit fixed exported-input control tap, current-pair versus processing-control observations, actual gate/envelope evidence |
| WP3 | Controller-owned multi-assessment responses, action links and historical feedback; same DecisionMaker port and one action per iteration |
| WP4 | Opt-in public intake receipt, neutral file/ID allowlist, source/context/policy metadata checks and application-enforced separation |
| WP5 | Existing coordinator/component integration, compatibility, focused/final verification and documentation |

No second loop, generic rule language or new DSP algorithm was added. Musical interpretation belongs to each controller; shared validation checks structure/references/authority, not a common musical answer. Signal measurement and method qualification remain separate. Existing experimental P1 qualification is unchanged.

### Typed context (WP1)

`MusicalContext.structured` is optional and omitted from legacy record encoding when None. `StructuredMusicalContext.facts` holds typed `ContextFact` values. Each fact has ID, kind, status, scope and assertions. Payloads are `GenreStyle`, `ProjectTempo`, `SectionLabel`, `MusicalRole`, `MusicalPriority`, `ProducerIntent` and `ConstraintLink`. Status is declared (one assertion), unknown (none), or conflicting (multiple differing values); each assertion preserves source ID and UTC time. Conflicts are not last-writer-wins.

Stable research genre IDs: `house_techno`, `trap_phonk_wave`, `drum_and_bass`. Style tags are open, e.g. Liquid/Underground. BPM is actual positive finite numeric data, without genre ranges. Sections require an associated time span. Role/priority scopes carry explicit track IDs; named layer groups also carry explicit members. Optional time/frequency scopes are preserved. Priority goals are lead/support/preserve, with optional relative tracks. These do not grant executable protection or direction. Constraint links must name the run's actual policy, renderer, processing specification or criteria.

Example logical content (the record codec additionally stores exact type tags):

```json
{"fact_id":"context01","kind":"genre","status":"declared","scope":{"track_ids":[]},
 "assertions":[{"value":{"family":"drum_and_bass","styles":["Liquid"]},
 "source_id":"public_producer","recorded_at":"2026-12-14T00:00:00+00:00"}]}
```

Multiple tracks may share a role. `role_candidates(role, scope)` returns all eligible declared IDs; conflicting/unknown declarations refuse resolution. A caller-supplied explicit track selection may narrow layers; unresolved multiplicity abstains. Scoped role matching is deliberately conservative (exact requested time/frequency scope); it does not interpolate sections or choose a convenient window. Legacy roles/notes remain readable and legacy exact-text policies keep their historical meaning.

For new policies, `intent_id` and/or typed `priority_goal` activate rules; natural-language `intent_text` remains a compatibility/configuration label, not a structured trigger. Original preference notes remain verbatim in the model packet. The engine is still the existing bounded rule implementation: no calibrated musical preset is bundled.

### Ducking processing evidence (WP2)

Rendering keeps `RenderDucking.control_input`, the exact fixed exported input before this runtime's additional processing. Its full artifact contains identity, SHA-256 and production revision. The control is not recomputed from an edited Kick fader/EQ and the export may have baked-in processing.

New processing metrics are distinct from `pair.current_*@1` and historical `ducking.*@1`:

- `processing.control_gate_activation_fraction@1` (ratio);
- `processing.target_gate_open_band_rms@1`, `processing.target_gate_closed_band_rms@1` (dBFS);
- `processing.control_envelope_mean@1` (ratio).

`Observation.processing_control` stores the fixed artifact, observed state revision, exact profile, tap string `fixed_input_before_additional_processing`, raw-gate digest and float64 smoothed-envelope digest. Artifact subjects remain current pair members; the separate dependency explicitly says which control actually drove the detector. AnalysisRequest's optional `processing_controls` declares permitted pairs/profiles. Root resolution of the fixed input is explicit and the existing verified file reader checks its content. Ordinary historical artifacts are not admitted as current sources. Gate conditioning and smoothed envelope remain distinct meanings.

Use `processing_control_definitions_for(...)` for new contextual runs; current-pair definitions may additionally be requested for comparison. The new interface requires the processing definitions rather than silently relying on current-pair statistics after control edits. The existing detector/bell algorithms are unchanged. Fixed-input bindings survive repeated target actions and control changes; no new routing graph or native-FL equivalence is claimed.

### Controller assessment and interface (WP3)

`DecisionResponse.assessment` optionally carries `ControllerAssessmentSet`; `DecisionFeedback.assessment` carries the same historical set. A set binds project, state revision and context version and contains zero or more entries plus action basis, addressed IDs and explanation. Each entry has local ID, P1/P2/P3 family, track/time/frequency scope, current evidence references, context-fact references, interpretation and diagnostic uncertainty. Status values are `controller_hypothesis`, `insufficient_evidence`, `no_supported_hypothesis`, `not_assessed`. No numerical confidence or calibrated diagnosis was introduced.

The contextual provider contract is packet 14 / `claude_mixing_prompt@2` / `decision_mixing_response@2`. Its strict response requires `assessments`, `action_basis`, `addressed_assessments` and `assessment_explanation` in addition to the ordinary one-action/no-change/abstain response. Example response extension:

```json
{"assessments":[],"action_basis":"exploratory","addressed_assessments":[],
 "assessment_explanation":"Evidence supports only an uncertain bounded probe; no fault diagnosis is claimed."}
```

An empty collection is not an all-clear. A claim to address controller hypotheses uses `addresses_controller_hypotheses` and explicit IDs whose entries cover the action target and cite current observations. This remains an uncalibrated controller interpretation. It does not activate the existing qualified `ProposeAction` route or turn a guard-only exploratory run into diagnosed-success verification. The existing action envelope and one-action budget are retained; technical disposition remains separate.

Historical assessments are projected as historical with their prior state revision and original interpretation, not as fresh observations. The journal stores full references. Rule-run inspection reproduces the full DecisionResponse. New structured policies use engine `public-context-rules@2` and study-scoped `study.contextual_rules.<policy_id>` plus policy fingerprint. Old engine-1 configurations/identities and all old omitted record defaults retain their meaning. No additional static baseline is implemented.

### Public intake (WP4)

`drivers.public_runtime.verify_public_bundle` validates an explicitly reviewed `public-runtime@1` manifest; both `OfflineAgentRuntime.create(..., public_bundle=...)` and `run_context_rules(..., public_bundle=...)` use it before execution. The manifest contains study ID, exact file allowlist, context/policy/criteria hashes, criteria provenance, allowed public assertion sources and an optional deterministic-policy hash. No mixed private manifest is copied or automatically sanitized. The provider-bound runtime stores the receipt in settings schema 2; historical settings schema 1 remains readable. Reopen/start recheck the receipt and public material.

The allowlist covers current inputs and every fixed processing dependency. Files are neutral WAV basenames, IDs are neutral, registered input roots and output roots are disjoint, extra roots/escaping links and evaluator metadata are refused. Reviewed context and policy hashes prevent unnoticed substitutions; explicit private-marker/path screens are additional checks, not a proof of semantic innocence. `criteria_origin` permits public producer tasks, independent development calibration, or guard-only scope, and refuses per-case reference targets. Provenance is a declaration requiring research audit; arbitrary numbers/prose can still encode undisclosed knowledge. Receipt hashes are not signatures or OS confinement.

This boundary is opt-in to preserve historical studies; final proposal-aligned preparation must require the public-bundle path. Legacy APIs are not magically isolated. Verified private-root inaccessibility under a restricted identity/container remains final-evaluation readiness, not a completed engineering claim. The old RMS reference-derived caps stay frozen and labelled technical target following, not a template for final musical targets.

### Current limits and next work

No musical thresholds, correction amounts, genre presets, qualified P1 detector, P3 action, paid call, FL/MIDI change, held-out access or commit was added. One ducking pair and fixed-profile depth remain the current provider scope; arbitrary project track counts and repeated roles are supported without promising arbitrary routing. Context/policy parameters still need a scientifically justified development contract. New structured metadata currently selects the shared mixed-tool library route; it is not a new native DAW context CLI. Problem-specific P1/P2/P3 evidence/verification is next, not broader infrastructure.


### Final implementation checks — 2026-12-14T11:55:36.094782+00:00

Completed full suite: 3 failed, 10145 passed, 5 skipped in 5506.01s (1:31:46); exit 1, unchanged tree. The three failures were obsolete test contracts (optional feedback field, exact codec allowlist, source-validator test-double signature). Only these three test files were corrected afterwards; production source/device bytes remain those of the full run. Final affected/compatibility/architecture selection: 761 passed in 74.37s (0:01:14); exit 0. After formatting only those test corrections, their three complete modules passed again (327 passed). No clean full-suite pass is claimed on the final tests. Focused integration before the last compatibility fix: 498 passed; focused post-fix analysis/DAW-continuation/new-context/public-intake check: 136 passed. Lint of src/tests/device, formatting of explicitly owned files and git diff --check pass. These are software results, not musical qualification or live-provider/native-tool validation.

The first full-suite attempt was deliberately stopped after identifying an old five-field AnalysisRequest signature pin and a real new feedback lookup defect. Feedback initially matched only DecisionId; an existing scripted DAW continuation reused that ID across rounds. The lookup now matches the durable DECIDE intent for the current call number before retrieving the response assessment. The original DAW regression reproduces the failure and passes after the fix. The aborted run's source hashes were unchanged; it is not counted as a suite pass. Exact field/module/import inventories were extended explicitly for approved contracts; historical byte pins were not loosened.

No product changes followed the final suite start; only the three explicit test-contract corrections followed it. Initial-to-final manifest confirms unrelated source, device and manuscript files preserved. Exact changed-file list and final evidence are in the chat's `outputs/wp0-wp5-20261214-v001/`; final Git remains dirty/uncommitted and unstaged. The full baseline working tree was already dirty before this increment. No paid calls, credentials loaded, FL/MIDI, held-out reference access, dataset creation, install, commit or push.


### F01–F03 targeted corrections — 2026-12-14T13:24:09.867871+00:00

Owner approved the independent review's three corrections, without redesign or a new full suite. ContextRule prerequisites now resolve participants before activation. Global intent remains global; track-scoped intent must cover the action target or use a direct explicit lead/support priority relationship through the existing relative_to field. No relationship is inferred from intent ID or natural-language text. Unknown/conflicting, opposing, out-of-scope and merely transitive relationships abstain. A relationship establishes declared scope, not musical causality, action permission or an instruction to cut/boost.

MusicalContext.role_candidates preserves legacy roles when no applicable typed role statement covers the track. Genre/BPM/intent-only metadata no longer erases roles. Explicit unknown/conflict is not absence. Simultaneous contradictory typed/legacy assignments refuse resolution. A replacement is explicit in a newly versioned context, removing the superseded legacy assignment there; the old record and both sources' provenance are unchanged. Repeated roles return every candidate; unresolved layers are not selected by order.

Cross-track assessments include the action target only after checking a direct scoped declared relationship to the observed participants. The assessment cites the matching context facts and explains the link. Unsupported cross-track actions abstain before response validation. The shared assessment/action validator is unchanged, as are action permissions and bounds.

Corrected structured rules use public-context-rules@3 so policy fingerprints bind the changed behavior. Historical engine-2 policy documents are refused explicitly by current inspection and require their recorded source; no migration or silent replay occurs. Engine-1 policy documents/fingerprints remain byte-stable, checked against the saved pre-fix implementation. No record schema, codec allowlist, packet identity, DSP algorithm, common verifier or coordinator changed. Historical structured context bytes remain readable; corrected candidate lookup is not a claim that the old engine's decisions reproduce under new source.

Regression evidence: initial 22 cases gave 15 failures and 7 passes before fixes; 22 passed afterwards. The final regression module has 34 cases, including additional relationship, authority, real shared-runtime/inspection and identity controls. The new engine identity control failed before versioning, while the pre-fix legacy fingerprint control passed. Final affected selection: 1088 passed in 88.38s (0:01:28); unchanged source/test/device pins during that run. It includes context/rules, packet/parser, assessment/feedback, inspection, codec/public contracts and architecture. Ruff src/tests/device, named-file formatting and git diff --check pass. The three accepted earlier test-contract fixes remain byte-identical to the starting state.

Only two product modules and one new test module changed, plus this implementation addendum and an append-only research-log entry. Receipts and exact command are in chat outputs/wp0-wp5-targeted-fixes-v001. Unrelated dirty work, device files, study artifacts and thesis chapters are preserved. No paid calls, credentials, private evaluator access, installation, FL/MIDI, commit or push. No new full suite was started. Ready for the owner-authorized single final integration suite; this is not a clean-full-suite claim.
