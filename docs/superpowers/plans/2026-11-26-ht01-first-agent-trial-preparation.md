# First HT01 agent trial: offline preparation — 2026-11-26

Status: configuration and real-data preflight prepared, not authorized for live execution. No production code changed. Owner approved the intent and numerical level checks; provider-model lookup and routing declaration followed. Runtime package: `C:/uni/Bachelor-Thesis/test/HT01-engineering-trial-001/`.

The package has tool.json/run.json and six hash-identical WAV copies with neutral names. Only inputs/ is an input root. Private source mapping, actual analysis/diagnosis and review notes live separately in offline-check/. Reference/injection materials and project files were not copied into inputs. Stores, journal and export directories remain empty.

See the complete settings/limits review at `C:/uni/Bachelor-Thesis/test/HT01-engineering-trial-001/offline-check/README.md` and machine-readable validation.json /summary.json alongside it. Tool hash35d199f4a35d3997897d842c5792a1a7ffd8ac997eed26c90f5e47e7064fdbfc; run hash85a3cbe3da22fde97653d9a2d2d72334ca0fd9dad71adc3c80c5a6686a784288.

## Evidence and outstanding scope

- Tool/run parsing, typed provisional request and existing no-transport preflight pass; source/copy hashes verified unchanged. No provider credential was accessed. No run store, FL journal or MIDI transport was created.
- Baseline whole-clip Bass RMS -22.909727517251447dBFS; approved engineering target -23.159727517251447, minimum improvement0.25dB, maximum Bass RMS change1dB, Kick delta0.1dB and Master sample-peak ceiling -1dBFS. One attempt/write, one decision, no retries, three recovery operations,600s active budget. These are execution-test criteria, not proof of musical improvement. Required offline-processing/recipe records are explicitly marked unused/logical; no native Master=sum(stems) claim is made.
- Actual unchanged experimental P1 rule:1931 frozen cells,448 robust (23.20% <25%), longest run7 calls >=4. ASSESSED but zero candidates; P2/P3 UNAVAILABLE. No window or threshold was adjusted after measuring this. The first provider call may abstain or return a refused proposal; no write is guaranteed.
- Owner confirmed Bass routes only toMaster, incoming Kick->Bass EQ controller unchanged. Current handoff refreshes Bass/Master, not Kick. The configured Kick guard uses the retained baseline, so it cannot verify freshly exported live Kick. Corrective-trial approval must explicitly settle this limitation, without fabricating a routing dependency.
- Proposed model claude-sonnet-4-6 is an active legacy choice compatible with the reviewed temperature-bearing transport; current Sonnet5.5 rejects temperature. Official docs checked2026-11-26; links and rate/limit discussion are in the external review note. Provider access and billing remain unverified, and no paid call was made.

Next: review the prepared configuration and whether to authorize a first honest abstention-path trial under the unchanged policy. Installation/profile work is complete; no live start is authorized here. A later correction trial needs the fresh-Kick verification decision. Avoid expanding the adapter merely to force a first successful correction.

## Decision interface v2 after `ht01-observe-001` (added 2026-11-26)

The first live call (`ht01-observe-001`) ended as `invalid_response` with no write; that run and its audit stay unchanged and terminal. The owner approved policy A (proposals require a supplied diagnosis problem candidate) and the interface changes of [ADR-045](../../decisions/0045-decision-interface-v2-and-diagnosis-required-proposals.md) (Proposed): packet, prompt and response schema version 2, per-call alias-restricted provider schemas, explicit `decision_options` including exhausted execution budgets, categorized parser failures, and version-labelled refusal of v1 records. Implemented with regression tests that fail against the previous code; uncommitted for review; full suite and ruff pass.

Consequences for this trial: a new run started with this code binds the v2 versions; the HT01 situation (zero candidates) offers only `no_change` and `abstain`. Objective-driven actions (policy B) are a separate design decision, not a workaround to force a write. A further live call needs separate owner authorization; one call would test only reachability and response validity, not provider reliability.


## Live zero-write trial 002 — 2026-11-26

After owner approval, verified clean committed v2 checkpoint b36a831 and unchanged zero-write configuration (max decision calls1, DAW writes0). Launched new run ht01-observe-002 with .env passed to uv; credentials were not displayed. Existing failed run ht01-observe-001 was preserved.

Outcome: exit0, ABSTAINED/no_justified_action; one decision call, zero attempts/recovery/writes/acceptances; authoritative and verified initial-001, final state unchanged. Provider HTTP200, claude-sonnet-4-6,4688 input and225 output tokens. Packet/prompt/response schema@2. The actual per-call schema offered only no_change/abstain because there were no supplied diagnosis candidates. Exact returned observation references validated. This exercises the observations-present/no-candidates schema, not the no-observations omission shape or the proposal variant.

Saved console and review under C:/uni/Bachelor-Thesis/test/HT01-engineering-trial-001/reviews/ht01-observe-002-console.txt and ht01-observe-002.json. Request SHA4fb73ffc41c5d2100aba4e566edc070e3e198a2da77d995ed4fbf167a5446983; response SHAc1f97abc246d0b841decabfad442a71fa75f69eae26cf7c2e2d7526d9d54172f; audit SHA72d7ac3370c7a0adb2be4974401cd10c886fd2bb7eebab09e125df49b97ad5a1. Audit phase fingerprints verified read-only. FL journal contains zero command rows. Original exported and copied WAV hashes unchanged; original failed-run audit still c3709e0a…. No provider retry or extra MIDI operation was performed during evidence review.

Semantic limitation: although the structured outcome is a valid abstention, the rationale also says no_change is appropriate and conflates exhausted execution budget with proposal unavailability. These are recorded explanatory-quality weaknesses, not silently normalized. No candidate is not an all-clear, and the unmet engineering objective remains unmet. One valid live exchange demonstrates this interface/abstention path, not broad provider reliability, correction, manual export continuation, recovery or musical improvement. No source changes or additional tests were needed for recording the trial.

## Objective-driven proposals (ADR-046, Proposed; added 2026-11-27)

Increments 1 and 2 are implemented and uncommitted for review. A run may now declare producer-approved measured objectives (run-file schema 2, `objective_approvals`). An unmet, exactly approved, single-stem level objective can justify a labelled objective-driven engineering action without a diagnosis candidate; admission, budgets, verification and recovery are unchanged. Using it for HT01 requires a new run file (schema 2) and a new run ID with separate owner authorization, including a write budget and a decision on the fresh-Kick verification limitation. The existing trials (`ht01-observe-001`, `ht01-observe-002`) stay unchanged and cannot be continued by this code (prompt and schema v3). An HT01 bass approval would match the configured target exactly; its declaration (who and when) is recorded, not authenticated.

### Trial 003 preparation (2026-11-29)

`run-objective-readonly-003.json` (SHA-256 9e1e3e3fec45254f12d3fbe3e153dfd9e03f084bf6cde333ce385b7752a32a7e) is prepared for the new run ID `ht01-objective-003`: one decision call, zero DAW writes, zero retries, unchanged thresholds, one owner-confirmed Bass objective. It tests v3 schema acceptance, reference validity and the objective gate only. A proposal would end at the zero-write budget; abstention is equally valid; neither establishes mixing quality. Not launched.
