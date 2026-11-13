# RND-029 — Native Epistemic Need Assessment

2026-11-13. **RND-029 — CLOSED.**

Final closure follows **ACCEPTED FOR CLOSURE** in independent RND-029/G review.
All seven C–F integrity corrections are confirmed. Accepted Python source and
verifier remain byte-identical to G; closure changes only this documentation.
RND-021–028 remain CLOSED and unchanged. Closure baseline: branch main,
HEAD 901619c6b77d5048bb8264a211b74fdcc5f5f498. One local closure commit is
authorized; no tags, remote operations, RND-030 or automatic next work.

**Epistemic insufficiency ≠ potential information gain ≠ action utility.**
**Diagnostic proposal ≠ authorization. RND-029 is not autonomous curiosity.**

## History and correction scope

A established limited native epistemic observability. B implemented a read-only
observer and reported 56 new +424 existing =480 unique unittest PASS. C reproduced
five defects despite those passing tests:

| Finding | Root cause | D correction |
| --- | --- | --- |
| P1 | Diagnostic exceptions escaped selector-return capture into the native pulse, stopping Heart before ordinary execution | Separate diagnostic fault-containment blocks; original native calls remain outside them |
| P2-A | POST combined PRE window/frame IDs with a recovery session/tick; equal memory/context allowed cross-arm attribution | Explicit issued/consumed trigger-permit lineage and separate actual observation / parent selection identities |
| P2-B | Only admitted evidence had timestamp checks; retained rows and disagreement could contain future knowledge | Validate every observation, retained row and execution binding before publishing any dependent facts |
| P2-C | all(empty executions) reported guard pass; False could also mean guard never reached | Explicit authoritative guard result snapshots; absent/unavailable/pre-guard results remain UNKNOWN |
| P2-D | terminal() ignored the first failure; later errors overwrote it | Immutable first-failure latch, terminal identity, no diagnostic retry after failure |

The complete C report and independent /tmp reproducers were read before edits.
D changes only scenarios/native_epistemic_need_assessment.py,
tools/verify_native_epistemic_need_assessment.py and this document. No production
Heart, selector, activation, coordinator, schema, Stage 1/2, memory or recovery
contract is edited.

## Passive capture and diagnostic fault containment

DiagnosticOwner holds a weak session reference. Trusted instance-local wrappers
forward actual retrieve, activate_native and select_native calls exactly once,
return the original objects and restore pre-existing wrappers on exit. The
ordinary owner still chooses and executes. No production IDs are allocated by
assessment, no acquisition admit/seal/prepare occurs for diagnostic purposes,
and no diagnostics are fed back into production selection.

Preparation reads a bounded store snapshot before native retrieval. At actual
selector return the adapter captures the query, candidates, activation, selection,
current sensor identities, existing retained data and native configuration. It
checks store/configuration stability. assess() parses detached bytes with the
existing strict normalizer/record adapter and independently validates the complete
native chain and operational formula using scalar data only.

Only detached preparation, processing, assessment and diagnostic reporting run
inside _diagnostic(). Their exceptions are contained: a BLOCKED, UNKNOWN,
INSUFFICIENT_EVIDENCE_TO_ASSESS failure report with no positive targets/support is
latched. The selected native result still returns unchanged, and ordinary action,
T+1, ticks, feedback, receipts and ID ordering continue normally. Oversized capture
bytes stop diagnostics, not native retrieval. Native retrieval/activation/selector
calls are outside diagnostic try blocks; exceptions from the native/external
execution context are annotated with bounded native failure metadata and bare
re-raised with their original identity and traceback. No broad containment around
the production pulse converts native failure into success.

The first diagnostic/native failure remains the authoritative terminal report.
terminal() returns that exact object; subsequent observation contexts skip further
diagnostic work, and assess_post() cannot replace it with a lineage/temporal
secondary error. A separately recorded first native failure does not replace an
earlier diagnostic failure; the native exception itself still propagates.

Failure construction uses a prevalidated scalar-only template, fixed bounded
reasons and built-in hashing. It does not call the assessor, public report
constructor, digest helper or arbitrary exception formatting. Even report-format
failure after successful selection cannot stop production or retain an exception.
No exception/traceback is stored in the immutable reports. Caller-owned native
tracebacks are intentionally preserved, not copied into diagnostics.

## Version 3 immutable contract

AssessmentInput and Assessment are frozen dataclasses with exact built-in scalar
values and immutable nested tuples. Subclasses, live dependencies, callbacks,
exceptions, tracebacks, NaN/inf and unbounded values are rejected. Native
projection avoids arbitrary deepcopy/custom serialization. The assessor receives
no Heart, session/world, selector, coordinator, writer, authority or permit.

The contract includes:

- diagnostic identity/version and experiment/arm;
- actual observation scope: session, window, frame IDs and observation tick;
- assessment_tick: the actual session knowledge cutoff, separate from observation time;
- selection_cutoff: the parent selection session cutoff, bound by recovery lineage;
- observation_context and the bounded genuine observation/provenance table;
- selection_scope, selection_observation and current_context: the explicitly
  historical ordinary selection baseline in POST, not a new selection claim;
- authoritative store identity, full byte fingerprint, completeness/stability;
- native configuration/fingerprint and actual candidate/activation/selection chain;
- canonical TargetCore plus separate persisted operational metrics;
- every retained transition, admitted evidence, exact grouping policy and existing
  execution bindings; actual guard result rows and independently captured native decisions;
- external declarative probe descriptors, support, coverage, conditional targets,
  constraints, history limits and unknown outcomes;
- parent_input_fingerprint and detached recovery lineage when sessions differ.

Assessment.integrity_verified means all structural, provenance, temporal and
native-chain checks passed. It does not mean action permission. A valid POST can
be BLOCKED due to exhausted budget while retaining genuine E4/support facts.
Malformed inputs have integrity_verified=False and publish no dependent facts.
compare() requires integrity-verified inputs/results and exact parent, store,
selection and lineage bindings, not merely equal fingerprints/context values.

| Resource | Bound |
| --- | ---: |
| Full authoritative UTF-8 snapshot | 131,072 bytes |
| Persisted records, including legacy | 16 |
| Retained/admitted transitions, disagreements, execution bindings, guard results | 8 each |
| Actual sensory observations | 9 |
| External targets | 4 |
| Combined record/evidence pair comparisons | 120 |
| Assessment events per capture owner | 64, plus one latched failure and one native failure report |
| Detached scalar nodes per input/output | 30,000 |
| Ordinary text / integer width | 1,024 characters / 64 bits |
| Context/action values | 128 each |
| Detached / parsed JSON depth | 24 / 20 |

Fixed input limits bound synchronous work. There is no preemptive CPU timeout,
concurrent snapshot isolation or hostile-Python authentication claim. Overflow,
incomplete bytes, stale configuration/store or invalid provenance cannot become
an absence-of-knowledge conclusion. Retention/history incompleteness remains
explicit rather than being interpreted as no historical observations.

## PRE → trigger/authorization → recovery → POST lineage

RecoveryLineage is an isolated diagnostic adapter receipt, not permission. It has
only a scalar snapshot and a weak recovery-session reference. It is created by
bind_recovery() after the external experiment has independently called unchanged
RND-028 detect()/ExperimentalAuthority.issue(), and before recovery execution.
The binding helper never detects, issues, redeems or executes.

Binding proves:

1. The PRE input is integrity-verified, belongs to the actual original terminal
   no-selection session/window/frame/tick and has the exact store identity.
2. The existing RecoveryTrigger identity/binding equals a reconstruction of its
   original observation/session, canonical source cores, store and configuration
   digest. Same context bytes alone do not establish this link.
3. Recovery trigger owner equals the declared experiment arm. Its exact permit
   refers to that exact trigger, and the existing authority registry contains
   the exact permit object in issued state. Bounds remain those of RND-028.
4. The fresh recovery session, temporary store path and baseline bytes/config
   match the declared binding. The scalar receipt is tied to that exact recovery
   object by a weak reference, without retaining authority or world graphs.

post_observation() requires this receipt for a different physical session and
checks the same permit in consumed state, exact trigger/session/store and original
PRE identity/fingerprint. A receipt cannot be reconstructed after execution or
substituted from another arm. Missing lineage returns a bounded DiagnosticInvalid;
DiagnosticOwner.assess_post() contains/latches that diagnostic failure. A
same-session historical supplement needs no recovery receipt but must retain its
exact original session/store binding.

POST uses its own real recovery window/frame IDs and actual observation tick.
Its separate assessment_tick is the Heart cutoff. PRE scope and context remain
only in explicitly named parent selection fields. R2 and R3 evidence histories
are never added together. A positive comparison needs an exact confirmed parent
relation; a genuine B observation does not become A support by sharing bytes.

No RND-028 authority change, new permit type, replay ledger or authorization
capability is introduced. The adapter reads existing trusted registry/internal
record interfaces. This is transient exclusive serialized ownership, not durable
restart continuation, concurrent ownership or cryptographic authentication.

## Temporal and causal integrity

Before any finding is emitted, validate_timeline() checks all observation and
execution metadata, including rows not used by the current target:

- exact scalar shape, current session, single-frame owned-world window/frame
  identity, modality/topology/context and sensory delivery references;
- monotonic real observation ticks, each no later than assessment_tick;
- actual scope/context matching the latest captured observation, while selection
  observation/context remains separately bound to its original scope;
- canonical execution occurrence IDs, action frame/transition identities, source
  session and action time, before/after windows and corresponding T/T+1;
- exact causal/action/context references and actual signed sensory delta;
- independent occurrence/order, complete execution binding and, when admitted,
  source, evidence digest and sensor-event identities.

The capture builds these tables from actual delivered owned sensor payloads,
original execution/pending objects, retained transition identity and native journal
records; it does not sample a new world state or repeat acquisition. At selector
return the current query can be bound to the actual delivered event before the
native pulse appends its final record. At completed POST all original records and
journal provenance must be present.

Future retained rows and future occurrence bindings are rejected even with the
correct session ID. Native MISS can become FACT only through its validated actual
retained T+1 and selected-source/action binding. Valid historical retained evidence
at a later PRE cutoff is preserved. Detached timestamp/frame substitutions in
negative tests are not fabricated physical outcomes.

## Guard evidence and E0–E6 semantics

Actual guard result rows distinguish no execution, explicit pass, explicit denial
and unavailable/pre-guard rejection. Empty rows imply UNKNOWN. False on
ACTUATOR_INCOMPATIBLE does not mean guard denial; an inconsistent True before guard
entry cannot prove pass. Bare constraint text passed/denied without corresponding
result evidence is rejected. A past guard pass is a fact about its actual action,
never future authorization. The production action guard is unchanged.

| Category | Bounded meaning |
| --- | --- |
| E0 | Validated ordinary selector return; sufficient for that selection only |
| E1 | Successful native empty match, with structural absence separate from below context threshold |
| E2 | Real candidates exist but activation/selector eligibility fails |
| E3 | Exact same-context/action prediction divergence; genuine validated native MISS; scoped conflict logic |
| E4 | Confirmed independent admitted support gap under the actual exact grouping policy |
| E5 | Exact known pair/effects indicate potential repetition; new independent support can still matter |
| E6 | Invalid/unavailable/forbidden/uncertain data or exhausted resources block positive conclusions |

Findings remain independent FACT/DERIVED/CONDITIONAL/UNKNOWN tuples. Different
actions with different predictions are not conflict. Support deduplicates exact
execution occurrences; changed replay or unretained/unbound evidence is rejected.
NO_DEMONSTRABLE_INFORMATION_GAIN only describes absence of an established target
in the inspected scope, not objective uselessness.

PRE future guard/policy/persistence statuses normally remain UNKNOWN, so genuine
PRE is PARTIAL with conditional targets. Pure declared-status controls use actual
past guard evidence and explicitly hypothetical other statuses; they are not
additional genuine permission or positive forecasts of action utility.

## Corrected S0–S7 and regression evidence

| Case | Outcome |
| --- | --- |
| S0/S1 | Normal MIXED and CENTER semantic parity, separate terminal validity; full production ID call order/counters and downstream allocation match |
| Diagnostic-fault S1 | Control and assess-raising arms still share selections/actions/T+1, feedback/receipts/metrics, ticks/resources, ID allocation and valid terminal state |
| S2 | Genuine HIT/MISS/MISS/HIT then fifth natural no-selection; two candidates, scores .34548333333333336/.34448333333333336, threshold .35, E2 and unknown future effect |
| S3 R2 | Explicit fresh-session lineage; one actual guarded action/T+1, independent support 1, gap 1, no CREATE |
| S3 R3 | Separate authorized right/left/right, 0→1→0→1, three occurrences, full support 2/1; POST before prepare/CREATE; novelty gate and authorized confirmed record 3 |
| S3 R4 | Fresh ordinary left-context selection source 3 at .775 and real guarded T+1 |
| S4 | Genuine known-pair remembered replication with support 1; no cross-training-reader evidence join; replay no increment; genuine MISS; consistent labelled negative conflict controls only |
| S5/S6 | Invalid/stale/incomplete snapshots, provenance, constraints, retained time/scope corruption, unavailable histories, starvation and budgets remain bounded |
| S7 | All 424 existing unique unittest PASS; no production/closed source changes |

R2/R3/R4 are fresh declared-context experiments, not continuous autonomous
recovery. PRE is created before authority and remains immutable. Information
targets do not contain expected future effect, occurrence, support, CREATE or
future selected source. Synthetic deterministic sequence validation stays in
RND-028, not native epistemic prediction. General utility, calibrated probability,
expected information gain, universal novelty, counterfactual outcomes and optimal
experiment choice remain UNKNOWN/N/A. Genuine exact contradictory world outcomes
remain N/A; negative scalar fixtures are not world evidence.

D adds **27 permanent unittest methods**, bringing the RND-029 verifier from 56
to **83**. D1–D3 cover fault parity, real native exception and select-return fault;
L1–L5 cover valid explicit lineage, cross-arm substitution, mixed identities,
independent histories and genuine acquisition/re-evaluation; T1–T5 cover future,
historical, malformed and genuine retained observations; G1–G4 cover guard states;
F1–F5 and additional controls cover first failure, secondary reporting, repeated
terminal, original native exception, resource/GC and authority separation.

Five representative new regressions were run against preserved pre-correction
source with only the updated verifier copied into a separate /tmp trial. All five
failed on their actual original defects: diagnostic fault escaped, cross-arm was
accepted, future retained PRE was accepted, empty guard was passed, first terminal
failure was lost. No missing-new-API failure is used as defect reproduction.
The same regressions and the full updated verifier PASS on corrected source.

Independent C probes were rerun in isolated /tmp roots. Their observation paths
were preserved; only valid fresh-session scaffolding was updated to pass explicit
lineage. Results: diagnostic-fault native trajectory equals control; wrong-arm
POST rejected; future retained data blocked and future MISS not FACT; zero
executions guard UNKNOWN; first reason snapshot_byte_budget retained through
terminal/re-entry. Native exceptions still propagate unchanged.

**83 targeted +424 existing =507 unique unittest PASS.** Existing suites remain
RND-021 40, RND-022 41, RND-023 22, RND-024 33, RND-025 40, RND-026 29, RND-027 63,
RND-028 52; Stage 2 evaluation/APPLY/replay 15/11/15; retrieval 5; CREATE 8;
guarded execution 8; Stage 1 persistence 9; representation 10; Heart B2 23.
Scoring/selection: **8 semantic checks PASS separately**. Temporary probes and
repeated runs are not additional test identities.

## Reproduction, safety and limitations

```bash
PYTHONDONTWRITEBYTECODE=1 python -B tools/verify_native_epistemic_need_assessment.py
PYTHONDONTWRITEBYTECODE=1 python -B -m scenarios.native_epistemic_need_assessment
```

D initially used /tmp/rnd029d-k2_5j_s7, including the preserved pre-correction
source and the five failing regression logs. Their failures and corrected runs
were confirmed before interruption; that temporary directory was subsequently
cleared by the environment. No old source or failing log is reconstructed.
Final resumed verification artifacts are in /tmp/rnd029d-final-hcspddma:
targeted/closed-suite logs, fresh-copy experiment, source/test identities and
safety manifests. Temporary artifacts may disappear; the permanent verifier
reproduces the corrected contracts.
The resumed final run confirms 507 unique unittest PASS, 83 targeted methods
PASS again in the fresh copy, standalone experiment PASS, final Python byte
parity, and syntax/whitespace PASS. independent-results.json records a separate
final-source check of all five corrected boundaries, all PASS.

All writable fixtures/logs/data use dedicated /tmp roots. Syntax is compiled in
memory without bytecode. Scope whitespace is checked independently of git diff
because the three files remain untracked. Fresh /tmp verification uses the same
final Python bytes and runs the targeted verifier plus genuine standalone
experiment. Test identities are counted by source module/class/method.

The original 628-file pre-correction inventory was captured before edits. Its
temporary manifest was cleared on interruption, so final verification separately
checks all tracked closed files against HEAD and all 628 resumed file hashes and
directory inventory across the final runs. Only the three RND-029 paths are in
correction scope; no other tracked source change exists except the preserved
user .gitignore diff. All 12 Production Memory files match HEAD; 119 ignored .pyc
are retained unchanged across final validation. User .gitignore remains untouched;
sf4.py remains ignored and
untracked with SHA-256
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
Staging is empty and main/HEAD unchanged. No new checkout directories, cache,
lock, service or manifest files are allowed. Historical Substrate FAIL remains
open at the same native_bounded_delivery.py, native_heart_session.py and
native_session.py runtime imports; no new violators are introduced.

Remaining scope: trusted synchronous exclusively owned Python dependencies;
owned single-frame visual delivery; transient private registry/record interfaces;
exact serialized coverage/grouping; no durable lineage restart protocol,
concurrency guarantee, adversarial authentication or universal world model.
Native/external exceptions are preserved, not made successful. Diagnostic
failure is fail-closed for conclusions and passive for ordinary execution.

## RND-029/F — final targeted corrections after E

E independently confirmed the five D corrections but found two remaining P2s.
P2-G accepted a genuine B guard row relabelled A, even when A had no execution:
session/tick/nonempty references did not prove ownership. P2-T compared a parent
PRE observation tick with the independent recovery cutoff: genuine PRE 10,
recovery start 0, T+1 1 and POST cutoff 2 failed observation_after_cutoff.

**P2-G FIXED.** The owner now captures immutable bounded decision rows directly
from the original NativeHeartTick execution, original before observation, issued
action/intent, native pending/signal and retained completion. This capture is
independent of guard_results. Rows bind session, occurrence, action frame/action,
before window/frame/context, action tick, execution/guard status, pending signal,
source and completion. Remembered source core/effect and exploratory issued intent
are checked; recovery authorization/configuration/owner match the lineage permit.
The guard table must equal the exact ordered projection of these decisions.
Completion must match independently captured retained execution bindings.
Missing, extra, relabelled or mismatched guard data fails integrity and publishes
UNKNOWN constraints, without a positive guard conclusion.

Genuine native denial uses issued-action/decision evidence without physical apply
or invented completion. Genuine pending or uncertain execution can preserve its
explicit verified past guard approval, but remains BLOCKED without a completed
outcome. Zero decisions remains UNKNOWN. Historical approvals remain facts about
their own occurrences, never permission for a future action. Snapshotting does
not invoke guard, motor transduction, selector, coordinator, CREATE or authority;
_opaque_frame_ref is only the existing pure hash projection, with no ID allocation.
Decision rows are bounded by eight transitions, contain scalar tuples only, and
retain no live world/session/exception or executable authority.

**P2-T FIXED.** selection_cutoff belongs to the actual parent PRE session.
Diagnostic lineage payload version 2 binds pre_cutoff as well as PRE fingerprint,
trigger, issued/consumed permit, owner and recovery identity. POST validates the
parent observation against this parent cutoff, and its own observations/retained
rows against assessment_tick in the recovery session. Same-session monotonicity
and future rejection remain mandatory. Cross-session order follows the verified
PRE→trigger→permit→recovery chain, without comparing independent numeric clocks.
No clock, observation identity or native tick is rewritten. Diagnostic contract
version 3 changes no production/ExpSM schema.

F adds **21 permanent tests**, retaining all previous 83: **104 targeted +424
existing =528 unique unittest PASS**. G1–G8 and T1–T8 are covered together with
pending/uncertain status, permit substitution, independent clock/cross-arm cases,
first-failure re-entry, immutable snapshots and authority/resource boundaries.
Offsets PRE 0/10/25 with fresh recovery 0 give equivalent semantic findings.
The nonzero PRE fixture uses real native world/session ticks; a factual detector
adapter exposes the actual captured no-selection to the existing recovery API,
whose closed NativeShadowEpisode constructor only starts at zero. Recovery action,
T+1, admission and authority are genuine; no synthetic timestamps or outcomes.

Both principal regression methods were run against the preserved pre-F source
with only the new verifier copied into an isolated trial. Guard relabel failed
because integrity incorrectly remained True; independent clocks failed specifically
with observation_after_cutoff. Both pass on corrected source. Independent E probes
were also run before and after F: relabelled foreign/zero-execution guard now has
integrity=False and guard UNKNOWN; genuine PRE 10/recovery 0 now has integrity=True,
real support group 1/2/1, with only the legitimate lifecycle budget BLOCKED status.
Future observations/MISS and cross-arm substitutions remain rejected. Independent
fault probes preserve ordinary trajectory, native exception identity/traceback,
first failure and native-failure recording.

S0–S7 remain as reported above: semantic and production ID parity, genuine MIXED,
E2/below-threshold cases, explicit lineage, R2 support 1, R3 support groups 2/1
and CREATE/readback 3, R4 source 3 at .775, genuine disagreement and bounded
invalid/unknown cases. All 17 closed suites (424 tests) pass. Eight scoring checks
pass separately. Historical Substrate baseline still fails at the same three
runtime imports; it is not reported as a pass. Probes/repeated runs add no tests.

F artifacts: /tmp/rnd029f-h5i39nwo contains the original 628-file/directory
baseline, preserved pre-F copy, two actual failing regression logs, independent
before/after results, closed-suite logs and final fresh-copy/safety checks.
The final verifier and standalone experiment run in a fresh /tmp copy with
identical source bytes. Syntax is compiled in memory; untracked-file whitespace
is checked explicitly. Only the three authorized files differ from the F
baseline; Memory (12 files), weights, closed sources, Stage 1/2, .gitignore,
sf4.py and all 119 .pyc remain unchanged; no checkout directories/files added.
Branch main, expected HEAD and empty staging remain unchanged. The earlier D
artifact loss described above does not apply to this preserved F baseline.

Trust remains synchronous and exclusively owned: independently captured native
facts are not cryptographic authentication against a hostile Python caller able
to replace the entire trusted owner. No durable restart/concurrency protocol,
autonomous policy, calibrated information gain or universal world model is added.

**F checkpoint: OPEN FOR TARGETED REVIEW; superseded by G acceptance and final closure below.**

## Final closure — accepted RND-029/G implementation

**RND-029 — CLOSED.** The experimental contract is:

`authoritative native observation → immutable bounded snapshot → passive epistemic assessment → conditional information target → optional independently authorized observation → genuine POST comparison`.

E0–E6 are independent findings, not mutually exclusive states: E0 describes
sufficiency for current ordinary selection; E1 absence of comparable experience
within checked scope; E2 existing records below eligibility; E3 bounded observed
divergence/disagreement; E4 insufficient independent supporting observations;
E5 potential redundancy; E6 forbidden, invalid and uncertain states. FACT denotes
validated observed evidence, DERIVED a bounded conclusion from that evidence,
CONDITIONAL a target dependent on stated conditions, and UNKNOWN an unsupported
or unavailable outcome. No general curiosity score or invented information-gain
probability is introduced.

### Confirmed S0–S7 results

- S0/S1: ordinary selection/action, physical T+1, feedback, production IDs/counters,
  native resource accounting, Heart lifecycle and terminal validity preserve
  semantic parity. Diagnostics have separately bounded overhead. Diagnostic-only
  faults do not interrupt healthy ordinary execution; native exceptions preserve
  original identity, traceback and failure semantics.
- S2: genuine A HIT → B MISS → A MISS → B HIT → no-selection. Terminal retrieval
  succeeds with two valid candidates, activations .34548333333333336 and
  .34448333333333336 below .35, no ordinary selection, E2 rather than E1, exact
  scoped coverage gap and future observed effect UNKNOWN.
- S3: immutable PRE precedes independent RND-028 authorization. R2 has genuine
  T+1/support 1/gap 1; R3 has three independent occurrences and groups 2/1,
  authorized CREATE/readback record 3; R4 ordinary source 3 activates at .775
  and executes with genuine guarded T+1. These remain separate fresh declared
  context experiments, not continuous autonomous recovery.
- S4–S6: potential redundancy, independent replication versus replay, genuine
  prediction/observation disagreement, temporal/lineage integrity, partial and
  incomplete observations, unknown policy/guard/persistence and fail-closed
  diagnostic conclusions are confirmed. Genuine exact contradictory world
  outcomes remain N/A.
- S7: production RND-021–028 and closed components are unchanged. No automatic
  epistemic recovery hook exists.

### Seven corrections confirmed by independent review G

1. P1: diagnostic exceptions do not cause false native STOP or cancel the ordinary
   action; production tick and ID allocation parity is preserved.
2. P2-A: exact PRE→trigger→permit→recovery lineage rejects cross-arm evidence.
3. P2-B: retained causal/temporal provenance rejects future observations as FACT.
4. P2-C: absent trustworthy guard decision/execution evidence remains UNKNOWN.
5. P2-D: the first terminal diagnostic failure survives later errors and re-entry.
6. P2-G: independently owner-captured native decision/execution binds exact
   session, occurrence, action frame, context, action, tick and status. Relabelled
   foreign guard is rejected; genuine approval/denial remains valid; pending or
   uncertain execution does not become completed.
7. P2-T: PRE/recovery observations use their own cutoffs; inter-session order uses
   lineage. Genuine PRE 10 → recovery 0 is accepted; same-session future is rejected.

G independently exercised GT1–GT7, same-session multi-execution substitution,
PRE offsets 0/25/100 with recovery 0, genuine denial, pending and actual MISS.
Pending recovery refuses POST before T+1. The existing recovery driver propagates
its genuine denial exception without physical apply or fabricated completed POST.

### Authority, evidence and preservation

Assessment owns no executable authority: it does not create an action, permit,
CREATE or recovery request; call production guard/motor; change selector thresholds;
repeat production activation/selection; allocate production IDs; update ExpSM;
invoke acquisition admit/seal/prepare; alter Heart lifecycle; or initiate CREATE/APPLY.
The independently authorized experiment driver performs its own explicit actions.
A positive diagnostic finding is not authorization.

G confirmed **104 targeted +424 existing =528 unique unittest PASS**, plus
**8 scoring/selection semantic checks PASS separately**. Fresh isolated-copy
verifier, standalone experiment, independent guard/clock probes, syntax,
whitespace, exception/GC/resource and passivity checks passed. Closure reuses
those accepted results rather than adding duplicate runs to the unique count.
Both accepted Python SHA-256 values are unchanged before/after documentation:

- scenarios/native_epistemic_need_assessment.py:
  b7746562fc6f9e5c05b89d9cc5ae3c3324c846c94bb8294e2fcda4c602e756fa
- tools/verify_native_epistemic_need_assessment.py:
  54033963c8173e7aef856fa9cec43cdff4e6aa91a80327f77c7aaf4bbd09e1ec

G artifacts were captured in /tmp/rnd029g-review-vskxrxge (verification.json,
probe-results.json and per-suite logs). Earlier F temporary artifacts had been
removed by the environment before G; G did not claim a new pre-correction run.
Temporary artifacts are not durable repository evidence; permanent verification
remains reproducible with the commands above.

Closure preserves all 12 Production Memory files and directory inventory, weights,
Stage 1/2, Heart, selector/activation, recovery authority, closed components, 119
baseline .pyc, the user's unstaged .gitignore change, and ignored/untracked sf4.py
with its documented hash. Only the three explicit RND-029 paths enter the local
closure commit. Historical Substrate FAIL remains at native_bounded_delivery.py,
native_heart_session.py and native_session.py runtime imports; it is not fixed or
reported as PASS. No new violators are introduced.

### Scientific limits at closure

The evidence establishes scoped coverage, conditional targets, genuine independent
support, observation provenance, session-local temporal integrity and diagnostic
passivity in a trusted synchronous experiment. It does not establish autonomous
curiosity/probe planning, expected information gain, generalized novelty,
calibrated success probabilities, universal action utility, counterfactual outcomes,
optimal experiment policy, continuous autonomous recovery, hostile-owner protection,
or concurrent/distributed snapshot consistency. Safety outside the isolated
synthetic experiment is not established.

**RND-029 — CLOSED. STOP AFTER CLOSURE.**
