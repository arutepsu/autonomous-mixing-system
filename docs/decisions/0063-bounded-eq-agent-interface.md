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
