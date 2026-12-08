# EQ pilot protocol review — 7 December 2026

Status: draft; not approved or frozen. No case preparation or provider dispatch.

Main protocol: [protocol.md](../../../test/development-data/house-mixing-study-v001/protocols/eq-study-v001/protocol.md). Review metadata: [review.json](../../../test/development-data/house-mixing-study-v001/protocols/eq-study-v001/review.json).

Protocol SHA-256: `10beb9cdd24fc7730cdb69af1ba64905e8cddaed019aa664242b20025c802864`.

Proposed first pilot: one development composition (HT04), five conditions (unchanged, two +6 dB bells, two −6 dB bells with balanced Q 1/3), three agent arms (gain feedback, EQ one-pass budget, EQ feedback), two repetitions. Thirty runs, at most 90 calls and 184320 output tokens. B0 and a private inverse control are separate; no competent rule-based EQ comparator is claimed. No held-out or perceptual validation is established.

Owner review before freeze: two-repetition/call cap, shared headroom trim formula, direction-neutral intent, provider/resource settings. Preparation script/RNG algorithm and draw order must be frozen before generating variants. No private folders or audio were opened while drafting.

Protocol additions beyond the implementation plan: one identical common trim across reference/cases, chosen by a fixed maximum-case-peak formula, to keep initial cases within the fixed technical guard; two repetitions; resource proposals; a concrete affected-band grid/overlap convention. Run-scoped aliases/order and clock values are disclosed nuisance differences, rather than a false promise of byte-identical arm inputs. All proposals, unavailable scores and negative outcomes remain reported. The previous January gate/break schedule is preserved unless explicitly changed.

During drafting I found a packet-9 wording defect missed in my self-review: inherited exploratory/control/decision-option glossary text still required gain controls despite offered EQ. Added a failing regression with EQ-only capabilities, then overridden only those three packet-9 meanings. Shared SEMANTICS and old packet bytes remain unchanged; no gate/schema/prompt version or numeric rule changes. Packet 9 has not been dispatched to a live provider, so this corrects its uncommitted implementation rather than rewriting live records. All 139 affected tests pass, including old-byte pins, EQ interface/replay and offline runtime. The 9101-pass full suite predates this wording-only follow-up and was not repeated.

Everything remains uncommitted. Next is review/freeze of the concrete protocol, then preparation tooling for review, not immediate injections or paid calls.
