# RND-032 — Native Need-to-Epistemic Grounding Diagnostic

2026-11-15. **RND-032 — CLOSED (LIMITED GROUNDING DIAGNOSTIC).**
Basis: **RND-032/G — ACCEPTED FOR LIMITED CLOSURE**. Final local closure: RND-032/H.

D corrected seven C findings. E independently found P2-8 (application freshness)
and P2-9 (scope-overflow passivity). F corrects those two boundaries; the current
F contract and independently accepted G validation supersede the historical D details below. Native
regulatory criteria and native epistemic questions remain separate; no genuine
need-derived epistemic goal is established. Only the three existing RND-032 files
are included in the local closure commit. No RND-033 work.

## Checkpoint, history and scope

Branch main; HEAD `a1dd0ec66f59c61207966806aa13b052b751add0`.
RND-021–031 remain CLOSED. Local AGENTS.md, the complete A audit/chat report, B
implementation/documentation and the C findings/reproducers were reviewed.

A: PARTIAL GROUNDING — ISOLATED EXPERIMENT ONLY. A actually reran 377 tests,
not the complete accepted baseline. B: LIMITED GROUNDING DIAGNOSTIC, 74 targeted
plus 801 existing unique unittest PASS; eight scoring checks separately. C reran
all 875 identities successfully, but independent probes established seven P2.
Passing those old tests alone did not establish correctness.

D baseline inventory: 637 files / 60 directories, including the three untracked
RND-032 files; empty staging; user .gitignore is the only tracked diff. Exact
pre-edit file/index hashes and source snapshots are under
`/tmp/rnd032d-k06dqpd8/baseline.json` and `red-source/`. All original 634 files
remain protected. The only authorized correction paths are:

- scenarios/native_need_epistemic_grounding.py
- tools/verify_native_need_epistemic_grounding.py
- docs/RND-032_native_need_epistemic_grounding.md

No production/CLOSED component, weights, schema, memory policy, Homeostasis,
ToneState, EvaluationField, native Heart, DAR, selector or ExpSM is changed.

## Architecture and feasibility retained

Two separate execution paths remain:

1. CLCRuntime modules: ToneState -> Homeostasis -> ActiveContextField ->
   ActionProposer -> ordinary selector. EvaluationSignal -> EvaluationField ->
   value targets -> mechanism candidates -> value feedback is a connected but
   distinct value pathway in that runtime.
2. Native Heart: delivery -> retrieval -> activate_native -> select_native ->
   guarded physical action -> actual T+1 -> RND-029 assessment -> RND-030 questions.
   RND-031 independently registers external experimental goals.

There is no verified shared need/selection lineage, no proved homeostatic blocker
and no contract establishing the effect of question completion on native need
restoration. Combining captures in one diagnostic ledger proves coexistence only.
Equal ticks, labels, session labels or context bytes cannot supply the missing
relation. Genuine composition need + genuine MIXED unknown stays UNLINKED_SCOPE.

The owner never registers a RND-031 goal, emits executable preference, issues a
permit, selects an action or invokes recovery/CREATE/APPLY. Existing standalone
training, feedback and S7 are separately owned, explicitly authorized closed
experimental driver operations confined to /tmp.

## C findings and D correction contracts

| ID | C root cause | D correction |
|---|---|---|
| P2-1 | terminal returned a shared report without checking saved content | Private owner-bound terminal record revalidates exact issued object AND retained canonical bytes. Corruption gives a safe bounded failure. |
| P2-2 | fixture linkage compared only session label | Full owner/capture UUID/source fingerprint/namespace/full scope binding is shared only by need/questions issued from one actual fixture capture. |
| P2-3 | candidate gate checked relation but not referenced blocker | Candidate additionally requires exact verified blocker, need/question/scope binding, complete alternatives, compatible constraints and incomplete question. |
| P2-4 | returned tone target treated as observed state change | PRE is CORRECTION_PROPOSED; an independent passive application capture issues a separate correction receipt. |
| P2-5 | gap==0 overwrote UNKNOWN with CONTRADICTED | Separate question_status COMPLETED/UNRESOLVED/UNKNOWN. Completion never manufactures contradictory relation evidence. |
| P2-6 | failure check preceded switching to external need_owner | Final owner is selected and checked before RND-032 projection/normalization/capture. Failed entrypoints do no further diagnostic work. |
| P2-7 | matching tone value implied complete producer history | Criterion applicability is separate from independently captured producer/application provenance and history completeness. |

### Terminal integrity and first failure

GroundingOwner retains the exact issued report plus immutable bounded canonical
bytes and owner identity in a private terminal record. The public reports tuple
and returned dataclass are not trusted sources of original content. terminal()
checks membership, exact scalar preflight and original payload before returning
success. Copies, missing fields, coordinated multi-field substitutions and nested
payload replacement fail. No normalization, arbitrary formatting/hash/equality or
custom conversion is used to reject malformed fields.

Frozen dataclasses alone are not the security boundary: object.__setattr__
corruption is explicitly tested. A successful fixture report cannot become a
trusted genuine-origin report by modifying its caller-visible object.

Failure is itself caller-visible. The fixed tiny failure payload has an independent
exact-built-in shape check, independent of a failed serializer/digest/constructor.
A corrupted failure object is replaced with a safe reserve; repeated returns of
that safe reserve preserve first-failure identity. No exception/traceback is kept.
This is in-process evidence integrity, not hostile-owner authentication.

### Full fixture provenance and blocker gate

NeedReceipt, QuestionReceipt and FixtureEvidence carry source_binding:

    diagnostic owner / capture UUID / source fingerprint / namespace / full scope

Need and questions from one fixture_capture share this binding. A second capture,
even with byte-equal data, the same labels and the same session string, is a
separate authoritative source. D intentionally does not infer cross-capture
fixture lineage. A full independently justified lineage adapter would be a future
contract. RND-029/030 interfaces are unchanged.

FixtureEvidence requires exact issued objects, unchanged payloads, full binding,
correct question/snapshot/completion/effect, and ordered need -> question -> proof.
A genuine or controlled/module receipt cannot be substituted into the fixture
contract. Need/source versions and thresholds remain developer-defined.

BlockerReceipt remains one conservative common blocker per need. It is VERIFIED
only if every represented question has its own matching proof in the same full
fixture binding, all constraints are known/compatible, the need is verified,
alternatives are complete, questions remain incomplete and no competing verified
need requires an unsupported comparison. One eligible question cannot verify a
partially unverified common blocker. Q1 allowed + Q2 denied gives no candidate.

CandidateGoal checks both relation and referenced blocker eligibility, exact need,
question and scope, completeness and temporal/source classification. The only
positive capability is still CANDIDATE_CONTRACT_FIXTURE_GOAL, origin
CONTRACT_FIXTURE, authority=none. Native goal_status remains explicitly
NO_VERIFIED_NEED_DERIVED_GOAL.

The finite fixture model FIXTURE_SUPPORT_GATED_RESTORATION_V1 stipulates one
fatigue criterion >.6, known corrective delta, no alternative restoration, and
admission conditioned on one exact support-completion predicate. The validator
checks this synthetic rule and bindings. It is L0 consistency evidence, not causal
proof that acquiring knowledge benefits native homeostasis.

### Proposed, applied and observed correction

The actual HomeostasisModule return authenticates a proposed operation, not its
application. PRE NeedReceipt.alternatives therefore records CORRECTION_PROPOSED
(or a proposed component with NET_RESTORATION_UNVERIFIED). It is never rewritten
after later application. Discarding the operation leaves tension .8 and creates
no observed correction receipt.

The observer also passively wraps the actual ContextMemory.add_event instance.
Application is recognized only for the exact weakly retained operation object
whose full original detached payload and PRE were captured in this adapter scope.
The native application delegates exactly once OUTSIDE the diagnostic catch.
Copies, another memory/session, changed operations and missing PRE cannot supply
an observed effect. Changed operation evidence is rejected without preventing or
replacing the ordinary native application.

After actual commit, the adapter binds the actual stored event and memory identity.
It publishes a separate immutable CorrectionReceipt:

- CORRECTION_APPLIED_UNCONFIRMED: actual application binding exists, but optional
  POST-state reading is unavailable. No state decrease is fabricated.
- CORRECTION_EFFECT_OBSERVED: actual PRE and POST, exact operation/stored-event
  application lineage and current ToneState identity agree.

Malformed or foreign available POST data is rejected; it is not downgraded into a
credible alternative observation. Correction receipts are membership/payload
validated again before being included in a report.

Changes record criterion, measured before/after and threshold_met. Tension
.8 -> .76 is partial relief; threshold .5 remains unmet. need_fully_resolved is
NOT_ESTABLISHED and additional_knowledge_unnecessary is UNKNOWN. Even a measured
threshold crossing does not establish global homeostatic satisfaction or causal
uselessness of additional knowledge. Known corrective mechanism, proposal,
authorization, application, measured change and complete restoration are distinct.
Application outside the active capture context has no application receipt.

### Criterion versus producer provenance

Supported native criteria remain fatigue >.6 and tension >.5 without recent strong
risk. Actual pressure patterns and the combined tension delta from fatigue,
integrity pressure and relief are checked against the real module return.

NeedReceipt adds criterion_status, producer_status and source_binding. A valid
scalar state can satisfy CRITERION_MET while status remains NEED_UNVERIFIED,
origin UNKNOWN_PRODUCER_OBSERVATION and complete=False. Bare caller tone events,
producer-name labels and unobserved actual module returns cannot authenticate the
producer path. Controlled interventions retain CONTROLLED_INTERVENTION_FIXTURE,
never spontaneous/genuine origin or assumed complete native history.

observe_tone_producer initially supports NeuromodulationModule.run composition.
It observes actual PRE/returned operation and actual ContextMemory commit. The
original native calls remain outside diagnostic catches. ProducerReceipt is
bounded/detached; actual stored-event identities are weak references. The owner
checks original operation bytes, commit/event identity, local tick, default-state
genesis, ordered contiguous before/after chain, complete retained event membership
and agreement with the actual homeostasis input state. Subsequent captured actual
homeostasis commits can extend that chain. Lost history stays incomplete; changed
captured source bytes/IDs are integrity failures.

Module composition still reproduces 32 native updates: fatigue 0 -> .64 followed
by real load pressure. With captured complete producer/application history this is
MODULE_COMPOSITION_OBSERVATION / VERIFIED_PRODUCER_HISTORY. It is not a full
physical-world autonomous experiment. The known reduce_load handler defines
fatigue -.08/tension -.05, but its present admissibility is not established here.

Curiosity is not used as a need for knowledge. EvaluationField template need and
priority are not homeostatic deficits. ValueReceipt keeps NEED_UNVERIFIED and
classifies actual signals developer-defined plus state-derived/outcome-derived.
The tone-harm template .55/.65 decays to .506/.598 without creating a goal.
Feedback-updated mechanism scores remain a separate existing learning path; B/D
never promotes them to learned epistemic goal criteria.

### Completion and temporal scope

RND-029/030 canonical question identity, separate snapshot identity, source
assessment, completion predicate, constraints and occurrence semantics are retained.
No question kind or completion predicate changed. Supported representations remain
MISSING_ASSOCIATION, SUPPORT_CONFIRMATION and DISAGREEMENT_VERIFICATION, subject
to their existing native contracts; all three have labelled fixture coverage.

Question completion is a fact independent of relation evidence. gap 0 plus absent
need gives UNKNOWN/NEED_UNVERIFIED; gap 0 plus unlinked scope stays UNKNOWN/
UNLINKED_SCOPE. A verified fixture relation may remain VERIFIED while its question
is COMPLETED, but cannot create a candidate to acquire already completed evidence.
No native contradictory-relation contract is available. D consequently never
emits CONTRADICTED without such a contract; an unsupported negative label is not
counterevidence. Future introduction of negative evidence requires its own exact
hypothesis/scope/temporal contract.

T_need, T_unknown, T_relation, T_goal, T_action, T_outcome and T_feedback remain
separate. Local ticks are not global time. Receipt order is capture order, not
proof that a goal preceded physical events. Native T_goal is NOT_FORMED. PRE
receipts/reports remain historical and immutable relative to retained snapshots;
POST cannot retroactively explain actions or supply missing PRE capture.

## Permanent regression coverage and previous expectations

The 74 B test identities remain. Five old test bodies change expectations while
retaining their original stimuli:

1. Completed target without relation proof: CONTRADICTED -> UNKNOWN, separately
   question_status=COMPLETED.
2. Multiple needs using proofs from other captures: early bounded provenance
   rejection, replacing the later NEEDS_NOT_COMPARABLE expectation.
3. Declared conflicting needs using cross-capture proofs: early bounded rejection,
   replacing the later conflict reason. Independent conflict abstention stays tested.
4. Manual state without producer provenance: preserve CRITERION_MET with unknown
   producer/incomplete source, replacing blanket diagnostic failure/no receipts.
5. Tension return: PRE alternative is CORRECTION_PROPOSED; actual application is
   checked separately as CORRECTION_EFFECT_OBSERVED.

All other original test method bodies remain unchanged. Added 82 unique identities
exercise T/S/B/H/R/O/P matrices, combined X1–X12 (some shared with the existing
negative matrix), native parity, terminal/scalar corruption, weakref release,
producer/application exceptions and persistent serializer failure.

## Red-before / green-after

All seven C violations were rerun BEFORE editing using the actual C scripts and
the saved original red-source. Results: red-terminal-probe.json,
red-scope-probe.json and red-probes.json under /tmp/rnd032d-k06dqpd8.

Green adaptations preserve fault stimuli and change only observation/assertions
for newly bounded/unknown outcomes. green-probes.py/json confirms:

- altered terminal report -> GROUNDING_BLOCKED, no native goal;
- different arm/namespace capture -> rejected fixture proof;
- verified relation + BLOCKER_UNVERIFIED -> zero candidates;
- discarded correction: actual .8, proposed .76, zero observed receipts;
- actually applied correction: .76 with independent effect receipt, PRE unchanged;
- completed question + unverified need -> UNKNOWN, separately COMPLETED;
- failed owner: ledger 0 -> 0, sources 0 -> 0, same first failure and native parity;
- bare caller source: CRITERION_MET, UNKNOWN producer, complete=False;
- actual observed composition producer: .64, verified history, complete=True.

Temporary probes/repeated runs are not included in unique unittest counts.

## S0–S8 and authority

| S | D result / limit |
|---|---|
| S0 | Existing ordinary native baseline; RND-029 capture is shared in parity arms. |
| S1 | Actual actions/T+1, HIT/MISS, persisted semantics, ticks/resources and production-ID order remain equal; independent complete native stop states are valid. Producer/composition state, operation and ID parity is also checked. |
| S2 | No verified need -> no native-derived goal. |
| S3 | Proposed vs applied/unconfirmed vs observed correction separated; partial relief is not complete restoration or epistemic necessity. |
| S4 | Verified producer-derived composition need + genuine MIXED questions -> UNLINKED_SCOPE. Terminal report integrity remains checked. |
| S5 | Controlled state intervention remains explicit; it does not acquire native origin. |
| S6 | No arbitrary utility/winner for multiple/conflicting needs; shared questions/support occurrences are not doubled. |
| S7 | Separately authorized RND-028 R2 performs one physical action/T+1, support 1, no CREATE; historical need/source/terminal snapshots and PRE remain unchanged. No shared homeostatic POST lineage is invented. |
| S8 | All 801 closed tests pass; originals and closed contracts remain unchanged. |

No genuine positive native-derived goal is created. Native positive-candidate or
shared homeostatic POST fault coverage cannot be claimed for absent contracts.
Fixture constructor faults and actual supported native capture/report faults are
covered separately. No diagnostics authorize, trigger or retry recovery.

## Bounds and fault containment

Per report: <=4 needs/blockers, <=4 questions, <=16 relations/proofs, <=4 source
assessment packets, <=6 declared conflict pairs, <=32 evidence refs. Graphs are
unsupported (0 edges, below ceiling 12). Correction receipts are <=4 per report.
Producer/commit capture is bounded by the same <=64 event ledger; no unbounded
monitoring is introduced. Weak memory scopes <=4; weak pending producers/operations
and commit bindings <=64, with <=1 MiB total encoded retained payload accounting.

Input <=1 MiB; report <=128 KiB; <=30000 scalar nodes; depth <=24. These are the
strict applicable downstream limits, not new CPU deadlines. IDs/contracts/text
and native container projections retain exact scalar/finite/bounded validation.
Raw counts are checked before deduplication/downstream normalization. Overflow
returns no partial positive grounding.

Failed owners short-circuit fixture/evaluation/native adapters before new work.
Final owner selection precedes RND-032 projection/capture. Independent upstream
RND-029 capture may still run; it is not continued work by the failed RND-032 owner.

Temporary wrappers restore prior instance/class methods in finally and retain no
native graph after exit. Owner holds only detached payloads and weak native identity
bindings; no callbacks, live exceptions/tracebacks, sessions/worlds or modules.
Native producer/application/selector/coordinator/world/writer exceptions preserve
identity and traceback. Diagnostic faults remain bounded and do not cancel the
ordinary native trajectory. Invalid custom str/repr/format/hash/eq counters stay
zero before rejection and unsafe normalization is not invoked.

## D validation and preservation (historical; F results below)

Updated targeted verifier: **156 unique unittest PASS** (74 retained +82 new).
Existing closed regressions actually rerun: **801 unique unittest PASS**.
Combined unique identities: **957**. Eight scoring/selection checks PASS separately.
Repeated runs and independent temporary probes are excluded from these totals.
Fresh isolated verifier/standalone, independent green probes, syntax/whitespace,
bounds/GC/exception, producer/application parity and native semantic/resource/tick/
production-ID parity are checked. Evidence is exclusively /tmp/rnd032d-k06dqpd8.

A multi-copy regression attempt hit the temporary disk quota before completion.
Only current-run disposable copies were removed; source snapshots, C reproducers,
logs and JSON results were preserved. Remaining suites use one disposable checkout
at a time. Interrupted/incomplete runs are not counted as PASS or added twice.

All Python invocations use PYTHONDONTWRITEBYTECODE=1 python -B. All writable native
fixtures and validation outputs are isolated /tmp. No commits, tags or remotes.

Final preservation compares exact pre/post hashes, directory inventory, Git status
and index hash. Original 634 files, all 12 Production Memory files, weights,
Stage 1/2, closed RND-021–031, 119 .pyc, user .gitignore and sf4.py remain unchanged.
Only the three authorized RND-032 files differ among 637 files /60 directories.
main/expected HEAD and empty staging remain. sf4.py is ignored/untracked, SHA-256:
`0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975`.

Historical Substrate FAIL remains OPEN solely on clc.patterns imports in
native_bounded_delivery.py, native_heart_session.py and native_session.py. No new
violator is introduced or historical violation corrected here.

## Scientific limits and stop

L0 rules/thresholds/templates/fixture contract remain developer-defined. L1 native
regulatory criterion and observed module history are distinct. L2 genuine verified
need-to-question relation remains absent; L3 learned goal criteria remain absent.
Association/reliability and mechanism-value learning do not establish learned
need-derived epistemic motivation.

No spontaneous epistemic motivation, causal knowledge benefit, global usefulness,
expected information gain, autonomous exploration, optimality, hostile-owner
security or concurrent/distributed snapshot isolation is claimed. There is no
continuous need-validity monitor, general cross-runtime lineage adapter or universal
comparison of needs. Native internal need != verified need for information.
Completion != contradictory relation evidence. Partial correction != complete
restoration. CandidateGoal != authorization.

**Historical D/F checkpoint: READY FOR TARGETED REVIEW; OPEN FOR ARCHITECTURE REVIEW.
Superseded by the accepted G review and final H limited closure below.**


## RND-032/F — Fresh target application and passive scope exhaustion

**Historical F checkpoint: READY FOR TARGETED REVIEW; OPEN FOR ARCHITECTURE REVIEW.
Superseded by G acceptance and H limited closure below.**

### Preflight and independently rerun red-before

Local AGENTS.md, the actual observer/setup/application contracts, ContextMemory
add_event, the complete E findings and prior corrections were reviewed before
editing. Baseline is main/expected HEAD, 637 files /60 directories, empty staging,
three RND-032 untracked paths and the unchanged user .gitignore tracked diff.
SHA-256 for every file and the Git index are saved in
`/tmp/rnd032f-x0ly3pog/baseline.json`; original source is `pre-F/`.

Actual E scripts were executed against that isolated pre-F source:

- new-probes.py: both fifth scopes raise memory_scope_budget, skip native body,
  leave owner healthy/NOT_EVALUATED; stale matching event yields APPLIED despite
  events 1 -> 1 and actual tension .8.
- foreign-commit.py: the real ContextMemory.add_event bound to another memory
  changes foreign state to .76, leaves target .8, and falsely confirms target
  application from its old matching event.

Results are red-new-probes.json and red-foreign-commit.json. Green runs execute
those SAME E scripts and fault stimuli against current source; no stimulus changes
or production checkout edits are used for red-before.

### P2-8 root cause and fresh application contract

The D checker inspected only the last matching serialized event, without capturing
the target event frontier before application. A stale target event could therefore
stand in for a new commit, especially when optional POST reading was unavailable.

Before delegating the actual application, F creates a private ephemeral
_ApplicationFrontier. It binds:

- owner identity, actual target memory weak identity and exact registered memory scope;
- identity of the target event collection;
- every existing event's weak identity and independent detached canonical payload;
- actual captured operation weak identity and original canonical payload;
- application phase and a fresh diagnostic attempt UUID.

Raw event count is checked before projection: at most 63 prior events, allowing
one new event within the existing 64-event supported history bound. Combined
frontier payload uses the existing strict scalar/depth/byte budget. The witness
holds the collection only for the duration of this synchronous call and is never
stored in owner/report state.

After the unchanged application delegate returns, confirmation requires:

1. The same target memory, collection, scope, owner, actual operation and attempt.
2. Exactly one new event under the current append-only ContextMemory.add_event
   contract. Counts alone do not establish provenance.
3. All previous event identities and canonical contents remain unchanged.
4. The new event is a new object, not a reused prefix member or the input operation.
5. Its canonical fields match the original actual-return operation.
6. Its native ToneState object is the exact object carried by that operation;
   byte-equal independently produced foreign ToneState is insufficient. The
   existing native add_event preserves this identity while cloning the operation.

The same checker protects homeostatic correction and tone-producer commits. Native
calls still delegate once outside diagnostic catches. Callback return values are
not commit evidence. No direct replacement call, retry, forced target application
or repair of a foreign callback is introduced.

CorrectionReceipt.application adds detached application_attempt and event_frontier
metadata. These are diagnostic identities, never production ID allocations.
Original PRE remains unchanged. A genuine new .8 -> .76 target commit gives
CORRECTION_EFFECT_OBSERVED and partial relief, with threshold .5 still unmet.

CORRECTION_APPLIED_UNCONFIRMED now requires the verified fresh target event above;
it is available only when optional POST reading is unavailable. Without fresh
target evidence there is no applied receipt. Available malformed, foreign or
mismatched POST still gives bounded rejection. RESTORATION_COMPLETED is not added:
threshold facts remain separate, need_fully_resolved stays NOT_ESTABLISHED, and
additional_knowledge_unnecessary stays UNKNOWN.

The initial adapter supports bounded projectable event prefixes and serialized
append-only memory application. Collection replacement, prefix mutation, multiple
new events, unsupported prefix data or opaque/unverifiable lineage abstain/fail
rather than generating positive evidence. This is not hostile callback/owner
security, atomic transaction proof or a universal causal model. It does not prove
global tick monotonicity, exclusive causation or need for information.

### P2-9 root cause and passive setup failure

Scope allocation used to raise before the generator's yield and outside diagnostic
containment. A fifth valid memory therefore prevented the caller's native body
from running without recording a failure.

Both observers now separate diagnostic setup from execution. Setup validates types,
reserves the bounded memory scope and reads existing delegates/IDs inside a narrow
handler. memory_scope_budget maps to a prevalidated GROUNDING_BLOCKED reserve with
reason diagnostic_resource_exhausted. It issues no scope, source or receipt and
allocates no production IDs. Other setup faults give the existing bounded failure.

The exception handler ends BEFORE yielding. On failure there is exactly one
pass-through yield with no instrumentation. Native body executes once, ordinary
memory changes persist, and native exceptions propagate with original identity,
traceback and no artificial diagnostic exception context. There is no catch around
the native body and no fallback retry of it.

Observer installation also has narrow containment with restoration of partially
installed methods. Normal cleanup restores existing instance methods in finally.
Only ephemeral local bindings hold native dependencies while the context is active.
Diagnostic setup errors are collectible before the native body begins.

Resource failure has its own immutable trusted canonical reserve. It preserves the
same first-failure identity across later failures/terminal accesses; corruption of
its caller-visible object yields a safe same-classification reserve, not positive
resurrection. A failed owner passes through later native operations but performs
no projection, normalization, registration or ledger/source mutation. Existing
confirmed historical receipts remain unchanged.

### Permanent A/B/C regressions and retained D coverage

F adds 43 unique targeted test identities. All 156 previous test method AST bodies
remain unchanged; no old expectation or negative stimulus is removed/relaxed.

Coverage includes A1–A12: original stale/no-op and foreign-bound-method cases,
real fresh target commit, wrong payload, byte-equal foreign operation/native state
identity, state change without event, fresh event without actual relief, partial
relief, detached corruption and independent attempt identities. Prefix-object
replacement and event-collection replacement are explicitly rejected.

B1–B12 cover four valid scopes and both fifth observers, one body call, no further
owner work, stable resource failure, native RuntimeError/KeyboardInterrupt identity
and traceback, actual preserved native changes, no extra production IDs and
preserved prior receipts. Additional cases check partial installation cleanup,
diagnostic exception GC before body and tampering of the new resource reserve.

C1–C12 combine scope exhaustion with stale/foreign commits, already failed owner
with real correction, a genuine commit followed by diagnostic failure, identical
payloads in distinct memory scopes, verified fatigue .64, bare caller provenance,
completed questions, fixture terminal tampering, cross-arm/genuine questions,
native exceptions and repeated terminal reads. Genuine MIXED parity is independently
compared with an exhausted need_owner; its ledger/sources stay unchanged.

All prior seven correction boundaries remain: terminal integrity, full fixture
binding, verified blocker gating, proposed/applied/observed separation, completion
independence, failed-owner terminality and producer completeness.

### Green-after and S0–S8

The original E scripts now report:

- stale target: events 1 -> 1, target tension .8, no correction receipt; owner blocked;
- foreign application: target .8, foreign .76, target event still old, no target
  correction receipt; the original foreign native effect is preserved;
- fifth homeostasis: no Invalid escapes, native body entered once, only native
  tone/homeostasis/op IDs are allocated, terminal GROUNDING_BLOCKED;
- fifth tone producer: same pass-through guarantee, one native tone/op allocation.

A1/A3 preserve the original independent fault setup. Both old and new results are
retained under /tmp/rnd032f-x0ly3pog. Verified application identity/provenance
claims refer only to the controlled intervention or module-composition category;
none is promoted to spontaneous native motivation.

S0/S1 retain native action/T+1/feedback/persisted-semantic/tick/resource/production-ID
parity, including exhausted diagnostic owner. S2 remains no verified need/no goal.
S3 now requires fresh application and keeps partial relief distinct. S4 keeps
verified composition need + genuine question UNLINKED_SCOPE. S5 stays controlled;
S6 has no universal utility/winner; S7 separately authorizes actual action/T+1 and
preserves PRE; S8 retains closed components and the historical Substrate boundary.

### F validation, preservation and limits

Updated targeted verifier: **199 unique unittest PASS** (156 retained +43 new).
Existing RND-021–031 suites actually rerun: **801 unique unittest PASS**.
Combined: **1000 unique unittest identities**. Eight scoring/selection checks PASS
separately. Repeated/fresh runs and temporary probes are not added to this count.

Fresh isolated verifier/standalone, original independent red/green reproducers,
syntax/whitespace, GC/first-failure/scalars/bounds/native exception safety and full
ordinary semantic/resource/tick/production-ID parity are verified. Evidence stays
exclusively under /tmp/rnd032f-x0ly3pog. All Python launches use
PYTHONDONTWRITEBYTECODE=1 python -B. Regression copies are sequential/disposable.

No ceilings increase: needs/blockers/questions <=4, relations <=16, assessment
sources <=4, conflict pairs <=6, evidence refs <=32, graph edges 0 (unsupported),
ledger <=64, input/encoded retained payload <=1 MiB, output <=128 KiB, <=30000 scalar
nodes and depth <=24. Private frontier refs/snapshots are bounded by the event
limit, remain call-local and are released after validation/native exceptions.

Final comparison retains 637 files /60 directories; only the three RND-032 contents
differ. Original 634 files, 12 Production Memory files, weights, Stage 1/2,
RND-021–031, ContextMemory, Homeostasis/ToneState/EvaluationField, Heart/DAR/selector/
ExpSM, 119 .pyc, user .gitignore and ignored/untracked sf4.py remain unchanged.
main/HEAD/index/empty staging are preserved. sf4 full SHA-256 remains
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
Historical Substrate FAIL remains OPEN on the same three runtime imports, with
zero new violators.

No genuine need-derived epistemic goal, learned epistemic criterion, causal
knowledge benefit, global usefulness, automatic permits/recovery/exploration or
RND-031 integration is introduced. There remains no verified cross-runtime
need–question restoration relation. Frontier evidence is bounded serialized native
application evidence; it is not hostile-owner authentication, concurrent snapshot
isolation, physical-clock proof, complete restoration or epistemic necessity.

**Historical D/F checkpoint: READY FOR TARGETED REVIEW; OPEN FOR ARCHITECTURE REVIEW.
Superseded by the accepted G review and final H limited closure below.**


## RND-032/H — Final limited closure after independent G acceptance

**RND-032 — CLOSED (LIMITED GROUNDING DIAGNOSTIC).**
Basis: **RND-032/G — ACCEPTED FOR LIMITED CLOSURE**.
CLOSED means completion and acceptance of the limited diagnostic experiment,
not proof of endogenous epistemic motivation. Historical negative cases, review
findings and scientific limitations above remain applicable.

The accepted mechanism is a bounded passive diagnostic of the possible chain
native operational state -> internal regulatory need -> operational blocker ->
grounded information question -> verified need-question relation. It implements
detached NeedReceipt and BlockerReceipt, canonical question binding,
NeedTargetRelation, a trusted owner and finite ledger, source/temporal provenance,
separate proposed/applied/observed correction evidence, fixture-only CandidateGoal
and bounded terminal failure. The full genuine native need-to-epistemic goal chain
is NOT established.

### Accepted observations and evidence categories

| Category | Permitted claim and boundary |
|---|---|
| GENUINE_NATIVE_OBSERVATION | MIXED HIT/MISS/MISS/HIT -> actual no-selection and canonical RND-029/030 questions; no verified homeostatic need-question lineage. |
| MODULE_COMPOSITION_OBSERVATION | Captured fatigue 0 -> .64, native load pressure and complete source/producer chain within the observed scope. Thresholds are developer-defined; global native clock monotonicity and information necessity are not established. |
| CONTROLLED_INTERVENTION_FIXTURE | Tension PRE .8, proposed .76, verified fresh target commit, authoritative POST .76 and CORRECTION_EFFECT_OBSERVED. This is partial relief; .76 remains above threshold .5. Full restoration and lack of need for further knowledge are not proved. |
| CONTRACT_FIXTURE | CandidateGoal requires verified fixture scope, blocker and relation. It stays CANDIDATE_CONTRACT_FIXTURE_GOAL, authority=none; no native goal, automatic RND-031 registration or action follows. |

These categories are not interchangeable. High EvaluationField need/priority or
curiosity does not establish epistemic motivation or learned goal criteria.
Combining genuine questions and the observed module-composition need remains
UNKNOWN/UNLINKED_SCOPE: no common CLCRuntime/Native Heart lineage or demonstrated
knowledge-to-restoration relation exists. Synthetic relation is not native relation;
completed question is not negative relation evidence; application evidence is not
causal evidence of knowledge benefit.

### Nine independently accepted corrections

| Finding | Accepted boundary |
|---|---|
| P2-1 | Terminal validation uses retained issued identity and original canonical payload; same-object tampering cannot promote a fixture to a genuine goal. |
| P2-2 | Full owner/arm/namespace/capture/source bindings replace session-label coincidence. |
| P2-3 | A verified relation is insufficient without the verified corresponding scoped blocker. |
| P2-4 | Proposed operation, fresh application, observed effect and verified need resolution remain distinct; a return is not execution evidence. |
| P2-5 | Completion does not manufacture CONTRADICTED from UNKNOWN; relation counterevidence would need its own contract. |
| P2-6 | Failed owner performs no further projection, capture, normalization or ledger mutation; first failure remains stable. |
| P2-7 | Criterion applicability to bare caller state does not authenticate producer history; provenance remains unknown/incomplete. |
| P2-8 | Application requires a fresh stored event in the exact target memory bound to the current operation. Stale events 1 -> 1 with target .8 and foreign commit with target .8/foreign .76 give no target application confirmation. |
| P2-9 | Scope overflow gives bounded GROUNDING_BLOCKED, one native body execution, no further owner work and preserved native state/exceptions/traceback. |

### Accepted validation; no closure rerun

**1000 unique unittest PASS — accepted RND-032/G results; not rerun at closure**
(199 targeted + 801 existing).
**8 scoring checks PASS — accepted RND-032/G results; not rerun at closure**.

G independently accepted A1–A14 freshness, B1–B14 overflow, C1–C12 combined probes,
the previous seven P2 regressions, valid fixture-only positive contract, S0–S8,
actual pre-F red-before/current-source green-after and fresh isolated verifier/
standalone. GC release, first-failure, scalar conversion safety, bounds, native
exception identity/traceback, production-ID/resource/tick parity and exact Git/
Production Memory preservation were accepted. G evidence is retained under
/tmp/rnd032g-jfxse6pf; repeated probes are not added to unique unittest counts.

S0 ordinary baseline; S1 passive observation including overflow; S2 no verified
need/no goal; S3 correction evidence separation; S4 UNKNOWN/UNLINKED relation;
S5 explicitly controlled intervention; S6 conflicts without arbitrary utility;
S7 separately authorized actual action/T+1 with immutable PRE and no retrospective
goal justification; S8 CLOSED RND-021–031 regression/preservation all remain accepted.
Native physical actions, actual T+1, feedback, ticks, resources, production-ID
call-order, persisted semantics and terminal validity retain parity; diagnostic
exceptions are contained. Passive means no influence on production execution,
not zero computational cost.

H verifies byte identity against the accepted G inventory before documentation
changes, before staging/commit and after commit. Accepted Python sources remain:

- scenarios/native_need_epistemic_grounding.py: 60978 bytes;
  SHA-256 9ed13dc8bc218e318868e8cdc1852198ce7e2e59022e49c7ec218e910a61a472.
- tools/verify_native_need_epistemic_grounding.py: 92378 bytes;
  SHA-256 3d4eab7df42dbfc437f3b4ce1e6164779cfe65bcadf52b7ab8031526329d2773.

Only this documentation changes during H; both accepted Python files are included
unchanged in the single local closure commit. Original 634 files, 12 Production
Memory files, weights, Stage 1/2, CLOSED components, 119 baseline .pyc, user
.gitignore and ignored/untracked sf4.py remain protected. The corrected expected
sf4.py SHA-256 is
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
The initial H attempt stopped without checkout/index changes because the supplied
expected hash contained a typo; user correction permits this closure to resume.
Historical Substrate FAIL stays OPEN solely on the same three runtime imports;
no production source changes or new violations are introduced.

### Final trust and scientific boundary

Guarantees apply in **trusted serialized append-only memory scope**. They do not
establish hostile-owner authentication, concurrent/distributed snapshot isolation,
a universal monotonic clock, spontaneous epistemic motivation, learned
goal-generation criteria, verified causal knowledge benefit, expected information
gain, global epistemic utility, optimal experiment selection, autonomous exploration,
independent authorization or production integration of need-derived goals.

**Internal operational need != verified need for information.**
**Known state correction != proven benefit of acquiring knowledge.**
**Fixture CandidateGoal != endogenous native goal.**

This work establishes diagnostic contracts and their boundaries. No genuine
native-derived CandidateGoal is established. No automatic permits, recovery,
CREATE/APPLY, action override or RND-031 goal registration is introduced.

**RND-032 — CLOSED (LIMITED GROUNDING DIAGNOSTIC). STOP AFTER CLOSURE.**
No tags, push, remote operations or RND-033.
