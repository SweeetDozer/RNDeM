# RND-034/AA — First isolated regulatory persistence and readback

**CLOSED (LIMITED REGULATORY PERSISTENCE). RND-034 OPEN.**
C/G/M/T remain CLOSED (LIMITED); their source, verifiers and contracts are unchanged.
No commit/tag/push. This is an experimental store, not integrated ExpSM/WL or a
new production memory architecture. No ordinary consumer/selector is implemented.

## Feasibility and minimal path

Legacy MemoryWriteReviewModule classifies symbolic core/support/confidence/valence;
MemoryDraftWriter and ExpSMCommitWriter require compatible drafts and commit policy.
Fabricating those values from one fatigue observation is not valid. Native
NFPExpSMCreateWriter accepts only its NFP context/action/effect/operational metadata
schema and validated creation request. ExpSMStoreTransaction's strict reader and
write_complete_store normalize only supported ExpSM record types. Regulatory G/T
records have no supported adapter preserving all criterion/PRE/POST/horizon/provenance.

Therefore AA reuses **C/G/M/T unchanged**, the existing G bounded scalar/semantic
validation and T actual verified readback, and the same file fsync → atomic replace
→ directory fsync → fresh-read confirmation pattern used by ExpSMStoreTransaction.
It does not call that writer: its hard schema gate is incompatible. The small
isolated JSON envelope has schema RND034_ISOLATED_REGULATORY_STORE, version1,
store identity, original destination and at most4 complete records, total1MiB.
No general-purpose persistence framework or production schema migration is added.

## Explicit authorization and write

Trusted experiment composition constructs RegulatoryPersistenceOwner with a tuple
of at most4 exact original T reviewers and a fresh absolute canonical /tmp path.
Reviewers are weak references; method identity and T source SHA are checked.
Enrollment itself writes nothing. Only the trusted root calls authorize with an
enrolled reviewer identity and actual local review locator. This operation is an
explicit experimental write decision, separate from retention assessment.

Authorize performs original T readback; only genuine RETAINABLE_OBSERVATION/VALID
with NONE authority, persistedFalse and unchanged full evidence is eligible.
Complete historical content is bounded/validated. The immutable authorization
binds owner/store/destination/review/occurrence/policy/full-review digest and writes1.
A second actual T readback compares against the prepared immutable content before
issuing the authorization into an owner-local identity registry. A hand-built
positive result, copied permit or matching text fields are not membership.

Commit accepts only that exact registered object with all original values intact,
matching destination and unused authorization. It consumes the authorization before
I/O, validates the existing store fully, and refuses duplicates by complete original
occurrence. A duplicate consumes its permit but does not create a new experience or
confirm a new write. Distinct occurrences with equal measurements remain distinct.

The complete prospective store is prepared and bounded, written to a fresh private
same-directory temporary file and fsynced. Then original T readback checks the
source/review again against the authorized immutable values. Only after that cutoff
and first-failure/reentry checks does atomic replacement occur, followed by required
directory fsync and fresh disk read/byte comparison. There are no injected user
callbacks or serializers between the final source check and replacement in ordinary
execution. Source freshness is at that cutoff, not continuously after return.

Failure consumes the permit and seals the experimental owner. Failures before
replacement cannot confirm persistence. Once replacement is attempted, any error
is UNCERTAIN, confirmedFalse: the file may exist and must be inspected separately.
No blind retry or success inference from a previous writer response. One owner has
at most4 authorizations,12 public calls; T/source budgets and60s source leases bind
earlier. Writer state and explicit root decisions are serialized and trusted.

## Store and fresh reader

Each record contains UUID identity, complete original15-field T review, explicit
9-field authorization and SHA-256 canonical content checksum. Original T
persistedFalse describes its historical review stage; AA's separate result reports
PERSISTENCE_CONFIRMED only after actual disk readback. This never changes T facts.

read_store reads bounded disk bytes every time, rejects duplicate JSON keys,
invalid version/schema, malformed/truncated/oversized content, digest/content/policy
mismatch, duplicate occurrences/identities/authorization IDs. It validates original
G candidate content and policy predicates while retaining all37 receipt fields.
The CLI module opens a new process and returns only disk content; no writer cache,
source candidate, live owner or lease is consulted. Historical stored evidence does
not become a live source credential or a production write permit.

Checksums detect accidental corruption, not a hostile rewrite with recomputed
checksums. Store authority is the trusted isolated experimental destination/root;
this is not portable cryptographic proof of admission. A copied archival store
retains original destination metadata; reading a copy grants no destination/write
rights. Owner re-enrollment on an existing store is deliberately unsupported.
No multi-writer concurrency, hostile filesystem/runtime or restartable authorization
ledger is claimed. Atomic replace/durability follows local filesystem semantics,
not an OS/power-loss proof. Leftover temporary files after a crash are not records.

## Scientific experiment and controls

P1 uses actual reduce_load fatigue .64→.56; P2 actual preserve_integrity .64→.64.
Actual C → G projection/encode/decode → M verified handoff → T review is unchanged.
After separate authorization and actual write, the source runtime graph is released;
a separate process retrieves and compares complete original evidence. P2 controlled
experimental origin and causal/independence UNKNOWN remain intact. No artificial
reward, confidence, support, valence or causal effectiveness is introduced.

Permanent verifier covers end-to-end P1/P2 and source GC, no authorization, fabricated
review/locator/token, negative review, wrong destination, token tampering/reuse,
duplicate occurrence, distinct equal measurements, corrupted/truncated/oversized/
duplicate-key store, failed/uncertain write with no retry, source invalidation or
review mutation after authorization, source expiry, invalidation/reentry during
file preparation, and no production writer/action/ID calls or Memory change.

Observed experience ≠ retention eligibility ≠ experimental authorization ≠ confirmed
persistence ≠ successful retrieval ≠ decision contribution ≠ learned utility.
AA demonstrates the first five only. Persistence remains isolated/experimental;
production Memory/weights and C/G/M/T contracts are preserved. RND-034 remains OPEN.

Durable report, exact source hashes, test identities, independent process outputs,
stored evidence copies and preservation manifests:
`../RND_Artifacts/RND-034/AA/` relative to checkout root. Temporary stores are under
/tmp; significant byte copies and reproduction scripts are outside Git and durable.
FIRST PASS — STOP FOR REVIEW. No next-stage work.


## AA first-pass validation

**READY FOR INDEPENDENT PERSISTENCE REVIEW — FIRST PASS. RND-034 OPEN.**
26 new permanent tests PASS;355 existing relevant regressions PASS (304 C/G/M/T
plus51 persistence). Two additional independently composed P1/P2 trajectories
persisted with explicit authorization and were retrieved by fresh processes after
source runtime collection; durable store copies also passed fresh process readback.
These runs/probes are separate and not summed with accepted Y1698/39/11 baseline.
Full suite not repeated: no common/closed component changed; independent acceptance
is still pending. Historical Substrate three-import FAIL unchanged. All652 original
files, Memory/weights, pyc, sf4.py, user .gitignore, HEAD and index preserved; only
three AA files added. Exact logs, hashes, source snapshots and experiment stores
are in durable RND_Artifacts/RND-034/AA. STOP FOR INDEPENDENT REVIEW.


## RND-034/AC — confirmed-store continuity correction

**FIRST PASS — OPEN FOR TARGETED PERSISTENCE REVIEW. AA/RND-034 OPEN.**
Basis: AB CORRECTION REQUIRED, one P2 with missing-file and valid-snapshot rollback
scenarios. Earlier AA first-pass validation above is historical, not AC acceptance.
C/G/M/T contracts, regulatory representation and retention policy remain unchanged.

Root cause: AA checked only current file contents/IDs. An absent file was treated
as fresh even after confirmation; a genuine older snapshot hid committed records
from duplicate lookup. Original AB fault scenarios were reproduced RED before
source correction using byte-identical original scripts and a pre-edit checkout.

The live writer now retains one independent RAM witness: None before confirmation,
or64 hexadecimal SHA-256 characters for the last fully confirmed **exact file bytes**.
This is outside the rollback domain of the JSON store. No checksum loaded from the
store is accepted as a new witness. Strict byte identity is intentional: even
formatting-only changes after confirmation refuse instead of silently rebasing.
A missing fresh destination or valid owned empty genesis is allowed before the
first confirmation; an existing nonempty file cannot establish initial history.

Before append/duplicate lookup the bounded disk digest must match the last confirmed
witness. After file preparation and original T source callbacks, another bounded
byte-digest check requires the same pre-operation snapshot before replacement or
returning a duplicate. That check uses fixed file/bytes/hash operations, not G/T
serializers, clocks or caller equality. Missing/rollback/empty replacement/record
loss/unexpected modifications cause STORE_CONTINUITY_LOST, no replacement and no
new success. Corrupted store is never automatically recreated. The first reason
is sticky; restoration cannot revive the failed writer or authorize blind retry.

The next digest and success result are prepared before publication. Witness advances
only after replace, required directory fsync, full fresh schema/content readback,
byte comparison and exact disk-digest confirmation all succeed. Failed/UNCERTAIN
writes keep the previous witness (including None on the first attempt) and seal the
writer. A normal confirmed append advances it; duplicate/rejected operations do not.
The witness retains no source objects/snapshots and remains constant-size. Existing
store/operation/source bounds and one-shot authorization remain intact.

### Lifetime guarantee and restart limitations

AC guarantees continuity relative to the last confirmed snapshot **during the same
existing writer's lifetime**, in the original trusted serialized experimental scope.
It is fail-closed detection at checked boundaries, not prevention of external file
loss or continuous/OS-level atomicity. Arbitrary hostile runtime/concurrent writers,
SHA-256 collisions and transient changes fully restored before a check are not claims.

There is no independent durable rollback witness. Destroying all trusted witnesses
removes knowledge of latestness. A fresh reader can still validate/read an older
content-valid snapshot; it cannot certify that it is the most recent history.
Existing-destination writer reopening remains refused; no restart-safe append or
global replay protection is introduced. If the file and all witnesses are destroyed,
a newly selected experiment cannot infer the previous lost history. Durable rollback
protection would require a separately reviewed independent durable witness; no such
production contract is promised here, so it is a limitation, not a hidden guarantee.

Genuine P1/P2, complete37-field lineage, separate authorization, neutral semantics,
causal UNKNOWN, historical T authority NONE and fresh-process reader are preserved.
No persistence schema, policy, consumer, selector or production Memory changes.

AC adds13 permanent continuity regressions: original AB scenarios, deleted/rollback/
valid-empty/lost-record/unexpected-valid-modification cases; initial absent and
owned empty genesis; normal consecutive writes; initial/append uncertainty with
unchanged witness; loss during preparation; restart latestness limitation. Each
fault checks actual bytes/IDs/status, no unexpected replacement and sticky retry.
The original26 AA tests remain. Durable RED/GREEN, test identities, exact hashes,
source snapshots and report are in ../RND_Artifacts/RND-034/AC. Full baseline is
reserved for the next independent acceptance review. STOP AFTER CORRECTION.


## AC completed first-pass validation

**READY FOR TARGETED PERSISTENCE REVIEW — FIRST PASS. AA/RND-034 OPEN.**
39 AA permanent tests PASS = original26 +13 new AC continuity cases;355 existing
relevant C/G/M/T/persistence regressions PASS. Counts remain separate from AB1724
accepted execution and from repeated/temporary probes. Original AB scenarios RED
before source correction, GREEN with actual REJECTED/STORE_CONTINUITY_LOST and no
new write. The GREEN copy adapts only missing-file result collection; all original
observation/authorization/fault/write operations are unchanged, with exact diff
preserved in artifacts. Fresh genuine P1/P2 retain full37 fields and separate
one-shot authorization; independent process readback after source collection PASS.
Uncertain append evidence confirms unchanged prior witness despite a readable
unconfirmed file; no blind retry. Historical Substrate FAIL unchanged. Only these
three AA files changed; original652/Memory/weights/index/.gitignore/pyc/sf4 preserved.
No full suite rerun; independent acceptance is pending. STOP AFTER CORRECTION.


## RND-034/AE — accepted limited persistence closure

2026-11-24. **RND-034/AA — CLOSED (LIMITED REGULATORY PERSISTENCE).**
**RND-034 — OPEN (REGULATORY LEARNING NOT YET ESTABLISHED).**
Basis: RND-034/AD — ACCEPTED FOR LIMITED REGULATORY PERSISTENCE CLOSURE.
Earlier AA/AC first-pass and OPEN statements above are historical checkpoints;
this section supersedes their status for AA only. C/G/M/T remain CLOSED (LIMITED).
Python implementation and verifier remain byte-identical to the AD-accepted files.

### Accepted persistence and retrieval

Genuine P1 action_reduce_load fatigue .64→.56 and P2 action_preserve_integrity
fatigue .64→.64 traverse actual observation → C admission → G projection/codec/full
content equality → M verified handoff → T retention review. Criterion/version/.6,
all37 measured receipt fields, declared horizon/context, action/effect/application/
consumption lineage, controlled experimental origin, confounders/missing evidence
and causal/independence UNKNOWN are preserved. Neutral evidence is not assigned
negative global utility; observed relief does not establish causal effectiveness.

Retention eligibility is not write authority. A separate trusted experimental root
enrolls exact live T reviewers and a fresh isolated destination. Actual original T
readback authenticates the review; the registered one-shot authorization binds owner,
store, destination, review, occurrence, policy and full-content digest with writes1.
Nonmember/copied/used authorization or negative/invalid review cannot authorize write.
Production permits/writers are not invoked. Failed or uncertain I/O never becomes
confirmation merely because a file later exists or can be read; owner seals without
blind retry.

Actual write uses bounded versioned JSON, same-directory temporary file fsync,
atomic replacement, required directory fsync and fresh full readback/byte comparison
before PERSISTENCE_CONFIRMED. Original T authority NONE/persistedFalse/utility
NOT_EVALUATED describe the historical review stage and are not rewritten by AA.
A new reader process receives only a store path after original runtime objects are
collected; external verification compares full stored/readback evidence. Reader
uses disk bytes, not original candidate, writer response or RAM cache. Historical
retrieval does not restore source/write authority.

Occurrence identity is retained in full. Distinct genuine occurrences with equal
measurements remain distinct records. Same occurrence replay returns
DUPLICATE_OCCURRENCE without another experience or confirmation; spent authorization
cannot be reused. Readback validates schema/content/digests and does not consume
or apply evidence to a decision.

### Accepted confirmed-store continuity and AB P2 correction

AB found silent history loss: an absent confirmed store was recreated, or an earlier
valid snapshot was accepted and lost records could be inserted under new UUIDs.
AC corrected that single P2; AD independently repeated both original fault scenarios
and confirmed REJECTED/STORE_CONTINUITY_LOST, no replacement, unchanged damaged
snapshot/path absence and sticky refusal on another attempt. The original observer
needed only missing-file result-collection adaptation, documented in durable evidence.

The existing writer retains an independent constant-size RAM SHA-256 witness of its
last fully confirmed exact file bytes. It checks this witness before duplicate/append
and rechecks the pre-operation snapshot after source verification before replacement.
Only successful write/fsync/full fresh readback/exact-byte confirmation advances the
witness. Failed/uncertain writes preserve the prior witness, including None before
first confirmation. Legitimate initial missing/owned empty genesis is allowed;
confirmed history loss, rollback, empty replacement and unexpected modification
refuse without automatic repair/recreation. Strict matching also refuses formatting
changes rather than silently rebasing. Checksums inside the same rollback domain
cannot supply this independent witness.

**Continuity is guaranteed only during the lifetime of the same existing writer,
in trusted serialized experimental execution, at checked operation boundaries.**
It does not prevent/recover external file loss or claim continuous post-return
freshness. **Durable rollback protection after restart is not claimed.** Once all
independent trusted witnesses are destroyed, a fresh historical reader cannot know
whether a valid snapshot is latest. Existing-store writer reopening remains refused;
restart-safe append/global replay protection are not implemented.

### Accepted AD validation

Durable acceptance report and SHA/test identities:
`../RND_Artifacts/RND-034/AD/report.md` relative to checkout root.

- 1737 unique permanent unittest PASS across37 modules: prior AB1724 plus13 AC,
  independently verified actual identities with no overlap/alias inflation;
- AA39 PASS separately, comprising original26 +13 AC (subset of1737);
- both original AB scenarios GREEN, with exact core provenance and observer-only diff;
- 16 independent continuity/end-to-end controls PASS, including genuine P1/P2;
- 11 standalone verifiers PASS;
- historical Substrate FAIL unchanged on exactly the three runtime imports in
  native_bounded_delivery.py, native_heart_session.py and native_session.py.

These overlapping/repeated/per-probe sets are not summed. AE runs only fresh AA39
and preservation/documentation/hash checks; accepted AD baseline is not relabelled
as a fresh AE full-suite execution. Durable AE report/manifest record the single
local commit SHA and fresh results outside Git.

### Remaining experimental limits

**Experimental storage is not a complete production ExpSM/WL architecture. Retrieval
is not consumption. Learned utility and influence of regulatory experience on actual
decisions remain unconfirmed.** No ordinary consumer, production memory adapter,
selector/RL changes, automatic causal conclusions or fabricated reward values.
Regulatory retention, experimental authorization, confirmed persistence, successful
retrieval, decision contribution and learned utility remain separate facts.

Trusted root/private state/fixed code and serialized execution are required. Local
filesystem fsync/replace is not an OS/power-loss proof; no hostile runtime/FS,
concurrent external writers, arbitrary asynchronous mutation, checksum collision or
transient-change history-sensor guarantee. Resource/source bounds remain unchanged.
The independent witness is RAM-only; readable old content is not latestness proof
or a portable signed authority certificate. Production Memory/weights and C/G/M/T
contracts remain untouched. RND-034 remains OPEN.

AE closes only the accepted isolated persistence/readback experiment. Fresh validation,
commit metadata and preservation evidence: ../RND_Artifacts/RND-034/AE/.
STOP AFTER CLOSURE. AF/consumer/next-stage work has not begun; no tags or push.
