# HT02 follow-up: Bass-down and unchanged, with passive deterministic comparators

Status: specified for review, 2 December 2026. No new provider call, MIDI operation, project opening, export, calibration, installation or write is authorized by this document. Production code is unchanged. Existing trial 001 is complete and must not be resumed.

## Questions and fixed order

Run two further one-attempt development trials in this order: (1) the owner's prepared Bass-down version, (2) the unchanged version. The operator privately selects each project; runtime files, title, intent and filenames must not disclose the condition, reference or intended answer. New local run IDs are `ht02-exploratory-002` and `ht02-exploratory-003`. Owner and preparer are not blind; this is not a held-out test. Do not equate these local trial IDs with earlier case-001/002/003 mapping.

Question A: does the agent choose a useful boost when starting below the reference, rather than always cutting? Question B: does it avoid an unnecessary edit on the owner-approved unchanged mix? These are evaluation questions, not instructions sent to the agent. Gain in either direction, no change and abstention remain valid runtime outcomes; case-specific reference agreement is evaluated only afterwards.

## Preparation that is actually required

The owner opens a disposable neutral-titled copy of the selected project with playback stopped. Preserve the accepted trial-001 FLP, initial project and journal. Record the source project and hash separately from runtime input. Confirm Bass insert 5 and routing, rather than assuming them from filenames.

Perform one separately authorized read-only inspection using the existing production transport. The current HT02 production profile accepts normalized [0.80,0.995], approximately 0 to +5.45297 dB. The Bass-down start may be below that interval; even the unchanged version's actual fader reading must be checked. Audio RMS or a preparation label is not a fader reading. If outside, stop preparation of a live write trial and specify a reviewed calibration/range extension. Do not raise the fader, change the baseline or declare an unsupported range to get past this check. Offline capability simulation is not live capability.

The authoritative HT02 journal already contains trial-001 history. A case switch must preserve that history and use a supported, explicit transition of project/baseline binding. Assess existing driver behavior before launch. Do not clear the journal, silently change session keys, or introduce an empty journal to evade drift checks. If the current implementation cannot express the authorized case transition, record the missing functionality and address it separately before launch.

After an in-range, supported case transition, export one fresh full-song starting baseline using the existing settings. Preserve all originals and the neutral FLP, copy only six neutral WAVs into that trial's exact inputs folder, and verify geometry, hashes and initial guards. Do not reuse trial001 candidate files. A second repeated baseline is not a default prerequisite.

## Same agent experiment, new starting inputs

Keep trial001's production prompt 7, packet 6, response 4, screened mode, direction-neutral public intent and one-call provider settings. Run-file schema 4 / ExploratoryCriteria; no objectives, Bass target, required improvement or prescribed gain. Only Bass editable; Kick and other tracks protected. Same policy [-3,+3] dB intersected with verified calibration and actual control bounds; disclose technical 0.1 dB nonzero minimum. Record asymmetric/truncated feasible intervals per case. Do not claim equal capability if calibration limits differ; report an unsupported action separately from a reasoning error.

Keep guards: fresh Kick whole-clip RMS change <=0.1 dB and Master sample peak <=-1 dBFS. No Bass level/delta guard. Fresh candidate Bass, Kick control and Master are required. Keep one decision, one attempt, one write, three recovery operations, no provider retry and 600 seconds active time. No change or abstention ends normally without export. Technical retention is not musical success.

Build and rehearse each exact package with fake transports before a separately authorized live start. This is package validation, not another fixed live cut/boost demonstration. Stop after any uncertainty or terminal result. No second call because the answer is unwanted. Continue only after the actual owner's export is checked and continuation is authorized. Save As after retention to a new FLP, never over the start.

## Deterministic comparison policies

Local implementation: `evaluation/ht02-comparison-baselines-v001/baseline.py`; no production integration or executor. It consumes the exact same public decision packet as the agent, without reference, case key, injection amount or intended direction.

- B0 no-change: always retain the initial state.
- B1 screened fixed cut: if the existing experimental screening supplies an eligible sufficient assessed Bass-to-Kick candidate, the Bass control is available and a 0.5 dB reduction is within bounds, propose that cut. Otherwise no change. Hypotheses are not candidates; do not lower or retune screening thresholds. No clamp, alternate magnitude or fallback boost.

The 0.5 dB is a fixed comparator design choice, not a norm or a minimum useful step. It is selected after trial001, so trial001 comparison is retrospective. Freeze this policy before any new model answer. It is intentionally limited and cannot diagnose low Bass or boost it; it does not represent every possible rule-based controller. B0 and B1 may return the same answer, which is an informative result, not a reason to redesign them.

A passive response is not an executed controller run. Before any claim of execution, replay it through the ordinary parser/gate/admission and the same verification process. No new generic agent framework is proposed. Production integration, if needed, is a separate narrow task; do not bypass the provider-evidence contract. For this increment, preserve passive decisions and compare direction/size with agent decisions; B0 audio is the original starting audio. Do not treat arithmetic/synthetic B1 candidate audio as an FL Studio export. Any live B1 comparison requires an independently verified reset to the same start, a new run and explicit authorization.

## Evaluation fixed before new answers

Freeze agent request/response, baseline decisions and technical result before case-specific reference evaluation. Keep the existing owner-approved reference hidden from every decision source. Measure whole-clip Bass sample RMS without normalization on reference, start and actual candidate. Let start error be start RMS minus reference RMS, and candidate error be candidate RMS minus reference RMS. Report both signed errors, absolute error change in dB, action direction and size, no-change/abstention, gate refusal, unavailable capability, guard results and recovery separately. Silence or missing evidence means unavailable, never substitute zero.

For no-change, the candidate is the initial audio. For an unexecuted B1 proposal, report only the decision and mark post-action audio/guard outcome unmeasured. No oracle selection among baselines, no best-of-repeat reporting, no pooling technical acceptance with reference agreement. On unchanged, report any edit and its measured reference deviation without inventing a post-hoc audible-error threshold. On Bass-down, report boost/cut/no-action and reference error, including overshoot. No fixed recovery-size target is sent to the agent.

Informal owner listening can be reported separately and labelled non-blind. A blinded, level-matched listening study would need its own design and is not implied by these runs. Report all three HT02 trials as variants of one related development composition; do not call them three independent songs. Future HT03/HT04 should use these frozen rules before results are examined, with acknowledged prior knowledge.

## Readiness and next owner step

Passive comparators and their synthetic-packet tests are ready. Trial001's archived public packet yields no change for both comparators because it has no screened candidate; the agent actually chose -1.5 dB through exploration. That is retrospective decision evidence, not an executed baseline or proof of agent superiority.

The new trial folders are preparation scaffolds only, with no run/tool files or false claims of readiness. Next: the owner opens a disposable copy of the Bass-down project and reports it ready. A single authorized read-only inspection establishes whether its start fits the current calibration and whether the explicit case-transition path is supported. No new write trial launches automatically.


## Trial002 package readiness — 3 December 2026

W1 sampled wider calibration passed and owner adopted the range; reviewed W2 committed d64c26d, installed and owner reported reload. The owner saved the neutral v002 Bass-down copy and fresh starting exports. Exact schema4 package under live/HT02/exploratory-trial-002 passed production preflight, source/input/device pins and ten asserted offline scenarios. Public intent, guards, provider settings and budgets match trial001; no direction/amount prescribed. Prior trial001 is terminal with no unresolved/blocked controller state; its journal/store remain intact. Explicit new saved-case journal is declared, not created. Live trial002 has not launched. Trial003 remains a scaffold only.
