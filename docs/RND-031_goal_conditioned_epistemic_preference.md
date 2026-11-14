# RND-031 — Goal-Conditioned Epistemic Preference

2026-11-14. **RND-031 — CLOSED.**

Closure basis: **RND-031/G — ACCEPTED FOR CLOSURE**. RND-031/H records final
closure of the limited experimental capability described here. Historical A–F
status statements below describe their checkpoints, not the current status.

Verdict: **LIMITED CONDITIONAL IMPLEMENTATION**. RND-031/A established
CONDITIONAL-ONLY FEASIBILITY. RND-021–030 remain CLOSED. No production integration,
endogenous goal generation or RND-032 is included in this closure.
RND-031/C found three P2 defects. Their D correction and evidence are documented
below; E confirmed those original fixes and found two related boundary defects.
Their F correction follows below. Independent G acceptance and final H closure
are recorded at the end of this document.

**External goal ≠ endogenous motivation.**
**Preference ≠ action selection ≠ authorization.**
**Goal satisfaction ≠ proof of optimality.**

## Checkpoint and feasibility gate

main, expected HEAD 24fe188f4401224e63c7f246f26540a66fc7799f; empty index;
the user's existing .gitignore diff; ignored/untracked sf4.py. Read AGENTS.md,
the full RND-031/A chat report, RND-028–030 contracts and their native adapters.
Only this document, scenarios/native_goal_conditioned_epistemic_preference.py
and tools/verify_native_goal_conditioned_epistemic_preference.py are added.

Gate PASS within the existing trusted serialized experiment boundary:

- RND-029 AssessmentInput/Assessment v3 preserve the actual capture and lineage.
- DiagnosticOwner construction receives the actual session before _capture.
- A new experimental subclass can register fixed external GoalSpecs at that
  construction boundary, then forward the original actual capture unchanged.
- RND-030 comparison v2, canonical identities, full PRE graph binding and the
  CONFIRMED_SUPPORT_COMPLETION_GAP:v1 profile can be consumed without edits.
- Existing separate RND-028 authorization and RND-029/030 POST verification remain
  authoritative. Goals are absent from their old snapshots; provenance is supplied
  by a new independent owner ledger, never inferred from those snapshots.

No arbitrary timestamp is used as evidence of event ordering. The instrument
temporarily replaces only the scenario DiagnosticOwner factory and restores it in
finally; no production class, method or native result is substituted.

## Goal registration and trust root

GoalSpec has a bounded operational predicate, one to four exact questions,
rule identity/version, required evidence contract, external source kind and
display label. Questions contain exact context/action and, for support goals,
one declared effect hypothesis. External hypotheses are not evidence.

GoalDeclaration is frozen and contains:

- generated goal identity and contract version 1;
- EXPLICIT_EXTERNAL_EXPERIMENTAL_GOAL in the canonical spec;
- issuer, owner-ledger UUID, actual experiment/session and store namespace;
- owner-generated registration event identity and increasing registration order;
- validity: subsequent captures of that bounded owner, with original scope and
  explicitly verified recovery descendants;
- immutable complete spec and native-canonical question payloads.

The owner independently retains (exact issued object, full scalar payload), plus
REGISTER events containing the spec and canonical questions. CAPTURE events retain
full source packets, original ComparisonInput, exact ComparisonReport and parent.
PREFERENCE events retain the complete immutable result. Neither hashes alone nor
two matching caller-supplied packets satisfy these checks. Exact object membership
and full retained payload/ledger equality are required at evaluate()/post().

register() accepts no caller timestamp, event identity or order. It closes at the
first capture attempt, including failed attempts. Goals cannot be registered after
comparison, backdated or changed for an old capture. Multiple distinct goals can
be preregistered before capture; each produces its own one-goal report. A changed
goal for a later experiment requires a fresh registration in its new owner scope;
old reports remain historical and cannot acquire the new declaration.

This is a finite transient trusted Python ownership contract. It does not prove
the issuer's psychological independence from knowledge obtained in another earlier
experiment. It does reject result-derived registration inside the same owner
history. Arbitrary modification of owner internals, hostile replacement of all
trusted history, concurrent execution, durable restart continuation and external
issuer authentication are outside scope. Issuer names are configured trust labels,
not cryptographic identities.

## Operational predicates and relevance

G1 EXACT_PERSISTED_ASSOCIATION applies to exact context/action pairs. Completion
requires a persisted association and confirmed readback. Support threshold alone
does not satisfy it. Its questions have no effect hypothesis/grouping contract.
G1 is evaluable for satisfaction but has no invented pairwise ordering formula.

G2 INDEPENDENT_SUPPORT_COMPLETION applies to exact context/action/effect hypotheses
under an explicit required evidence contract. The goal's ALL predicate is satisfied
only when every declared question has sufficient independent matching support.
The declared contract must match actual authoritative grouping before support
facts justify preference or satisfaction. A declaration does not install a hidden
PRE grouping policy. Missing future matching outcomes remain UNKNOWN.

G3 disagreement completion is unsupported: represented disagreement facts do not
provide a sufficiently established completion predicate for this implementation.
Vague knowledge goals, empty predicates, unsupported source/version/rules and
unbounded/duplicate question declarations are rejected.

Relevance is determined from canonical exact pair, hypothesis, question kind,
completion predicate and evidence contract, independently of display labels:

| Status | Meaning |
| --- | --- |
| VERIFIED_RELEVANCE | Exact target completion implements the scoped goal predicate |
| CONDITIONAL_RELEVANCE | Missing-association question could yield support only under independent matching observation and authoritative grouping conditions |
| UNKNOWN_RELEVANCE | Required grouping semantics are unavailable |
| NO_VERIFIED_RELATION | No appropriate relation is established within the checked scope |

The last status is not universal uselessness. Context alone, common session,
activation or label equality are insufficient. Future observation relevance is
conditional; no matching outcome is promised. Occurrence sets deduplicate replays.
One occurrence referenced by several questions remains one occurrence, not several
independent observations. RND-030's incomplete enumeration of potentially relevant
observations/observed overlap remains unchanged.

## Conditional interpretation and immutable reports

Rule A CONFIRMED_COMPLETION_PROXIMITY compares smaller confirmed support deficits
within the verified G2 domain. It means closer to the declared current threshold,
not greater expected information gain, lower cost, greater system utility, greater
safety, faster completion or an internally generated desire.

Rule B VERIFIED_UNRESOLVED_DEFICIT first checks completion eligibility. A completed
target is excluded from this rule's pairwise domain. Two verified unresolved
targets use the same completion-proximity criterion. This is not an inverse score
and does not manufacture a winner when one target is excluded.

Both targets must have verified relevance for a positive pair. Unknown conditional
facts give INSUFFICIENT_EVIDENCE; incompatible objectives or excluded domains give
NO_JUSTIFIED_PREFERENCE. Equal criterion values yield scoped equivalence, not
question identity. NO_TARGETS, PAIR_REQUIRED and GOAL_UNDEFINED are normal results.
Integrity, provenance, budgets and diagnostic failures give PREFERENCE_BLOCKED
with no partial positive fields. Successful multi-pair reports use COMPLETE with
the precise A/B/equivalence statuses in their pair rows.

Reports include goal canonical payload/provenance/order/scope, exact comparison v2
binding, source and question/snapshot identities, relevance and conditions,
criterion facts and eligibility, pairwise results, independent feasibility,
unknowns, resource usage and immutable report identity. All stored values are
built-in scalars/tuples or frozen detached envelopes. No callbacks, owners,
exceptions, permits, executable action requests or production IDs are retained.

RND-030 dominance alone cannot yield preference: absent goal, conditional/unknown
relevance, wrong contract or Rule B eligibility all prevent that conversion. The
new claims are verified external goal provenance, goal-conditioned interpretation,
explicit abstention and independent evaluation of the original goal after POST.

## Genuine PRE, R2/R3/R4 and POST

The ordinary MIXED trajectory is genuine A HIT → B MISS → A MISS → B HIT → natural
no-selection. Retrieval succeeds with two candidates; calculated scores
.34548333333333336/.34448333333333336 fail the unchanged .35 activation threshold.
Actual activated/selected tuples are empty. Two grounded coverage questions can
be described; PRE grouping_policy remains empty. External support goals do not
turn that PRE into a justified support ranking: INSUFFICIENT_EVIDENCE is expected.
Without registration, genuine targets give GOAL_UNDEFINED.

The explicit recovery driver attempts to register four fixed goals before the actual
ordinary PRE capture. The first two cover two declared support hypotheses under
Rules A/B; the third covers only the rightward support hypothesis; the fourth is
the exact persisted rightward association. Successful diagnostics retain immutable
PRE reports. Independently of their availability, the driver uses the original
RND-029 native capture and separately calls unchanged RND-028 detect()/authority.issue(), creates
the recovery session, binds lineage, runs it and admits/seals genuine transitions.
These driver operations are not evaluator capabilities.

| Experiment | Actual physical results | Original goal evaluation before CREATE |
| --- | --- | --- |
| R2 | 1 action/T+1, support/required/gap 1/2/1, no CREATE | Right support UNSATISFIED; exact persistence UNSATISFIED |
| R3 | 3 independent actions/T+1, groups 2/2/0 and 1/2/1 | Right support SATISFIED; ALL two-group support UNSATISFIED; exact persistence UNSATISFIED |
| Separate R3 CREATE/readback | CREATED, CONFIRMED_PERSISTED, record 3 | Exact persistence SATISFIED in a separate readback observation |
| R4 | Fresh ordinary selector chooses source 3 at .775, guarded execution/T+1 | Not used to rewrite PRE |

post() requires the exact stored PRE preference and capture, the original registered
goal, an exact captured child POST and unchanged RND-030 PRE/POST verification.
The original ALL predicate is checked against actual evidence. It never recalculates
PRE preference from POST. Support increments and independent occurrence references
remain separate from persistence and question completion.

observe_request() registers the actual prepared upstream request before CREATE,
bound to the exact G1 question, original PRE report, genuine POST and acquisition.
observe_created() independently captures the actual CREATE return and readback
immediately before downstream diagnostic handoff. observe_readback() then checks
both retained receipts, exact object membership, full typed request/record payloads
and fresh authoritative store bytes. No writer/reconciliation is invoked by these
observers. Missing/uncertain current readback after an actual CREATE gives UNKNOWN;
invalid or substituted evidence gives bounded BLOCKED. Full scalar evidence is
retained; only private weak membership references point to temporary live objects.

R3 current evidence can be evaluated under goals registered before that snapshot.
Rule A produces a conditional preference for gap 0 over gap 1. Rule B reports no
pairwise preference because the completed target is excluded. The underlying
comparison remains identical. This is genuine goal dependence of eligibility,
not a demonstrated opposite winner between two eligible native unresolved tasks.
The same distinction is independently tested with labelled contract fixtures;
no artificial reversal is claimed. R3 evidence is never described as known before
R3 actions, and R2/R3 histories are never pooled.

## S0–S8 and negative coverage

| Scenario | Verified contract |
| --- | --- |
| S0/S1 | Ordinary retrieval, activation, selection, action, T+1, feedback, state, terminal validity, tick/resource and production-ID allocation call-order parity |
| S2 | Genuine no-selection and distinct grounded coverage questions; no goal gives GOAL_UNDEFINED; no hidden support contract |
| S3 | Registration against actual session before capture; exact source binding; genuine PRE abstention and genuine R3 conditional interpretation |
| S4 | Two independently preregistered rules on identical R3 evidence change eligibility; no inverse-score winner claim |
| S5 | Wrong kind/completion/action/hypothesis/grouping, absent grouping, partial evidence, foreign/stale/changed capture cannot justify preference |
| S6 | STOP/PAUSE, guard/policy denial, pending/uncertain outcome, exhausted budget and unknown future cost remain descriptive; no evaluator-issued authority |
| S7 | Sealed PRE exists at real authority.issue(); genuine lineage/T+1; original support versus persistence predicates; immutable PRE; separate readback |
| S8 | All closed baseline suites and scoring semantics preserved; existing Substrate failure unchanged |

Permanent tests exercise public registration/capture/evaluate/post/readback
boundaries: late/winner-derived/backdated goals, copied declaration objects,
same-object payload mutation, cross-owner goals and POST, same labels/different
identities, unsupported source/versions/predicates, wrong relevance/completion,
unknown/incomparable facts, completed eligibility, forged source and both caller
bindings, graph/identity mutation, repeated/conflicting occurrence, diagnostic
exceptions and first-failure latch, real selector/coordinator/world exception
identity/traceback/terminal parity, no reselection, no permits/CREATE/APPLY from
evaluation, raw bounds, four-question/six-pair domain and GC release.

Constraints/status denial cases constructed in contract fixtures are explicitly
synthetic. The new genuine native observations are R2/R3/R4 and ordinary MIXED.
Closed native guard/authority negative regressions run separately; synthetic
constraints are not presented as newly observed native denials.

## Bounds and fault containment

One goal per report, up to 8 registrations and 64 ledger events per owner. Each
spec has at most 4 exact fixed-shape questions; no expression evaluator/callbacks.
Up to 4 raw targets, 6 pairs, 4 relations, 32 evidence references and 12 existing
graph edges. This first pass captures exactly one source assessment per report
(within the requested ceiling of four), not a new multi-source join mechanism.
Input ceiling 1 MiB, output 128 KiB, scalar nodes 120000, depth 32; all existing
RND-029 limits remain in force. Caller payloads are bounded before equality/replay;
raw target/source/edge counts are checked before deduplication. Each event is also
bounded; ledger retention is finite, not an unbounded historical database.

Physical/action cost is UNKNOWN; previous action/tick counts are observations,
and experiment ceilings are constraints, never surrogate utility. The evaluator
does not access live production owners or policy/weights/memory. Only isolated
trusted adapters borrow temporary scenario objects for actual capture/readback.

Diagnostic exceptions latch a prevalidated scalar-only PREFERENCE_BLOCKED reserve.
Later evaluate calls return that exact first-failure object without replay.
RND-029 native failure handling also latches the preference owner while preserving
the original native exception. Separate rejected POST diagnostics do not overwrite
the earlier terminal latch or cancel a genuine physical observation. No exception
formatting or traceback is retained in reports. Native calls remain outside
preference diagnostic catches. Synchronous validation is bounded by finite inputs,
not preemptive CPU timeouts. Concurrent/nested instruments are not supported.

## Validation and preservation

All Python commands use PYTHONDONTWRITEBYTECODE=1 python -B. Writable experimental
stores/logs and validation copies live only in isolated /tmp.

    PYTHONDONTWRITEBYTECODE=1 python -B tools/verify_native_goal_conditioned_epistemic_preference.py
    PYTHONDONTWRITEBYTECODE=1 python -B -m scenarios.native_goal_conditioned_epistemic_preference

Historical B/C targeted verifier: **67 unique unittest identities**. Closed baseline: **681 unique
unittest PASS**, rerun in separate isolated copies. Combined: **748 unique unittest
identities**; repeat/fresh runs and independent probes are not added. Scoring:
**8 checks PASS separately**. Fresh isolated verifier/standalone runs, negative
PRE/POST tests, GC/resource/exception/parity tests and syntax/whitespace checks are
part of final validation. No new RND-030 test identity is counted twice.

Evidence: /tmp/rnd031b-baseline.json, /tmp/rnd031b-target.log,
/tmp/rnd031b-experiment.log, /tmp/rnd031b-regressions/ (results and suite logs),
/tmp/rnd031b-final-validation/ (fresh copy, fresh logs, unique test identities,
static checks, Substrate and final safety inventory).

The baseline contains 631 files outside .git and 60 directories. Final preservation
compares every original file/directory, including all 12 Production Memory files,
weights, Stage 1/2, Heart, selector/activation, value modules, ExpSM and CLOSED
RND-021–030. All 119 existing ignored .pyc remain; no new bytecode, lock, cache,
service or manifest is created in the checkout. Exactly the three authorized
RND-031 paths are added. The user .gitignore diff and empty index remain unchanged.
sf4.py remains ignored/untracked at SHA-256
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.

Historical Substrate FAIL remains OPEN on the same runtime imports in
clc/runtime/native_bounded_delivery.py, clc/runtime/native_heart_session.py and
clc/runtime/native_session.py. No Substrate PASS or new violation is claimed.

## Scientific limitations and review stop

No endogenous epistemic motivation, learned goal generator, general utility,
expected information gain, calibrated matching probability, future physical cost,
optimal strategy, causal benefit of preference, autonomous planning/recovery or
production publication is established. Existing homeostasis/EvaluationField/value
feedback are not integrated: no verified bridge to these question identities and
completion predicates exists. G3 and general cross-objective trade-offs remain
unsupported. Matching-support references do not enumerate all relevant observations.

The support/effect questions and rules are externally declared experimental
contracts. Genuine observations validate their bounded factual consequences, not
the universal desirability of the contracts. A satisfied goal does not show that
the passive preference caused its satisfaction. This diagnostic never controls
the unchanged native trajectory or RND-028 authorization.

## RND-031/D — diagnostic containment and G1 request/readback integrity

**READY FOR TARGETED REVIEW. OPEN FOR ARCHITECTURE REVIEW, not CLOSED.**
Only the existing three RND-031 files change. main/HEAD and the accepted CLOSED
RND-021–030 contracts remain unchanged.

### Independently reproduced defects and narrow correction

| Finding | Root cause | Correction |
| --- | --- | --- |
| P2-A | Preference-owner construction/registration occurred outside containment; REGISTER event fault escaped ordinary trajectory | Only new diagnostic initialization/registration is caught; original DiagnosticOwner initialization and native execution remain outside. Initialized owners latch their first failure; constructor failure uses a prevalidated unavailable-diagnostics reserve |
| P2-B | Driver assumed pre_reports[-1] existed and indexed it after CREATE | Original RND-029 input binds recovery regardless of preference availability. Missing captures/reports are explicit BLOCKED diagnostics; the genuine G1 PRE report is optional and never replaced with a G2 report or reconstructed from POST |
| P2-C | created/readback/store agreement did not prove original request or G1-question binding | Independent pre-CREATE RequestBinding and immediate post-CREATE OutcomeBinding preserve full upstream payloads and exact weak object membership; downstream readback must match both and the exact G1 association |

Initialization failures are not GOAL_UNDEFINED. Partial registration is historical
failed diagnostic state: no retry, no late registration and no positive preference.
If failure happens before a GoalOwner exists, UNAVAILABLE has empty immutable
goal/capture/report collections and the prevalidated PREFERENCE_BLOCKED terminal.
No exception text or traceback is stored. A pre-existing first failure survives
registration cleanup and later native errors; native errors themselves propagate.

Missing preference diagnostics do not invalidate the native PRE, authorization,
recovery, persisted result or ordinary R4. The driver still issues the same separate
RND-028 permit, performs the same authorized actions and sole CREATE/readback, and
runs the ordinary selector on the genuine store. Diagnostic POST evaluation is
unavailable when its original PRE report/capture is missing. No fake PRE report,
implicit goal or retrospective reconstruction is introduced. Partial successful
G2 reports cannot substitute for a missing G1 PRE report.

### Request-bound evidence chain

The isolated diagnostic observers establish:

    registered exact G1 / genuine PRE target
      -> verified native recovery POST / acquisition
      -> prepared original typed request (before attempted CREATE)
      -> actual CREATE return and readback (before downstream handoff)
      -> fresh store record matching that request
      -> exact G1 completion evidence

The prepared request is read from the actual acquisition, not a caller-supplied
detached replacement. Its session, store and admitted evidence must match POST;
its exact context/action must be a verified G1 question and original missing-pair
target. Proposal evidence IDs/support are checked against exact independent POST
occurrences. The existing pure ExpSMRecordCreationRequestBuilder reconstructs the
expected handoff from the actual proposal/representative evidence; no proposal,
request ID generator, acquisition operation or writer is invoked diagnostically.

RequestBinding records the complete typed request fields, original preference and
goal, exact POST identity, occurrence/evidence references, owner event identity and
order. The owner separately retains its scalar payload and weak exact membership
references to the acquisition and original request. Registration is allowed only
while prepared, unattempted, before CREATE, with unchanged pre-CREATE store bytes.

OutcomeBinding observes the real CREATE return plus acquisition readback. It records
complete scalar result/record payloads and independently retains weak membership
references. This extra local identity check is necessary: separate native arms can
have equal record IDs, proposal IDs and byte-equal readback payloads. Equal contents
do not prove the origin of an object presented from another arm.

At readback, the upstream request must remain the exact captured object and full
payload. The created/readback record must equal the existing typed request's pure
materialize_for_validation(record_id), including effect, operational initialization,
creation metadata and other record fields. CREATE and readback IDs, actual return
objects, full saved payloads, ledger order and authoritative store record must all
agree. A coherent substituted record 1 is rejected even when correct record 3 is
also present in the store. Exact context with the wrong action is insufficient.

The observers never call CREATE, APPLY, authority.issue(), acquisition.prepare(),
reconciliation, selector or Heart. A receipt/serialization failure cannot cancel
the physical path. Invalid G1 evidence does not rewrite an already verified G2
support result. A single CREATE receipt confirms only its matching G1 question;
other present associations do not inherit that receipt's confirmation.

### Satisfaction and temporal semantics

- Before CREATE, the authoritative absence of the exact association still gives
  G1 UNSATISFIED, even when G2 support is SATISFIED.
- After an attempted CREATE, missing/uncertain confirmation gives UNKNOWN, not
  a stale reuse of pre-CREATE absence as a current UNSATISFIED result.
- Tampered request/result/readback, another arm or question, missing upstream
  receipts, wrong record/action/context or changed PRE binding gives BLOCKED.
- Genuine original request -> record 3 -> authoritative matching readback gives
  SATISFIED; ordinary source 3 selection at .775 remains a separate R4 observation.

Goal registration order, snapshot-relative validity, the distinction between
T_world/T_goal/T_capture, and the genuine ALL goal over both R3 hypotheses are
unchanged. Registration before capture alone does not prove registration before
the physical evidence. No support pooling, inverse ranking or new Rule A/B policy
is introduced. G3 remains unsupported and goals remain explicitly external.

### Permanent tests, red-before and independent probes

Added **29 new unittest identities** in TargetedCorrectionTests. One existing
assertion in test_exact_goal_needs_actual_readback_even_after_create changes from
UNSATISFIED to UNKNOWN; its original missing-readback stimulus and nonconfirmation
assertion remain. The other 66 existing method AST bodies remain unchanged.

New tests cover diagnostic preflight/constructor/REGISTER/partial-registration failure, first failure,
ordinary MIXED parity, registration fault with independent R2 and R3, calculate
fault with zero/partial successful reports, actual CREATE/R4 continuation,
post-CREATE diagnostic serialization failure, native R4/authority/writer exception
identity, original request and result receipt ordering, original goal mismatch,
record 1/context/action substitutions, changed/copied request, byte-equal foreign
arm readback, missing/uncertain readback, missing request/outcome receipt, combined
G2 success/G1 rejection, receipt-event failures, immutability and weak-reference GC.

Recovery parity tests independently observe actual native session records, action
frames and guarded results, real sensory T+1, ticks, ShortMemory/delivery accounting,
production ID allocation order/counters, CREATE count and final native records.
Controls and injected registration/calculate/readback failures preserve these facts;
R3 remains three physical actions, one CREATE record 3 and genuine R4 at .775.

Red-before used the unchanged saved C reproducer in an isolated pre-correction
copy: REGISTER RuntimeError; missing-report IndexError after CREATE; record 1 false
SATISFIED. Three new core permanent tests against the old source independently
produce two errors and one failure. No unrelated red-before coverage is claimed.
The green adaptation preserves the same three fault stimuli, changing only result
observation/assertions: ordinary completion/parity, CREATE/R4 without a report,
and bounded rejection of the wrong evidence. Both versions of the probe and their
logs/results are retained in /tmp, not in the checkout.

Updated targeted verifier: **96 unique unittest PASS**. CLOSED baseline:
**681 unique unittest PASS**. Total: **777 unique unittest identities**;
repeats, fresh runs and external probes are excluded. **8 scoring/selection checks
PASS separately**. Standalone and fresh isolated verifier/experiment pass; syntax,
whitespace, source hashes, bounds/GC/native-exception checks and S0–S8 are retained.

The same 1 MiB input, 128 KiB output, 120000 nodes, depth 32, one-goal/four-target/
six-pair/four-relation limits apply. Request/outcome collections are each bounded
by the 64-event ceiling; every event is bounded before retention. Scalar result
reports have no live references; private receipt memberships are weak, with no
callbacks or strong acquisition/session/request/result retention. There is no
durable replay/authentication or concurrency guarantee.

D evidence: /tmp/rnd031d-correction contains baseline.json, pre-correction/,
red-before.log/json, red-tests/, permanent-red-before.log, green-probe.py/log/json,
target-final.log, standalone.log, regressions/ and final-validation/.

All 634 checkout files and 60 directories remain. Only the three authorized
RND-031 contents differ from the D baseline. All 12 Production Memory files,
weights, Stage 1/2, CLOSED components, Heart/selector/ExpSM, value modules,
119 existing .pyc, user .gitignore and sf4.py are preserved. main/expected HEAD,
empty staging and exactly the three RND-031 untracked paths remain. Historical
Substrate FAIL is unchanged on the same three runtime imports; no new violators.
All Python runs use PYTHONDONTWRITEBYTECODE=1 python -B and writable validation
outputs are isolated /tmp. No commits, tags or remote operations.

The D checkpoint above is historical. The current F correction follows.

## RND-031/F — R4 packet availability and safe normalization entry

**READY FOR TARGETED REVIEW. OPEN FOR ARCHITECTURE REVIEW, not CLOSED.**
Only the three existing RND-031 files change. CLOSED RND-021–030, native normalizer,
production execution, policy/weights and all goal/preference semantics are unchanged.

### Two independently reproduced P2 defects

P2-R4: actual R4 selected source 3 at .775, executed and obtained genuine T+1.
RND-029 contained its diagnostic assessment failure, but the driver indexed empty
results/inputs while constructing after and raised IndexError after native completion.

P2-ID: a downstream ExpSMCreateResult copy carried a record_id object with custom
__str__. observe_readback called materialize_for_validation before authenticating
the actual return or bounding its ID. The result was BLOCKED, but __str__ had run.
Rejection after an unwanted side effect did not satisfy the boundary contract.

### Optional packet boundary

assessment_packets checks the already captured exact input/result pair, availability
and first-failure state, full scalar budgets, actual session/store/experiment scope,
and detached source integrity. It does not run the world, selector, retriever or a
new capture. Missing, partial, mismatched, incomplete or failed packets return the
existing PREFERENCE_BLOCKED reserve, without generating an RND-029 result.

r4_after performs only the optional scalar projection after ordinary.run() has
returned. Native run/selector/coordinator/world/authority/writer calls remain outside
its suppression boundary. Healthy source 3/.775 diagnostics retain their original
tuple shape. Unavailable diagnostics use BLOCKED; summary serializes that existing
status explicitly. CREATE/readback and earlier G1/G2 reports retain their own
provenance and are not revoked or relabelled as physical failure.

The adjacent packet accesses were checked as the same local availability class:

- Original PRE packet pairs are validated before diagnostic lineage construction.
  If unavailable, the unchanged detector and separately invoked authority still
  operate on genuine native owner/session evidence. No replacement PRE is fabricated.
- The recovery lineage receipt is optional diagnostic data. Its failure disables
  dependent POST diagnostics; native RecoverySession still independently validates
  its actual scoped permit and guards, and native denial/errors still propagate.
- Immutable PRE checking and late support projection have bounded diagnostic
  failure handling after physical execution. Earlier accepted observations remain
  historical; absent support projection is not a fabricated zero-support fact.
- Empty owner/report collections yield the existing unavailable reserve. The
  experiment checks native terminal validity and reports the actual no-goal
  diagnostic status. It does not turn a calculation failure into GOAL_UNDEFINED.
- The remaining indexed accesses in captured-packet helpers are preceded by exact
  shape/count validation. Observed._capture's existing availability catch and the
  guarded GoalOwner.terminal last-report access remain in place. Verifier accesses
  to explicitly asserted healthy control fixtures are intentional test oracles.

Thus missing diagnostics neither grant authority nor prohibit the separately
authorized native trajectory. No feedback, selector threshold or execution policy
is changed, and no packets are reconstructed from world state or future outcomes.

### Pre-normalization handoff safety

The downstream validation order is now:

    exact native result/enum types
      -> available actual-return object membership (identity only)
      -> exact scalar projection and string/integer bounds
      -> full combined input budget and immutable captured payload binding
      -> existing native request materialization
      -> full request/result/readback/store/G1 completion checks

created_payload and readback_payload accept exact native dataclasses/enums and
project only permitted built-ins. IDs require exact str, not numbers, booleans,
None on a CREATED result, or str subclasses. String fields are bounded to the
existing 1024-character diagnostic ceiling before encoding or native conversion.
Record status/counters and creation support/tick fields require exact integers.
record_payload still checks exact native component types and scalar budgets.

No str/repr/format, custom hash/equality, arbitrary iteration or exception formatting
is used to reject a bad value. Captured cp/rp values are compared as bounded built-in
JSON bytes, distinguishing scalar types without user equality methods. The actual
captured result identity is checked before an untrusted ID is inspected. For an
actual object whose field was corrupted in place, safe projection rejects that
field before request materialization. Missing/uncertain readback remains UNKNOWN
under the existing contract; malformed fields are not treated as evidence.

The same preflight also protects observe_created's native materialization entry.
It does not bypass or change native validation. No lossy coercion, new goal field,
new status, production ID, writer, permit or action authority is introduced.

### Genuine and adversarial outcomes

| Case | Diagnostic outcome | Native outcome |
| --- | --- | --- |
| Actual R4 assessment fault after CREATE | after=BLOCKED; no retry/capture | source 3/.775, action/T+1 and native terminal match control |
| Missing input, result, both, or invalid/incomplete packet | BLOCKED, no fabricated POST | same actions, IDs, ticks/resources and persisted records |
| Registration/calculate fault plus unavailable R4 diagnostics | respective failures remain failures; no reconstructed PRE | independently authorized R3, sole CREATE record 3 and genuine R4 complete |
| Correct original request/actual return/readback | G1 SATISFIED | record 3 and native R4 preserved |
| Record 1, copy or byte-equal foreign arm handoff | BLOCKED before normalization | correct record 3 stays persisted; R4 unchanged |
| Missing confirmed readback after CREATE | UNKNOWN | physical CREATE is not reinterpreted as absent |
| Before CREATE with confirmed exact absence | G1 UNSATISFIED while right-support G2 SATISFIED | no cross-hypothesis support pooling |
| Custom ID/other field, including same-object corruption | BLOCKED; conversion/format/hash/equality counters zero | no extra native calls or memory change |

The pure projection and type guards preserve goal provenance, exact G1/G2
predicates, shared two-hypothesis ALL goal, Rule A proximity, Rule B exclusion,
PRE immutability and separate session clocks. No opposite winner, endogenous
motivation, action recommendation, future cost or utility claim is introduced.

### Permanent verification and red/green evidence

Added **24 new unique unittest identities** in AvailabilityInputSafetyTests.
All **96 previously accepted test method AST bodies remain unchanged**. Shared
test-only tracing/cleanup helpers now also observe actual native selector returns
and complete native stop state, and can restore deliberate same-object corruption.

Permanent coverage includes actual R4 assessment failure; empty input/result/both;
invalid, incomplete and mismatched packets; registration/calculate plus packet
failure; healthy diagnostics; real selector/coordinator/world exceptions; optional
PRE/lineage/late-projection failure; whole-experiment completion and scalar summary;
custom str/repr/hash/eq/format counters; numeric/bool/None/string-subclass/oversized
IDs; missing fields; created copies; actual byte-equal foreign-arm result/readback;
record 1; malformed non-ID fields; first-failure short-circuit; actual writer error;
and R4 diagnostic exception GC release.

Adversarial tests check counters independently of returned status and install a
test-only spy after actual CREATE: invalid handoffs make zero calls to native
request materialization. Both downstream copies and corrupted fields of the actual
captured object are exercised. Correct native request-bound controls still pass.

Parity checks observe the initial native terminal, genuine R3 and R4 session records,
actual selector source/activation (not reconstructed diagnostic data), guarded action
results, actual retained sensory T+1, complete stop state, pending/unresolved/in-flight
flags, tick/resource accounting, production ID allocation order/counters, CREATE
count and final native memory records. Each injected diagnostic case matches the
control and independently has a valid terminal with no unresolved native work.

Both unchanged E fault stimuli were rerun against a saved pre-F isolated source:
native R4 success followed by IndexError, and malformed ID with one __str__ call.
Green adaptations change only observation/assertions: no error with bounded after,
and BLOCKED with zero conversion calls. Physical R4/source/T+1 parity is preserved.
Temporary probes and repeat runs are not added to the unique test count.

Updated targeted verifier: **120 unique unittest PASS**. CLOSED regressions:
**681 unique unittest PASS**. Combined: **801 unique unittest identities**;
**8 scoring checks PASS separately**. Standalone, fresh isolated verifier/experiment,
syntax/whitespace, exception/GC/resource checks and S0–S8 pass. The unchanged
96-test baseline includes the C/D fixes and E's confirmed source/request integrity.

Evidence lives only in /tmp/rnd031f-correction: baseline.json, pre-correction/,
red-*.py/log/json, green-*.py/log/json, target-final.log, regressions/,
standalone.log and final-validation/. All Python invocations use
PYTHONDONTWRITEBYTECODE=1 python -B.

The 634-file/60-directory inventory is retained. Only the three authorized RND-031
contents differ; the original 631 files, all 12 Production Memory files, weights,
Stage 1/2, CLOSED components, homeostasis/EvaluationField, 119 .pyc, user .gitignore
and ignored/untracked sf4.py remain unchanged. main/expected HEAD, empty staging and
exactly the three RND-031 untracked paths remain. Historical Substrate FAIL is still
OPEN on the same three runtime imports, with no new violators.

**STOP AFTER CORRECTION. READY FOR TARGETED REVIEW. No commits, tags, remote
operations, closure, RND-031/G or RND-032. Scientific limitations remain unchanged.**


## RND-031/H — Final closure

**RND-031 — CLOSED.** Basis: **RND-031/G — ACCEPTED FOR CLOSURE**.
This closes a limited passive experimental capability: Goal-Conditioned Epistemic
Preference relative to independently registered external experimental goals.
It does not close all possible mechanisms of goal formation or motivation.

### Accepted architecture and goal contracts

    trusted goal registration -> genuine native capture -> RND-029 assessment
      -> RND-030 comparison -> goal-target relevance validation
      -> bounded conditional preference report

    immutable PRE goal/preference -> independent RND-028 authorization
      -> actual T+1 -> verified POST evidence -> goal satisfaction evaluation

Independent external goal provenance, trusted serialized registration ledger,
immutable declarations, registration closure/order and temporal bindings are
verified. Late/backdated/cross-arm/replayed declarations are rejected. Exact
relevance and goal-specific eligibility precede conditional preference; insufficient
facts give justified abstention. PRE is immutable; POST is a separate evaluation.
Registration-before-capture does not establish goal-before-physical-events:
T_world, T_goal and T_capture remain distinct.

G1, Exact persisted association, requires the full chain:

    G1 question -> original acquisition.request
      -> independent pre-CREATE request capture -> actual authorized CREATE
      -> actual CREATE return -> authoritative readback
      -> independent outcome capture -> verified G1 satisfaction

Support alone, any existing store record, mutually consistent downstream copies,
foreign readback, or caller-supplied request copies are insufficient. Genuine
record 3 is SATISFIED; substitution of record 1 is BLOCKED even while record 3
exists. Missing authoritative readback is UNKNOWN. Verified exact absence before
CREATE is UNSATISFIED.

G2, Independent support completion, requires exact context/action/effect hypothesis,
authoritative grouping contract, independent occurrences, support threshold and
correct evidence scope. A shared ALL goal may cover multiple exact hypotheses;
their evidence is never pooled into one group. Right-support G2 can be SATISFIED
before CREATE while shared ALL remains UNSATISFIED. G3 remains UNSUPPORTED.

Rule A, Completion proximity, prefers the smaller confirmed support deficit under
one verified contract. It establishes no expected utility, future cost, safety,
need for further research or optimality. Rule B, Completed-target exclusion,
excludes completed targets from its pairwise domain without assigning negative
utility or inventing a winner when one target remains. Missing valid goal,
relevance, completion facts or comparable targets produces no positive preference;
UNKNOWN is neither positive nor negative preference.

**External goal != endogenous motivation.**
**Preference != action choice != authorization.**

### Genuine S0–S8 results accepted by independent G review

| Scenario | Accepted result |
| --- | --- |
| S0/S1 | Ordinary retrieval/activation/selection, physical action/T+1, feedback, persisted state, ticks/resources, production-ID call order and independently valid terminals match control, including diagnostic faults. |
| S2 | Genuine PRE without registered goal gives GOAL_UNDEFINED. |
| S3 | Independently registered external goal gives verified relevance and conditional preference or justified abstention. |
| S4 | Rule A/B interpret the same evidence differently; no artificial opposite winner. |
| S5 | Unverified or inconsistent target-goal relevance gives no positive preference. |
| S6 | Evaluator issues no permits, runs no actions/recovery/CREATE/APPLY, changes no Heart/ExpSM and creates no production IDs. |
| S7 | Immutable PRE, separate RND-028 authorization, actual observations, PRE tick 10 -> recovery tick 0 with verified lineage; R2 support 1/2, R3 groups 2/2 and 1/2; G2 completion precedes CREATE, G1 requires correct CREATE/readback; ordinary R4 source 3 at .775; no retrospective PRE recalculation. |
| S8 | CLOSED RND-021–030 components, native authority/source/exception boundaries and Production Memory preserved. |

### Five independently verified P2 corrections

| Defect | Accepted correction |
| --- | --- |
| P2-A | Preflight/constructor/registration failure is bounded; ordinary trajectory continues, without partially valid goal or retry. |
| P2-B | Missing successful PRE preference report does not interrupt separately authorized R3/CREATE/R4; PRE is not reconstructed from POST. |
| P2-C | Original request and exact G1 question bind CREATE/readback; consistent existing-record-1 substitution is rejected. |
| P2-R4 | Missing, partial or corrupt R4 packets yield bounded diagnostic failure; completed native action, T+1, persisted state and prior verified evidence survive. |
| P2-ID | Exact scalar, bounds and provenance validation precedes unsafe conversion/normalization; invalid payload never gains authoritative status. |

G independently checked zero calls to __str__, __repr__, __hash__, __eq__ and
__format__, and zero native normalizer calls for invalid scalar/membership.
Native selector/coordinator/world/writer exception identity and traceback are
preserved. First failure, GC release, no live exception/traceback/native-owner
retention and input/output/work bounds remain verified. Limits remain one goal
per evaluation, four targets, six pairs, four relations/sources, 32 evidence refs,
12 graph edges, 1 MiB input, 128 KiB output, 120000 scalar nodes and depth 32.
No native behavior or evaluator authority is added at closure.

### Validation and preservation

**801 unique unittest PASS — accepted RND-031/G results; not rerun at closure.**
Breakdown: 120 targeted + 681 existing. The original 96 targeted test bodies are
unchanged; 24 additional identities are unique. **8 scoring checks PASS separately**,
also accepted G results, not rerun at closure. G included independent R4 availability
and adversarial conversion matrices, original E red-before/current green-after,
G1/G2 integrity, earlier C/D faults, native parity/exceptions/GC/bounds and fresh
isolated verifier/experiment. Temporary probes and repeated runs are not counted.

H changes documentation only. Both accepted Python SHA-256 values are checked
before the documentation change, before commit and after commit:

- scenarios/native_goal_conditioned_epistemic_preference.py:
  75acf035299f3e9e3f7a6c895a1ffdbad8a9341bc78fd2eeacdfc49c4ae5a4e3
- tools/verify_native_goal_conditioned_epistemic_preference.py:
  3fe156d1f7012c9e34df63de09745b8df02236ea8f50836ff00e6440941db68e

Closure checks cover syntax, whitespace, full staged diff, exact three-path scope,
source-byte equality and Git/Production Memory preservation. Inventory remains
634 files / 60 directories excluding .git. Original 631 files, all 12 Production
Memory files, weights, Stage 1/2, CLOSED components, Heart/selector/ExpSM,
RND-028 authority, RND-029 assessor, RND-030 comparator, homeostasis/EvaluationField
and 119 baseline .pyc remain unchanged. User .gitignore stays outside the commit.
sf4.py remains ignored/untracked with SHA-256
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
The historical Substrate FAIL on native_bounded_delivery.py,
native_heart_session.py and native_session.py remains OPEN and unexpanded.

### Scientific limitations and stop

Endogenous epistemic motivation is unproven; learned goal generation is absent.
Homeostasis/EvaluationField is not integrated into the verified RND-031 preference
chain. Universal utility, expected information gain, optimal exploration and causal
benefit of preference are unestablished; future physical cost is UNKNOWN.
Hostile-owner authentication and concurrent/distributed snapshot isolation are not
provided. Registration-before-capture does not prove goal-before-world events.
Historical RND-030 observed-overlap limitations remain.

**Goal satisfaction != causal proof that preference caused satisfaction.**

Exactly one local closure commit is authorized, containing the three RND-031 files:
`feat(learning): add goal-conditioned epistemic preference`.
No tags, push, remote operations, native value/homeostasis changes or RND-032.
**STOP AFTER CLOSURE.**
