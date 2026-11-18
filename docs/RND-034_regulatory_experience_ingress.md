# RND-034/C — Isolated Trusted Regulatory Evidence Ingress

2026-11-18. **RND-034/C — CLOSED (LIMITED ISOLATED TRUSTED REGULATORY INGRESS).**

**RND-034 — OPEN (REGULATORY LEARNING NOT YET ESTABLISHED).**

Basis: **RND-034/D — ACCEPTED FOR LIMITED INGRESS CLOSURE**. Final limited
closure: RND-034/E. RND-021–033 remain CLOSED. The first-pass evidence and
limitations below remain historical records; the final E section governs status.
STOP AFTER CLOSURE; no RND-034/F or RND-035.

## Contract and scope

Basis: RND-034/A `CONTRACT DESIGN REQUIRED` and RND-034/B
`TRUSTED REGULATORY INGRESS EXPERIMENT FEASIBLE`. B Contracts A/B are the
implementation boundary: trusted isolated ingress and observational candidate,
not B's future persistence/readback/consumer/learning Contracts C–F.
Reports: `/tmp/rnd034a-audit/RND-034-A-report.md` and
`/tmp/rnd034b-contract/RND-034-B-report.md`. The latter's section 17 specifies
these exact three new paths, used instead of the alternative names in the C task:

- `scenarios/regulatory_experience_ingress.py`
- `tools/verify_regulatory_experience_ingress.py`
- `docs/RND-034_regulatory_experience_ingress.md`

No existing source, test, documentation, production module or CLOSED contract is
changed. The source observer has no public authenticated export API. Following B,
this implementation uses an explicitly **private, version-pinned, scenario-only
bridge**, not a newly claimed production API. Pinned source SHA-256:

- RND-033 `prospective_regulatory_experience.py`:
  `f9ddd263d009dc60b59ed7dee73739be9de150e8b0f09a617e37b06090fbf169`
- RND-032 `native_need_epistemic_grounding.py`:
  `9ed13dc8bc218e318868e8cdc1852198ce7e2e59022e49c7ec218e910a61a472`

The pre-implementation feasibility probe observed live original-issued receipt
membership, original canonical source bytes, exact same-memory frontier, actual
selection/decision/effect/application witnesses. Equal dataclass copies did not
have issued membership. Original complete reduce/preserve receipts were available;
proposed-only source was incomplete. No synthetic certificate was created.

## Trust root and source lifecycle

`RegulatoryIngressAuthority.register` is called by the trusted composition root
**before** RND-033 observe or any memory events. It accepts exact native types,
empty/default memory and an unused exact `CaptureOwner`. It records experiment,
arm, epoch and allowed original origin, original source/memory weak references,
source memory collection identity and frozen `SourceRegistration` plus canonical
bytes. Unknown origins, posthoc registrations, subclasses, copied bindings and
changed native source methods are not accepted. One authority registers one source
and claims one ingress instance; copying the ingress or creating another ingress
with the same registration cannot reset issuance or duplicate budgets.

The observer remains authority-free. Registration permits **isolated candidate
admission only**. There is no writer, action, production-ID or memory-mutation
permission. This is trusted serialized Python experiment ownership. It does not
protect against a hostile trusted authority rewriting its private ledger, class
code or an entire experiment. Source hashes are compatibility pins, not
cryptographic source authentication against a hostile owner.

Actual RND-033 public interfaces reused: `CaptureOwner.observe`, `finish`,
`terminal`, `RegulatoryExperienceReceipt`, `pack` and scalar encoding. The pinned
private bridge uses `_issued/_reports`, `_healthy`, `_check_memory`, `_attempts`,
`_frontier` through the original checks, `_memory/_origin` and local cutoff order.
The source and its current method implementations must still match the registered
objects; no fallback to matching IDs, labels, floats or hashes of caller data.

Handoff occurs after `finish` and observer context exit, before further events or
capture activity. Memory/observer must still be live, unchanged and at the source
POST frontier. An opaque trajectory after memory GC is not an admissible source.
The bridge does not reconstruct processed effects or selection from late audit.
It trusts original source checks only after exact issued object and retained bytes
validation. RND-033's actual decision handoff, exact processed effect version,
original candidate and same-memory fresh application remain necessary.

## Immutable admission and candidate representation

Frozen scalar-only dataclasses:

- `SourceRegistration`: independent issuer/epoch/experiment/arm and exact
  original source owner/session/memory identity/origin/profile.
- `EvidenceAdmission`: ingress-owned admission header, source occurrence and
  digest, original capture, source cutoff, local admission ordinal, eligibility
  and original origin. Separate original header/canonical bytes are retained.
- `RegulatoryActionExperienceCandidate`: owner-local UUID identity, ingress and
  issuer/epoch/arm, scoped occurrence, **all 37 original source fields**, source
  digest, admission header, measured raw delta/deviation relief/threshold crossing,
  criterion-local outcome classification and explicit epistemic limitations.
- `AdmissionResult`: separate stages and reason/status; no universal success flag.
- `IngressReport`: owner-local terminal inventory and explicit downstream limits.

Source payload is canonicalized from original-issued bytes and detached into exact
built-in tuples/scalars. Every original receipt field survives: need PRE/source,
action PRE/context/config, candidate/selection witness, original decision,
executor-consumed decision, guard/execution, effects, actual processed versions,
fresh applications, POST/frontier, horizon declaration, timeline, interventions,
confounders, measurements/status/missing/complete, source/session/origin/authority.
No mutable native object, callable, memory, session, exception or traceback is in
candidate/readback/report payloads. `evidence` creates a fresh dictionary view of
immutable values. No stable production execution identity is invented from the
diagnostic execution UUID. Original need alternatives remain source metadata,
not acquired expected effects.

Candidate evidence level is `OBSERVATIONAL_ASSOCIATION`, causal attribution
`CAUSAL_ATTRIBUTION_UNKNOWN`, uncertainty `NOT_ESTIMATED`, applicability
`OBSERVED_SCOPE_ONLY`, review `SINGLE_OBSERVATION_ONLY`, independent occurrence
count `UNKNOWN`. No utility, confidence, selector score, reward, learned goal,
new action or causal law is introduced. Unsupported verified stability need,
global utility, general eligibility and production execution identity are explicit.

## Admission and origin policy

`SOURCE_VERIFIED` and `OBSERVATION_ADMISSIBLE` are distinct stages. Complete
source must retain PRE_VERIFIED, ACTION_OBSERVED, ACTION_LINKED_OUTCOME and
CAUSAL_ATTRIBUTION_UNKNOWN, exact supported fatigue criterion/version/threshold,
original selection and consumed decision, effect processing, application and POST.
Original registered scope/origin must match. `complete` alone is insufficient.

Outcomes:

- `ADMITTED_OBSERVATIONAL_COMPOSITION` → `CANDIDATE_FORMED`, source origin remains
  MODULE_COMPOSITION_OBSERVATION.
- `ADMITTED_OBSERVATIONAL_CONTROLLED` → `CANDIDATE_FORMED`, source origin remains
  CONTROLLED_INTERVENTION_FIXTURE.
- CONTRACT_FIXTURE → `FIXTURE_DIAGNOSTIC_ONLY`, no candidate support.
- GENUINE_NATIVE_OBSERVATION is unsupported by RND-033 and rejected during
  registration. Native modules do not upgrade a composition into spontaneous
  full-runtime behavior.
- Legitimate but partial source → `INCOMPLETE_OBSERVATION`, no candidate.
- Wrong type, copied or foreign source → REJECTED/SOURCE_REJECTED, no promotion.
- Supported-source integrity/cutoff/budget conflict → `TERMINAL_BLOCKED`.

Known accounted OTHER_TONE_PRODUCER entries remain in the candidate and do not
prevent storing an observational association. Unknown/unaccounted producers or
missing lineage prevent admissibility. No exclusive causal attribution is inferred.
Neutral and adverse observations are not rejected because of desirability. No
native adverse outcome is claimed here: adverse classifier coverage is a clearly
labelled controlled structural fixture, rejected as an ingress source.

Fatigue branch v1 is `homeostasis:fatigue:branch`, threshold `.6`. Need PRE and
action PRE remain separate. For action PRE x and measured POST y, raw delta=y−x,
relief=max(0,x−.6)−max(0,y−.6). Classification is RELIEF/NO_RELIEF/WORSENING based
on that deviation relief, without interpreting action names. Decrease entirely
below the branch threshold is not extra branch relief. Raw native floats remain
unrounded; source rounded measurement summaries also survive unchanged. Full
fatigue target `.15` is not the `.6` branch threshold.

## P1/P2 and in-memory readback

| Case | Actual origin | Source → candidate | Admitted interpretation |
|---|---|---|---|
| P1 ordinary reduce_load | MODULE_COMPOSITION_OBSERVATION | fatigue `.64 → .56`, actual selection/execution/processing/application, declared tick34 POST | RELIEF; branch crossed, full target not reached, causality UNKNOWN |
| P2 ordinary preserve_integrity with controlled active thought | CONTROLLED_INTERVENTION_FIXTURE | fatigue `.64 → .64`, actual allowed action/effect/processing/application, declared tick34 POST | NO_RELIEF for fatigue; stability change not promoted to fatigue relief or verified stability need |

Both cases were independently replayed under a new `/tmp` root. Candidate readback
preserved all 37 source fields and exact canonical candidate bytes. Duplicate
admission returned the same candidate identity, leaving one occurrence. In P1,
raw delta is `-.07999999999999996` and relief `.040000000000000036`; source summary
remains `-.08`/`.04`. These floating-point differences are not silently normalized.

`readback(local_candidate_id)` consults only the bounded owner-local ledger.
It returns a fresh frozen candidate object with immutable detached substructure;
foreign IDs, string subclasses or non-string objects are rejected. All issued
outputs, stored candidates and admission headers are rechecked against original
canonical bytes on subsequent boundaries, including terminal calls. Normal writes
raise FrozenInstanceError; bypass mutation using `object.__setattr__`, deletion or
extra fields triggers fail-closed integrity rejection before further use.
A source receipt mutation cannot change the already detached candidate bytes;
it invalidates the owner's further admission/readback/terminal integrity.

Terminal seals admission. Later receipt replay cannot reopen the epoch or create
new support. Readbacks after a healthy seal remain bounded and integrity-checked.
There is no disk store for candidates and no ExpSM persistence adapter. Owner
collection releases local candidates; returned detached values can outlive it as
non-authoritative copies. Missing live source/authority prevents future authorized
readback, rather than treating a detached copy as a credential.

## Occurrence, independence and bounds

Dedup key: `(experiment, arm, original owner, session, memory scope, actual
observer execution occurrence)`, authenticated through original source lineage.
Same key/digest is duplicate; conflicting original source integrity fails terminal.
Two delayed outcomes, two reports, repeated reads or reserialization are not new
occurrences. Equal local decision IDs across owners are not an identity join.
Separate real executions with equal action/effect payload remain distinct scoped
observations, with statistical independence UNKNOWN. A second complete source
capture sharing the earlier need-to-POST interval is rejected from aggregation;
retaining it as an extra independent trial is not supported.

No confidence aggregation, cross-session import, restart trust restoration,
durable replay ledger or autonomous exploration is implemented. Four is an upper
bound, not a promise that all four captures can be admitted under source/budget
constraints. The original RND-033 bound of two Homeostasis calls also remains.

| Resource | Ceiling |
|---|---:|
| Registered source / claimed ingress per authority | 1 / 1 |
| Admission calls (including invalid and duplicates) | 8 |
| Candidates / occurrence reservations | 4 |
| Readback calls | 8 |
| Aggregate uniquely retained encoded candidate/header/result/report bytes | 1 MiB |
| Aggregate retained scalar nodes | 30000 |
| Individual encoded output / terminal | 128 KiB |
| Scalar depth / string length / integer width | 24 / 1024 / 64 bits |
| Authority-bound ingress lifetime | 60 seconds monotonic from registration |
| Original source events / effects / confounder refs / candidate field | 64 / 8 / 16 / 20 |

Source limits are not enlarged. Exact types/raw counts are checked before
normalization. The existing bounded scalar encoder rejects unknown objects,
nonfinite values and oversized tuples/text before user formatting/hash/equality
hooks. Candidate schemas also reject extra attributes rather than ignoring hidden
claimed authority. Output readback shares only already immutable scalar trees and
original canonical bytes; repeated output objects are capped by the readback bound.
No identity entries are evicted to permit replay. Repeated sealed/failed calls do
not reopen issuance. First-failure reserve is tiny, checked without source
serialization and safe even if the failed report itself contains poisoned fields.
Failure reasons intentionally use bounded coarse categories, not arbitrary native
exception text.

## Fault containment and native passivity

Ingress is invoked after native execution; it never wraps/dispatches native action,
selector or producer calls. The driver uses the unchanged RND-033 observe contract;
original delegates/body run outside diagnostic exception catches. The new broad
containment blocks include only registration, source verification, scalar handling
and local candidate operations. Original native errors propagate with their
identity/traceback, and wrapper cleanup remains the original observer's finally.

Permanent parity tests compare actual native committed operations, ticks, complete
production-ID call sequence/counters, handled decisions, cooldowns and guard audit
against observer-off execution. Readback/terminal allocate no production IDs and
emit no native operation. A failed ingress invoked during the unsupported open
capture window remains failed while ordinary source body runs exactly once to
actual fatigue `.56`. Serializer failure causes no native retries. GC checks show
no retained native memory/observer graph via authority/ingress/candidate. No
exception/traceback is retained by the new owner.

## Permanent ingress regressions N1–N30

The N numbering below is the C task numbering. B used different numbers for some
cases; B's persistence/consumer controls are intentionally NOT implemented as
fictional positive integrations.

| N | Permanent case and maximum result |
|---|---|
| 1 | Byte-equal unissued receipt → SOURCE_REJECTED |
| 2 | Foreign actual owner/session → SOURCE_REJECTED |
| 3 | Foreign authoritative memory → TERMINAL_BLOCKED |
| 4 | Fixture/composition relabelled genuine → terminal or registration rejection |
| 5 | Matching local IDs, foreign actual occurrence → no lineage join |
| 6 | Late selected-candidate metadata replacement → integrity failure |
| 7 | Foreign executor-consumed decision packet → no positive source/candidate |
| 8 | Substituted processed effect version → no positive source/candidate |
| 9 | Missing verified need → no admissible observation |
| 10 | Missing POST → INCOMPLETE_OBSERVATION |
| 11 | Unreached horizon → INCOMPLETE_OBSERVATION |
| 12 | Proposed-only → INCOMPLETE_OBSERVATION |
| 13 | Guard-denied → no candidate |
| 14 | Created but unprocessed effect → no candidate |
| 15 | Claimed application from unverified producer → no candidate |
| 16 | Prediction-only state change → no executed association |
| 17 | Unaccounted producer → no complete admission |
| 18 | Duplicate original observation → same candidate ID, no support increase |
| 19 | Two outcome packets from one action → one occurrence |
| 20 | Equal payload from distinct actual executions → distinct scopes, independence UNKNOWN |
| 21 | Receipt replay after terminal → epoch remains sealed |
| 22 | Cross-arm/session source → no promotion |
| 23 | Neutral fatigue observation → NO_RELIEF; tampered positive flag fails |
| 24 | Stability improvement → no fatigue relief transfer |
| 25 | Observational association promoted to causal law → failure |
| 26 | Caller utility/confidence/unknown keywords → no admitted learned utility |
| 27 | Malformed exact scalars/Poison/string subclass → no user hooks |
| 28 | Input/readback/bytes/nodes/depth/lifetime limits → bounded terminal |
| 29 | Terminal/report/candidate/header mutation → integrity failure |
| 30 | Failed-owner re-entry → same first failure, no extra diagnostic work |

Additional tests cover pre-capture-only registration, exact binding copies,
single-ingress ownership/shallow cloning, source pin/method drift, lossless
serialization without authority, detached source mutation, GC, source-terminal
mutation, known confounders, genuine-origin rejection, local readback identity,
extra candidate/source attributes, overlapping horizons, duplicate source events,
stale POST frontier, raw-size before normalization and native exception/passivity.
B N14–18 persistence failures, N20 historical legacy provenance, N21–26 consumer
and learning conditions remain downstream NOT_ATTEMPTED/NOT_ESTABLISHED, not fake
persisted/consumed positives.

## Validation and preservation

Final validation logs, unique test identities, fresh replay outcomes, source hashes
and before/after inventories are in `/tmp/rnd034c-ingress/`; final results are
recorded in `/tmp/rnd034c-ingress/RND-034-C-report.md` after completion of the runs.
Repeated development runs are not added to unique counts.

Final standard unittest results: **67 new unique ingress tests PASS**, and
**1226 existing unique unittest PASS** (the exact accepted 226 RND-033 +1000
baseline identities). Their disjoint union is **1293 unique tests**, executed in
separate invocations. New runs repeated during development are not summed.
The 12 standalone invocations returned **11 PASS** and the expected historical
Substrate FAIL, with exactly the same three runtime import offenders. Fresh
isolated P1/P2 replay, criterion/origin/readback preservation and AST checks pass.

An initial custom baseline launcher lacked a multiprocessing main guard; spawned
children re-entered the entire runner, producing timeouts. That invalid run was
stopped and is not accepted as baseline evidence. The full corrected run used
`PYTHONDONTWRITEBYTECODE=1 python -B -m unittest` and passed all 1226 identities in
218.587 seconds. The final 67 new tests passed in 53.587 seconds. Existing baseline
validation uses its own temporary stores; the C ingress/candidate driver calls no
CREATE/APPLY/draft writer or persistent candidate store. All 640 original repository
files remained byte-identical through those runs.

Baseline HEAD `db9426fbdd162370b3d32cc34ebff6e2747545c9`, branch main, empty
staging; user `.gitignore` diff and ignored/untracked sf4 remain preserved.
Original inventory is 640 files, including 12 Production Memory files and 119
existing `.pyc`. All 640 original files must remain byte-identical; only the three
listed new files are permitted. No commits/tags/remotes. Historical Substrate FAIL
for the imports in native_bounded_delivery.py, native_heart_session.py and
native_session.py remains OPEN; no new runtime import is added.

Remaining blockers: stable production source-export authority, genuine runtime
need/capture provenance, versioned ExpSM representation and independent write
admission/readback/durable replay, criterion-aware ordinary applicability/consumer,
matched native changed-decision/future-outcome evidence and causal identification.
The internal action effect definitions and Homeostasis policy are unchanged.

**Correct result:** a verifiable in-memory regulatory experience candidate formed
from an admitted bounded observation.

**Not established:** persisted acquired knowledge, ordinary future consumption,
more useful action choice, production learning or causal learning.

## RND-034/E — Final limited ingress closure

**RND-034/C — CLOSED (LIMITED ISOLATED TRUSTED REGULATORY INGRESS).**

**RND-034 — OPEN (REGULATORY LEARNING NOT YET ESTABLISHED).**

Basis: **RND-034/D — ACCEPTED FOR LIMITED INGRESS CLOSURE**. Independent D
accepted the declared isolated ingress/candidate/readback boundary without a
blocking finding. This closes that component only; it does not close regulatory
learning or extend the observer's authority.

### Accepted evidence chain

`Verified RND-033 Observation`
`→ Trusted Evidence Ingress`
`→ Admission`
`→ Immutable Regulatory Experience Candidate`
`→ Owner-Local In-Memory Readback`.

Acceptance covers original source provenance and registered issuer/owner/memory,
actual selected/consumed decision and processed-effect/application lineage,
verified need criterion, exact measured PRE/POST, preserved experimental origin,
bounded candidate/occurrence identity, immutable detached representation,
duplicate/replay rejection, causal uncertainty, owner-local readback integrity,
first-failure containment and native execution passivity. Caller-visible copies,
matching IDs or self-consistent hashes are not independent source authority.

P1 retains MODULE_COMPOSITION_OBSERVATION: native fatigue PRE `.64`, ordinary
reduce_load, actual guarded execution/effect processing and fresh same-memory
application, declared tick34 POST `.56`; admitted candidate retains the original
criterion and all 37 source fields. P2 retains CONTROLLED_INTERVENTION_FIXTURE:
ordinary preserve_integrity with controlled active input, fatigue `.64 → .64`;
NO_RELIEF is retained without a global negative action rule or transfer of
stability improvement to fatigue. Both remain observational associations with
CAUSAL_ATTRIBUTION_UNKNOWN and OBSERVED_SCOPE_ONLY applicability. Statistical
independence remains UNKNOWN; full fatigue target `.15` is not the branch `.6`.
Neither case establishes spontaneous full-runtime behavior or exclusive causality.

D independently checked S/A/O/M/D/C source, admission, origin, readback,
occurrence and causal controls; X1–X12 cross-boundary probes; fresh isolated P1/P2;
native pass-through, exception identity/traceback, scalar safety, first failure,
GC and bounds. Writer-entry traps recorded zero writer calls in the ingress
experiment. D also admitted a controlled native adverse observation `.64 → .67`
as WORSENING with unchanged causal uncertainty; this extends the first-pass
fixture-only classifier evidence, not the scope to production learning.

### Accepted validation, not rerun in E

**1293 unique unittest PASS — accepted RND-034/D results, not rerun at closure**
(67 ingress +1226 existing, including 226 RND-033 +1000 earlier baseline).

**11 standalone PASS — accepted RND-034/D results, not rerun at closure**.

Independent probes and preservation PASS are accepted D evidence, not new E runs.
Historical Substrate FAIL remains OPEN for exactly the same three runtime imports;
it is not fixed or reclassified by this closure. Historical C execution results
and its invalid recursive-launcher episode above remain attributed to C; D used
the standard launcher and independently passed all 1293 identities in 258.998s.

The scenario and verifier remain byte-identical to accepted D:

- scenario SHA-256:
  `ddee82d47c345192f234701c59b388e0e4c2965845b1aa110b71a166d240f87d`
- verifier SHA-256:
  `c0ce3be3e09c27b3cb1b6d416ceadf503cfbb00db2222a8b119c2694900246f1`

E checks source hashes, documentation, exact staged/committed paths and original
file/Memory/weight/.pyc preservation; it adds no runtime implementation or test
run. D review: `/tmp/rnd034d-review/RND-034-D-review.md`. E closure evidence:
`/tmp/rnd034e-closure/`.

### Unchanged safety and scientific boundaries

The bridge remains private, source-version-pinned, scenario-only and limited to
trusted exclusively owned synchronous Python dependencies. It is not hostile-owner
authentication or full CLCRuntime parity. Source/memory/authority must remain live
for authorized readback; returned detached copies are not import credentials.
Readback returns immutable data with canonical integrity checks, not cryptographic
immutability against arbitrary Python authority/ledger rewriting. All original
bounds remain: one registered source/claimed ingress, at most 8 admission calls,
4 candidates, 8 readbacks, 1 MiB retained encoding/30000 scalar nodes, 128 KiB
output and 60s lifetime from registration, subject to stricter source limits.
Four is a ceiling, not a guarantee of four independent same-owner observations.

Outside this closure:

- No regulatory experience persistence in production ExpSM, or authoritative
  persistent readback of a new regulatory record.
- No ordinary future consumer of the candidate or need-conditioned learned
  action utility.
- No demonstrated future action-selection change caused by acquired evidence,
  or proven causal effectiveness of the action.
- No independently acquired need–knowledge relation or endogenous epistemic goal.
- No automatic exploration, new execution/write permits or independent actions.

The existing authority grants only the accepted isolated candidate admission;
closure grants no additional permits. Candidate formation is not persisted
learning. In-memory readback is not future consumption. No implementation plan
for the missing capabilities is introduced here.

**RND-034/C — CLOSED (LIMITED ISOLATED TRUSTED REGULATORY INGRESS).**
**RND-034 — OPEN (REGULATORY LEARNING NOT YET ESTABLISHED).**
STOP AFTER CLOSURE. No RND-034/F or RND-035.
