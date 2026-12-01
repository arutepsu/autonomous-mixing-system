# ADR-051 — Owned hypothesis runtime composition, B1 (2026-12-01)

- **Status:** Proposed. Increment B1 implemented with tests first, uncommitted for review. B2 (run file and CLI selection) is not started. No provider call, MIDI device, installation, dataset access or live run.
- **Source:** `../superpowers/plans/2026-12-01-hypothesis-runtime-composition.md`, sections 3, 5 to 9 (B1); owner approval of B1 only.
- **Relation:** extends ADR-041, 042, 046, 048, 049 and 050 without editing them. Concerns FR-05, FR-06, FR-12, FR-19, FR-20 and QR-03; no requirement text or status changes.

## Decision

1. **Binding.** `DawHypothesisAgentBinding` adds the owned `runtime_settings` to `HypothesisProviderRunBinding`, with the settings rules of `DawAgentBinding` (one shared private check). The binding type alone is the mode; no mode flag is stored. Existing binding fields, tags and encoded bytes are unchanged.
2. **Admission.** `RunRequest` admits a closed set of exact types: the two screened bindings and the owned hypothesis binding, the latter only with a DAW session. The generic hypothesis binding stays refused, and so does any subclass.
3. **Two policies, kept apart.** `measurement_policy_of` returns the screened policy that owns the measurement plan, jobs and screening values. The rule identity is always the bound policy's own method, so a hypothesis run requires the outer method on its masking rows. The wrapper gets no transparent plan or jobs. No threshold is copied or changed.
4. **Consumers, together.** Assembly, analysis provenance, diagnosis validation, evidence replay, reopen and status read the measurement policy where they need the plan or jobs. Under a hypothesis policy the loop also refuses any other family's row that names a method, as a recorded `runtime_contract_failed` before any decision call.
5. **Selection.** `DawAgentRuntime.create` takes a keyword-only `diagnosis_mode` (`screened`, the default, or `interaction_hypotheses`), checked before any artifact. `reopen` takes none: the stored binding decides, and neither mode is translated into the other.
6. **Reopen order (both modes).** Reopen now verifies the stored evidence and classifies the recorded run before constructing the provider transport; the MIDI transport was already lazy. Previously the provider transport was constructed first and closed on refusal. A changed model mapping is refused earlier, beside the settings drift check.
7. **Damaged local stores (both modes).** Reopen requires the run store, decision audit and FL journal to exist as databases before opening them, verifies the stored evidence before opening the FL journal, and turns unusable settings, audit stores and FL journals into typed refusals that name the reason (settings by exception type only, since they hold local paths). A refused reopen creates and changes no file in the tested cases. The record codec reports data nested too deeply as its documented `ValueError`, so a damaged run or audit store is refused and released instead of escaping as an interpreter error; one such store no longer hides other runs from `daw status`. The FL command journal has its own decoders (ledger records, command requests, wire commands, outcomes and grants); they report deep nesting the same way, and both of its constructors close the connection on any failure. Encoding and accepted data are unchanged.
8. **Status.** Read-only status shows the mode, the outer method, the prepared-plan digest and, for hypotheses, the mapping digest and "informational, not an action basis", in JSON and plain form. The mode line is additive for screened runs; nothing new is read.

**Screened behavior.** Successful screened runs keep their semantics: the same binding bytes, rule, packet, admission, acceptance, recovery and budgets. Their refusals intentionally change: an unresumable or unverifiable run is refused before a provider transport is constructed, evidence is verified before the FL journal opens, missing or empty local databases are refused instead of created, and refusal types and messages differ (decisions 6 and 7). Status adds a mode line.

Hypotheses still never justify a diagnosis-based action (ADR-050). A hypothesis-only run ends in no change or abstention. An approved objective remains an independent engineering basis with its own evidence, track and direction checks; its acceptance confirms no hypothesis, fault, masking correction or perceptual improvement.

## Consequences

- A library caller can run the hypothesis interface end to end on the owned runtime. No run file or CLI option selects it.
- `daw continue` and `daw status` handle a stored hypothesis run because they use the recorded binding; `daw start` cannot create one. CLI labels through `main` belong to B2.
- Packet and prompt stay v5 and the response schema v3: the public payload is unchanged.
- The test double for a blocked direct decision differs by path: without an audited exchange the evidence gate refuses it before the core gate and before any attempt charge; with a claimed exchange the evidence record refuses it. The core gate's own block and its charge are covered by ADR-050's tests.

## Evidence and limits

`tests/unit/test_hypothesis_runtime.py` (138 tests) and its child process, and `tests/unit/test_deeply_nested_stores.py` (25 tests, independent of this increment; they also pass on `955b3ba` with only the codec and FL journal changes), with simulated transports and synthetic files. The research log records the staged failing-first evidence, the mutation probes and a test-fixture fault found on the way. The tests show contract behavior only: no fault discrimination, perceptual validity or provider behavior is established, and Increment C and any live run need separate authorization. Not addressed: a copied store is listed under its recorded run ID, a store whose provider binding was removed is listed as an ordinary run (it cannot be continued by the runtime), and reopen does not check the original input WAVs; all three predate this increment. The Codex review asks for the first two before B2, as a small status-consistency task; reopen refuses both stores.
