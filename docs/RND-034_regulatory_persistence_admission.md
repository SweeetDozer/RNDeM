# RND-034/M — Isolated Trusted Regulatory Admission Handoff

2026-11-19. **RND-034/M — CLOSED (LIMITED TRUSTED REGULATORY DIAGNOSTIC ADMISSION).**

**RND-034 — OPEN.** Basis: RND-034/P — ACCEPTED FOR LIMITED ADMISSION CLOSURE.

RND-034 remains OPEN. CLOSED C/G and all prior production components unchanged.
Basis: `/tmp/rnd034l-authority/RND-034-L-report.md`, M1 only. Exact paths follow L
rather than alternative trusted_regulatory_admission names in the M template.
No production review/write operation, permit, persistence or consumer implemented.

## Trusted root and actual handoff

`RegulatoryAdmissionHandoff(original_C_ingress)` is a trusted composition-root
operation **before observation/admission**, not a public endpoint accepting a
caller-selected source. C must already have its original pre-capture registered
authority/observer/memory. Constructor checks exact registration/current fresh
state, original owner references and source/code pins. Enrollment after capture,
missing/foreign object types, failed/sealed source, or nonempty history refuses.
The owner captures scalar registration/identity/lease and weak references only.

Trust begins with the experiment root selecting that exact original C owner. It
does not begin with record IDs, class shape, checksum, arbitrary copied candidate,
caller-created token or `trusted=True`. The Python root is assumed trusted and
serialized, as in C/G; this is not a portable service authentication system or
protection against a fully compromised trusted runtime. Creating a separate
experimental owner does not grant production rights.

Actual chain in `scenarios/regulatory_persistence_admission.py`:

1. `handoff(candidate_id, encoded=None)` borrows only enrolled source and calls its
   original `readback` method itself. ID is only a bounded locator.
2. Original C readback verifies membership, issuer/epoch, source/memory health and
   retained canonical history. Returned copy is a legitimate source-issued copy;
   no universal Python object identity requirement is imposed on its data.
3. G projection is compared directly against the original candidate's **entire**
   scalar payload. G decode uses internally produced bytes or optional caller
   bytes, then full content equality against that same original. Caller bytes
   cannot select a source or supply a trusted candidate.
4. After codec work, independent borrow/health check and **second actual original
   C readback** establish the same candidate still belongs to the same live source.
   Fresh projection and direct full payload comparison confirm rebinding.
5. Only then an immutable diagnostic input is issued into this owner's local
   membership registry. Binding records the two real C read counter steps and
   original observation/occurrence/cutoff, not caller-reported transfer claims.

Methods/source pins are checked at every borrow. Foreign/session/arm data even
with matching local IDs/checksum cannot replace the source. Source invalidation
between codec phases fails before output. ABA regression checks monotonic C read/
call/observer clock frontiers and fixed enrollment epoch/registration lease.
No lease is renewed by decode. No offline/durable source credential is created.

## States and API

Positive `HandoffResult` has stages:
`FORMAT_VALID → SOURCE_BOUND → EVIDENCE_PRESERVED → DIAGNOSTIC_REVIEW_READY`.

These are checked diagnostic facts within this live owner's scope. L's
SOURCE_VERIFIED maps to SOURCE_BOUND; neither becomes policy eligibility or write
authorization. `WRITE_AUTHORIZED` and `COMMITTED` are unreachable. Result and input
authority always `none`; input.review_status is `NOT_EXECUTED`.

- `handoff(local_candidate_id, encoded=None)` produces a new diagnostic input once
  per source occurrence. No caller-candidate/token parameter.
- `readback(local_input_id)` verifies this owner's issued-output integrity and
  repeats original C membership/evidence validation, returning a fresh immutable
  copy. A copied/constructed/serialized output is not self-authenticating; a future
  adapter must independently know this live owner and use verified readback.
- Replay returns `DUPLICATE_HANDOFF`, no new input or support. Changed content for
  the same occurrence refuses; no second independent observation invented.
- `terminal()` closes M to new handoff/readback. First failure is terminal and
  subsequent calls preserve its small scalar reason without inspecting new input.

C's **healthy sealed** state is different: C explicitly permits verified
readback after seal while prohibiting new source admission. M accepts that
healthy readback under its original live lease, as required by L. Failed/expired/
unavailable C source refuses; M's own terminal seal refuses all further positives.

## Detached diagnostic schema

Frozen/slotted `DiagnosticReviewInput` has only:

- local diagnostic identity (UUID, not production ID or capability);
- full immutable G candidate_values, preserving every C field and all37 original
  observation fields;
- immutable binding tuple: M owner identity, original registration scalar values,
  C ingress identity, candidate identity, source observation identity, complete
  occurrence tuple, first/second actual read steps, original POST cutoff, ordinal.

Its format is `RND034_DIAGNOSTIC_REVIEW_INPUT_V1`. No live owner/session/memory,
store handle, callback, permit, CLC operation marker, commit review, approval or
pending write status is present. `HandoffResult` contains status/stages/optional
input/reason/authority. All nested output values are immutable builtins; fresh
candidate/evidence dict views cannot mutate the issued payload. Forced caller
mutation is detected against original canonical bytes on the next verified
boundary. This is not cryptographic protection from hostile trusted owner code.

Every field, including exact criterion/version/.6, measured need/action PRE and
POST, horizon/declaration/order, source/action/effect/application/consumption refs,
origin, causal UNKNOWN, confounders, completeness/missing/unknown/applicability,
observed count1 and independent-occurrence UNKNOWN is retained. No utility,
confidence, reward, goal, stability criterion or default context is invented.

## Policy and authority boundary

DIAGNOSTIC_REVIEW_READY means data are ready for a **future diagnostic policy
compatibility check**, not that MemoryWriteReview accepted them. Existing symbolic
review expects core/support/confidence/valence and cannot accept this new type
without an explicitly reviewed adapter/policy. M does not invoke it, create review
operations, force neutral observations into reward semantics or set a future
review decision. Review status remains NOT_EXECUTED, even for P1.

The input is a distinct non-Mapping type without legacy if/then/result or native
pending/approved fields. Native NFP CREATE validator refuses it. No integration
into ContextMemory, MemoryWriteReview, DraftCommitGate, writer or selectors.
A consumer would have to introduce a new explicit adapter; none exists here.

## Resources, integrity and passivity

Unchanged C/G ceilings constrain the experiment:8 calls/8 local reads/4 candidate
records,128KiB per output,1MiB total retained, cumulative M retained nodes30000,
remaining lifetime at most60s from original registration and M enrollment. G node/
depth/text/numeric limits and narrower C source limits also apply. All retained
inputs/results and canonical bytes are cumulatively charged. Each new handoff
uses2 C reads, verified M readback uses1, replay uses1; C's total read ceiling8
can bind earlier. Four candidates is a ceiling, not a promise. No hidden retries.

Scalar/metaclass preflight uses G's exact-builtin gate before equality/hashing/
serialization of caller content. C/G source SHA and relevant original method
identities are pinned. Invalid external data cannot install callbacks. Errors
retain only first bounded reason; no live exception/traceback or session graph.
Native execution happens outside M in the driver; M never calls proposer/selector/
executor or native IdGenerator. Diagnostic failures do not catch native execution
exceptions. Filesystem use in M is read-only verification of fixed source pins.
No action, state update, memory write, write permit or production ID allocation.
No preemptive OS-time/concurrent-hostile-runtime guarantee is claimed.

## Experiments and negative regressions

| Case | Verified behavior |
|---|---|
| P1 | Original C reduce_load .64→.56, RELIEF, MODULE_COMPOSITION_OBSERVATION, causal UNKNOWN; both source read steps and full payload retained |
| P2 | Original C preserve_integrity .64→.64, NO_RELIEF, CONTROLLED_INTERVENTION_FIXTURE; neutral not rejected merely for no relief or converted into negative/global utility |
| P3 | Correct decoded G data remain semantic content; missing/late authoritative enrollment cannot produce SOURCE_BOUND/DIAGNOSTIC_REVIEW_READY |
| P4 | Positive handoff under review/writer/action/native-ID traps has zero entries; authority none, review NOT_EXECUTED |

Permanent N1–N24 in `tools/verify_regulatory_persistence_admission.py`:

| Control | Expected bounded result |
|---|---|
| N1/N6 | Missing original source or late enrollment/checksum alone → terminal refusal |
| N2/N3/N17 | Foreign owner/session/arm with equal locator/claim IDs → content/scope refusal |
| N4 | M terminal seal → no new ready input; separate healthy C seal remains valid per C contract |
| N5/N16 | Replay → duplicate/no new input; fabricated observed count2 refused |
| N7 | Forged trusted field → invalid format, no binding |
| N8 | Substituted projection dependency → refusal before call; foreign caller bytes also checked |
| N9–N15 | Changed criterion, swapped PREPOST, horizon, origin, cause, neutral utility, confounders → refusal, no evidence silently dropped |
| N18/N19 | Version mismatch/malformed/oversized bytes → bounded terminal refusal |
| N20 | Actual source mutation after capture → source integrity refusal at verified readback |
| N21 | Permit/writer callback cannot be installed on immutable slotted input; no write-shaped fields |
| N22 | Pure production authorization input validator refuses; production writer is never called |
| N23 | Failed owner stays terminal/first reason unchanged/no partial output |
| N24 | Arbitrary object/metaclass/string/hash/equality/etc hooks stay zero in rejection paths |

Additional controls: healthy C seal, read-counter ABA, output tampering, failed
source plus genuine format, source invalidation during codec, source callback
substitution, poisoned output, call/read/lease/source/cumulative budgets, weakref
GC, exception GC, exact native exception propagation, frozen aliases, static and
runtime no-production-entry checks. User-visible IDs are lookup claims; validation
always returns the owner-issued actual record, not a submitted copy as authority.

## Historical M validation and remaining blockers

44 new unique M unittest cases PASS in a fresh isolated process. Existing1379
regression identities and11 standalone results actually rerun are recorded in
`/tmp/rnd034m-admission/RND-034-M-report.md`. Independent manual C composition
outside the verifier and outside C.trajectory confirms P1/P2, full source equality,
actual read steps and unchanged native event/tone/ID state during diagnostic work.
No probe/subTest/repeated-run additions to unique counts.

Old historical /tmp identity archives are unavailable. Existing suite modules
were reconstructed explicitly from closed-regression suites, loaded IDs saved,
and imported older B2 alias/non-baseline suites excluded; archival identity-set
comparison is not claimed. Before/after646 source hashes and exact Git state
preservation are checked. Only the three L-named files are new; no existing test
or CLOSED component changed. Historical Substrate three-import FAIL remains OPEN.

M establishes owner-local diagnostic source/evidence handoff only. Independent
retention/admission policy, reviewed draft, real single-use content/store permit,
durable replay ledger, schema-compatible writer/actual commit/fresh authoritative
persistence readback, ordinary consumer and learned behavioral usefulness remain
missing. No N/035 work, commit/tag/push or RND-034 closure.

**FIRST PASS — OPEN FOR INDEPENDENT ARCHITECTURE REVIEW. STOP FOR REVIEW.**

Final M validation:1379 selected existing unique regressions PASS (421.039s),
44 new unique M tests PASS (fresh60.176s; audited repeat54.236s). Unique union1423,
not a single combined-run claim and not a sum of repeats.11 standalone PASS;
historical Substrate FAIL unchanged on the same three imports. Independent manual
P1/P2 source traces pass with zero review/write entries and unchanged native IDs/
events/tone during handoff. No acceptance/closure beyond first-pass readiness.


## RND-034/O — targeted safety and terminality correction

Independent N found two blocking P2 defects. Its original scripts were rerun
before editing M, with only fixture/output paths redirected into the O archive.
Registration and genuine C.readback-copy storage subclasses each executed one
caller __len__ before refusal. Storage-triggered nested failure still allowed
an outer ready result. The independent G fault also reproduced ready issuance
after source authority failed during the final projection.

P2-1 root cause: M called C._payload before its own scalar scan, while C obtains
vars(obj), then calls len/iteration without an exact-dict-storage gate. C._check
also walks retained caller-visible outputs. A later serializer refusal cannot
undo an already executed callback. M now preflights the exact delegated source
graph, including registration, admissions, retained candidates/results/reports,
observer receipts/reports, event payloads and tone/frontier metadata. Exact known
classes and builtin storage/container types are required before their contents
are read. Unsupported storage is refused without caller len/iter/equality/hash/
format/type hooks. Node/depth/text/byte/container limits bound the traversal.
Weak references are leaves; memory services and registries are not traversed.
MappingProxyType is supported only when gc.get_referents exposes one exact dict
backing store; unsupported representations refuse. This uses CPython's backing
store inspection and is not a general arbitrary-Mapping validation facility.

P2-2 root cause: entry checked failure only once; nested failure did not prevent
later _issue from appending a positive result. All three public operations now
use an in-flight gate. Unsupported synchronous re-entry records the first terminal
reason; the outer operation cannot erase it. Lifecycle checks run at live source
boundaries and after codec work. _issue prepares serialization/budgets/local tuple
allocations before its final live source/history check and failure guard, and
updates local positive registries only after those checks pass. Failed operations
retain no partial ready input or positive output. Original source methods remain
required; no fresh lease, successful mocked readback or C/G modification is used.

After correction, both original storage probes have hook count zero, including
the original nested-call storage reproducer (its callback is never entered).
Independent serializer-seam re-entry verifies lifecycle protection separately:
inner and outer operations refuse, first reason persists, no positive registry
entry appears. Authority invalidation during final G projection also refuses.
The final check establishes a finite synchronous cutoff before issuance. It does
not promise continuous source validity after return, thread atomicity, or safety
against changes to trusted code/runtime outside the declared composition scope.

Permanent O coverage adds 30 named cases: S1–S10 storage, F1–F12 first-failure
lifecycle and X1–X8 combined boundaries. First/second actual C-read faults and final
G/issuance faults are tested separately. Existing 44 M cases remain unchanged.
Original N independent scripts and the full C/G regression suites are rerun,
with exact counts/results archived in /tmp/rnd034o-correction/RND-034-O-report.md.

Genuine P1 reduce_load .64→.56 and P2 preserve_integrity .64→.64 preserve the full
37-field observation, criterion/version/threshold, horizon, original candidate
identity, action/source lineage, labelled experimental origin, causal UNKNOWN,
confounders/missing evidence and independent-occurrence UNKNOWN. Two genuine C
readbacks remain required. Healthy C seal, replay and ABA semantics are unchanged.
No actual MemoryWriteReview acceptance, production memory write, permit, native ID,
selector/action change, acquired utility, consumer or learning is introduced.
RND-034 remains OPEN; C/G remain CLOSED (LIMITED). O stops for independent review.


Final O validation: **1453 unique unittest PASS** (all1423 previous IDs retained,
exactly30 new S/F/X IDs; repeats/subTests/probes excluded). A combined1453 run was
followed by a final sticky-guard ordering refinement and fresh74/74 M tests on
the final source. The1379 other test modules do not import M; their files and
dependencies remain unchanged. The final clock-callback probe also refuses.
11 standalone PASS; historical Substrate same three-import FAIL. Original N
reproducers GREEN; independent N summary49/49 expected; five additional source
boundary probes PASS with zero storage hooks and no partial M output. Actual
P1/P2 full37-field comparisons, two-read lineage and passivity traps pass. All646
original files, Memory12, weights in Memory/WL,119 .pyc, .gitignore, sf4, HEAD/index
remain unchanged; only the three authorized M files changed. No commit/tag/push.

**READY FOR TARGETED INDEPENDENT REVIEW. STOP AFTER CORRECTION.**
M/RND-034 are OPEN. No P/035 work or persistence implementation.


## RND-034/Q — final limited closure

Accepted chain: Trusted RND-034/C Candidate → Live Source Handoff → RND-034/G
Representation → Verified Source Rebinding → Detached Diagnostic Review Input.
The original C owner/session/capture binding, two genuine C readbacks of that
source, all37 source fields and immutable detached input are preserved, including
criterion/version, measured PRE/POST, horizon, action/effect/source occurrence
lineage, labelled controlled origin, causal uncertainty and missing/confounder
information. Two readbacks are not two independent observations or issuers.
Replay/ABA and foreign-owner restrictions, bounded validation without unexpected
storage hooks and first-failure terminality are accepted in the serialized scope.
DIAGNOSTIC_REVIEW_READY is the positive diagnostic result; write authority is none.

P2-1 is closed by M _storage/_safe_source_view exact-type/storage preflight before
C helpers, including retained/nested source outputs. P2-2 is closed by the in-flight
gate, sticky first failure, post-fallible lifecycle checks and final _issue guard
before positive registry assignment. P independently accepted these corrections;
its sections2–6 reported original reproducers, zero hooks and no positive issuance
after terminal failure. No arbitrary threading/continuous post-return guarantee.

Historical P acceptance:1453 unique unittest PASS including74 M,40/40 independent
probes, original N reproducers PASS,0 unexpected hooks,11 standalone PASS, no
blocking defects. These historical results are NOT RERUN AT CLOSURE as that exact
suite. P/O /tmp archives were lost; this is not a restored original evidence archive.
On explicit user authorization, Q created a replacement preservation baseline and
fresh checks:453 unique tests (74 M,67 C,86 G,226 RND-033),4 reconstructed independent
storage/re-entry/final-invalidation probes and11 standalone PASS. Historical
Substrate still reports the same3 imports. New logs and identities are in
/tmp/rnd034q-closure. Historical preservation before that replacement baseline
cannot be independently re-established for ignored files. Current Python SHA
matches the accepted values recorded in the prior review conversation; no Python
byte changed. Closure preservation compares all646 pre-M files to this explicitly
authorized replacement baseline.

Diagnostic readiness ≠ actual MemoryWriteReview acceptance; semantic validity ≠
source authority; source binding ≠ write permit; successful handoff ≠ persisted
experience; persisted experience ≠ demonstrated learning; observational association
≠ causal law. P1 reduce_load .64→.56 and P2 preserve_integrity .64→.64 remain
controlled observations with original causal uncertainty. Actual regulatory review
policy, MemoryDraftWriter integration, DraftCommitGate authorization,
ExpSMCommitWriter integration, production persistence, authoritative persisted
readback, ordinary future consumer and behavioral learning remain absent.

M CLOSED (LIMITED TRUSTED REGULATORY DIAGNOSTIC ADMISSION); C/G CLOSED (LIMITED).
RND-034 OPEN. STOP AFTER CLOSURE; no R/035 implementation.
