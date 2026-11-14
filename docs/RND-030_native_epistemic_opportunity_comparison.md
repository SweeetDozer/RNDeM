# RND-030 — Bounded Epistemic Opportunity Comparison

2026-11-14. **RND-030 — CLOSED.**

Independent RND-030/I: **ACCEPTED FOR CLOSURE**. Final closure and verification
provenance are recorded in the RND-030/J section. Earlier OPEN/READY statements
below are historical checkpoints, superseded by J. RND-021–029 remain CLOSED.
Comparison contract v2; ordered profile CONFIRMED_SUPPORT_COMPLETION_GAP:v1.

**Comparison ≠ preference ≠ authorization.**
**Support gap ≠ expected information gain.**
**Evidence deficit ≠ expected number of physical actions.**
**RND-030 is not autonomous curiosity.**

## Checkpoint and feasibility

Read local AGENTS.md, the complete RND-030/A report in the chat, RND-028/029
contracts and relevant RND-024–027/native interfaces. Branch main, expected HEAD
4409b0f0e820ca1ac0cb1994761a53130834485a; empty staging; only the existing user
.gitignore modification. RND-021–029 remain CLOSED.

The pre-implementation gate used genuine acquired records and the MIXED trajectory
in /tmp/rnd030b-id34s4yh. The original PRE had one conditional target, empty
admitted evidence and empty grouping_policy. Detached reassessment with the actual
left context and the two distinct retrieved candidate action representations
returned two integrity-verified coverage questions. No closed interface change was
needed. **Feasibility gate PASS.**

RND-029 compare() remains a PRE/POST observational evaluator, not an inter-target
comparator. RND-030 adds a separate module and verifier, plus this document only.

## Trust boundary and native inputs

native_source(input, assessment) projects exact frozen RND-029 v3 envelopes into
built-in scalar/tuple source packets. It recomputes the detached assessor and
requires full assessment equality, including integrity, fingerprints, selection,
timeline, guard and lineage results. It does not read a live world or owner.

The pure compare(request, trusted_sources) boundary additionally requires exact
canonical packet equality with a separately supplied trusted capture allowlist.
An integrity_verified flag or a self-consistent hash is insufficient. Altered
source/input pairs must still match the original retained capture. Result packets
are rehydrated only into scalar-only RND-029 dataclasses for independent validation.

ComparisonOwner receives these inputs at the actual DiagnosticOwner capture
boundary, before the original selector return continues to ordinary execution.
It stores bounded immutable reports and scalar timing observations only. The
explicit serialized instrument() context temporarily supplies an experimental
DiagnosticOwner subclass, restores the previous factory in finally, and delegates
the original capture. No production file/class or native return object is changed.

This is trusted synchronous experiment ownership, not hostile-Python security,
cryptographic authentication, durable receipt storage or concurrent snapshot
isolation. A caller controlling both source packets and the trusted allowlist
controls the trust root. CURRENT means coherent authoritative state **as of the
captured cutoff**; a pure detached comparator cannot discover later external file
changes without a new trusted capture.

Native inputs include full bounded authoritative store bytes, store/config
fingerprints, actual observation and parent selection scopes, session-local
cutoffs, native candidate representations, retained/admitted transitions,
occurrence bindings, guard decisions, constraints, history limits and recovery
lineage. Retained transitions are not automatically admitted support.

## Contract v2 (D correction; ordered profile remains v1)

ComparisonInput is a frozen envelope containing:

- Up to four detached source tuples and four raw target declarations.
- Bounded dependency declarations.
- CURRENT or explicitly HISTORICAL mode; explicit fixture-origin marker.
- Exact integer comparison contract version 2.

Untrusted input is checked at compare(), including inputs constructed with invalid
field values. Only exact built-in None/bool/int/finite-float/str/tuple values are
accepted inside the envelope; mutable containers, subclasses, callbacks, owners,
exceptions and tracebacks are rejected before canonical serialization.

A declaration contains source identity, display label, question kind, exact
context/action, represented effect hypotheses, evidence contract and completion
predicate. Supported question kinds are MISSING_ASSOCIATION,
SUPPORT_CONFIRMATION and DISAGREEMENT_VERIFICATION. Completion predicates are
respectively exact persisted association, matching independent support threshold,
and independent disagreement verification. They are not interchangeable.

Native MISSING_ASSOCIATION requires exact absence plus a source target, actual
current-context/native-candidate action, or actual support-group grounding.
SUPPORT_CONFIRMATION requires a genuine admitted group with the exact effect.
DISAGREEMENT_VERIFICATION requires a genuine bound native MISS or exact persisted
same-context/action prediction divergence. Arbitrary future hypotheses are refused.
Generic semantic contradiction and different-action prediction conflicts are not
implemented. Disagreement facts are filtered to the target's actual pair.

ComparisonReport is frozen and contains:

- Comparison identity, profile/version, mode and explicit origin.
- Source identities/fingerprints, actual context, scopes/cutoffs, observations,
  execution/guard provenance, lineage and completeness/history limitations.
- Canonically ordered targets with question and snapshot identities plus their
  canonical payloads.
- FACT/DERIVED/CONDITIONAL/UNKNOWN criterion rows: coverage, support, required
  support, deficit, occurrence references, contract, constraints, selection
  relevance, redundancy, scoped disagreement, resource ceilings and unknown costs.
- Pairwise criterion facts, scoped relation and reasons; typed bounded graph.
- Rejection/failure information, unknown future parameters and resource usage.
- Immutable canonical_input: contract/profile version, mode/origin, source identities,
  deduplicated canonical declarations and the complete verified canonical graph.

Successful reports accept the validated canonical targets, collapsing duplicate
aliases. Failures reject ALL_DECLARATIONS, publish no targets/pairs/dominance and
retain only a bounded fixed reason. There is no partial ranking after overflow.
No report contains a live production owner, permit, exception or traceback.

## Question identity, snapshot identity and deduplication

Question payload: store namespace, exact context/action, question kind, represented
effects, evidence-contract identity, completion predicate and applicable native
hypothesis/disagreement references. A SHA-256 question key accompanies that payload.

Snapshot payload: question key, assessment/input identity, store/config/evidence
fingerprints, actual session/observation scope and assessment cutoff. Its digest
identifies a version, not a global durable production entity.

Labels are excluded from semantic identity. Different kinds on the same pair are
different questions. Different labels for the same question/version collapse.
Conflicting canonical payload under one digest/key fails closed; hashes never
replace payload comparison. Local candidate/proposal IDs are not global identity.
Hidden semantic equivalence is not inferred.

Different cutoffs are different snapshots and their evidence is not added together.
CURRENT sources must share namespace, authoritative store/config, actual scope,
cutoff and evidence/retention state. HISTORICAL mode requires exactly a validated
native PRE/POST pair and the existing RND-029 compare() lineage checks. It produces
no current dominance. Cross-arm R2/R3 joining is rejected.

Canonical order is question key then snapshot identity. Source and descriptor
permutations preserve semantic digest, target facts, relations and graph. Labels
can repeat across source snapshots; edge endpoints may use (source identity,label),
or an unambiguous label shorthand. Conflicting labels within one source are refused.
Independent runs have different genuine source/session identities and need not
produce equal digests or equal A/B orientation.

## Ordered profile and descriptive facts

The sole ordered profile is CONFIRMED_SUPPORT_COMPLETION_GAP:v1:

    gap = max(0, required_support - confirmed_independent_support)

It applies only to SUPPORT_CONFIRMATION questions with a verified common exact
context/action/effect grouping contract, known required support, adequate evidence
completeness, common completion semantics and a coherent current scope.

A_DOMINATES_B means only that A has a smaller confirmed deficit. The reverse
orientation is symmetric. Equal deficits yield EQUIVALENT_WITHIN_SCOPE, not target
identity. Transitivity holds within one fixed profile/contract/snapshot domain.
On targets this is a preorder; the antisymmetric partial order is on equivalence
classes of the profile coordinate. Cross-domain transitive inference is forbidden.

Native PRE grouping_policy=() is preserved. The future acquisition constant 2 is
never substituted. No additional PRE evidence-contract issuer is implemented;
without a verified native contract, required support stays UNKNOWN. Zero support
for a not-yet-observed exact effect is not invented in a native PRE.

Relations distinguish:

- INCOMPARABLE: different objectives/contracts, or an explicitly historical pair.
- INSUFFICIENT_EVIDENCE: missing required support/complete support, or no applicable
  support-completion question.
- COMPARISON_BLOCKED: invalid integrity, capture binding, incoherent CURRENT
  snapshots, unsupported contract, malformed input, graph cycle or resource overflow.
- NO_TARGETS and SINGLE_TARGET: no pairwise ranking.

C1 coverage, C3 scoped disagreement, C4 redundancy, C5 costs/ceilings, C6 feasibility
and C7 relevance remain descriptive. There are no weights or scalar curiosity
scores. Native confidence/activation/repeatability are not success probabilities;
RND-026/027 do not provide a calibrated world model or hidden alternative outcomes.
Starvation/history gaps do not prove low reliability.

Denied guard/policy, STOP/PAUSE, pending, uncertain execution/persistence or exhausted
budget remain visible separately from the information relation. A forbidden target
is not assigned zero information value. Support dominance does not authorize an
observation or recommend physical retry. Physical costs and future authorization
remain UNKNOWN. Verified recovery lineage exposes declared intent/action/tick
ceilings; past guard passes are never future permission.

## Bounded overlap/dependency

Graph relation kinds: KNOWN_STRUCTURAL_DEPENDENCY, CONDITIONAL_DEPENDENCY,
POTENTIAL_OVERLAP, OBSERVED_OVERLAP, UNKNOWN.

Known support-before-proposal dependency is accepted only for the same compatible
pair and evidence contract. Its reason explicitly preserves separately authorized
CREATE/readback and later ordinary reevaluation; success is not guaranteed.
Conditional dependencies require a known positive deficit and compatible
observation predicate. They say "if a new independent matching observation", not
that it will occur.

Potential overlap requires compatible exact observation predicates. Disjoint exact
effects do not gain overlap merely by sharing context/action. Observed overlap
requires shared verified occurrence references. One occurrence remains one
occurrence even when it supports two different question kinds. Repeated exact
fixture delivery deduplicates; changed content under one occurrence is rejected.
Native occurrence integrity remains RND-029's existing validated contract.

Observed-overlap completeness is limited: occurrences in target facts are
matching-support references, not all relevant observed references. A broad missing
association question with no effect hypothesis can retain no matching-support refs
even when the actual observation is relevant to it. Such a pair may expose only
POTENTIAL_OVERLAP. D preserves this conservative contract: no automatic expansion
of observed overlap, no false observed edge, and no duplicated independent support.

A bounded closure rejects prerequisite cycles; UNKNOWN/overlap edges are not
executable dependencies. No recursive dependency expansion, motor schedule or
multi-step experiment planner is produced.

## Resource and exception safety

| Resource | Maximum |
|---|---:|
| Source assessments / trusted capture entries | 4 / 4 |
| Raw target declarations, before deduplication | 4 |
| Unique unordered pair comparisons | 6 |
| Unique retained/admitted evidence occurrence references | 32 |
| Dependency plus overlap edges, including inferred edges | 12 |
| Total input including trusted capture payload | 1 MiB |
| Result payload | 128 KiB |
| Scalar nodes / nested tuple depth | 120000 / 32 |
| Successful diagnostic events per owner | 64, plus one latched failure |

RND-029 v3 limits remain effective: 131072-byte store, 16 records, corresponding
8-transition limits, nine observations, scalar/depth/type limits and native
120-pair assessment work bound. Each source is independently assessed once per
compare call (at most four/480 native bounded pair checks); declarations then use
cached validated sources. Target pair work is at most six; cycle closure at most
four cubed. Canonicalization follows a bounded scalar walk, with an incremental
size check and an exact encoded-byte check. Work bounds are not a CPU deadline.

The input ceiling includes both supplied sources and trusted snapshots; therefore
some combinations below individual source ceilings can still exceed the aggregate
ceiling and are rejected. No silent truncation or fallback default is used.

Failures use prevalidated immutable templates prepared at import time. Exceptions
from comparison, canonicalization and report construction cannot leak via terminal
failure construction. Error text is fixed and never uses arbitrary exception
formatting. ComparisonOwner preserves the first diagnostic failure object and
stops later comparisons. Diagnostic-only exceptions do not surround or replace
native retrieval/activation/selection/execution calls. Primary native exceptions
retain their identity and propagate through the existing RND-029 native boundary.

Reported bytes/nodes/validation counts measure diagnostic work. Bounded per-event
elapsed nanoseconds are kept separately by the experimental owner, excluded from
semantic identity; one run is not a portable performance guarantee. DAR admits
structural internal work, not motor probes. This module submits no DAR requests
and treats internal retained cells/work as distinct from physical probe cost.

## S0–S8 evidence

| Case | First-pass result |
|---|---|
| S0/S1 | Genuine MIXED HIT/MISS/MISS/HIT then fifth no-selection; independently valid terminals; complete semantic, resource and production ID call-order parity |
| Diagnostic fault | Injected comparator-only error yields BLOCKED and no positive targets; ordinary native trajectory and ID order remain identical |
| S2 single | Original PRE contains one missing exact persisted pair; SINGLE_TARGET and no pairs |
| S2 multiple | External descriptors from actual left context and native candidate right/left actions yield two grounded coverage questions; INSUFFICIENT_EVIDENCE for support ordering, no information-value winner |
| S3 genuine R2 | One genuine guarded apply/T+1; support 1, required 2, gap 1; no CREATE |
| S3 genuine R3 | One POST snapshot contains groups (2,2,0)/(1,2,1); scoped completion order is possible there; external CREATE/readback source 3 and ordinary R4 .775 remain native results |
| S3 contract fixtures | Explicit CONTRACT_FIXTURE origin: zero/one/two support, gap 2/1, equivalence, orientation, transitivity and equivalence classes; never counted as native observations |
| S4 | Different objectives/contracts and historical comparisons are incomparable; unknown/incomplete support is insufficient; unknown costs/outcomes stay unknown |
| S5 | Question/version identity, alias dedup, canonical permutations, genuine shared R2 occurrence, compatible/disjoint predicates, structural/conditional dependency and cycle rejection pass |
| S6 | Tampered flags, capture bindings, store/config/completeness/time, malformed/bounded data and unsupported grouping fail closed; genuine guard denial/pending/uncertain execution remain explicit; no authority calls |
| S7 | PRE report captured before external permit issuance; actual lineage checked; separate POST reports genuine increments without changing PRE |
| S8 | All 528 existing unique unittest PASS; closed implementation bytes remain unchanged |

R2 and R3 are fresh independent declared-context native experiments. Their support
histories are never pooled and they are never presented as one CURRENT snapshot.
Two distinct positive native deficits with a common contract are not claimed.
Different coverage questions do not establish statistical independence of outcomes.
The left/left descriptor does not enlarge RND-028's action allowlist.

S7 separately reports support-threshold observation and question completion. After
R3 the threshold is met but the original missing-persisted-association question is
still unresolved in POST before CREATE. Neither future effect, required support,
permit, actual costs, CREATE nor R4 selection is backfilled into PRE.

## Verification

Run from repository root, with bytecode writes disabled:

    PYTHONDONTWRITEBYTECODE=1 python -B tools/verify_native_epistemic_opportunity_comparison.py
    PYTHONDONTWRITEBYTECODE=1 python -B -m scenarios.native_epistemic_opportunity_comparison

Historical B/C verifier: **90 unique unittest methods**. Existing regression baseline:
**528 unique unittest methods**, all rerun in this implementation pass. Combined:
**618 unique unittest PASS**, counting identities once, not repeated checkout or
fresh-copy runs. Scoring/selection has **8 semantic checks PASS separately**.

Existing suites: bounded acquisition 40; exploratory bootstrap 41; first acquired
loop 22; outcome feedback 33; competing experience 40; confidence diagnostic 29;
shadow evaluation 63; bounded recovery 52; epistemic assessment 104; native feedback
evaluation/APPLY/replay 15/11/15; retrieval 5; policy-gated CREATE 8; guarded
execution 8; Stage 1 persistence 9; native representation 10; native Heart B2 23.

Targeted verifier and standalone experiment are also run on byte-identical Python
files in a fresh isolated /tmp copy. AST syntax and whitespace checks pass. All
writable stores/logs/registries are isolated /tmp fixtures. Test negatives reach the
actual comparator boundary; fixture provenance is not passed off as world evidence.

Artifacts: /tmp/rnd030b-id34s4yh: baseline.json, target-final.log,
standalone-final.json, regressions.json and per-suite logs; fresh-validation/
contains the isolated checkout, fresh targeted/experiment logs and verification
results. Temporary artifacts are review evidence, not durable repository inputs.

## Production/Git preservation and limitations

Exactly three new paths are authorized: the isolated scenario, verifier and this
document. No closed source, production Memory, weights, Stage 1/2, Heart, selector,
activation, schema, RND-028 authority or RND-029 assessor is edited. All pre-existing
628 checkout files and directory inventory are checked against the initial hash
baseline; 12 Production Memory files and 119 baseline .pyc remain unchanged.

sf4.py remains ignored/untracked with SHA-256
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
The user's .gitignore diff is preserved. Expected main/HEAD and empty staging
remain; no service/cache/lock/manifest files or directories are introduced.
Historical Substrate FAIL remains the same three runtime imports in
native_bounded_delivery.py, native_heart_session.py and native_session.py. It is
not fixed or reported as PASS; there are no new violators.

Not established: universal information value/ranking, expected information gain,
matching probabilities, physical action costs, semantic novelty/embedding,
statistical independence, autonomous probe choice, arbitrary-world safety,
continuous recovery, durable cross-process receipts, concurrent ownership or
protection from a malicious owner controlling trusted capture inputs. The
experimental factory instrumentation is serialized and scenario-local. More
independent native support-gap cases and any new decision policy need separate
review. Successful POST observations do not validate a universal PRE ranking.

**RND-030/D — STOP FOR TARGETED REVIEW.**
No commits, tags, remote operations, RND-030/E or RND-031.


## RND-030/D — targeted correction evidence

Read local AGENTS.md, the complete A/C chat reports, B documentation and the two
independent C reproductions before editing. Checkpoint main/HEAD
4409b0f0e820ca1ac0cb1994761a53130834485a matched; staging was empty. Only the three
existing untracked RND-030 paths are edited. Full pre-correction source and the
631-file hash/directory baseline were retained in
/tmp/rnd030d-correction-3p_c9gax/pre-correction and baseline.json.

### P2-I: native canonical identity

Root cause: validators constructed normalized native values but the adapter hashed
the original raw context/action/effect tuples. Thus native equality accepted
integer/float aliases or signed zeros while question digests distinguished them.
Support aliases became two questions instead of one deduplicated question.

The order is now bounded raw input -> native validation/normalization -> canonical
copies -> grounding -> question/snapshot identity -> deduplication -> comparison.
canonical_patterns uses the unchanged SerializedNFPContextV1,
SerializedNFPActionV1 and SerializedObservedEffectV1 constructors. Their accepted
numeric components become native floats. Equal signed zeros become positive 0.0.
This is the only additional equality normalization: no decimal rounding, tolerance,
embedding or uncontrolled str/float conversion. Native-distinct values, including
an effect component of 1e-30 versus zero, remain different. Topology dimensions
retain native integer semantics; shapes/modalities are not coerced.

Bool values and numeric subclasses do not become aliases; nonfinite/malformed
values are rejected. Grounding and evidence matching then use the canonical
copies. Source packets, fingerprints, native observations and original assessments
are never normalized in place. Authoritative source bindings remain exact: two
independent captured observations do not become one snapshot merely by equal
pattern values.

Canonical patterns feed the question payload and thereby snapshot identity,
canonical target order, graph endpoints and semantic digest. Native hypothesis
reference IDs stay exact; effect-valued hypotheses use the same normalization.
Different question kinds, effects, grouping contracts and completion predicates
remain distinct. Labels remain absent from identity. Same-question raw aliases
collapse even when an edge names an alias label; endpoints bind to the surviving
(question key,snapshot identity). Conditional prerequisite self-cycles created by
alias collapse are rejected, rather than preserving a fabricated second target.

Question and snapshot digest collisions are separately checked against canonical
payloads across all accepted targets, not only one combined dictionary key.
Hashes remain consistency bindings, not authentication.

### P2-G: full canonical PRE graph binding

Root cause: post_evaluation rebuilt declarations but discarded declared graph
edges before comparing the reconstructed PRE result. A genuine two-target PRE
with an UNKNOWN edge therefore failed despite valid recovery lineage.

Comparison contract version 2 now stores canonical_input in the frozen report.
It records the verified canonical declarations, exact source identities and full
canonical graph, including question/snapshot endpoints, kinds and reasons/evidence
references. Both inferred and declared edges are preserved after validation and
canonical sorting. This payload is part of comparison identity; it is not a graph
supplied independently by POST.

POST replays declarations and the saved canonical graph through compare(), which
rechecks grounding, grouping, overlap evidence, prerequisites and cycles. Endpoints
must match the PRE question/snapshot identities. Recomputed graph reasons and all
semantic report fields are compared using exact canonical serialized payloads,
including identity and canonical_input; only raw-input resource accounting is
excluded. This also rejects metadata retyping such as False for cutoff 0: numeric
pattern equivalence does not permit weakening provenance types.

Changing displayed edges, saved edge kind/endpoints/reasons, source binding,
adding/removing edges, or changing both graph copies while retaining the original
identity is rejected. Raw edge order is normalized before the original report is
created. Replaying a valid graph does not allocate another occurrence or support.
An empty graph remains valid. The old PRE report is never rewritten.

No POST observation is used to reconstruct PRE. The existing native.compare()
lineage check still runs after full PRE revalidation. Cross-arm inputs and future
PRE observations remain invalid; PRE tick 10 -> fresh recovery tick 0 is preserved.
This POST API accepts one exact native parent packet. Missing canonical_input
returns COMPARISON_BLOCKED/pre_contract_missing; unavailable additional parent
packets return COMPARISON_BLOCKED/pre_contract_sources_unavailable. It does not
heuristically rebuild missing source data or silently accept a legacy graph.

The original trusted driver holds the immutable PRE report before permit issuance.
As before, a hostile caller replacing the whole trusted capture and original report
controls the trust root; no new authentication or durable registry is claimed.

### Permanent and independent validation

The 90 original test methods retain their AST bodies unchanged. **35 new methods**
exercise the actual comparator/POST boundaries. Updated targeted verifier:
**125 unique unittest PASS**. Existing closed regressions: **528 unique unittest
PASS**, rerun in D. Combined **653 unique unittest PASS**, identities counted once.
Eight scoring/selection semantic checks pass separately; repeated/fresh/probe runs
are not added to the unique count.

Four new native regressions were also run against the saved pre-correction scenario
with the new verifier: integer context alias, signed-zero action alias, actual R2
effect alias and the exact UNKNOWN-graph-to-POST case. They produced three assertion
FAIL and one pre_report_binding error before correction. All four pass afterward.
This red-before evidence applies to these four cases, not an asserted run of all
35 new tests on the old implementation.

| D case | Confirmed result |
|---|---|
| I1/I2 | Genuine PRE integer/float and signed-zero aliases -> one question, no extra pair |
| I3 | Genuine R2 effect alias -> one support question, support 1, one evidence reference |
| I4/I5 | Actual left/right versus left/left and different question kinds remain distinct; no rounding of distinct effects |
| I6-I9 | Snapshot distinction, conflicting bindings, permutations and independent question/snapshot collision checks pass |
| G1/G2 | Same genuine two-target PRE with/without UNKNOWN graph both bind to actual R2 POST |
| G3-G5 | Modified edge kind/endpoints, added/removed edges and altered contract/reasons are rejected |
| G6 | Equivalent raw edge permutations have identical canonical contract/digest and POST evaluation |
| G7-G10 | Wrong arm/future PRE/cyclic aliases reject; R2 support remains (1,2,1) |
| Combined | Numeric aliases named by graph edges bind to the canonical nodes; original PRE target references/digest survive POST unchanged |
| S0-S8 | Ordinary semantic/resource/ID parity, genuine independent R2/R3, no future support default, scoped profile, faults/GC and closed regressions retained |

The C independent probes were copied into the D temporary root and rerun against
corrected source. Integer/float and signed-zero probes now report SINGLE_TARGET;
R2 support alias has no pair relation and support stays 1. The graph probe reports
ACCEPTED with and without the edge. Math/bounds probes remain explicitly contract
fixtures. These temporary probes are not permanent unittest identities.

Targeted verifier and standalone experiment also pass on byte-identical final
Python files in a fresh /tmp copy. Syntax/whitespace and safety inventory checks
pass. All 631 original checkout paths/directory entries remain except the authorized
content changes to the three RND-030 files; no paths are added or removed. The 12
Production Memory files, 119 .pyc, weights, Stage 1/2, closed RND-021–029, user
.gitignore and sf4.py remain byte-identical. main/HEAD and empty staging remain.
Historical Substrate FAIL stays at the same three runtime imports, with no new
violators and no claim of PASS.

D artifacts: /tmp/rnd030d-correction-3p_c9gax contains baseline.json,
pre-correction/, red-before.log, target-final.log, standalone-final.json,
probe-results.json, graph-post-results.json, math-bounds-results.json,
regressions.json/per-suite logs, fresh-validation/ and safety.json. Temporary
artifacts are review aids; the permanent verifier reproduces the contracts.

The ordered profile remains CONFIRMED_SUPPORT_COMPLETION_GAP:v1. Genuine R3 still
has left/right gap 0 and center/left gap 1 under the same exact contract; this is
completion proximity only. R2/R3 histories are not pooled. PRE without a verified
grouping contract remains insufficient. Question identities stay fixed when
question kind/effects/contract/completion remain fixed; a new support-confirmation
question after observation is a different question, while POST evaluation retains
the original PRE target identity. No observed-overlap completeness expansion,
probabilistic information gain, universal preference, motor planning or additional
authority is introduced.

**READY FOR TARGETED REVIEW. OPEN FOR TARGETED REVIEW. STOP.**
No RND-030 closure, RND-030/E, RND-031, commit, tag or remote operation.


## RND-030/F — bounded unsupported PRE version handling

**OPEN FOR TARGETED REVIEW. READY FOR TARGETED REVIEW, not CLOSED.**
Read local AGENTS.md, the current RND-030 documentation and E's conclusion before
editing. main/HEAD 4409b0f0e820ca1ac0cb1994761a53130834485a matched, staging was
empty, and the user's .gitignore/sf4.py state was preserved. Only the same three
RND-030 paths are edited. The full pre-correction source and 631-file baseline are
retained under /tmp/rnd030f-correction-vze9jwjc.

### Remaining P2 and minimal correction

E independently demonstrated genuine two-target PRE + UNKNOWN edge -> authorized
R2/T+1 -> POST. Current v2 succeeded and missing canonical data returned a bounded
failure, but canonical versions 1/3 escaped as Invalid: pre_contract_binding.
The combined require() mixed version compatibility with current-payload integrity.

post_evaluation now uses the existing prevalidated immutable failure templates:

| Canonical PRE contract | Result |
|---|---|
| Missing | COMPARISON_BLOCKED / pre_contract_missing (unchanged) |
| Exact built-in int version other than 2 | COMPARISON_BLOCKED / pre_contract_version_unsupported |
| Malformed version type, including bool, string or float | COMPARISON_BLOCKED / pre_contract_version_invalid |
| Current exact int version 2 | The unchanged full bounds/profile/source/graph/identity/lineage validation |
| Tampered supported-v2 payload | Existing binding rejection; no weakening of integrity checks |

The discriminator checks the fixed tuple shape and exact version type without
coercion, custom formatting or traversing an unsupported graph. It returns only a
fixed bounded negative report; there is no migration, positive result, graph replay
or reconstruction for unsupported versions. Public report construction already
checks scalar/result bounds; supported-v2 replay still checks the full report
before interpreting declarations/edges. Numeric subclasses are rejected by the
public immutable constructor; a defensive corrupted-version fixture additionally
checks the actual POST guard without invoking subclass callbacks or retaining data.

The current schema and VERSION=2 are unchanged. No production exception handler
was added. Native source/native execution exceptions keep their existing semantics;
the version discriminator does not convert them into diagnostic version failures.
The existing owner's first-failure latch is unchanged. Independent POST version
failures do not overwrite an owner's earlier authoritative diagnostic failure.

### Permanent and independent evidence

Added **12 permanent tests**, V1-V10 plus failure-payload/idempotence/GC and
unsupported-no-replay/authority controls. The 125 original test method AST bodies
remain unchanged. Targeted result: **137 unique unittest PASS**. Closed RND-021–029
regressions rerun: **528 unique unittest PASS**. Total: **665 unique unittest PASS**;
repeated runs and independent probes are not added. Scoring/selection: **8 checks
PASS separately**.

V3/V4 ran against the saved pre-correction scenario using the new verifier, in an
isolated copy. Both reproduced Invalid: pre_contract_binding. The same permanent
tests pass after correction and return the precise bounded unsupported reason.
Independent copies of E's reproducer passed for both older v1 and future v3,
including the original genuine current-v2 graph/POST control. No red-before run of
unrelated tests is claimed.

Verified: missing data; True/False/string/float/None/tuple version rejection;
current-v2 graph/endpoint/identity and cross-arm rejection; native coordinator
exception identity/original traceback/terminal parity; first-failure preservation;
PRE immutability; a genuine nonempty graph at PRE tick 10 -> recovery tick 0;
malformed-version object release; immutable bounded failure fields; idempotent
unsupported results; no replay or permit from an unsupported-version attempt.

P2-I/P2-G regression coverage and S0-S8 remain green: aliases deduplicate, distinct
questions survive, original PRE graph/identity bind to genuine POST, native behavior
and production ID order match, and R2/R3 support remains 1 and 2/1 respectively.
The ordered-profile implementation, canonicalization and canonical PRE replay
logic are unchanged beyond the compatibility discriminator. The profile remains
CONFIRMED_SUPPORT_COMPLETION_GAP:v1; no curiosity score, new action authority or
observed-overlap completeness expansion is introduced. The previously documented
matching-support versus relevant-observation limitation remains in force.

Targeted verifier and standalone experiment also pass in a fresh isolated /tmp
copy using byte-identical final Python files. Syntax/whitespace and preservation
checks pass. All directory entries/files remain; changes are confined to the three
authorized RND-030 contents. Production Memory (12 files), 119 baseline .pyc,
weights, Stage 1/2, closed components, .gitignore and sf4.py remain unchanged.
main/HEAD and empty staging remain. Historical Substrate FAIL is still the same
three runtime imports; no new violators and no claim of PASS.

F artifacts: /tmp/rnd030f-correction-vze9jwjc contains baseline.json,
pre-correction/, red-before.log, target-final.log, standalone-final.json,
unsupported_v1/v3 probe scripts/logs, independent-version-results.json,
regressions.json/per-suite logs, fresh-validation/, unique-tests.json and safety.json.
All Python invocations use PYTHONDONTWRITEBYTECODE=1 python -B; writable fixtures
and logs are isolated /tmp artifacts.

**READY FOR TARGETED REVIEW. STOP AFTER F.**
No closure, commits, tags, remote operations, RND-030/G or RND-031.

## RND-030/H — bounded public PRE validation boundary

**OPEN FOR TARGETED REVIEW. READY FOR TARGETED REVIEW, not CLOSED.**
G independently found one remaining P2: expected malformed PRE-contract or
report-binding rejection escaped post_evaluation as Invalid. Integrity checks
rejected the mutations correctly; their public failure representation was wrong.
Only the existing three RND-030 files are changed. RND-021–029 remain CLOSED.

### Taxonomy and minimal correction

The two G missing-data probes were structurally different. canonical_input=()
means the entire optional canonical contract is unavailable. canonical_input[:-1]
is a nonempty six-field contract with its required graph slot removed. H preserves
this distinction rather than assigning pre_contract_missing to both.

| Input | Public result |
|---|---|
| Entire optional canonical contract is () | COMPARISON_BLOCKED / pre_contract_missing |
| Nonempty malformed contract, missing required slot/invalid declaration or edge row shape | COMPARISON_BLOCKED / pre_contract_binding |
| Exact built-in int v1/v3 in a seven-field contract | COMPARISON_BLOCKED / pre_contract_version_unsupported |
| Malformed version type in a seven-field contract | COMPARISON_BLOCKED / pre_contract_version_invalid |
| Current v2 canonical target fails verified replay | COMPARISON_BLOCKED / pre_contract_binding |
| Canonical endpoint absent from captured target identities | COMPARISON_BLOCKED / pre_contract_endpoint |
| Canonical source packets unavailable | COMPARISON_BLOCKED / pre_contract_sources_unavailable |
| Declaration/graph/count budget mismatch | COMPARISON_BLOCKED / pre_contract_budget |
| Valid reconstructed contract does not bind exactly to the supplied PRE report | COMPARISON_BLOCKED / pre_report_binding |
| Valid current v2 genuine PRE graph and genuine R2 POST | Accepted, support increment 1 |
| Genuine source/lineage/native failure | Existing exception semantics |

_validate_pre_contract contains comparator-owned PRE structure, replay and exact
report binding checks. Row shapes are checked before indexing/destructuring.
post_evaluation converts only Invalid from this specific helper call to an existing
prevalidated immutable scalar-only failure template. No broad except Exception
was added. Source decode and PRE phase verification run outside this catch;
native.compare lineage verification runs after successful PRE validation, also
outside it. Tests inject the very same Invalid class at source decode and lineage
calls and confirm identity survives, so containment is scoped by call site, not
merely exception type across the method.

The complete declared PRE graph is still reconstructed and verified. Exact bounded
serialized payload comparison remains; digest alone is insufficient. Unsupported
versions return before graph replay, without migration. Failures publish no targets,
pairs, edges or partial positive conclusions, and retain no live exception/traceback.
The first-failure owner latch is unchanged; a separate POST rejection cannot replace
an earlier recorded failure or undo an actual physical observation.

### Tests and independent evidence

**9 existing assertion sites in 9 existing test methods** now require precise
bounded BLOCKED results instead of assertRaises(Invalid). Their original negative
stimuli remain: forged identity; changed edge kind/endpoint; added/removed edge;
removed canonical graph; graph reason/provenance mutation; retyped cutoff metadata;
combined graph/contract mutation; current-v2 report tampering. Loop sites retain
all their inputs. Native POST-as-PRE, invalid source, cross-arm lineage and internal
constructor/validator exception assertions remain where the original error contract
still applies. The previous 137 test AST bodies are therefore NOT all unchanged.

Added **16 new test identities, H1–H16**: genuine graph/POST; entire missing versus
malformed required slot; target/endpoint/kind/added/removed graph mutations;
unsupported/no-migration; malformed version; native source/lineage exception
isolation including same-class errors; first-failure latch; real selector,
coordinator and world exceptions with original traceback and terminal parity;
diagnostic-only fault with ordinary full semantic/production-ID/resource parity;
shape rejection, immutable bounded result, GC release and no permit calls; actual
PRE tick 10 to recovery tick 0 with both valid and malformed graph contracts.

Updated targeted verifier: **153 unique unittest PASS**. Closed regressions:
**528 unique unittest PASS**. Combined: **681 unique unittest PASS**. Scoring/selection:
**8 semantic checks PASS separately**. Repeat/fresh runs and independent probes do
not increase the unique count.

Red-before ran H3–H8 against preserved pre-correction scenario bytes in /tmp, using
the updated tests: **6 errors**, Invalid pre_contract_binding/pre_report_binding.
The full updated verifier is green after correction. The independent G reproducer
also ran on both revisions: missing required field and canonical target/graph
mutations escaped on the old source and return bounded BLOCKED on the new source.
Its current-v2 genuine graph/POST control accepts and confirms support 1 in both.
No claim is made that unrelated new tests were run red-before.

P2-I numeric canonical identities and P2-G immutable graph binding remain accepted.
Comparison VERSION=2, report schema, canonicalization and the ordered profile
CONFIRMED_SUPPORT_COMPLETION_GAP:v1 are unchanged. S0–S8 regressions pass, including
native terminal validity and semantic/tick/resource/production-ID call-order parity,
R2 1/2/1 and separate R3 groups 2/2/0 and 1/2/1, no cross-arm pooling and no hidden
PRE min_support. No physical action-cost interpretation is added.

Standalone experiment and the verifier/experiment in a fresh isolated /tmp copy
pass; final RND-030 files are byte-identical in that copy. Syntax/whitespace pass.
All Python invocations use PYTHONDONTWRITEBYTECODE=1 python -B. Writable fixtures
and logs live only in isolated /tmp.

### Safety and remaining limits

Bounds remain 4 sources, 4 raw declarations, 6 pairs, 32 evidence references,
12 graph edges, 1 MiB input and 128 KiB result. No production IDs, activation,
selector, Heart, permit, CREATE/APPLY, recovery authority or memory mutation is
introduced by the validator. GC and native exception identity/traceback checks pass.

All 631 checkout files and directory inventory are checked against the H baseline;
only the authorized three RND-030 contents change. Production Memory (12 files),
weights, Stage1/2, closed RND-021–029 components, 119 existing ignored .pyc, user
.gitignore and sf4.py are preserved. main/HEAD
4409b0f0e820ca1ac0cb1994761a53130834485a, empty staging and exactly the existing
three untracked RND-030 paths remain. sf4.py retains SHA-256
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
Historical Substrate FAIL remains the same three runtime imports; no new violations.

Matching-support references remain narrower than all relevant observations;
OBSERVED_OVERLAP completeness is not expanded. No universal epistemic ranking,
expected information gain, matching probabilities, future physical costs, optimal
experiment selection, autonomous curiosity, automatic planning, hostile-owner
authentication or concurrent snapshot isolation is established. Limited comparability
and passive authority boundaries remain.

H evidence: /tmp/rnd030h-correction-7hywku7p contains baseline.json, git-before.json,
pre-correction/, red-before.log, independent-red/ and independent-green/ results,
target-final.log, regressions.json and per-suite logs, experiment.log, static.json,
unique-tests.json, fresh/ validation logs and safety.json. STOP AFTER CORRECTION;
no commits/tags/remote operations, RND-030/I or RND-031.

## RND-030/J — final closure

2026-11-14. **RND-030 — CLOSED.** Independent RND-030/I verdict:
**ACCEPTED FOR CLOSURE**, no new actionable findings. RND-021–029 remain CLOSED.
Earlier OPEN/READY/STOP statements in B–H sections are historical checkpoints,
superseded by this final closure. No RND-031 is started.

### Purpose and accepted capability

Bounded Epistemic Opportunity Comparison is a passive, bounded comparison of
verified characteristics of multiple information tasks. Its architecture is:

    genuine native evidence → RND-029 assessment → detached targets → canonical identity/provenance validation → bounded pairwise comparison → immutable comparison report

RND-030 does not control execution. It obtains grounded information targets from
RND-029; separates question identity from snapshot identity; deduplicates native-
equivalent representations while preserving distinct questions; validates trusted
source/capture provenance; compares confirmed support deficits within verified
contracts; represents feasibility separately; and retains bounded dependency/overlap
graphs. INCOMPARABLE denotes incompatible criteria, INSUFFICIENT_EVIDENCE insufficient
facts, and COMPARISON_BLOCKED integrity or budget rejection. Immutable PRE reports
bind to separate genuine POST evaluation. Diagnostic fault containment preserves
production semantic and ID behavior.

Comparison contract remains **v2**. The sole ordered profile remains
**CONFIRMED_SUPPORT_COMPLETION_GAP:v1**:

    gap = max(0, required_support - confirmed_independent_support)

Dominance means only a smaller confirmed support deficit within one verified common
evidence/grouping/completion contract. It is not general utility, expected
informativeness or investigation cost. There is no universal scalar ranking.

### Accepted S0–S8 results

| Scenario | Final result |
|---|---|
| S0/S1 native passivity | Ordinary selection/action, physical T+1, tick/resource and production-ID allocation call-order parity; independent terminal validity; no production side effects; diagnostic-only faults contained |
| S2 genuine targets | Ordinary PRE has SINGLE_TARGET; two distinct grounded candidate actions yield two coverage questions; numeric/signed-zero aliases deduplicate; absent verified PRE grouping gives INSUFFICIENT_EVIDENCE without hidden min_support |
| S3 genuine completion | R2 support/required/gap 1/2/1; R3 supports 2/1 and gaps 0/1 under exact grouping (1.,1.,1.,2); current acquisition scope only; no R2/R3 history pooling; labelled fixtures are not native evidence |
| S4 uncertainty | INCOMPARABLE, INSUFFICIENT_EVIDENCE and COMPARISON_BLOCKED remain distinct; unknown facts do not imply dominance |
| S5 identity/graph | Canonical question keys, snapshot versions, occurrence identity, deduplication, bounded dependency/overlap, cycle rejection and canonical endpoints |
| S6 constraints/authority | Invalid source/contract, policy/guard denial, pending/uncertain execution and bounded resource failure; no comparator-issued permit or action |
| S7 PRE/POST | Immutable PRE with full canonical graph binding; independent RND-028 authorization; actual physical T+1; verified POST lineage and support increment; no retrospective PRE change; genuine PRE tick 10 → fresh recovery tick 0 |
| S8 preservation | Closed RND-021–029 components, Production Memory, weights and Stage1/2 preserved |

### Four independently accepted corrections

- **P2-I — canonical native identity:** native-equivalent integer/float and signed-
  zero representations share a question identity. Native-distinct values and question
  kinds remain distinct. No arbitrary rounding/tolerance or false merging.
- **P2-G — immutable canonical PRE graph:** complete canonical declarations, graph,
  endpoints, provenance and identities bind to PRE; genuine nonempty graph passes
  POST; tampered graph is rejected.
- **P2-V — version boundary:** current exact v2 requires full validation; unsupported
  v1/v3 gives pre_contract_version_unsupported; malformed version gives
  pre_contract_version_invalid. Both are bounded COMPARISON_BLOCKED, without migration.
- **P2-B — public PRE validation boundary:** expected PRE validation rejection gives
  bounded COMPARISON_BLOCKED through a narrowly scoped validator catch. Source,
  native and lineage failures retain their original semantics. First-failure is
  preserved within the corresponding ComparisonOwner terminal scope.

| PRE failure | Exact bounded reason |
|---|---|
| Entire optional contract missing | pre_contract_missing |
| Required canonical field missing | pre_contract_binding |
| Canonical target tampered | pre_contract_binding |
| Graph/report binding tampered | pre_report_binding |
| Unsupported version | pre_contract_version_unsupported |
| Invalid version type | pre_contract_version_invalid |

Failures contain no positive pairs or partial accepted graph, and retain no live
exception/traceback. True selector/coordinator/world exceptions preserve identity
and original traceback. Already observed physical outcomes are not cancelled by a
subsequent diagnostic POST rejection.

### Verification provenance and closure checks

**681 unique unittest PASS — accepted RND-030/I review results; not rerun at closure.**
This consists of 153 targeted and 528 existing unique tests. **8 scoring/selection
checks PASS separately**, also accepted I results and not rerun at closure. Repeated
runs and temporary independent probes are excluded from the unique count. I also
confirmed standalone experiment, fresh isolated /tmp verifier/experiment,
resource/GC/authority safety, native/source exception safety and full S0–S8 parity.

H intentionally updated 9 existing assertion sites from uncaught Invalid to precise
bounded BLOCKED while retaining negative stimuli, and added 16 test identities.
Independent I verified these expectations, V0–V10, partial-graph rejection, N1–N6,
first-failure scope and genuine independent session clocks.

The closure changes documentation only. Both accepted Python files retain exact
SHA-256 before and after documentation update and commit:

- scenarios/native_epistemic_opportunity_comparison.py:
  ee9ee3fa59bb169e33af55511175eeb6ccbefcc91977c3bad27855c697b5386c
- tools/verify_native_epistemic_opportunity_comparison.py:
  5b0dc7a8e1fba3a32792caa66980ce0a094a5b38c2b4d638c7f4a90ba3b48ac6

Closure checks cover AST syntax, whitespace, exact staged paths/content and
preservation. The pre-commit checkpoint is main at
4409b0f0e820ca1ac0cb1994761a53130834485a, empty staging and the user's .gitignore
as the only tracked diff. The one authorized local closure commit contains exactly
the scenario, verifier and this document, with message:

    feat(learning): add bounded epistemic opportunity comparison

All 631 checkout paths and directory entries remain. Except this documentation,
all pre-closure file hashes are preserved: 12 Production Memory files, weights,
Stage1/2, closed RND-021–029, Heart, selector/activation, ExpSM, RND-028 authority,
RND-029 assessor and 119 ignored .pyc. User .gitignore stays outside the commit.
sf4.py stays ignored/untracked with SHA-256
0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975.
No new cache/lock/manifest or production artifact is introduced. Historical Substrate
FAIL remains OPEN on the same three runtime imports; closure neither fixes it nor
claims Substrate PASS.

All Python commands use PYTHONDONTWRITEBYTECODE=1 python -B; writable verification
outputs live only in isolated /tmp. I evidence is /tmp/rnd030i-review-b53fxt1a;
closure evidence is /tmp/rnd030j-closure-s2c24h4g. No tags, push or remote operations.

### Scientific limits and stop

The result is **limited comparability** within a trusted serialized-capture experiment.
Not established: universal epistemic-value ranking, expected information gain,
calibrated matching probabilities, future physical action costs, optimal experiment
selection, autonomous curiosity, automatic motor planning, continuous autonomous
recovery, hostile-owner authentication or concurrent/distributed snapshot isolation.

Matching-support references are not a complete enumeration of relevant observations;
observed-overlap detection remains incomplete. Its mechanism and scope are unchanged.

**Comparison ≠ preference ≠ authorization.**

**STOP AFTER CLOSURE.** No RND-031, new decision policy or additional changes.
