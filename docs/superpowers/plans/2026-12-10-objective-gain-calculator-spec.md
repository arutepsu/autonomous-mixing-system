# Objective gain calculator — specification v2

Review amendments: behavior is placed in the loop layer to preserve stage separation; projected improvement failure is not automatically acceptance failure; new result records are auto-registered by the existing codec without changing old shapes.

Date: 10 December 2026. Status: proposed design, documentation only. Source checkpoint: 824325bc1b44c13e83a11e516cfd76423410a868. No implementation, new provider call, render, MIDI, installation, run-file change or thesis scope change is authorized by this specification alone.

## 1. Purpose and evidence

Move exact arithmetic for an explicit approved numerical objective into a deterministic, read-only calculation tool. Keep deciding whether a musical intervention is justified separate. The calculator does not infer a desired Bass/Kick relation, diagnose masking/resonance, turn an anchor role into a boost, choose an objective from a hidden reference or certify better sound.

Motivation: DNB01 target control emitted -1.25/+2.25/-3/no_change for central requirements -0.75/+2.25/-3/met. The first action disagreed with its explanation and failed the predicted Bass floor. The post-hoc arithmetic comparator met all three explicit targets analytically. Neither result identifies the cause of earlier 1.5 dB choices. The comparator was implemented after outcomes; it is not the final executed B1 or independent musical evidence.

## 2. Bounded first increment: C1

Implement only a pure calculation/projection library and tests. No provider exposure, new action, gate rule, run file, binding subtype, runtime composition, record-field extension, provider-native tool call or prompt/schema version change in C1.

Proposed placement, to confirm against architecture inventories in the implementation plan:

- core/loop/objective_calculation.py: pure, read-only composition of existing capability and verification functions. The current layer rules permit only loop to compose stages. No admission-to-verification edge or orchestration/dispatch behavior is added.
- core/records/objective_calculation.py: immutable result records with typed status/reasons and algorithm identity. Existing stored record shapes are unchanged. The existing codec auto-registers new public record dataclasses/enums, so additive tags and round-trip tests are expected; no codec code/omission allowlist or old field set changes. No new calculation result is written into a run store by C1.
- tests/unit/test_objective_calculation.py: synthetic contract fixtures, independent arithmetic controls and adversarial binding tests.
- Only necessary architecture inventory updates and a separate ADR; no generic agent/strategy refactor.

Tentative API: calculate_objective_gain(situation, objective_evidence, policy, renderer, processing_spec), and project_objective_gain(the same frozen inputs, candidate_absolute_gain_db). Return data, never an Action or an instruction to dispatch. The implementation plan fixes names/signatures before tests; this specification fixes semantics, not an unverified module inventory.

## 3. Supported calculation

Version 1 supports exactly one approved single-track whole-window audio.sample_rms_dbfs@1 objective in dBFS, an inclusive LE or GE target, an offline state, a declared supported linear gain-only processing path, and one advertised gain control on its target track. Refuse native DAW state, additional EQ/state/processing, unsupported metrics/operators, ambiguous or unavailable measurements and multi-objective selection. Do not rank conflicting objectives or extrapolate to peak, loudness, spectrum or masking goals.

Use the current measured RMS L, current absolute application gain g_current, and central target threshold T:

    delta = T - L
    g_central = g_current + delta
    predicted_RMS(g_candidate) = L + (g_candidate - g_current)

The current gain need not be zero. A computed zero can reset an existing nonzero gain and is not automatically no_change. If the objective is already met under its actual inequality, report target_met with no offered candidate; do not move a satisfied state to a different boundary merely because T differs from L.

Use actual typed values, not rounded display text, producer prose, example gains, track names, case labels, hidden reference data or a previous response. No fixed 1.5 step, minimum audible/useful amount, automatic margin, normalization, clamping, musical threshold or silent rounding is introduced.

The central solution is one calculated candidate, not the only valid action. Other gains can satisfy the existing target/guard interval. For example, a small interior margin can be valid while differing from the central solution. Do not add an exact-equality gate against the calculator's candidate.

## 4. Binding and trust

Require the objective approval to match an actual configured target value-for-value: track, selector/metric/version, scope, operator, threshold and direction. Require the recorded assessment to bind to the exact current state, criteria and full observation records, not only repeated IDs or revision labels. Recompute its verification result with the existing core verifier and detect contradiction with the supplied result; do not trust a stored met/unmet flag alone.

Use existing measurement matching/provenance rules to identify the one current RMS observation and its cited evidence. Same-ID substitutions, wrong settings/source artifact/scope/unit, stale state, mismatched criteria or contradictory assessment are integrity failures, not zero change or target_met. Establish capability consistency from the supplied policy/renderer/current state/context using existing core functions. Version references alone do not prove equal values.

Require the processing contract to declare the supported linear offline path. An offline-shaped state alone is not proof of eligible processing. The calculator has no filesystem or host access and cannot verify waveform authenticity, loaded plugins or calibration. Composition and fresh execution verification retain those duties. Do not import an adapter/DSP module into core.

## 5. Report and limits

Use an algorithm identity such as objective.linear_rms_gain@1. Proposed statuses:

- computed: a finite central candidate and its explicitly limited projections are available.
- target_met: this objective is satisfied; no offered candidate and no claim that every criterion or the mix is acceptable.
- unavailable: the calculation or central candidate cannot be offered, with a specific reason (missing/ambiguous evidence, unrepresentable result, outside available bounds, or a violated supported absolute guard).
- unsupported: outside the declared metric/operator/state/processing/single-objective scope.

Malformed input or contradictory bound evidence raises a clear ValueError; it must not escape as incidental AttributeError, OverflowError or ZeroDivisionError. Preserve distinctions between unsupported, unavailable and integrity failure. Never substitute zero or a default gain for an unavailable result.

Report the bound project/revision/objective and current observation identities, full numeric inputs, current gain, computed delta/absolute candidate when offered, predicted RMS, raw supported condition results and explicit unprojected conditions. Final record fields must prevent unavailable values looking like measured zero. An unavailable central solution is not proof that no other action could satisfy an inequality; do not claim infeasibility without a separate proof/search.

Project the selected RMS target and supported same-track/same-scope RMS absolute guards and directional improvement conditions for a candidate. Record raw comparisons. Mark other conditions, especially combined mix peak, as not_projected/pending measurement. Do not treat pending as pass, emit a VerificationResult pretending these are fresh measurements, or claim full acceptance. The 0.01 condition in the development control is input data, not a calculator default or an admission step.

Raw improvement failure must not be treated as an automatic rejection: current ATTEMPT verification can accept a state whose targets are satisfied and guards pass despite an available failing improvement. Report its predicted check honestly; do not suppress a central candidate solely for that failure or invent a new all-checks-must-pass acceptance rule. A projected supported absolute-guard violation can make the central candidate not offered, without removing existing proposal options or claiming no other action could make valid progress. No predicted aggregate verdict is returned while conditions remain unprojected.

The candidate projector must evaluate the actual proposed gain, not the explanatory text. A stale action such as -1.25 remains -1.25 even if a rationale says -0.78. C1 reports its projected outcomes; it does not rewrite it or change admission/retention. No free-text semantic validator is added.

Validate finite inputs/results and representability at numeric operations. Use existing raw comparison semantics; do not silently promote the experiment's 1e-10 analytical roundoff convention into a production acceptance tolerance. Tests distinguish floating-point agreement checks from actual configured condition outcomes. No command, action identity, budget mutation, clock wait, network, file I/O, audio or state mutation belongs in the pure calculator.

## 6. Tests first and completion for C1

Write synthetic tests before implementation. Study cases may motivate regressions but are not the sole oracle. Include:

1. Positive/negative/zero central changes and nonzero current gain; current +1.5 and -1.5 gains can produce a legitimate absolute-zero reset when their measured targets require it.
2. An inequality already satisfied away from its boundary returns target_met without an edit.
3. Independent arithmetic checks over varied L/T/current gains, not a lookup of the four known values. Changing only a public threshold changes the computed result.
4. Exact bounds and out-of-bounds central candidates: no clamping and no unsupported global infeasibility claim. Both directions and sub-0.01 changes where the supplied policy permits them.
5. A target/guard interval: central candidate valid, another interior candidate valid, an overshoot reports the failed guard; central proximity and actual conditions are distinct. Larger configured improvement requirements must be reported honestly rather than secretly changing the target solution.
6. Met/unmet assessment recomputation; stale state/criteria, same-ID changed observations, wrong target/direction, missing/duplicate/Unavailable data, scope/unit/version/settings/source mismatches, and unsupported processing/native/EQ/multiple objectives.
7. Nonfinite, malformed and unrepresentable numeric cases; no leaked incidental conversion exception or magic zero. No new tolerance or arbitrary step.
8. Pending combined guards never become pass/full acceptance; input records unchanged; no provider, audio, filesystem or host collaborator exists.
9. Pre-change byte pins for representative gain/objective records and packets; all legacy provider bodies and record encodings remain unchanged. Architecture checks prevent adapter imports and unintended public/stored fields.

Small deliberate-fault probes should demonstrate detection of: omitting current gain, reading a rounded/wrong observation, treating absolute zero as keep, ignoring the opposite guard, clamping to bounds and trusting a stale status. Run appropriate affected suites, architecture and formatting/whitespace checks on the final tree. Retain named failures and one final broad/full test log if required by the implementation scope; do not claim a partial earlier run covers changed files. No live or provider test is needed for C1.

## 7. Provider/runtime exposure is a separate C2 decision

Do not quietly enable the calculator in existing calls. A later host-side calculation section is the preferred bounded integration to design first: the harness computes read-only results before request construction, like existing measurement tools. This is not a provider-native tool-calling loop, a second agent, automatic correction or a new musical problem detector.

Before C2 implementation, settle how explicit selection is frozen and recovered from stored configuration/binding, without an unrecorded in-process toggle or implicit activation by metric presence. Verify which owned runtime can compose offline approved-objective requests; do not assume one exists or hide a new runtime in this helper. Request construction, parser reprojection, restart and provider evidence must all recover the same selection and recompute the same report. Supplied contradictory reports are refused, not trusted as new authority.

Tool-enabled packets need the next unused packet version and the algorithm identity. Keep explanations inside that new section rather than editing shared semantics embedded in old packets. Preserve old prompt7/9 and packet6-9 byte paths; response schema can remain unchanged if actions remain unchanged. Do not preassign a version already used by another contribution. Old source-bound records remain frozen and follow explicit replay compatibility rules; do not bypass or relabel them.

A calculator result does not create an approved objective, make an unavailable action available, force a proposal, require the central gain exactly, or turn a predicted condition into measured acceptance. Existing parser, objective gate, admission, budgets, fresh render/export verification and retention remain authoritative unless a separate prospective design explicitly changes them. no_change and abstain remain normal outcomes under their existing rules.

Exposing a computed answer changes the information given to the model. A tool-enabled result tests tool-assisted decision-following, not improved unaided arithmetic. Any new paid comparison needs its own fixed protocol, hashes, cost ceiling and explicit authorization. Never pool it silently with the existing target control or musical probes.

## 8. Scientific and scope boundary

This design does not select the thesis's final task. Direction-neutral musical exploration and explicit technical-goal following are different claims. The existing final-comparison recommendation still needs owner/supervisor agreement; an arithmetic calculator is not a substitute for musical diagnosis, perceptual evaluation or the missing executed deterministic B1.

No new dataset, provider batch, native EQ, effect, controller threshold, final-study target or generic agent refactor is included. Keep known development material labelled as such and avoid further prompt tuning to these outcomes. Implement C1 only after its implementation plan is reviewed; C2 remains a separate decision after the study/claim boundary is settled.
