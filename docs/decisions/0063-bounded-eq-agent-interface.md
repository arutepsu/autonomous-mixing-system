# ADR-063: Bounded single-slot EQ agent interface

Date: 7 December 2026. Status: Proposed; E2d implementation under review.

## Decision

Use packet 9 and response schema 5 for offline feedback runs whose stored processing specification declares the EQ rule. Derive a local immutable EqInterfaceContext from the stored RunRequest; introduce no new persisted selection field. Permissions and renderer capabilities determine the available operations independently of that selection. Thus a matched gain-only arm also uses packet 9, with an empty EQ list.

Keep the old packet families, prompt 7 and response 4 unchanged. EQ interface runs use prompt 8: the exploratory-trial and control wording names gain or bell EQ, and numerical reasoning names the proposed operation rather than only gain. The existing illustrative gain values remain unchanged. Packet semantics explain the absolute replacing slot, zero-gain clearing, Cookbook Q, immutable-source processing order, descriptive spectrum limitations and technical-only retention.

Response 5 accepts exactly one advertised gain or bell-EQ operation. Its per-call schema uses the current packet aliases and actual operation availability. The parser independently checks shape, finite non-boolean parameters and references; it never clamps parameters or invents a musical minimum. Numeric permissions remain admission's responsibility. Normal no-change and abstention remain available.

History represents the actual operation and current absolute EQ slot. Completed exchanges replay under their recorded packet/prompt/schema and exact frozen context without resending; pending exchanges are not resent. Evidence verification reconstructs the exact request. Native DAW EQ, non-feedback EQ and combination with partial-completion reporting remain outside this increment.

## Scope and consequences

The processing-rule selection resolves a contradiction in the earlier design: selecting only by active EQ permissions would give the gain-only comparison arm a different interface. Prompt 8 resolves prompt 7's explicit gain-only trial wording. These are engineering interface choices, not a balance or resonance diagnosis.

E2d supplies adapter request/response, audit replay and stored-request context recovery. It does not compose a provider-backed offline runtime; that remains E2f after spectral analyzer wiring in E2e. No live call, study-audio processing, native plugin control or perceptual validation is established by these software tests.

## Addendum 2026-12-08: EQ prompt 9, stopping versus absolute gain

Source: `docs/superpowers/plans/2026-12-08-stopping-and-absolute-gain-specification.md`. In the post-hoc HT04 audit, the explanation of run-014 decision 3 described stopping while its action set Pluck gain to 0 dB from a current -1.5 dB.

**Decision.** The EQ interface now uses prompt 9. EQ_SYSTEM inserts one clarification, the specification text verbatim, directly after the existing absolute-gain sentence. The clarification says that no_change keeps the state, that the relative change is gain_db minus current_application_gain_db, and that 0 dB is a reset unless the gain is already zero. It also says that an exact repeat is a valid no-movement proposal.

Nothing else changes:
- legacy SYSTEM, PROMPT 7 and its request bytes;
- packet 9 and response 5, whose payload and output-schema bytes are pinned before and after the change;
- glossary, examples, parser, schema option order, admission, gate, budgets, renderer and termination reasons.

No musical restriction, minimum change or rationale-based rejection is added.

**Compatibility.**
- **Gain-only runs.** Prompt-7 runs (HT01–HT03 and the HT02 native comparison) are unaffected.
- **Exchanges recorded under prompt 8.** These include all 30 HT04 runs. They remain readable as stored records: request.json, the SQLite stores, raw text and labels. The current adapter refuses to replay or revalidate them and never resends.
- **Offline runs bound to prompt 8.** `OfflineAgentRuntime.reopen` refuses them because the provider configuration differs from the frozen run binding. The refusal happens before any provider transport exists and changes no stored byte. Offline runs were already non-resumable once started, so no continuation is lost.
- **Historical verification.** The frozen HT04 scoring and verification tooling calls `reopen`. It must therefore run against its recorded source commit (`fae5538`; `2d40bce` has the same `src/`), for example in a separate checkout. It cannot run against the prompt-9 tree.
- **Frozen material.** No frozen request, report, script or pin was rewritten.

**Evidence status.** The tests pin wording delivery and deterministic semantics only. Synthetic scripted controls cover the specification's regression matrix and passed before the wording change. Four mutation probes on temporary copies were caught. None of this shows that a model follows the clarification; that would need separately specified fresh proposal-only cases. The audit's numerical-reading, spectral-normalisation and combined-peak findings remain separate limitations.
