# ADR-053 — Checked reasoning instructions, prompt v7 (2026-12-01)

- **Status:** Proposed. Implemented with tests first and reviewed. No provider call, MIDI device, dataset change or live run.
- **Source:** owner request after the two E2 observations (research log, 2026-12-01); wording approved by the owner before implementation.
- **Relation:** changes instruction text only, on top of ADR-052. No requirement text or status changes.

## Context

In the six E2 answers the model stated guard safety before any export, called a step the smallest likely to be measurable without support, treated a measured difference as an imbalance, and in one case argued that a gain brings two levels closer although it moves them apart. Prompt v6 told it to "respect every ... guard", which cannot be done before export, and asked for no check of its own arithmetic.

## Decision

1. Prompt v7 asks the model to separate measurement, assumption and musical judgement; to check that the gain moves the relationships it relies on as claimed; to name results that the values do not determine as assumptions; to explain the amount without an unsupplied minimum step; and to treat guard outcomes as predictions until measured after export, for every proposal kind.
2. "Respect every producer constraint, guard and budget" becomes "Respect every producer constraint and budget, and take every guard into account".
3. The text says that these points are no further conditions for a proposal and that no_change and abstain remain normal. There is no rejection rule, threshold, response field, preferred direction, example answer or second agent. Parser, gate, admission and verification are unchanged.
4. Only the prompt version changes (6 to 7). Packet, with its glossary, stays v6 and the response schema v4. The gain numbers in the illustrative shapes are unchanged.

## Consequences

- Runs recorded under prompt v6 stay readable and are not continued. Results under v6 and v7 must not be pooled.
- The E2 preparation, dispatch and post-call scripts pin the v6 source and stop on this one. Their records are unchanged; a recheck needs this folder at `1ed68f9`.
- Explanations may become longer within the same output limit.

## Evidence and limits

A test over the complete built request, and the pinned versions. This shows that the instructions are sent, not that the model follows them: an earlier "no minimum change" instruction was not always followed. Nothing checks explanations automatically, and no effect is claimed.
