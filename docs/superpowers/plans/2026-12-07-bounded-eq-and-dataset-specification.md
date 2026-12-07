# Bounded EQ and parallel dataset preparation

Date: 7 December 2026. Status: draft for owner/Claude review; specification only. Source checkpoint: 1778816 (partial masking completion reporting). No implementation, data injection, live provider call, MIDI operation, device installation or scope reduction is authorized by this document. This EQ work concerns the resonance/buildup research target; it is unrelated to the implementation increment also called P2.

## 1. Research purpose and claims

Add a frequency-selective action to the existing single-agent system, and test whether the agent can choose track, frequency, gain and bandwidth from descriptive measurements and producer intent. A gain-only system cannot answer that richer action-selection question. One bell filter is an initial capability, not comprehensive mixing or a validated unwanted-resonance detector.

Research chain: defined spectral perturbation -> descriptive measurements -> agent proposal -> deterministic reversible EQ -> fresh measurements and technical checks -> separately computed evaluation scores. Existing negative HT01/HT02/HT03 outcomes stay unchanged. A lower spectral feature is not automatically a better mix. Injected defects are controlled engineering conditions, not expert or perceptual ground truth.

## 2. What the code currently supports

- Action.operation accepts SetTrackGain only (core/records/actions.py); capabilities and permissions are gain-specific.
- GainMixProcessor renders absolute gain from a fixed target input and recomputes a declared linear stem sum. FileRunRenderer dispatches to that processor; it is not an EQ-capable runner.
- SciPy, NumPy and soundfile are already dependencies. No filter implementation or EQ action was found in the inspected source.
- The FL bridge controls calibrated faders, not EQ plugin parameters. Do not send an EQ operation through a gain conversion or claim equivalence with Fruity Parametric EQ 2.
- Existing processing state, admission, proposal/schema, renderer planning, history and verification consumers must be inspected together before integration. A standalone filtered WAV does not establish an integrated agent tool.

## 3. Responsibilities: one agent, existing tools and harness

Agent: choose permitted gain, EQ or no action; explain intended effect and uncertainty using available observations. It may make exploratory musical judgements without a diagnosed fault. Do not prescribe an inverse injection or require a fixed correction amount.

Tools: deterministic measurement, one bell-filter operation, candidate mix rendering and fresh analysis. Tools never decide that a mix improved.

Harness: expose actual capabilities, validate parameter domains and source identity, charge existing budgets, manage candidate state and restore retained artifacts on rejection. Reuse the current loop, history, technical verification and artifact management; add no second agent or generic orchestration framework.

Evaluator: join private reference/injection records after responses and candidate audio are frozen; compare all declared outcomes, including no change and failure. Private references do not select runtime actions, parameters, guards or acceptance targets.

## 4. EQ numerical specification (proposed for review)

Operation: one stereo-linked peaking biquad on one declared stem. Parameters: centre_frequency_hz, gain_db, q. Use the peakingEQ coefficient convention in the W3C Audio EQ Cookbook, including its definition of A and Q. Normalize coefficients by a0 and execute one causal second-order section, independently per channel with identical coefficients. Use scipy.signal.sosfilt; no forward/backward filtering, which changes the magnitude response.

Working engineering envelope: 40-12000 Hz, below Nyquist at the actual sample rate; gain -6 to +6 dB; Q 0.5-6. These are proposed finite tool domains, not scientifically established useful/audible ranges. Confirm them against numerical tests and the owner protocol before implementation. Do not import the MIDI fader's 0.1 dB minimum: it belongs to that device path. A zero-gain EQ must be an exact bypass/no edit, independent of frequency and Q. No silent parameter clamping or automatic makeup gain.

Process float64 internally. Reset filter state at clip start, carry state across chunks, use zero initial state, keep input sample count and alignment, and record discarded end-tail policy explicitly. The short-clip/edge-transient limitation must be scored or reported rather than hidden by cropping after seeing results. Choose a supported output encoding in the implementation plan; avoid integer clipping/quantization as an implicit correction. Preserve channel count and sample rate.

Reversibility means retaining/reselecting the original artifacts, not running an inverse filter. Gain and EQ affect mix phase/peaks; fresh mix measurement decides guard outcomes. Rebuild a mix only from a documented linear stem recipe. Nonlinear master processing or cross-track dependencies cannot be reconstructed by summing exported stems; either use a dedicated linear offline study export or defer that case to a separately specified native workflow.

Parameter-state semantics must be fixed in the implementation plan: replace one named EQ slot, rather than accidentally append a new filter on each feedback round. Render from an immutable input plus explicit current gain/EQ state; record filter order. Existing gain-only encodings and behavior remain valid. Do not silently expand old records' exact field sets.

## 5. Measurements and agent information

Before building a detector, provide a reproducible descriptive spectral view covering the EQ domain, with explicit frequencies in Hz, units, channel aggregation, analysis window/hop, averaging and silence behavior. Do not repurpose the P1 partition mapping as a conventional frequency-band table.

The implementation plan must fix the estimator and exact settings, table size, active-region policy, numerical floor and unavailable behavior before musical outputs are examined. Candidate approach: Welch power spectral density per channel, mean channel powers, then a fixed log-frequency summary plus a bounded list of local spectral contrasts against neighboring bands. Cite the estimator; frequency grids and contrast neighborhoods are declared design choices, not validated resonance criteria. No peak is labelled unwanted solely because it is large. Avoid inventing a confidence score or success threshold.

Compare initial/current measurements on the same defined geometry. Keep absolute levels and spectral shape distinguishable so a broadband gain change cannot masquerade as selective spectral repair. The agent sees descriptive measurements, roles, producer intent, permitted tools and history, never clean audio features or injection frequency/Q/sign. If measurement design cannot support meaningful frequency selection, stop at a tested tool and state that missing capability instead of supplying the hidden answer.

## 6. Parallel owner dataset work

Prepare one new composition, provisionally HT04, without altering HT01-HT03. Suggested project name: HT04-balanced-v001.flp. The identifier and all runtime names must not encode a fault. A different arrangement and timbral palette is more useful than another near-copy; changing genre is optional, not evidence of independence by itself.

Practical composition target: 45-60 seconds with a stable section and a transition, roughly 6-10 meaningful tracks. Include kick, bass and a sustained harmonic or melodic source suitable for frequency-selective changes. These are workload suggestions, not eligibility thresholds. Establish the balanced version by the owner's musical judgement; document that this is a subjective reference.

Save the editable project and sample/source/licence inventory privately. Prefer CC0 or self-created material, but record each actual source URL/licence and access date; do not assume an entire site's samples share one licence. Record tempo, meter, track roles, routing, sidechains, nonlinear processing, master chain, export settings and intent written before variants. Do not force all faders to 0 dB.

Export synchronized stems with the same start/end/sample rate and a master. For the offline EQ study, also provide an explicitly labelled linear sum of the processed stems, with no additional master effects, normalization or limiting. Compare that sum numerically before adopting it as the study mix. Keep creative/native master exports separately; they are not interchangeable. Preserve originals. No need to re-export existing HT projects merely to fill a new folder layout.

Use the existing study root C:/uni/Bachelor-Thesis/test/development-data/house-mixing-study-v001. Proposed additions within that root (not created here):
- private/projects/HT04/: FLP, source inventory and reference exports;
- private/evaluation-keys/eq-study-v001/: injection recipe, reference mapping and private scoring predictions;
- protocols/eq-study-v001/: reviewed public preparation, measurement and scoring protocol;
- runtime/eq-study-v001/cases/<neutral-id>/: permitted stems and public manifest;
- evaluation/eq-study-v001/: frozen requests/responses, candidates, scores and interpretation.

Do not create defect variants yet. After measurement/tool/scoring design is frozen, define a small balanced set: unchanged, bell boost and bell cut; optionally one mixed gain-plus-EQ challenge if time permits. Choose magnitudes/frequencies/Q under a declared preparation rule before calls, not to make the current model succeed. Preserve nominal and measured modifications. Development pilot material and held-out material must be named honestly: all variants of a composition stay in one split. If HT04 measurements/results are inspected during design, it becomes development material; a later independently prepared project is needed for an untouched test. No population/generalization claim follows from a handful of owner-created songs.

## 7. Evaluation protocol to finish before injecting variants

Retain B0 unchanged input, B1 a documented deterministic rule, B2 one-pass agent and B3 feedback agent. Same input/tool domains/measurement code/technical checks within each claimed comparison; declare differing feedback, calls and opportunities explicitly. No change is a valid outcome. Include unchanged cases and sign-balanced perturbations so an always-cut system cannot appear successful.

Do not invent B1 from the challenge answers. Specify its source, parameters, tuning data and abstention behavior before evaluation. If only no-change is established, call it B0, not an effective rule-based EQ comparator. An oracle inverse filter is a private engineering upper-bound/control, never an equally informed runtime baseline. Its transient/quantization limitations must be recorded.

Primary engineering outcomes: valid choice, execution, retention/restoration, calls/writes, failures and measured side effects. Reference-based research outcomes: declared log-spectral distance before/after, in/out-of-band changes and gain/level change; frequency/gain/Q error as secondary diagnostics because multiple EQ settings can give similar responses. Freeze formulas, bins, silence handling, tolerances and scoring windows before calls. Report baseline distances and unchanged controls. Technical acceptance is not reference recovery; reference recovery is not proven perceptual improvement. Listening requires a separate protocol; informal owner comments remain informal.

Where feasible compare gain-only and gain-plus-EQ on identical cases to establish whether the new tool adds useful capability. This is a separate capability comparison from one-pass versus feedback; do not vary both and attribute the result to one. Small development studies report per-case outcomes, not population significance.

## 8. Implementation stages and acceptance

E0 - Claude drafts a concrete file/contract plan after inspecting code. It must settle state semantics, spectral estimator/settings, bounded packet representation, output encoding, baseline and score definitions. Propose only the record/interface version changes actually needed; preserve old stored forms. No implementation in E0.

E1 - tests-first DSP primitive: frequency response versus independently evaluated transfer-function coefficients; centre gain and zero bypass; both signs/Q/frequency boundaries; stable finite output, stereo and chunk equivalence; edge behavior; originals untouched. Synthetic numerical signals are unit-test data only, not musical evaluation.

E2 - integrate the action across explicit capability/permission, admission, processing state, renderer, history, packet/schema/parser and fresh verification. Support gain or one EQ action per decision initially; do not require a multi-action planner. Test rejected/uncertain candidates, no action and feedback replacing a slot rather than unintentionally stacking. Do not advertise EQ on the existing DAW path. Test legacy gain records/requests and representative full loops.

E3 - freeze protocol and prepare a small offline development pilot. Owner preparation can proceed alongside E0/E1; injections wait for the frozen protocol. Inspect all outcomes, record limitations, and freeze changes before any held-out test. Provider dispatch is separately authorized; scripted replies prove contracts only.

E4 - optional native FL EQ: separate design for plugin parameter identity, conversion/calibration, restoration, fresh exports and operator handoff. No promise of live EQ by a specific date; offline end-to-end agent execution is a genuine end-to-end study, clearly distinguished from native DAW control.

## 9. Calendar and division of work

7-13 December: finish P1/P2 checkpoint; E0 and, if reviewed in time, E1. Owner composes/exports balanced material in parallel. Writing proceeds from completed gain/feedback evidence.
14-17 December: aim for E2 plus pilot package if feasible; archive runnable state, limitations and restart instructions. If integration is not ready, retain it as an incomplete extension; do not replace core evaluation/writing with rushed plugin work.
18 December-4 January inclusive: break; no work assumed.
5-10 January: bounded declared evaluation of capabilities actually ready. 11-17 January substantive draft; 18-24 January review; 25-31 January submission preparation/buffer; working submission deadline 1 February.

One person/assistant owns implementation at a time; dataset owner work and thesis writing may proceed in parallel. Do not edit chapters 05-08 owned by another contributor. Tests match each change; run one full suite at the coherent integrated checkpoint, not after every wording change. Retain named failures and source hashes.

## 10. Sources and open decisions

- Existing scope: docs/research/project-scope.md; requirements FR-08, FR-13, SR-08, SR-10 and SR-01; docs/research/methodology.md and dataset-plan.md. P2/P3 research targets are not silently dropped.
- W3C Audio EQ Cookbook (8 June 2021): https://www.w3.org/TR/audio-eq-cookbook/ . Source for peaking-biquad coefficients/convention, not unwanted-resonance detection or numerical safety limits.
- SciPy sosfilt documentation: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html . Source for causal SOS implementation/state behavior.
- SciPy Welch documentation: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html . Candidate descriptive estimator; exact settings and interpretation still require specification.

Open for E0 review: proposed tool envelope; spectral representation/settings; processing/output and edge semantics; independently defined B1; scoring formulas; feasible project allocation between development and held-out evaluation. This draft authorizes writing that concrete plan, not silently resolving scientific choices from hidden evaluation material.
