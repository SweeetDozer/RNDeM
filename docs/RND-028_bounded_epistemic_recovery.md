# RND-028 — Isolated Bounded Epistemic Recovery

2026-11-13. **CLOSED — ACCEPTED FOR CLOSURE after RND-028/E.**

The final closure section below supersedes historical OPEN/review checkpoints.
RND-028/C findings were corrected in D and independently accepted in E.

RND-028/C required correction of P1 lifecycle admission bypass and P2 cloned
single-use ledger. Both are addressed in the correction section below. Historical
first-pass results remain recorded; they do not establish closure.

## Checkpoint and explicit design decision

Read AGENTS.md and the complete RND-028/A chat report. Branch main, parent HEAD
ecd4f7162ed4f8928246cd1c31e0ededb06b1ade. RND-021–027 remain CLOSED.
The user explicitly authorized a new isolated recovery trigger and scoped permit.
This does not authorize automatic production recovery. Only three new files;
no production, closed component, Heart, selector, schema, Stage 1/2 or weight edits.

RND-027 MIXED is genuinely reproduced: acquired A/right and B/left, independent
training sessions, support 2/1 each, authorized CREATE/readback. Four production
actions A/right HIT, B/left MISS, A/right MISS, B/left HIT. Persisted metrics
A=(1,1,.290,.361), B=(1,1,.285,.361). Fifth episode at column 0 retrieves two
valid candidates with similarity .33333333333333337, threshold 1/3. Scores
.34548333333333336 and .34448333333333336 are below activation threshold .35.
Activation is empty; selector .35 returns None. Terminal no_eligible_selection,
zero fifth-episode execution or feedback. Recovery does not lower thresholds.

## Authorization boundary, verified before execution integration

The first nine permanent authority tests passed before adding execution code.
The detector validates the completed genuine native owner, session identity,
terminal category, candidate/activation chain, absence of execution, pending,
unresolved or uncertain state. It performs strict fresh retrieval, checks exact
source set, persisted metrics/core/action/effect/creation provenance and structural
similarity, and confirms ordinary empty activation/selection.

RecoveryTrigger is frozen and binds the original observation/session/window/frame
identities, tick, topology/values, sources and TargetCore fingerprints, complete
authoritative store bytes including metrics, terminal category and retrieval/
activation/selector configuration. Repeated detection of the same outcome has the
same trigger ID. It does not issue permission.

ExperimentalAuthority is a separate explicitly invoked trusted object. Opt-in is
false by default. Its exact-object registry issues at most eight permits/triggers,
never evicts history, and issues at most once for a trigger. RecoveryPermit binds
owner, exact trigger, commands, intent/action/tick bounds and monotonic expiry
(at most 60 seconds). Only (right,) or (right,left,right) schedules are accepted.
The sequence itself is an explicit allowlist, not a learned strategy.

Redemption consumes the permit before external reads/sensor work, so denial,
staleness, expiry, interruption and uncertainty cannot reopen it. Copied permits,
another authority, changed owner/trigger, replay and a recreated session fail.
The first real observation, fresh strict store read and configuration must match
before policy issue. Each subsequent step must preserve memory/configuration and
match the declared synthetic sequence envelope with a real occurrence-bound T+1.
The envelope is a validation expectation, never supplied as observation/evidence.

Trust scope: exclusively owned synchronous Python dependencies and a trusted
experimental authority. Digests are bindings, not hostile-caller authentication.
Registry is transient; a reconstructed authority rejects an old permit object.
There is no durable cross-process issuance ledger or protection against a hostile
caller fabricating an entire trusted experiment. No restart continuation protocol.

## Separate execution integration

NativeHeartSession's RND-022 fallback still requires empty retrieval candidates
and NO_COMPARABLE_RECORDS. It cannot execute this recovery. No fake empty result,
record removal, threshold changes or selector-result substitution occurs.

RecoverySession is an isolated NativeDeliverySession subclass with its own
explicit pulse orchestration. It reuses the owned delivery sensor, time adapter,
ContextMemoryManager, ShortMemory, SyntheticExplorationPolicy.issue and existing
coordinator.execute_exploratory. The driver uses existing internal delivery trace
and unresolved bookkeeping interfaces to publish genuine records/journal bindings
required by RND-021. This is trusted scenario integration, not a newly supported
production API. No monkeypatch to production classes and no automatic Heart hook.
One instance-local apply wrapper counts actual calls, delegating the original.

The original shared topology/guard/transducer/apply path remains authoritative.
Exact issued exploratory intents carry no remembered source/core/prediction.
One physical apply per fresh occurrence; pending tracking; next pulse's real
owned sensor delivery; exact retained transition and journal provenance. Any
unexpected state is terminal STOP. Guard denial consumes admission, does not
fall back or retry. External exceptions that propagate through the coordinator
are bare re-raised; diagnostic reason is fixed and bounded. Coordinator-caught
execution errors retain its existing status semantics, not a fabricated success.

R2/R3 use fresh declared column-0 worlds matching the terminal context. These are
separate context-matched recovery experiments, not continuous continuation of
the original MIXED physical world. Continuous same-session recovery is not claimed.

## Resources and DAR

Existing DAR admits structural comparison work and has no motor authority.
No fake DAR requests are submitted. Motor authority is the scoped permit plus
existing actuation guard. Pure bounded structural validation is synchronous
scenario work, not presented as DAR admission.

| Resource | R2 | R3 |
|---|---:|---:|
| Intents / admitted actions | 1 / 1 | 3 / 3 |
| Physical applies / unique occurrences | 1 / 1 | 3 / 3 |
| Maximum simultaneously pending | 1 | 1 |
| Sensor delivery pulses | 2 | 4 |
| Real consequence observations | 1 | 3 |
| Retained evidence | 1 | 3 |
| Exploration diagnostics | 1 | 3 |
| CREATE calls | 0 | 1 |

Denied guard attempts consume one admitted action with zero physical apply.
Permit is consumed once for the whole sequence. Failure ends the cycle;
new session cannot reset it. No automatic no-selection→recovery loop.
Native delivery journal is finite; acquisition retains default bounded limits
(16 inputs, 8 evidence, 4096 values, 60 seconds), one proposal/request/CREATE.
One acquisition invocation per recovery session, including failure/no support.

## Genuine acquisition and novelty

R2's single observation has support 1 and produces no request/CREATE.
R3's actual trajectory is left→center→left→center, ticks 0→1→2→3,
commands right,left,right, three distinct execution occurrences. All retained
transitions are admitted through unchanged RND-021, including return support 1.
Exact context/action/effect thresholds are 1/1/1; independent minimum support 2.
Full-set conflict checking is retained before prepare/CREATE; no evidence filter.

A separate read-only novelty gate checks current authoritative fingerprint and
all persisted context/action pairs. Exact effect duplicate denies CREATE;
different effect for the same context/action denies CREATE absent conflict policy.
This is an experiment gate, not a claimed built-in writer guarantee. Matching is
exact serialized semantics; near-duplicates/generalized equivalence are outside
scope. Existing source records and their feedback metrics remain unchanged.

R3 creates writer-owned ID 3, context left, action right, effect (-1,+1,0),
support 2. Fresh authoritative readback confirms persisted state. CREATE uses
existing temporary policy-gated writer, never a hand-written learned record.
READBACK_FAILED allows existing read-only reconciliation. WRITE_FAILED, including
failure after possible replace, is terminal even if retry_safe suggests otherwise.
No automatic update of existing records or repeated CREATE after uncertainty.

## R0–R7 and evidence levels

| Case | Result / evidence boundary |
|---|---|
| R0 | Natural MIXED: four applies, 2 HIT/2 MISS, fifth no-selection, no recovery |
| R1 | Missing permit: zero apply/evidence/CREATE, unchanged store; stale/expired/mismatch/replay controls reject |
| R2 | One guarded recovery apply, unique occurrence, actual T+1 and retained transition; Level 1 only |
| R3 | Three applies/T+1, support 2/1, novel authorized CREATE ID 3, confirmed_persisted; Level 2 |
| R4 | Fresh ordinary left context, three retrieval candidates, source 3 selected at .775; one ordinary guarded action and actual center T+1; Level 3 |
| R5 | Retrieval failures, provenance/core corruption, policy/guard denial, pending/uncertain state, missing T+1, stale state/config/context and uncertain persistence stop |
| R6 | One/three-action ceilings, duplicate calls, recreated sessions and repeated detection cannot refresh the same permit/trigger budget |
| R7 | Existing suites unchanged; no automatic integration |

R4 keeps old candidates: their scores remain .34548333333333336 and
.34448333333333336. New exact-context record starts with (0,0,.5,.5), activation
.775 and wins ordinary native selection. Exploration is None. This is a fresh
declared-context re-evaluation, not seamless physical trajectory restoration.
Actual T+1 agrees with the new association here; no reward, utility improvement,
optimal exploration, general usefulness or counterfactual knowledge is claimed.
Level 1 does not imply Level 2/3; the one-probe/no-acquisition control still
produces ordinary no-selection.

## Verification, limitations and safety

Permanent verifier covers boundary classification/issuance/replay, finite budgets,
genuine execution/occurrence/T+1/acquisition, no fake retrieval, novelty duplicate/
conflict refusal, full-set conflict gate, CREATE policy/readback and possible
post-replace failure, propagated exception identity/traceback, bounded diagnostic,
GC of session/world, and failure without fallback. Negative injected world/record/
status cases are not counted as genuine observational evidence.

Run explicitly with PYTHONDONTWRITEBYTECODE=1 python -B. Fixtures/stores/logs only
in isolated /tmp; the standalone scenario prints a bounded JSON result.

Remaining review concerns: experimental driver owns pulse orchestration and uses
internal delivery bookkeeping; exact novelty is not generalized deduplication;
guard checks mode/tick rather than hazards; declared synthetic sequence validation
is environment-specific; no durable restart/replay solution, automatic Heart
recovery, production permission, concurrency support or learned utility policy.

User .gitignore addition for sf4.py remains untouched. sf4.py stays ignored and
untracked, SHA-256 0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
No staging, commit, tags, remote operations or RND-029. STOP FOR REVIEW.

### Historical first-pass verification (before RND-028/C review)

**Feasibility gate PASS; READY FOR ARCHITECTURE REVIEW.** Final verifier:
**36 unique unittest methods PASS** in checkout and fresh /tmp copy. Repeated
runs and historical initial authority runs are not added to the count.

| Existing suite | Unique PASS |
|---|---:|
| RND-021 bounded acquisition | 40 |
| RND-022 exploratory bootstrap | 41 |
| RND-023 first acquired loop | 22 |
| RND-024 outcome feedback | 33 |
| RND-025 competing experience | 40 |
| RND-026 diagnostic bench | 29 |
| RND-027 shadow evaluation | 63 |
| Stage 2 evaluation / APPLY / replay | 15 / 11 / 15 |
| Native retrieval/activation/selection | 5 |
| Policy-gated CREATE | 8 |
| Guarded execution | 8 |
| Stage 1 persistence | 9 |
| Native representation | 10 |
| Native Heart B2 | 23 |
| **Existing total** | **372** |
| **With RND-028** | **408** |

Separate scoring/selection script PASS. Historical Substrate **FAIL** reproduced:
only existing runtime imports in native_bounded_delivery.py,
native_heart_session.py, native_session.py. Not fixed or relabeled PASS.

Regression copy: /tmp/rnd028-regression-zzsfrau5/repo (all existing suites).
Final new verifier copy: /tmp/rnd028-final-nklvvrch/repo; final two Python files
match checkout bytes. The final scalar-validation/experiment additions were
verified by the final 36-method suite; production regression implementation is
unchanged. Additional guard/Stage1/representation/Heart suites ran in final copy.
Logs: /tmp/rnd028-target.log, /tmp/rnd028-regressions.json and each copy's parent.
Standalone R0–R4 evidence: /tmp/rnd028-results.json (occurrences, actual values,
ticks, support, CREATE/readback and ordinary R4 source/score).

Safety baseline /tmp/rnd028b-baseline.json, result /tmp/rnd028-safety.json:
all 622 pre-existing checkout files and directory inventory unchanged; exactly
three new files (625 total). SHA-256/inventory of all 12 Production Memory files,
119 baseline .pyc, weights, Stage 1/2, closed RND-021–027 files and user .gitignore
unchanged. No new cache/lock/service/manifest files or directories in checkout.
AST parse and whitespace checks PASS. main and expected HEAD preserved, staging
empty; Git shows user .gitignore modification and exactly three RND-028 untracked
files. No commit/tag/remote or RND-029. **OPEN FOR ARCHITECTURE REVIEW.**

## RND-028/D — targeted lifecycle and authority correction

**OPEN FOR TARGETED REVIEW. READY FOR TARGETED REVIEW, not closure.**
Only this document, the isolated recovery scenario and its verifier changed.
Read the full RND-028/C review and its original /tmp review_probes.py reproducer.

### P1 root cause and correction

RecoverySession used the existing sensor/control dispatch but omitted Heart
admission checks before issuing/executing exploratory actions. Accepted STOP/PAUSE
therefore closed admission while the driver still performed a physical apply.

The driver now reads admission after sensor/control dispatch, checks it again
after processing the real incoming observation, before intent issue, and directly
before coordinator entry. No dispatch occurs between the final check and execution.
The pre-existing reservation-before-sensor policy is retained: permit consumption
precedes external work, so lifecycle denial cannot leave a reusable authorization.

Denial has the exact built-in reason recovery_lifecycle_denied and state
lifecycle_denied. It creates no new execution, apply or pending occurrence and
cannot invoke acquisition. At tick 0 the sensor's actual initial observation may
be recorded, but no causal evidence or synthetic T+1 is created. The ordinary
time adapter finishes an idle pulse, keeping Heart/world time synchronized.

Explicit experiment terminal policy: STOP cancels the cycle. PAUSE also cancels
this finite recovery cycle instead of allowing resume with the consumed permit.
The recovery owner requests Heart.stop on either denial; the closed production
Heart/PAUSE implementation itself is unchanged. resume/run and recreated sessions
cannot turn the denied cycle back into action.

If an earlier action has already happened, denial never declares it absent.
Actual delivered T+1 for that preceding occurrence can be completed and retained
before cancelling the next action. If no T+1 arrives, existing pending/unresolved
remain visible; no transition is fabricated. In both cases no next action/CREATE.

### P2 root cause and correction

Default deepcopy cloned ExperimentalAuthority's mutable issued-permit registry,
including matching copied token objects. Both ledgers could authorize separate
cycles with identical original trigger/permit IDs.

ExperimentalAuthority now explicitly rejects copy.copy and copy.deepcopy with
TypeError(recovery_authority_noncopyable). RecoverySession likewise rejects both
operations with recovery_session_noncopyable, preventing shallow owner aliasing
and deep authority-bearing session graph cloning. No global registry is added.
Rejection does not mutate the original registry, reservation or permit state.

Copying an immutable permit/trigger alone remains possible. A copied permit
cannot redeem against the original exact-object ledger; copying a trigger cannot
obtain another permit for its already-issued identity. The original issued permit
remains usable once after a failed copy operation; consumed state remains consumed.
Another genuine trigger can still receive a separately issued permit.

This covers ordinary Python copy/deepcopy within a trusted synchronous experiment,
not hostile private-state reconstruction, arbitrary serialization/restart recovery
or cryptographic authentication. No concurrent ownership guarantee is introduced.

### Permanent regressions and original reproductions

The former 36 tests are unchanged in strength. Sixteen new unittest methods cover:

- public ingress STOP and PAUSE before the first action, accepted control plus
  actual sensor in the same pulse, zero guard/apply/pending/evidence/CREATE;
- multi-step STOP/PAUSE after the first action with genuine delivered T+1:
  exactly one retained occurrence and no second action;
- lifecycle cancellation after an apply without delivered T+1: prior pending is
  preserved, not reported absent, with no further action;
- admission changing during fresh state validation and immediately after intent
  issue: the before-issue and final execution gates both prevent apply;
- direct authority copy/deepcopy before and after consumption; exact whole-graph
  deepcopy((authority, trigger, permit)) before and after consumption;
- recovery session copy/deepcopy, immutable token copying, copy failure atomicity,
  another genuine trigger's permit, and GC after denial/rejected copying.

The new STOP, PAUSE and whole-graph tests ran against the preserved pre-correction
scenario and all three failed, reproducing C's defects. With corrected code they
pass. Existing exception identity/traceback, uncertainty/no retry, acquisition,
novelty/conflict and normal R0–R7 controls remain active.

Updated targeted count: **52 unique unittest PASS**. Existing regressions:
**372 unique unittest PASS**; combined **424 unique PASS**, repeats not summed.
Scoring/selection script passes separately. Fresh /tmp targeted validation uses
the same final Python bytes. Historical Substrate FAIL remains the same three
runtime imports; no new violators and no claim of PASS.

R0–R4 remain genuine: natural MIXED 2 HIT/2 MISS and fifth no-selection;
R1 zero unauthorized applies; R2 one guarded apply/T+1 and no CREATE;
R3 three unique occurrences on 0→1→0→1, full-set support 2/1, novelty-gated
authorized CREATE ID 3/readback with records 1/2 preserved; R4 ordinary source 3
at .775 and actual guarded consequence. R2–R4 remain separate fresh-world,
declared-context experiments. No continuous autonomous recovery or general
usefulness claim is added.

Correction baseline and pre-correction copy:
/tmp/rnd028d-correction-lcaz8_c4/baseline.json and pre-correction/.
Pre-correction failures: pre-correction-regressions.log in that root.
Targeted checkout log: /tmp/rnd028d-target.log.
Final validation, original-equivalent probes, regression logs and safety report
are kept under the correction root, exclusively outside checkout.
Final copy: final-validation/. The corrected-review-probes.json confirms accepted
STOP/PAUSE each produce zero intents/applies/observations/pending, and whole-graph
deepcopy rejects while the original permit still executes once. Nominal R0–R4
results are in nominal-results.json; all suite results are in regressions.json.
Safety result: safety.json. AST comparison confirms the former 36 test methods
are unchanged; only 16 new methods were added. Final Python files match the
validated copy byte-for-byte.

Safety: only the three permitted RND-028 paths may differ from the correction
baseline. Production Memory inventory/SHA-256 (12 files), weights, Stage 1/2,
closed RND-021–027, production Heart/selector/execution, 119 baseline .pyc,
user .gitignore and root sf4.py are preserved. No new checkout files/directories,
cache/lock/service/manifest artifacts. Expected main/HEAD and empty staging remain.
No commit, tags, remote operation or RND-029. **STOP FOR TARGETED REVIEW.**

## Final closure — CLOSED

2026-11-13. **RND-028/E verdict: ACCEPTED FOR CLOSURE. RND-028 CLOSED.**
Architecture review and final targeted authority/lifecycle review are complete.
P1/P2 are corrected and independently verified; no blocking findings remain.
Closure changes only this document. Accepted Python source is unchanged.

### Accepted architecture and permission boundary

genuine no-selection → verified epistemic insufficiency → separate scoped
authorization → bounded exploratory execution → actual T+1 → independent
evidence → optional policy-gated CREATE → ordinary native selection.

**Insufficient knowledge can justify requesting authorization; it is not itself
authorization to act.** The trusted experimental authority issues a separately
opted-in, single-use permit bound to exact trigger identity, owner, context,
authoritative memory including metrics, configuration, declared commands, lifetime
and bounded sequence. Existing guarded execution remains authoritative. DAR does
not grant motor authority. No automatic Heart recovery hook, change to RND-022's
no-candidates exploration trigger, or new production execution authority exists.

### Three independently demonstrated levels

- **Level 1, R2:** one separately authorized intent, one guarded physical apply,
  unique occurrence, actual sensor T+1 and retained ShortMemory transition.
  Support 1; no CREATE.
- **Level 2, R3:** three authorized actions and independent occurrences on actual
  trajectory 0→1→0→1, with genuine T+1 after each. All three transitions admitted,
  support groups 2/1, full-set conflict checking and persisted novelty/conflict
  gate. One authorized CREATE gives writer-assigned ID 3, fresh confirmed readback,
  with original records 1/2 unchanged. Novelty guarantees apply only to the
  exclusively owned isolated single-writer experiment, not concurrent global dedup.
- **Level 3, R4:** fresh authoritative ExpSM, production retrieval/native activation
  and ordinary DecisionSelector select source 3 at .775. Ordinary guarded execution
  obtains actual T+1. R2–R4 use fresh declared-context worlds; this is not continuous
  autonomous recovery of the original session or proof of general usefulness.

R0 genuine MIXED remains 2 HIT/2 MISS followed by natural fifth no-selection.
R1 remains zero recovery actions without permission. R5/R6 reject forbidden
triggers, invalid/stale/expired/mismatched permits, lifecycle denial, replay,
cloning and budget exhaustion. R7 preserves the closed production trajectories.

### P1/P2 closure and negative guarantees

**P1 CLOSED:** the former STOP/PAUSE admission bypass is fixed by current admission
checks after control dispatch, before intent issue and immediately before
execution. Tick-0 STOP/PAUSE produce zero intents/applies/pending/evidence/CREATE.
After the first action they prevent the next action; genuine preceding T+1 remains
valid, and missing observation leaves prior pending visible rather than falsely
claiming no action. Both controls terminally cancel this finite experimental cycle;
resume or a new session cannot restore its permit allowance.

**P2 CLOSED:** the former whole-graph deepcopy cloned a usable independent ledger.
The independent pre-correction probe confirmed two applies with identical
trigger/permit IDs. Authority/session copy and deepcopy now reject; whole-graph
deepcopy cannot create a second usable ledger. Rejected copying preserves original
permit state: an issued permit works once; consumed/replayed permits remain invalid.
This is a trusted single-process copying contract, not hostile-Python protection.

Retrieval/provenance failures are not triggers. Guard/policy denial is not bypassed.
Stale context/memory/config invalidates permission. Pending/unknown execution
does not allow blind retry. Uncertain persistence does not prove absence of a
record, and possible unconfirmed CREATE is not repeated. Duplicate/conflicting
experience is refused by the isolated novelty gate. Exhausted triggers cannot
automatically create a new cycle or renewed allowance.

### Evidence and accepted implementation

Independent RND-028/E validation confirmed **52 targeted + 372 existing = 424
unique unittest PASS**; repeated runs/probes are not summed. Scoring/selection
passes separately. Public-ingress lifecycle and whole-graph copying reproducers
pass after correction; the preserved pre-correction probe confirms the original
cloning defect. R0–R7, exception identity/traceback, bounded diagnostics, GC,
resource boundaries, syntax and whitespace checks pass.

Final review evidence: /tmp/rnd028e-review-wq1fzgns/regressions.json,
independent-probes.json, pre-correction-copy-reproduction.json, exception-gc.json
and safety.json. Closure first compared all 625 checkout files and the complete
directory inventory with the accepted E baseline: exact match. Therefore no
unnecessary repeat of the full regression is performed for this document-only edit.

Accepted Python SHA-256:

| File | SHA-256 |
|---|---|
| scenarios/bounded_epistemic_recovery.py | d9b4410fedccf68ffc5f5615d84a9f0b34ddd975e858218634819e9ebfeeb4f7 |
| tools/verify_bounded_epistemic_recovery.py | f14479191bc41f45b7d1f1ecb35407cd87f30e874d1c29a6479bd59362c15839 |

### Limits, safety and local commit scope

Not demonstrated: continuous autonomous recovery, autonomous choice to explore,
utility/reward optimization, general behavioral improvement, safety in arbitrary
environments, durable cross-process replay protection, or concurrent-safe global
semantic deduplication. No claim of full curiosity or independent goal formation.

Production Memory's 12 files/directory inventory, weights, Stage 1/2, closed
RND-021–027, production Heart/selector/coordinator, ExpSM schema and all 119 ignored
baseline .pyc remain unchanged. No new cache/lock/service/manifest artifacts.
Historical Substrate FAIL remains open at the same three runtime imports in
native_bounded_delivery.py, native_heart_session.py and native_session.py; no new
violations and no claim of PASS.

Root sf4.py remains ignored/untracked and untouched, SHA-256
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
The separate user .gitignore diff is preserved byte-for-byte, excluded from staging
and commit. The final tracked working tree is intentionally still modified by it.

One authorized local commit on main from parent
ecd4f7162ed4f8928246cd1c31e0ededb06b1ade, message:
feat(learning): add bounded epistemic recovery.
Exactly three committed paths: scenarios/bounded_epistemic_recovery.py,
tools/verify_bounded_epistemic_recovery.py and this document. Full staged diff,
explicit path list and whitespace are checked before commit; staging is checked
empty afterwards. Closure baseline: /tmp/rnd028-closure-o8j2tfa_/baseline.json.
The resulting commit identity is reported in the final response/Git history.
No tags, remote operations, automatic recovery, new exploration policy or RND-029.

**RND-028 CLOSED. STOP AFTER CLOSURE.**
