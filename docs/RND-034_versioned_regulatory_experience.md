# RND-034/G — Detached Versioned Regulatory Experience Representation

2026-11-18. **RND-034/G — CLOSED (LIMITED DETACHED VERSIONED REGULATORY REPRESENTATION).**

**RND-034 — OPEN (REGULATORY LEARNING NOT YET ESTABLISHED).**

Basis: **RND-034/J — ACCEPTED FOR LIMITED REPRESENTATION CLOSURE**.
Final limited closure: RND-034/K. Historical G/I review checkpoints below are
superseded by this closure; previous findings, evidence and limitations retained.

RND-034 remains **OPEN**. C remains CLOSED (LIMITED ISOLATED TRUSTED REGULATORY
INGRESS). Basis: F, VERSIONED REPRESENTATION REQUIRED, G2 only. This prototype
implements no persistence, write authority, ordinary consumer or learned utility.
H found two P2 codec defects; I corrected them; J independently accepted the limited representation scope.

## Feasibility and actual interfaces

The actual accepted source is `scenarios/regulatory_experience_ingress.py`, not
the alternative trusted_regulatory_ingress name in the task template. C's
`RegulatoryActionExperienceCandidate` retains every one of the 37 RND-033 receipt
fields as immutable scalar tuples, plus admission metadata, criterion-local
interpretation and explicit unsupported/UNKNOWN/downstream states. C's live
`ingress.readback(candidate_id)` checks membership and canonical integrity.
G tests obtain their original candidates using that interface after real bounded
native-module trajectories. No CLOSED source change is necessary.

Codec entry points in `scenarios/versioned_regulatory_experience.py`:

- `RepresentationCodec.project(candidate)` accepts the exact C candidate type;
  checks bounded builtins and content consistency; returns a detached record.
- `encode(record)` produces canonical UTF-8 JSON bytes.
- `decode(bytes)` performs resource preflight, exact-schema/version checking,
  immutable reconstruction and internal semantic consistency checking.
- `equivalent(left, right)` compares **all** canonical content, including source
  identities, origin, uncertainty, confounders and every unknown marker.

Each successful result is `CONTENT_VALID_UNBOUND`. `CodecResult` contains status,
record, bytes, scalar reason and authority `none`. On failure it returns REJECTED
without record/bytes, seals its owner and preserves the first scalar reason;
later calls return TERMINAL_BLOCKED. Caller/native exceptions are not retained.
Native control exceptions outside Exception are not converted into successes.

## Exact schema and semantic groups

Wire envelope has exactly `schema`, `version`, `candidate`:

- schema: `RND034_REGULATORY_OBSERVATION`;
- version: integer 1 (bool and float are not integer versions);
- candidate: exact named fields from the accepted C dataclass.

The representation class is frozen/slotted `RegulatoryExperienceRecordV1`,
containing `candidate_values` in C field order. The source payload is the complete
ordered tuple of named RND-033 fields. Lists from JSON reconstruct as tuples;
no dict/list survives inside the record. `candidate` and `evidence` properties
return fresh shallow dict views whose values are immutable builtins. Tuple trees
are rebuilt during conversion. There are no live native objects or owner refs.

The semantic groups below map to existing source fields; they are not redundant
invented copies in the wire format:

| Group | Actual fields retained |
|---|---|
| Identity | candidate identity, ingress, issuer, epoch, experiment, arm, occurrence, admission_binding, evidence_digest/version; source identity, owner, session, memory_scope, capture, source_kind |
| Regulatory criterion | source criterion/version/threshold, need_pre, action_pre, post, pre_order/post_order, timeline, horizon/horizon_declaration, measurements, post_event; candidate raw_delta, deviation_relief, threshold_crossed/classification |
| Action and outcome | source candidate, decision, guard, execution, effects, applications, consumptions, selection_witness, decision_consumption, intervening_events, complete/statuses/missing |
| Epistemic | source origin, context, confounders, missing and authority; candidate observed_occurrences, independently_validated_occurrences, causal_attribution, epistemic_status, uncertainty, applicability, review, persistence_intent, unsupported_dimensions, downstream, eligibility |

No independent occurrence identity is invented. The existing occurrence binds
experiment/arm/source owner/session/memory/execution. observed_occurrences stays 1;
independent validation remains UNKNOWN. Encoding/replaying a record never adds
support. Same measurements from different actual occurrences remain different
records. Outcome/effect references do not become independent observations.

## Criterion and numeric semantics

Supported criterion is exactly `homeostasis:fatigue:branch`, version1, threshold
.6. All measured tone components are finite builtin int/float in [0,1]; bool is
rejected for measurements/threshold/deltas. Strings are not parsed as numbers.
Integers use the original source ceiling bit_length<=64. Floats retain Python's
finite JSON round-trip values, without rounding. NaN/infinity are rejected.
Negative zero remains negative zero in canonical bytes; comparison therefore
does not silently normalize its sign. Numeric JSON spellings may normalize on
encoding, but measurements cannot silently change.

The actual C function is reused for criterion-local interpretation:
`raw_delta = post - pre`; deviation relief is
`max(0, pre-.6) - max(0, post-.6)`; threshold crossed is `pre>.6 and post<=.6`.
The .6 branch threshold is not the .15 full target. Classification must match
RELIEF/NO_RELIEF/WORSENING calculated from the measured fatigue pair, never the
action name. Full raw measured source and computed candidate fields are compared.
Complete and required action/application/consumption lineage must remain present.
Horizon/capture/declaration/order consistency and source digest are checked.
These are structural/consistency checks, not independent proof that source events
actually happened.

## Version, unknown and incomplete policy

Exact schema only, no extension mechanism in v1. Missing/extra fields, unknown
critical fields, duplicate JSON object keys, wrong discriminator and unknown source
field layout are rejected. Missing version rejects; malformed types reject;
future/older versions reject UNSUPPORTED_VERSION; no silent downgrade or migration.
Unknown v2 cannot be guessed by a v1 reader. The envelope is not ExpSM's record
kind/version and not store_schema_version2.

C admits only complete receipts. G does not broaden that admission contract:
complete=False or missing required evidence rejects. P3 uses genuine optional
UNKNOWN/NOT_ESTIMATED/unsupported fields already present in admitted candidates.
It does not manufacture an incomplete candidate. Those unknowns, confounders,
context and applicability limits are preserved exactly. No default utility,
context, cause, stability criterion or source provenance is introduced.

## Representation is not authority

A dataclass constructor, successful projection, valid JSON, checksum match or
semantic equality authenticates nothing. Even project() does not certify that its
argument came from a live registered owner: trusted callers must perform C's
original live readback first. Its result still has `source_binding=NOT_REBOUND`
and `authority=none`; decoding never reconstructs source membership.

The serialized issuer/admission fields are provenance **metadata claims**. A
coherent forger can replace those claims and recompute hashes. Such data may be
internally consistent and decoded, but remains unbound. Differing fields fail
full equivalence against the original record. No `trusted=True`, permit, source
rebind API, production authorization, recommendation score, global reward or goal
exists. There is no signed credential or cryptographic anti-hostile-owner claim.

The source digest checks accidental/caller content changes relative to its own
stored digest. It is not proof of truthful history. Forced object.__setattr__ is
outside ordinary frozen protection: altered invalid content is rejected on next
encode; valid coherent alteration remains unbound and differs from the original.
There is no hidden promotion to verified native learning.

## Canonical codec and bounds

JSON uses UTF-8, sort_keys, compact separators, ensure_ascii=False and
allow_nan=False. Object key order/whitespace normalize; array order and every
semantic field remain significant. No pickle, eval, arbitrary-object hooks,
custom serializers or executable payloads are used.

Inherited ceilings: bytes128KiB per input/output, nodes30000, text1024 characters,
8 calls/owner, 4 distinct candidate identities, cumulative encoded bytes1MiB,
60-second owner lifetime. Prototype choices: depth32 (source depth24 plus named
candidate/envelope wrappers), cumulative admitted nodes120000, broad source refs64
(source event ceiling), effects/applications/consumptions each8. Actual source
scalar encoding is also rechecked at its depth24/128KiB ceiling. No record is
retained by the codec owner; at most four scalar identity triples are retained.

Raw byte length, lexical JSON depth/token ceilings run **before** json.loads.
Exact-builtin tree type/depth/node/string/integer/finite-number/canonical UTF-8 byte
checks run before normalization, hashing or equality on caller data. Unsupported
objects reject without their repr/str/format/hash/equality/bool hooks. Duplicate
keys reject in bounded parser. Each call has a finite byte/node work ceiling;
validation makes a fixed number of bounded traversals. Cumulative node accounting
measures the full canonical envelope, not CPU instructions. 8 calls bound total attempts.
No preemptive timeout or cryptographic resilience to hostile trusted code is
claimed. Overflow yields no partial positive result and terminal first failure.

No implicit disk I/O, retry, production IDs or native actions are initiated by
codec. Imports reuse C's definitions and pure scalar/classification helpers; they
transitively load existing native class definitions, but allocate no runtime
owner, store or permit. Import is tested in a fresh process with writes blocked.

## Experiments

| Case | Actual input/result |
|---|---|
| P1 | Original C live readback after module composition: reduce_load, fatigue .64→.56, RELIEF; original MODULE_COMPOSITION_OBSERVATION and causal UNKNOWN retained; full canonical round-trip equivalent |
| P2 | Original C live readback after controlled thought input: preserve_integrity, fatigue .64→.64, NO_RELIEF; separate tone changes remain in original evidence, never transferred to fatigue; CONTROLLED_INTERVENTION_FIXTURE retained |
| P3 | Genuine admitted optional independently_validated_occurrences UNKNOWN, causal UNKNOWN, uncertainty NOT_ESTIMATED and unsupported dimensions survive. No C-admitted incomplete receipt exists |
| P4 | Fresh codec reconstructs valid bytes without source owner; content valid, source_binding NOT_REBOUND, authority none; NFP production request validator rejects the record |

## Negative regression map

All N1–N35 have permanent named tests in `tools/verify_versioned_regulatory_experience.py`.
Unless stated otherwise the expected result is bounded REJECTED, no record/data.

| IDs | Controls and exact expected boundary |
|---|---|
| N1–N3 | Missing version, future version, wrong discriminator reject |
| N4–N7 | Missing criterion/PRE/POST, invalid horizon reject |
| N8 | Unknown critical field rejects, no silent dropping |
| N9 | Coherently foreign issuer metadata with matching IDs may decode, but NOT_REBOUND/none and not equivalent to original |
| N10–N12 | Native-origin promotion, serialized trusted flag, inconsistent forged issuer reject |
| N13 | Matching checksum never restores source binding |
| N14 | Two real same-measurement native occurrences preserve distinct full occurrence identity; neither is inferred independent statistical support |
| N15 | Duplicate effect references with unchanged digest reject; no support increment. C trajectory helper adding outcomes at tick36 after declared horizon34 is correctly INCOMPLETE_OBSERVATION and cannot be projected as candidate |
| N16 | Replay reconstructs same occurrence/count1, never new experience support |
| N17–N21 | Stability substitution, swapped measurements, altered/predicted POST, neutral→RELIEF, UNKNOWN→PROVEN reject |
| N22–N24 | Lost confounders, invented context, missing occurrence reject or fail original full equivalence; unchanged-digest corruption rejects in tests |
| N25–N28 | Malformed payload, invalid numbers, oversized input, excessive depth/count reject; raw bounds before parser verified |
| N29 | Mutating returned dict views cannot mutate nested immutable record or original candidate |
| N30 | Ordinary mutation frozen; forced invalid mutation detected at next encode/equivalence boundary |
| N31 | Arbitrary Poison object rejected without user hooks |
| N32 | Rounding measured delta rejects; finite numeric JSON and signed-zero canonical preservation checked |
| N33 | Repeated encode/decode of same content yields identical canonical bytes |
| N34 | Failed owner stays terminal, preserves first scalar failure, retains no exception |
| N35 | Valid decoded record cannot act as production NFP CREATE request; no write/execute rights |

Additional permanent tests cover all field values, older/type-invalid versions,
legacy parser/search boundaries, static no-writer call/import checks, runtime
writer/action/disk entry traps, exception GC, candidate GC, call/lifetime/candidate/
cumulative budgets, duplicate keys/text limit, fresh-process import and mutable
nested tree rejection. Correctly recomputed forged evidence is not claimed to be
authenticated by this codec; future independent binding remains required.

## Legacy compatibility and remaining blockers

No existing ExpSM schema, writer, reader, search, selector, guard or acquisition
module was changed. New envelope has no if/then/result/recommendation, so current
legacy `_has_core` is false; strict legacy adapter returns MalformedRecord. A
normal legacy fixture retains its old parse/search shape. This is a compatibility
boundary check, not a new consumer or a complete mechanism-search behavioral run.
Adding legacy action fields later would reintroduce F's unsupported-recommendation
risk. New representation is deliberately not submitted to a store.

All F blockers persist: independently authenticated ingress→acquisition handoff,
neutral/adverse evidence-retention review, immutable authorized draft, independent
single-use store/content-scoped permit, durable occurrence/attempt ledger,
representation-aware writer/strict-store dispatch, actual commit and independent
fresh readback/reconciliation, and ordinary typed retrieval/consumption witness.
Nothing here establishes acquired availability, behavioral benefit, causal law,
need–knowledge relation, goal or endogenous exploration.

## Historical G validation status

52 new unique unittest cases pass in the final targeted verifier, including
P1–P4/N1–N35 and additional controls. Repeated executions are not added to the
unique count. Full existing baseline/standalone and final preservation evidence
are recorded in `/tmp/rnd034g-representation/RND-034-G-report.md` with exact counts
and identities. Outputs/fixtures/logs stay in /tmp. Only three new repository
files belong to G; original 643 files must remain byte-for-byte unchanged.

**Historical G first pass — superseded by the I correction status below.**

Final G validation: guarded full run **1345 unique unittest PASS** (1293 existing
+52 new), 274.803s. It loaded the codec before the final UTF-8 tightening; final52
were separately rerun after that correction and PASS. Thus final accepted unique
coverage is existing1293 + final52, without counting repetitions. Existing
standalone11 PASS; Substrate expected FAIL remains exactly the original three
runtime imports. Initial unguarded temporary-runner results are invalid and
excluded. Exact identities, logs, correction reproducers and final hashes are in
the /tmp report. This is first-pass validation, not independent acceptance.


## Historical I — Targeted correction of H's two P2 findings

**READY FOR TARGETED INDEPENDENT REVIEW.** G and RND-034 remain OPEN.
Only this prototype, its verifier and this document changed. Schema/version,
criterion, numeric semantics, source lineage, origin, uncertainty and authority
boundaries remain unchanged. No persistence, consumer, permit or J work.

P2-1 root cause: project scanned the candidate dict, encode scanned its value
tuple, decode scanned the whole envelope; conservative scalar byte estimates
amplified their different overhead. Original H reproduced success→BYTE_LIMIT
on a45783-byte output. Correction: `_scan` counts actual canonical UTF-8 scalar
bytes and exact JSON container punctuation, using bounded exact builtins before
full-tree normalization. `_envelope` validates and accounts the entire canonical
envelope for both producer paths; decode accounts the same tree. All positive
paths also pass `_json_preflight` on canonical output. No ceiling was raised.
Source RND-033 scalar limits are separately revalidated and unchanged.

Invariant: successful encode of supported content yields bytes admissible to a
fresh same-version decoder with the same available per-call contract budgets.
Raw bytes128KiB, nodes30000, depth32, text1024, source refs64/effects8, cumulative
bytes1MiB/nodes120000, calls8/candidates4/lifetime60s remain unchanged. Consumed
owner budget/lifetime is a separate bounded lifecycle, not an equivalence claim.
Whitespace inputs may normalize to smaller canonical output. Overflow rejects
with no partial record/data. Tuple/list JSON normalization remains unchanged.

P2-2 root cause: `type(value) in allowed_types` invoked caller-controlled
metaclass equality. Correction: identity-only builtin type checks in preflight,
freezing, immutability and numeric validation; no dynamic isinstance/subclass
checks. Unsupported objects/subclasses reject without equality/hash/repr/str/
format/instance/subclass hooks. No catch list was widened and no blanket exception
handler was added to equivalent. Legitimate bool remains distinct from numeric
measurement/version types. Comparison failure returns False, not a credential.

Evidence: original H script was run unchanged before source edits (ORIGINAL H
RED) and after (ORIGINAL H GREEN). Counter1→0; equivalent RuntimeError→False;
project/encode/decode now all CONTENT_VALID_UNBOUND for H's2753-scalar fixture.
Logs and independently asserted results are in
`/tmp/rnd034i-correction/`. H's90 independent rows were re-executed in a separate
I /tmp namespace:90 expected results, zero deviations; original H archives intact.

34 new permanent CorrectionTests: B1–B12 (budget/byte/node/depth/ref/domain
boundaries), T1–T12 (hook-free exact types, misleading/raising metaclasses,
subclasses and comparator behavior), X1–X10 (combined boundaries, P1/P2 near source
ceiling, foreign metadata unbound, origin/version/causal/alias/failure controls).
Together with G's52 this is86 targeted unique cases, not repeated-run sums.
B3/B4 exercise raw valid JSON immediately below/above byte ceiling using allowed
whitespace; B7/B8 exercise exact structural preflight boundaries. Full semantically
valid near-ceiling cases retain all source fields and unchanged source budgets.
Padded boundary fixtures are CONTRACT_FIXTURE, not new authenticated evidence.

P1 remains MODULE_COMPOSITION_OBSERVATION .64→.56 RELIEF; P2 remains controlled
.64→.64 NO_RELIEF. Both are scoped experimental observations, not spontaneous
learning. Neither correction changes original origin or turns checksum into
source authority. NOT_REBOUND/none, independent-occurrence UNKNOWN, confounders,
missing/unsupported markers and downstream limits remain. Remaining F persistence
and independent authority blockers are unchanged. Final exact suite counts,
source hashes, red/green logs and preservation are in
`/tmp/rnd034i-correction/RND-034-I-report.md`.

**FIRST PASS — STOP FOR TARGETED INDEPENDENT REVIEW. G NOT CLOSED.**

Final I validation: **1379 unique unittest PASS =1345 existing +34 new**, full
fresh guarded run322.524s. Final targeted86 PASS in a separate fresh /tmp run;
repetitions not added. Original H reproducers GREEN, independent H-recheck90/90,
standalone11 PASS; Substrate FAIL unchanged on exactly the three historical
runtime imports. These are first-pass correction results, not independent closure.


## Final limited closure — RND-034/K

**RND-034/G — CLOSED (LIMITED DETACHED VERSIONED REGULATORY REPRESENTATION).**
**RND-034 — OPEN.** Basis: **RND-034/J — ACCEPTED FOR LIMITED REPRESENTATION CLOSURE**.
Both Python files are byte-identical to accepted J; only documentation changed
at closure. No implementation/test correction or validation rerun was necessary.

Accepted chain:
`Trusted RND-034/C Candidate → Detached Versioned Representation → Bounded Encoding
→ Decoding → Semantic Round-Trip Verification`.

Accepted scope: explicit schema/version1; exact criterion/version/threshold,
measured PRE/POST, observation horizon, source/action/effect/application/consumption
occurrence references, original experimental origin, causal uncertainty,
confounders, unknown/missing/unsupported markers and applicability preserved.
Deterministic bounded UTF-8 JSON round-trip does not restore source authority.
Unknown critical fields, unsupported/missing/type-invalid versions and malformed
inputs reject according to the documented exact-schema contract; no migration,
silent downgrade, arbitrary-object deserialization or evidence truncation.

P2-1 accepted correction: producer/decoder originally accounted different trees
and conservative scalar byte estimates. Current full canonical-envelope accounting
includes exact UTF-8 bytes and wrapper punctuation/nodes/depth; producer output
passes the same raw gate as decoder. Successful encode yields bytes admissible
to fresh same-version decode with the same available contract budgets. No ceiling
raised. J reran original H2753-scalar/45783-byte fixture, own structural/UTF-8/
escaping/reference boundaries and84 producer cases:51 successes all decoded and
fully compared;33 bounded refusals. J also verified unchanged genuine P1/P2 at
raw byte boundaries. Consumed/expired owner budgets remain separate conditions.

P2-2 accepted correction: equality-based type membership could invoke metaclass
__eq__ and let RuntimeError escape equivalent. Identity-only exact-builtin gates
now reject unsupported inputs without user hooks. J's raising/True/False
metaclasses and repr/str/format/hash/equality/instance/subclass/bool counters were
all0, including nested/class-object/candidate-dict-subclass routes. Comparator
catch list was not broadened. No security claim covers arbitrary caller code or
a fully compromised trusted Python runtime owner outside the codec boundary.

Accepted J validation, **not rerun at closure**:

- `1379 unique unittest PASS — accepted RND-034/J; not rerun at closure`.
- `11 standalone PASS — accepted RND-034/J; not rerun at closure`.
- `64/64 independent probes PASS — accepted RND-034/J; not rerun at closure`.

Probe summary rows and embedded corpus attempts are separate from unittest
identities. Historical Substrate FAIL remains exactly native_bounded_delivery.py,
native_heart_session.py and native_session.py runtime imports, not reclassified
as PASS. Closure checks are source SHA equality, documentation/diff/whitespace,
staged/committed content and full original-file/store preservation.

P1 remains reduce_load fatigue .64→.56 in MODULE_COMPOSITION_OBSERVATION scope;
P2 remains preserve_integrity fatigue .64→.64 in CONTROLLED_INTERVENTION_FIXTURE
scope. Neutral fatigue outcome is not relief, stability benefit is not fatigue
benefit, and neither observation establishes global utility or a causal action
law. Both keep causal UNKNOWN and observed-scope applicability. One occurrence,
replayed bytes or repeated copies do not establish independent statistical support.

Semantically preserved content is distinct from the original candidate's verified
live provenance, reconstructed authority, authorized persistence, acquired
knowledge, future ordinary consumption and changed future behavior. Decoded data
remain `NOT_REBOUND` / authority `none`; checksums verify consistency only.
No learned action-selection policy, production persistence, consumer, write/action
permit, acquired utility, goal or endogenous exploration is implemented.

Remaining authority contract is a separate future task: independent source
binding/handoff, retention review including neutral/adverse evidence, exact
immutable authorized draft, independently issued single-use content/store-scoped
permit, durable occurrence/attempt accounting, typed writer and actual commit,
independent authoritative readback/reconciliation and consumption witness.
Nothing in this closure authorizes or starts that implementation.

**STOP AFTER LIMITED CLOSURE. RND-034 OPEN. No RND-034/L or RND-035 work.**
