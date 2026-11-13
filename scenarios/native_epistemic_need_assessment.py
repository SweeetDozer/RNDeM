"""RND-029: bounded passive diagnostics, explicitly invoked trusted /tmp experiments.

No production hooks. assess() accepts detached scalars, owns no authority, and
never executes, allocates production IDs, or advances an acquisition owner.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
from dataclasses import dataclass, fields
import hashlib
import json
import math
from pathlib import Path
import tempfile
import weakref

from clc.consolidation.expsm_store_transaction import ExpSMStoreTransaction
from clc.experience.expsm_representation import (
    ExpSMRecordAdapter, NFPNativeOperationalRecordV1, LegacyOperationalRecord,
    SerializedNFPContextV1, SerializedNFPActionV1, SerializedObservedEffectV1,
    NFPExpSMCreationMetadataV1,
)
from clc.expsm.nfp_feedback_target import NFPFeedbackTargetCore
from clc.expsm.nfp_operational_retrieval import (
    NFPExpSMRetrievalResult, NFPExpSMRetrievalCandidate, ActivatedNFPExpSMCandidate,
    SelectedNFPExpSMExperience,
)
from scenarios import native_feedback_shadow_evaluation as native

VERSION = 3
MAX_BYTES = 131072
MAX_RECORDS = 16
MAX_TRANSITIONS = 8
MAX_TARGETS = 4
MAX_PAIRS = 120
MAX_EVENTS = 64
MAX_NODES = 30000
MAX_TEXT = 1024
MAX_VALUES = 128
UNKNOWN_OUTCOMES = ('future_effect', 'independent_matching_support', 'novel_proposal',
                    'create_authorization', 'future_selection', 'utility')
CONSTRAINT_KEYS = ('lifecycle', 'policy', 'guard', 'pending', 'execution', 'persistence', 'budget')
ALLOWED_CONSTRAINTS = {
    'lifecycle': ('open', 'stop', 'pause', 'unknown'),
    'policy': ('allowed', 'denied', 'unknown'),
    'guard': ('passed', 'denied', 'unknown'),
    'pending': ('clear', 'unresolved', 'unknown'),
    'execution': ('clear', 'uncertain', 'unknown'),
    'persistence': ('confirmed', 'uncertain', 'unknown'),
    'budget': ('available', 'exhausted', 'unknown'),
}


class DiagnosticInvalid(ValueError):
    """Fixed bounded diagnostic reason, distinct from dependency error payloads."""


def require(ok, reason):
    if not ok:
        raise DiagnosticInvalid(reason)


def scalars(value, *, text_limit=MAX_TEXT, depth=0, count=None):
    """Exact built-ins only; never stringify arbitrary objects or exceptions."""
    if count is None:
        count = [0]
    count[0] += 1
    require(count[0] <= MAX_NODES and depth <= 24, 'scalar_budget')
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        require(value.bit_length() <= 64, 'integer_budget')
    elif type(value) is float:
        require(math.isfinite(value), 'nonfinite_scalar')
    elif type(value) is str:
        require(len(value) <= text_limit, 'text_budget')
    elif type(value) is tuple:
        require(len(value) <= MAX_NODES, 'tuple_budget')
        for item in value:
            scalars(item, text_limit=text_limit, depth=depth + 1, count=count)
    else:
        raise DiagnosticInvalid('non_scalar_input')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def frozen(value):
    # No asdict/deepcopy/custom serialization of caller-controlled objects.
    allowed = (NFPFeedbackTargetCore, SerializedNFPContextV1, SerializedNFPActionV1,
               SerializedObservedEffectV1, NFPExpSMCreationMetadataV1)
    count = [0]
    def convert(item, depth=0):
        count[0] += 1
        require(count[0] <= MAX_NODES and depth <= 24, 'native_projection_budget')
        if type(item) in allowed:
            return tuple((f.name, convert(getattr(item, f.name), depth + 1))
                         for f in sorted(fields(item), key=lambda f: f.name))
        if type(item) is tuple:
            require(len(item) <= MAX_NODES, 'native_projection_budget')
            return tuple(convert(v, depth + 1) for v in item)
        scalars(item)
        return item
    return convert(value)


def context(value):
    if type(value) is SerializedNFPContextV1:
        return (value.modality, value.topology, value.frames)
    return (value.modality.value, value.topology.shape, tuple(f.values for f in value.frames))


def action(value):
    if type(value) is SerializedNFPActionV1:
        return (value.modality, value.topology, value.values)
    return (value.modality.value, value.topology.shape, value.values)


def effect(value):
    if type(value) is SerializedObservedEffectV1:
        return (value.modality, value.topology, value.delta_values)
    return (value.modality.value, value.topology.shape, value.delta_values)


def config(c):
    from clc.expsm.expsm_activation_module import (
        MIN_MATCH_SCORE, LEGACY_CONFIDENCE_SOFT_CAP, MAX_ACTIVATIONS_PER_TICK,
    )
    return (c.retrieval_config.context_similarity_threshold, c.selector.decision_threshold,
            MIN_MATCH_SCORE, LEGACY_CONFIDENCE_SOFT_CAP, MAX_ACTIVATIONS_PER_TICK)


def candidate(c):
    require(type(c) is NFPExpSMRetrievalCandidate, 'candidate_type')
    require(type(c.target_core) is NFPFeedbackTargetCore, 'candidate_core')
    require(type(c.action) is SerializedNFPActionV1 and type(c.effect) is SerializedObservedEffectV1
            and type(c.creation_provenance) is NFPExpSMCreationMetadataV1, 'candidate_payload_type')
    return (c.candidate_id, c.source_experience_id, c.context_similarity,
            action(c.action), effect(c.effect), (c.hits, c.misses, c.confidence, c.repeatability),
            frozen(c.target_core), frozen(c.creation_provenance))


def activation(a):
    require(type(a) is ActivatedNFPExpSMCandidate, 'activation_type')
    return (a.activation_id, a.retrieval_candidate_id, a.source_experience_id,
            a.context_similarity, a.activation, action(a.action), effect(a.effect),
            (a.hits, a.misses, a.confidence, a.repeatability), a.effective_confidence,
            a.viability, frozen(a.target_core))


def selection(s):
    if s is None:
        return ()
    require(type(s) is SelectedNFPExpSMExperience, 'selection_type')
    return (s.selection_id, s.activation_id, s.retrieval_candidate_id, s.source_experience_id,
            s.context_similarity, s.activation, action(s.action), effect(s.effect),
            s.confidence, s.repeatability, s.viability, frozen(s.target_core))


def validate_pair(ctx, act):
    scalars((ctx, act))
    require(type(ctx) is tuple and len(ctx) == 3 and type(act) is tuple and len(act) == 3,
            'pair_shape')
    require(len(ctx[2]) <= MAX_VALUES and sum(len(f) for f in ctx[2]) <= MAX_VALUES,
            'context_value_budget')
    require(len(act[2]) <= MAX_VALUES, 'action_value_budget')
    SerializedNFPContextV1(*ctx)
    SerializedNFPActionV1(*act)


@dataclass(frozen=True)
class AssessmentInput:
    identity: str
    scope: tuple                 # experiment, session, window, frame IDs, tick
    phase: str
    store_identity: str
    store_text: str              # full bytes decoded as UTF-8; hash binds original bytes
    store_fingerprint: str
    complete: bool
    stable: bool
    configuration: tuple
    configuration_fingerprint: str
    current_context: tuple
    retrieval: tuple             # native status, bounded native reason, candidates
    activated: tuple
    selected: tuple
    constraints: tuple
    evidence: tuple = ()         # admitted occurrence, transition, evidence, context/action/effect, ticks, refs
    retained: tuple = ()         # detached retained transition rows, not automatically admitted support
    probes: tuple = ()           # external descriptor ID, context, action; never executable requests
    history_scope: str = 'bounded_retained_only'
    evidence_complete: bool = True
    grouping_policy: tuple = ()  # exact context/action/effect thresholds and required support
    disagreements: tuple = ()   # bound native evaluator results, not acquisition support
    selection_scope: tuple = () # original production decision identity, preserved in POST
    assessment_tick: int = 0    # cutoff, distinct from the actual observation tick in scope
    observation_context: tuple = ()
    observations: tuple = ()    # actual sensory identity/context/provenance rows
    selection_observation: tuple = ()
    execution_bindings: tuple = ()
    lineage: tuple = ()         # detached explicit PRE/trigger/permit/recovery binding
    parent_input_fingerprint: str = ''
    guard_results: tuple = ()   # actual execution status/guard evidence, not permission
    decisions: tuple = ()       # independent owner-captured native decision snapshots
    selection_cutoff: int = 0   # cutoff in selection_scope's own session
    version: int = VERSION

    def __post_init__(self):
        require(type(self.store_text) is str and len(self.store_text.encode('utf-8')) <= MAX_BYTES,
                'snapshot_byte_budget')
        count = [0]
        for f in fields(self):
            if f.name != 'store_text':
                scalars(getattr(self, f.name), count=count)
        require(all(type(getattr(self, name)) is str for name in
                    ('identity', 'phase', 'store_identity', 'store_fingerprint',
                     'configuration_fingerprint', 'history_scope', 'parent_input_fingerprint')), 'text_contract_types')
        require(all(type(getattr(self, name)) is tuple for name in
                    ('scope', 'configuration', 'current_context', 'retrieval', 'activated',
                     'selected', 'constraints', 'evidence', 'retained', 'probes', 'grouping_policy',
                     'disagreements', 'selection_scope', 'observation_context', 'observations',
                     'selection_observation', 'execution_bindings', 'lineage', 'guard_results', 'decisions')),
                'tuple_contract_types')
        require(type(self.complete) is bool and type(self.stable) is bool
                and type(self.evidence_complete) is bool and type(self.version) is int,
                'exact_contract_types')
        require(len(self.evidence) <= MAX_TRANSITIONS and len(self.retained) <= MAX_TRANSITIONS,
                'transition_budget')
        require(len(self.probes) <= MAX_TARGETS, 'target_budget')
        require(len(self.disagreements) <= MAX_TRANSITIONS, 'disagreement_budget')
        require(len(self.observations) <= MAX_TRANSITIONS + 1
                and len(self.execution_bindings) <= MAX_TRANSITIONS
                and len(self.guard_results) <= MAX_TRANSITIONS
                and len(self.decisions) <= MAX_TRANSITIONS, 'observation_budget')
        require(type(self.assessment_tick) is int and self.assessment_tick >= 0,
                'assessment_cutoff')
        require(type(self.selection_cutoff) is int and self.selection_cutoff >= 0,
                'selection_cutoff')
        require(len(self.retrieval) == 3 and len(self.retrieval[2]) <= MAX_RECORDS
                and len(self.activated) <= MAX_RECORDS, 'candidate_budget')


@dataclass(frozen=True)
class Assessment:
    identity: str
    input_fingerprint: str
    phase: str
    assessment_status: str
    selection_state: str
    information_assessment: str
    reason: str
    sources: tuple = ()
    scores: tuple = ()
    coverage: tuple = ()
    support: tuple = ()
    findings: tuple = ()          # E category, FACT/DERIVED/CONDITIONAL/UNKNOWN, code, refs
    targets: tuple = ()
    constraints: tuple = ()
    unknown: tuple = UNKNOWN_OUTCOMES
    context_scope: tuple = ()
    selection_scope: tuple = ()
    selection_snapshot: tuple = () # store ID, full fingerprint, complete, stable
    configuration_fingerprint: str = ''
    integrity_verified: bool = False
    failure_origin: str = ''
    assessment_tick: int = 0
    lineage: tuple = ()
    guard_results: tuple = ()
    decisions: tuple = ()
    selection_cutoff: int = 0

    def __post_init__(self):
        count = [0]
        for f in fields(self):
            scalars(getattr(self, f.name), count=count)
        require(self.assessment_status in ('COMPLETE', 'PARTIAL', 'BLOCKED'), 'assessment_status')
        require(self.selection_state in ('SUFFICIENT', 'MISSING_COMPARABLE', 'LOW_ELIGIBILITY', 'UNKNOWN'),
                'selection_state')
        require(type(self.integrity_verified) is bool and type(self.assessment_tick) is int
                and self.assessment_tick >= 0 and type(self.selection_cutoff) is int
                and self.selection_cutoff >= 0, 'result_contract_types')


def input_digest(x):
    return digest(tuple(getattr(x, f.name) for f in fields(x)))


def _records(text):
    raw = json.loads(text)
    # JSON may contain containers, but detached contract/output never does.
    def check(v, depth=0, count=None):
        if count is None:
            count = [0]
        count[0] += 1
        require(depth <= 20 and count[0] <= MAX_NODES, 'snapshot_tree_budget')
        if type(v) is dict:
            for k, item in v.items():
                scalars(k)
                check(item, depth + 1, count)
        elif type(v) is list:
            for item in v:
                check(item, depth + 1, count)
        else:
            scalars(v)
    check(raw)
    state = ExpSMStoreTransaction.normalize_store(raw)
    require(len(state.experience) <= MAX_RECORDS, 'record_budget')
    result = []
    for sid, item in state.experience.items():
        parsed = ExpSMRecordAdapter.parse(sid, item)
        require(type(parsed) in (NFPNativeOperationalRecordV1, LegacyOperationalRecord),
                'unsupported_or_malformed_memory')
        if type(parsed) is NFPNativeOperationalRecordV1:
            r = parsed.record
            ctx, act = context(r.context), action(r.action)
            validate_pair(ctx, act)
            result.append((r.record_id, ctx, act, effect(r.effect), native.metrics(r),
                           frozen(NFPFeedbackTargetCore.from_record(r)), frozen(r.creation_metadata)))
    return tuple(result)


def similarity(live, stored):
    if live[:2] != stored[:2] or len(live[2]) != len(stored[2]):
        return None
    return sum(max(0., min(1., 1. - sum(abs(a - b) for a, b in zip(l, s)) / len(l)))
               for l, s in zip(live[2], stored[2])) / len(live[2])


def observation_scope(experiment, row):
    return (experiment, row[0], row[1], row[2], row[3])


def validate_observation(row, cutoff):
    require(type(row) is tuple and len(row) == 6, 'observation_row_shape')
    sid, wid, frames, tick, ctx, refs = row
    require(type(sid) is str and sid and type(tick) is int and 0 <= tick <= cutoff,
            'observation_after_cutoff')
    # This adapter supports the closed owned-world single-frame delivery contract.
    require(wid == f'{sid}:window:{tick}' and frames == (f'{sid}:visual:{tick}',),
            'observation_identity_binding')
    validate_pair(ctx, ('action', (2,), (0., 1.)))
    require(ctx[0] == 'visual' and len(ctx[2]) == 1, 'observation_context_shape')
    require(type(refs) is tuple and len(refs) == 5 and type(refs[0]) is str and refs[0]
            and refs[1:4] == ('owned-synthetic-world', 'visual', tick), 'observation_delivery_binding')


def validate_timeline(x):
    from uuid import UUID
    require(type(x.assessment_tick) is int and x.assessment_tick >= 0, 'assessment_cutoff')
    require(x.observations, 'observation_snapshot_missing')
    by_window = {}
    previous_tick = -1
    for row in x.observations:
        validate_observation(row, x.assessment_tick)
        require(row[0] == x.scope[1] and row[1] not in by_window
                and row[3] > previous_tick, 'observation_session_or_order')
        by_window[row[1]] = row
        previous_tick = row[3]
    latest = x.observations[-1]
    require(x.scope == observation_scope(x.scope[0], latest)
            and x.observation_context == latest[4], 'observation_scope_mismatch')
    # A parent observation belongs to its PRE clock. Cross-session ordering is
    # established by validate_lineage(), not by comparing numeric clock origins.
    validate_observation(x.selection_observation, x.selection_cutoff)
    require(x.selection_scope == observation_scope(x.selection_scope[0], x.selection_observation)
            and x.current_context == x.selection_observation[4], 'selection_observation_binding')
    if x.phase == 'PRE':
        require(x.scope == x.selection_scope and not x.lineage
                and x.assessment_tick == x.selection_cutoff == x.scope[4], 'pre_scope_mismatch')
    elif not x.lineage:
        require(x.scope[1] == x.selection_scope[1], 'recovery_lineage_required')
    if x.scope[1] == x.selection_scope[1]:
        require(x.selection_cutoff <= x.assessment_tick, 'selection_after_same_session_cutoff')
    bindings = {}
    for b in x.execution_bindings:
        require(type(b) is tuple and len(b) == 10 and b[0] not in bindings, 'execution_binding_shape')
        require(type(b[0]) is str and str(UUID(b[0], version=4)) == b[0]
                and type(b[1]) is str and b[1] and type(b[2]) is str and b[2]
                and type(b[3]) is int and b[3] >= 0 and b[6] == x.scope[1], 'execution_binding_identity')
        before, after = by_window.get(b[4]), by_window.get(b[5])
        require(before is not None and after is not None and before[3] == b[3]
                and after[3] == b[3] + 1 <= x.assessment_tick and after[5][4] == b[0]
                and b[8] in ('action_executed_observation_pending', 'executed_and_observed'),
                'execution_binding_temporal_scope')
        validate_pair(before[4], b[7])
        bindings[b[0]] = b
    previous_tick = -1
    seen = set()
    for row in x.retained:
        require(type(row) is tuple and len(row) == 9, 'retained_shape')
        occurrence, tid, eid, ctx, act, eff, ticks, refs, sid = row
        require(type(ticks) is tuple and len(ticks) == 2
                and all(type(t) is int and t >= 0 for t in ticks)
                and ticks[1] == ticks[0] + 1 and ticks[1] <= x.assessment_tick,
                'retained_after_cutoff')
        require(sid == x.scope[1] and ticks[1] > previous_tick and occurrence not in seen,
                'retained_session_or_order')
        require(type(occurrence) is str and str(UUID(occurrence, version=4)) == occurrence
                and type(tid) is str and tid and type(eid) is str, 'retained_identity')
        require(type(refs) is tuple and len(refs) in (3, 6)
                and all(type(v) is str and v for v in refs[:3]), 'retained_references')
        before, after = by_window.get(refs[0]), by_window.get(refs[2])
        require(before is not None and after is not None
                and (before[3], after[3]) == ticks and before[4] == ctx
                and before[4][:2] == after[4][:2], 'retained_observation_binding')
        validate_pair(ctx, act)
        SerializedObservedEffectV1(*eff)
        delta = tuple(b - a for a, b in zip(before[4][2][-1], after[4][2][-1]))
        require(eff == (ctx[0], ctx[1], delta) and after[5][4] == occurrence,
                'retained_actual_effect_binding')
        b = bindings.get(occurrence)
        require(b is not None and b[:8] == (occurrence, tid, refs[1], ticks[0], refs[0], refs[2], sid, act)
                and b[8] in ('action_executed_observation_pending', 'executed_and_observed'),
                'retained_execution_binding')
        if eid:
            require(len(refs) == 6 and refs[3] == 'owned-synthetic-world'
                    and type(refs[4]) is str and len(refs[4]) == 64
                    and refs[5] == (before[5][0], after[5][0]), 'retained_admission_binding')
        seen.add(occurrence)
        previous_tick = ticks[1]
    return bindings


LINEAGE_KEYS = ('version', 'pre_identity', 'pre_fingerprint', 'pre_scope', 'pre_observation', 'pre_cutoff',
                'store_identity', 'store_fingerprint', 'configuration_fingerprint',
                'trigger', 'recovery_session', 'recovery_store_identity', 'permit', 'arm')


def expected_trigger(x, records):
    ctxkey = (x.current_context[1], x.current_context[2])
    sources = tuple((r[0], digest(r[5])) for r in records)
    snapshot = (x.selection_scope[1], x.selection_scope[2], x.selection_scope[4],
                x.selection_scope[3], ctxkey, sources, x.store_fingerprint,
                x.configuration_fingerprint, 'no_eligible_selection')
    return (digest(snapshot), x.scope[0], digest(snapshot), x.store_fingerprint,
            x.configuration_fingerprint, ctxkey, sources, 'no_eligible_selection')


def validate_lineage(x, records):
    if not x.lineage:
        return
    require(tuple(k for k, v in x.lineage) == LINEAGE_KEYS, 'lineage_shape')
    p = dict(x.lineage)
    require(p['version'] == 2 and x.phase == 'POST_OBSERVATION'
            and p['pre_fingerprint'] == x.parent_input_fingerprint
            and p['pre_scope'] == x.selection_scope and p['pre_observation'] == x.selection_observation
            and p['pre_cutoff'] == x.selection_cutoff
            and p['arm'] == x.scope[0] == x.selection_scope[0]
            and p['recovery_session'] == x.scope[1]
            and p['store_identity'] == p['recovery_store_identity'] == x.store_identity
            and p['store_fingerprint'] == x.store_fingerprint
            and p['configuration_fingerprint'] == x.configuration_fingerprint, 'lineage_scope_mismatch')
    trigger = p['trigger']
    require(type(trigger) is tuple and len(trigger) == 8, 'lineage_trigger_shape')
    require(trigger == expected_trigger(x, records),
            'lineage_trigger_mismatch')
    require(type(p['permit']) is tuple and len(p['permit']) == 4
            and p['permit'][1] in (1, 3) and p['permit'][2] == p['permit'][1]
            and p['permit'][3] == p['permit'][1] + 1, 'lineage_permit_bounds')


def validate_decisions(x, records, bindings):
    """Bind guard rows to the independently captured native return/intent table.

    A guard packet cannot manufacture an execution by choosing nonempty IDs.
    All tables come from the trusted owner; this is not hostile-caller auth.
    """
    from uuid import UUID
    from clc.actuation.motor import _opaque_frame_ref
    before_guard = ('stale_selection', 'invalid_selected_experience', 'causal_slot_occupied',
                    'actuator_incompatible')
    after_guard = ('transduction_rejected', 'world_execution_failed',
                   'action_executed_causal_tracking_failed', 'action_executed_observation_pending',
                   'executed_and_observed')
    observations = {row[1]: row for row in x.observations}
    sources = {row[0]: row for row in records}
    seen, projection, previous = set(), [], -1
    for d in x.decisions:
        require(type(d) is tuple and len(d) == 15, 'decision_shape')
        sid, occ, fid, tick, wid, frames, ctx, act, status, passed, pending, signal, source, origin, completed = d
        require(sid == x.scope[1] and type(tick) is int and previous < tick <= x.assessment_tick
                and status in before_guard + after_guard + ('guard_denied',)
                and type(passed) is bool, 'decision_scope_or_status')
        obs = observations.get(wid)
        require(obs is not None and obs[2:5] == (frames, tick, ctx), 'decision_context_binding')
        previous = tick
        if fid is None:
            require(occ is None and not act and not passed and status in before_guard
                    and not pending and not signal and not completed
                    and origin == ('unmaterialized', source), 'decision_unmaterialized_guard')
        else:
            require(type(occ) is str and str(UUID(occ, version=4)) == occ and occ not in seen
                    and type(fid) is str and fid and fid not in frames and fid != wid,
                    'decision_occurrence_binding')
            seen.add(occ)
            validate_pair(ctx, act)
            require(type(origin) is tuple and origin, 'decision_provenance')
            if origin[0] == 'remembered':
                r = sources.get(source)
                require(r is not None and origin == ('remembered', source, r[5], r[3])
                        and act == r[2], 'decision_source_binding')
            else:
                require(origin[0] == 'exploratory' and len(origin) == 9 and source is None
                        and all(type(v) is str and v for v in origin[1:5])
                        and origin[5:] == (sid, wid, tick, act[2]), 'decision_intent_binding')
                if x.lineage:
                    p = dict(x.lineage)
                    require(origin[2:5] == (p['permit'][0], p['arm'], p['permit'][0]),
                            'decision_permit_binding')
            if pending:
                require(type(pending) is tuple and len(pending) == 6 and type(pending[0]) is str
                        and pending[0] and pending[1:] == (occ, fid, tick, tick + 1, wid),
                        'decision_pending_binding')
            if signal:
                require(type(signal) is tuple and len(signal) == 4 and type(signal[0]) is int
                        and signal[0] >= 0 and signal[1:] == (_opaque_frame_ref(fid), tick, act[2]),
                        'decision_signal_binding')
            if status == 'guard_denied' or status in before_guard:
                require(not passed and not pending and not signal and not completed,
                        'decision_denied_or_unchecked')
            else:
                require(passed, 'decision_guard_result')
                if status == 'transduction_rejected':
                    require(not pending and not signal and not completed, 'decision_rejected_execution')
                else:
                    require(signal, 'decision_missing_signal')
                if status in ('world_execution_failed', 'action_executed_causal_tracking_failed'):
                    require(not pending and not completed, 'decision_uncertain_completion')
                if status == 'action_executed_observation_pending':
                    require(pending, 'decision_missing_pending')
                if status == 'executed_and_observed':
                    require(completed, 'decision_missing_completion')
            if completed:
                require(type(completed) is tuple and len(completed) == 3
                        and completed[2] == tick + 1 <= x.assessment_tick, 'decision_completion_time')
                require(bindings.get(occ) == (occ, completed[0], fid, tick, wid, completed[1],
                                              sid, act, status, source), 'decision_completion_binding')
            else:
                require(occ not in bindings, 'decision_omitted_completion')
        projection.append((sid, occ, fid, tick, status, passed))
    require(set(bindings) <= seen, 'decision_missing_execution')
    require(x.guard_results == tuple(projection), 'guard_decision_binding')


def _assess(x):
    require(x.version == VERSION and x.phase in ('PRE', 'POST_OBSERVATION', 'POST_ACQUISITION'),
            'contract_version_or_phase')
    require(len(x.scope) == 5 and type(x.scope[4]) is int and x.scope[4] >= 0,
            'observation_scope')
    require(all(type(v) is str and v for v in x.scope[:3])
            and type(x.scope[3]) is tuple and x.scope[3], 'observation_identity')
    require(x.complete, 'incomplete_snapshot')
    require(x.stable, 'unstable_snapshot')
    require(hashlib.sha256(x.store_text.encode()).hexdigest() == x.store_fingerprint,
            'snapshot_fingerprint_mismatch')
    require(digest(x.configuration) == x.configuration_fingerprint, 'configuration_mismatch')
    require(len(x.configuration) == 5, 'configuration_shape')
    rt, st, at, cap, top = x.configuration
    require(all(type(v) in (int, float) and 0 <= v <= 1 for v in (rt, st, at, cap))
            and type(top) is int and 1 <= top <= MAX_RECORDS, 'configuration_values')
    require(tuple(k for k, v in x.constraints) == CONSTRAINT_KEYS, 'constraint_keys')
    blocked_constraints = []
    for key, value in x.constraints:
        require(value in ALLOWED_CONSTRAINTS[key], 'constraint_status')
        if value in ('stop', 'pause', 'denied', 'unresolved', 'uncertain', 'exhausted'):
            blocked_constraints.append('constraint_' + key + '_' + value)
    validate_pair(x.current_context, ('action', (2,), (0., 1.)))
    records = _records(x.store_text)
    require(len(x.selection_scope) == 5, 'selection_scope')
    bindings = validate_timeline(x)
    validate_lineage(x, records)
    validate_decisions(x, records, bindings)
    guard = dict(x.constraints)['guard']
    if guard in ('passed', 'denied'):
        require(guard_summary(x.guard_results) == guard, 'guard_evidence_unavailable')
    rs, reason, candidates = x.retrieval
    require(rs in ('ok', 'no_comparable_records'), 'retrieval_' + rs if type(rs) is str else 'retrieval_status')
    require(reason in ('', 'below_native_threshold', 'no_structurally_comparable_native_records'),
            'retrieval_reason')
    expected, structural = [], 0
    for r in records:
        sim = similarity(x.current_context, r[1])
        if sim is not None:
            structural += 1
            if sim >= rt:
                expected.append((r, sim))
    require((rs == 'ok') == bool(expected), 'retrieval_snapshot_mismatch')
    if not expected:
        require(reason == ('below_native_threshold' if structural else
                           'no_structurally_comparable_native_records'), 'empty_retrieval_reason')
    require(len(expected) == len(candidates), 'candidate_count')
    seen = set()
    scored = []
    for c, (r, sim) in zip(candidates, expected):
        require(len(c) == 8 and type(c[0]) is str and c[0] and c[0] not in seen, 'candidate_identity')
        seen.add(c[0])
        require(c[1] == r[0] and c[2] == sim and c[3:] == (r[2], r[3], r[4], r[5], r[6]),
                'candidate_provenance')
        h, m, conf, rep = r[4]
        eff = min(max(0., min(1., conf)), cap)
        viability = (h + 1) / (h + m + 2)
        score = max(0., min(1., sim * .55 + eff * .20 + rep * .15 + viability * .10))
        scored.append((c, score, eff, viability))
    eligible = sorted((v for v in scored if v[1] >= at), key=lambda v: v[1], reverse=True)[:top]
    require(len(eligible) == len(x.activated), 'activation_count')
    aids = set()
    for a, (c, score, eff, via) in zip(x.activated, eligible):
        require(len(a) == 11 and type(a[0]) is str and a[0] and a[0] not in aids,
                'activation_identity')
        aids.add(a[0])
        require(a[1:] == (c[0], c[1], c[2], score, c[3], c[4], c[5], eff, via, c[6]),
                'activation_provenance')
    winner = max(x.activated, key=lambda a: a[4]) if x.activated else None
    if winner is not None and winner[4] >= st:
        a = winner
        require(len(x.selected) == 12 and type(x.selected[0]) is str and x.selected[0]
                and x.selected[1:] == (a[0], a[1], a[2], a[3], a[4], a[5], a[6],
                                       a[8], a[7][3], a[9], a[10]), 'selection_provenance')
        selection_state, final_reason = 'SUFFICIENT', 'SUFFICIENT_FOR_CURRENT_SELECTION'
    else:
        require(not x.selected, 'unexpected_selection')
        selection_state = 'LOW_ELIGIBILITY' if candidates else 'MISSING_COMPARABLE'
        final_reason = ('below_activation_threshold' if candidates and not eligible else
                        'below_selector_threshold' if candidates else reason)
    findings = [('E0' if x.selected else 'E2' if candidates else 'E1', 'FACT', final_reason,
                 tuple(c[1] for c in candidates))]
    findings += [('history', 'UNKNOWN', 'observation_history_gap', (x.history_scope,)),
                 ('counterfactual', 'UNKNOWN', 'unselected_and_future_outcomes_unknown', ())]
    findings += [('E6', 'FACT', why, ()) for why in blocked_constraints]
    for sid, occurrence, tid, predicted, actual, threshold, sim in x.disagreements:
        SerializedObservedEffectV1(*predicted)
        SerializedObservedEffectV1(*actual)
        record = next((r for r in records if r[0] == sid), None)
        require(record is not None and predicted == record[3] and predicted[:2] == actual[:2],
                'disagreement_provenance')
        expected_sim = 1. - sum(abs(a - b) for a, b in zip(predicted[2], actual[2])) / len(actual[2]) / 2.
        require(type(threshold) is float and 0 <= threshold <= 1 and sim == expected_sim
                and sim < threshold and occurrence and tid, 'disagreement_classification')
        require(any(row[0] == occurrence and row[1] == tid and row[5] == actual for row in x.retained),
                'unretained_disagreement')
        require(bindings.get(occurrence, ())[-1:] == (sid,), 'disagreement_execution_source')
        findings.append(('E3', 'FACT', 'prediction_observation_disagreement', (sid, occurrence, tid)))
    if any(v == 'unknown' for k, v in x.constraints):
        findings.append(('E6', 'UNKNOWN', 'constraints_unavailable',
                         tuple(k for k, v in x.constraints if v == 'unknown')))
    # Exact conflicts only. Different actions never constitute a conflict.
    comparisons = 0
    for i, left in enumerate(records):
        for right in records[i + 1:]:
            comparisons += 1
            require(comparisons <= MAX_PAIRS, 'pair_budget')
            if left[1:3] == right[1:3] and left[3] != right[3]:
                findings.append(('E3', 'DERIVED', 'exact_prediction_divergence', (left[0], right[0])))
    groups, occurrences = {}, {}
    retained_by_occurrence = {t[0]: t for t in x.retained}
    require(len(retained_by_occurrence) == len(x.retained), 'retained_occurrence_collision')
    if x.evidence:
        require(len(x.grouping_policy) == 4 and x.grouping_policy[:3] == (1., 1., 1.)
                and type(x.grouping_policy[3]) is int and x.grouping_policy[3] > 0,
                'grouping_policy_unavailable')
    required_support = x.grouping_policy[3] if x.grouping_policy else 0
    for row in x.evidence:
        require(len(row) == 9, 'evidence_shape')
        occurrence, transition, eid, ctx, act, eff, ticks, refs, scope = row
        validate_pair(ctx, act)
        SerializedObservedEffectV1(*eff)
        require(scope == x.scope[1] and ticks[1] == ticks[0] + 1 and ticks[1] <= x.assessment_tick,
                'evidence_scope_or_future')
        require(type(occurrence) is str and occurrence and type(eid) is str and eid and refs,
                'evidence_identity')
        require(retained_by_occurrence.get(occurrence) == row, 'unretained_evidence')
        if occurrence in occurrences:
            require(occurrences[occurrence] == row, 'occurrence_conflict')
            continue
        require(all(v[2] != eid for v in occurrences.values()), 'evidence_identity_collision')
        occurrences[occurrence] = row
        key = (ctx, act, eff)
        groups.setdefault(key, []).append(occurrence)
    support = tuple((ctx, act, eff, len(ids), required_support,
                     max(0, required_support - len(ids)), tuple(ids))
                    for (ctx, act, eff), ids in groups.items())
    for g in support:
        if g[5]:
            findings.append(('E4', 'DERIVED', 'independent_support_gap', (g[3], g[4], g[5], g[6])))
    ev = tuple(occurrences.values())
    for i, left in enumerate(ev):
        for right in ev[i + 1:]:
            comparisons += 1
            require(comparisons <= MAX_PAIRS, 'pair_budget')
            if left[3:5] == right[3:5] and left[5] != right[5]:
                findings.append(('E3', 'FACT', 'scoped_observed_conflict', (left[0], right[0])))
    coverage, targets = [], []
    require(len({p[0] for p in x.probes}) == len(x.probes), 'probe_identity_collision')
    for pid, ctx, act in x.probes:
        require(type(pid) is str and pid, 'probe_identity')
        validate_pair(ctx, act)
        known = tuple(r[0] for r in records if r[1:3] == (ctx, act))
        effects = tuple(r[3] for r in records if r[1:3] == (ctx, act))
        matching = tuple(g for g in support if g[:2] == (ctx, act))
        gap = any(g[5] for g in matching)
        coverage.append((pid, ctx, act, known, effects, tuple(g[6] for g in matching)))
        if known:
            findings.append(('E5', 'CONDITIONAL', 'potential_redundancy', known))
        if gap or not known:
            why = 'support_confirmation' if gap else 'missing_exact_persisted_pair'
            refs = known + tuple(o for g in matching for o in g[6])
            targets.append((pid, ctx, act, why, refs,
                            ('matching_prior_effect', 'different_effect', 'incomparable_or_missing_observation'),
                            ('compare_actual_effect', 'verify_occurrence_and_support'), UNKNOWN_OUTCOMES))
            findings.append(('target', 'CONDITIONAL', why, (pid,)))
    unavailable = any(v == 'unknown' for k, v in x.constraints)
    partial = unavailable or not x.evidence_complete
    info = ('INSUFFICIENT_EVIDENCE_TO_ASSESS' if unavailable or blocked_constraints else
            'SUPPORT_CONFIRMATION_TARGET' if any(t[3] == 'support_confirmation' for t in targets) else
            'POTENTIAL_NOVEL_OBSERVATION' if targets else 'NO_DEMONSTRABLE_INFORMATION_GAIN')
    return Assessment(x.identity, input_digest(x), x.phase,
                      'BLOCKED' if blocked_constraints else 'PARTIAL' if partial else 'COMPLETE',
                      selection_state, info, blocked_constraints[0] if blocked_constraints else final_reason,
                      tuple((r[0], r[5], digest(r[5]), r[4]) for r in records),
                      tuple((c[1], score, x.configuration[2], x.configuration[1])
                            for c, score, eff, via in scored), tuple(coverage), support,
                      tuple(findings), tuple(targets), x.constraints,
                      context_scope=x.scope, selection_scope=x.selection_scope,
                      selection_snapshot=(x.store_identity, x.store_fingerprint, x.complete, x.stable),
                      configuration_fingerprint=x.configuration_fingerprint, integrity_verified=True,
                      assessment_tick=x.assessment_tick, lineage=x.lineage, guard_results=x.guard_results,
                      decisions=x.decisions, selection_cutoff=x.selection_cutoff)


def assess(x):
    require(type(x) is AssessmentInput, 'assessment_input_type')
    try:
        return _assess(x)
    except (ValueError, TypeError, KeyError, IndexError, RecursionError, OverflowError) as error:
        # Only fixed reasons from this module are exposed, never arbitrary error text.
        reason = error.args[0] if type(error) is DiagnosticInvalid and len(error.args) == 1 else None
        safe = type(reason) is str and len(reason) <= 96 and all(c.islower() or c == '_' for c in reason)
        reason = reason if safe else 'invalid_assessment_data'
        return Assessment(x.identity, input_digest(x), x.phase, 'BLOCKED', 'UNKNOWN',
                          'INSUFFICIENT_EVIDENCE_TO_ASSESS', reason,
                          findings=(('E6', 'FACT', reason, ()),),
                          constraints=tuple((key, 'unknown') for key in CONSTRAINT_KEYS),
                          context_scope=x.scope, selection_scope=x.selection_scope,
                          selection_snapshot=(x.store_identity, x.store_fingerprint, x.complete, x.stable),
                          configuration_fingerprint=x.configuration_fingerprint, failure_origin='validation',
                          assessment_tick=x.assessment_tick, selection_cutoff=x.selection_cutoff)


def bounded_read(path):
    with Path(path).open('rb') as handle:
        raw = handle.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, 'snapshot_byte_budget')
    return raw


def transition_row(t, session_id, evidence_id=''):
    return (t.execution_occurrence_id, t.transition_id, evidence_id,
            context(t.before_sensory_window), action(t.action_frame),
            (t.before_sensory_window.modality.value, t.before_sensory_window.topology.shape,
             tuple(b - a for a, b in zip(t.before_sensory_window.frames[-1].values,
                                        t.after_sensory_window.frames[-1].values))),
            (t.action_tick, t.observation_tick),
            (t.before_sensory_window.window_id, t.action_frame.frame_id, t.after_sensory_window.window_id),
            session_id)


def timeline_snapshot(session, current=None):
    """Read owned sensor/retention/record bindings; no new observation or IDs."""
    from clc.transduction import VisualFieldTransducer
    require(len(session.records) <= MAX_TRANSITIONS + 1, 'observation_budget')
    windows = tuple(r.observation for r in session.records if r.observation is not None)
    if current is not None and not any(current is w for w in windows):
        windows += (current,)
    require(0 < len(windows) <= MAX_TRANSITIONS + 1, 'observation_budget')
    rows = []
    for w in windows:
        events = tuple(j.event for j in session.delivery.journal
                       if j.stage == 'native_admitted' and j.detail == w.window_id and j.event is not None)
        if not events and w is current:
            events = (session._delivered_visual,)
        require(len(events) == 1 and events[0] is not None, 'observation_sensor_missing')
        event = events[0]
        require(event.session_id == session.session_id
                and event.source_id == session.delivery.VISUAL_SOURCE
                and event.stream_id == session.delivery.VISUAL_STREAM
                and event.admission_tick == event.payload.active_tick == w.end_tick
                and event.source_sequence == event.payload.snapshot_id
                and event.source_timestamp is None and len(w.frames) == 1
                and VisualFieldTransducer().transduce(event.payload, frame_id=w.frames[0].frame_id) == w.frames[0],
                'observation_sensor_binding')
        rows.append((session.session_id, w.window_id, tuple(f.frame_id for f in w.frames),
                     w.end_tick, context(w), (event.delivery_event_id, event.source_id,
                     event.stream_id, event.admission_tick, event.execution_occurrence_id)))
    retained = session.components.short_memory.snapshot()
    require(len(retained) <= MAX_TRANSITIONS, 'transition_budget')
    bindings = []
    for t in retained:
        before = next((r for r in session.records if r.tick == t.action_tick), None)
        after = next((r for r in session.records if r.tick == t.observation_tick), None)
        require(before is not None and before.execution is not None, 'retained_execution_missing')
        execution = before.execution
        pending = execution.pending_transition
        require(before.observation is t.before_sensory_window
                and execution.before_context_at_T is t.before_sensory_window
                and execution.action_frame is t.action_frame
                and execution.execution_occurrence_id == t.execution_occurrence_id
                and pending is not None and pending.transition_id == t.transition_id
                and pending.action_frame is t.action_frame
                and pending.before_sensory_window is t.before_sensory_window
                and pending.execution_occurrence_id == t.execution_occurrence_id
                and ((after is not None and after.recent is t and after.observation is t.after_sensory_window)
                     or (after is None and current is t.after_sensory_window
                         and session.components.context_manager.current_external_sensory_window is current)),
                'retained_causal_binding')
        bindings.append((t.execution_occurrence_id, t.transition_id, t.action_frame.frame_id,
                         t.action_tick, t.before_sensory_window.window_id, t.after_sensory_window.window_id,
                         session.session_id, action(t.action_frame), execution.status.value,
                         execution.source_experience_id))
    return tuple(rows), tuple(bindings)


def guard_status(executions):
    """No result is not approval; False before guard entry is not denial."""
    from clc.actuation.remembered_action_execution import (
        NFPRememberedActionExecutionResult, NFPRememberedActionExecutionStatus,
    )
    if not executions or any(type(x) is not NFPRememberedActionExecutionResult
                             or type(x.guard_passed) is not bool
                             or type(x.status) is not NFPRememberedActionExecutionStatus for x in executions):
        return 'unknown'
    if any(x.status is NFPRememberedActionExecutionStatus.GUARD_DENIED for x in executions):
        return 'denied'
    after_guard = ('transduction_rejected', 'world_execution_failed',
                   'action_executed_causal_tracking_failed', 'action_executed_observation_pending',
                   'executed_and_observed')
    return 'passed' if all(x.guard_passed is True and x.status.value in after_guard for x in executions) else 'unknown'


def guard_summary(rows):
    if not rows:
        return 'unknown'
    if any(row[4] == 'guard_denied' for row in rows):
        return 'denied'
    after_guard = ('transduction_rejected', 'world_execution_failed',
                   'action_executed_causal_tracking_failed', 'action_executed_observation_pending',
                   'executed_and_observed')
    return 'passed' if all(row[5] is True and row[4] in after_guard for row in rows) else 'unknown'


def guard_snapshot(session):
    from clc.actuation.remembered_action_execution import (
        NFPRememberedActionExecutionResult, NFPRememberedActionExecutionStatus,
    )
    require(len(session.records) <= MAX_TRANSITIONS + 1, 'observation_budget')
    executions = tuple((r.tick, r.execution) for r in session.records if r.execution is not None)
    require(len(executions) <= MAX_TRANSITIONS, 'guard_result_budget')
    rows = []
    for tick, x in executions:
        if type(x) is not NFPRememberedActionExecutionResult or type(x.status) is not NFPRememberedActionExecutionStatus:
            rows.append((session.session_id, None, None, tick, 'unavailable', None))
        else:
            rows.append((session.session_id, x.execution_occurrence_id,
                         x.action_frame.frame_id if x.action_frame is not None else None,
                         x.action_frame.active_tick if x.action_frame is not None else tick,
                         x.status.value, x.guard_passed))
    return tuple(rows)


def decision_snapshot(session):
    """Independent projection of original native returns and their issued actions.

    Does not consume guard_results or create a completed execution for denial.
    It reads the actual record/context/frame/intent/signal/pending objects only.
    """
    from clc.actuation.remembered_action_execution import (
        NFPRememberedActionExecutionResult, NFPRememberedActionExecutionStatus,
    )
    from clc.actuation.synthetic_exploration import ExploratoryIntent
    from clc.actuation.motor import _opaque_frame_ref
    from clc.patterns import PatternOrigin, PatternModality
    require(len(session.records) <= MAX_TRANSITIONS + 1, 'observation_budget')
    retained = session.components.short_memory.snapshot()
    require(len(retained) <= MAX_TRANSITIONS, 'transition_budget')
    rows = []
    for record in session.records:
        x = record.execution
        if x is None:
            continue
        require(len(rows) < MAX_TRANSITIONS, 'decision_budget')
        require(type(x) is NFPRememberedActionExecutionResult
                and type(x.status) is NFPRememberedActionExecutionStatus
                and type(x.guard_passed) is bool, 'native_decision_unavailable')
        before = record.observation
        require(before is not None, 'native_decision_observation_missing')
        frame = x.action_frame
        pending = signal = completed = ()
        if frame is None:
            require(not x.guard_passed and x.execution_occurrence_id is None
                    and x.pending_transition is None and x.actuator_signal is None,
                    'native_decision_unmaterialized')
            act, fid, origin = (), None, ('unmaterialized', x.source_experience_id)
        else:
            require(x.before_context_at_T is before and frame.active_tick == record.tick == before.end_tick
                    and frame.origin is PatternOrigin.ACTION_GENERATED
                    and frame.modality is PatternModality.ACTION, 'native_decision_context_binding')
            act, fid = action(frame), frame.frame_id
            if x.exploratory_intent is not None:
                intent = x.exploratory_intent
                require(type(intent) is ExploratoryIntent and x.source_experience_id is None
                        and x.target_core is None and x.predicted_effect is None
                        and intent.session_id == session.session_id and intent.context_window_id == before.window_id
                        and intent.context_tick == record.tick and intent.command == frame.values,
                        'native_decision_intent_binding')
                policy = session.exploration
                require(policy is not None, 'native_decision_policy_missing')
                diagnostics = policy.diagnostics
                require(len(diagnostics) <= 64 and any(row.intent is intent
                        and row.execution_occurrence_id == x.execution_occurrence_id
                        and row.guarded == x.guard_passed for row in diagnostics),
                        'native_decision_policy_binding')
                origin = ('exploratory', intent.intent_id, intent.authorization_id, intent.test_owner_id,
                          intent.configuration_id, intent.session_id, intent.context_window_id,
                          intent.context_tick, intent.command)
            else:
                require(type(x.target_core) is NFPFeedbackTargetCore
                        and type(x.predicted_effect) is SerializedObservedEffectV1
                        and x.predicted_effect == x.target_core.effect
                        and x.target_core.action == SerializedNFPActionV1(*act), 'native_decision_source_binding')
                origin = ('remembered', x.source_experience_id, frozen(x.target_core), effect(x.predicted_effect))
            if x.pending_transition is not None:
                p = x.pending_transition
                require(p.before_sensory_window is before and p.action_frame is frame
                        and p.execution_occurrence_id == x.execution_occurrence_id,
                        'native_decision_pending_binding')
                pending = (p.transition_id, p.execution_occurrence_id, p.action_frame.frame_id,
                           p.action_tick, p.expected_observation_tick, p.before_sensory_window.window_id)
            if x.actuator_signal is not None:
                sig = x.actuator_signal
                require(sig.source_frame_ref == _opaque_frame_ref(fid) and sig.active_tick == frame.active_tick
                        and sig.values == frame.values, 'native_decision_signal_binding')
                signal = (sig.signal_id, sig.source_frame_ref, sig.active_tick, sig.values)
            matches = tuple(t for t in retained if t.execution_occurrence_id == x.execution_occurrence_id)
            require(len(matches) <= 1, 'native_decision_occurrence_collision')
            if matches:
                t = matches[0]
                after = next((r for r in session.records if r.tick == t.observation_tick), None)
                current = session.components.context_manager.current_external_sensory_window
                require(t.before_sensory_window is before and t.action_frame is frame
                        and ((after is not None and after.recent is t and after.observation is t.after_sensory_window)
                             or (after is None and current is t.after_sensory_window)),
                        'native_decision_completion_binding')
                completed = (t.transition_id, t.after_sensory_window.window_id, t.observation_tick)
        rows.append((session.session_id, x.execution_occurrence_id, fid, record.tick,
                     before.window_id, tuple(f.frame_id for f in before.frames), context(before), act,
                     x.status.value, x.guard_passed, pending, signal, x.source_experience_id, origin, completed))
    result = tuple(rows)
    scalars(result)
    return result


@dataclass(frozen=True)
class RecoveryLineage:
    """Trusted adapter receipt, not authority. Weak reference, scalar payload only."""
    snapshot: tuple
    _session: object

    def __post_init__(self):
        scalars(self.snapshot)
        require(tuple(k for k, v in self.snapshot) == LINEAGE_KEYS, 'lineage_shape')
        require(type(self._session) is weakref.ReferenceType, 'lineage_weak_reference')


def bind_recovery(pre, terminal, session):
    """Prove the exact existing trigger/issued-permit relation BEFORE execution.

    Never detects, issues, redeems or executes. The external driver has already
    invoked the unchanged RND-028 authority. No authority reaches assess().
    """
    from scenarios import bounded_epistemic_recovery as r
    require(type(pre) is AssessmentInput and pre.phase == 'PRE'
            and assess(pre).integrity_verified and not pre.selected, 'lineage_pre_invalid')
    require(type(session) is r.RecoverySession and session.state == 'new' and not session.records,
            'lineage_before_execution_required')
    require(terminal.records and terminal.session_id == pre.scope[1]
            and pre.scope == observation_scope(pre.scope[0], timeline_snapshot(terminal)[0][0])
            and str(Path(terminal.components.retriever.store_path).resolve()) == pre.store_identity,
            'lineage_pre_session_mismatch')
    report = terminal.stop_report()
    require(not report.pending and not report.unresolved_occurrences and not report.in_flight
            and not report.synchronization_blocked
            and all(row.execution is None for row in terminal.records), 'lineage_pre_unresolved')
    trigger, permit, authority = session.trigger, session.permit, session.authority
    require(type(trigger) is r.RecoveryTrigger and type(permit) is r.RecoveryPermit
            and type(authority) is r.ExperimentalAuthority and permit.trigger is trigger
            and session.owner_identity == trigger.owner == pre.scope[0], 'lineage_authority_scope')
    entry = authority._permits.get(permit.identity)
    require(entry is not None and entry[0] is permit and entry[1] == 'issued', 'lineage_permit_not_issued')
    path = str(Path(session.components.retriever.store_path).resolve())
    require(path == pre.store_identity and bounded_read(path).decode('utf-8') == pre.store_text
            and config(session.components) == pre.configuration, 'lineage_store_mismatch')
    values = (2, pre.identity, input_digest(pre), pre.scope, pre.selection_observation, pre.assessment_tick,
              pre.store_identity, pre.store_fingerprint, pre.configuration_fingerprint,
              tuple(getattr(trigger, f.name) for f in fields(trigger)), session.session_id, path,
              (permit.identity, permit.max_intents, permit.max_actions, permit.max_ticks), pre.scope[0])
    snapshot = tuple(zip(LINEAGE_KEYS, values))
    # Validate the trigger's digest against its exact original native observation,
    # not merely matching context/store bytes in another independent arm.
    require(tuple(getattr(trigger, f.name) for f in fields(trigger))
            == expected_trigger(pre, _records(pre.store_text)), 'lineage_trigger_mismatch')
    return RecoveryLineage(snapshot, weakref.ref(session))


def check_recovery_lineage(pre, session, lineage):
    from scenarios import bounded_epistemic_recovery as r
    require(type(lineage) is RecoveryLineage and lineage._session() is session, 'recovery_lineage_required')
    p = dict(lineage.snapshot)
    require(p['pre_identity'] == pre.identity and p['pre_fingerprint'] == input_digest(pre)
            and p['recovery_session'] == session.session_id
            and p['recovery_store_identity'] == str(Path(session.components.retriever.store_path).resolve()),
            'recovery_lineage_mismatch')
    require(type(session) is r.RecoverySession and type(session.authority) is r.ExperimentalAuthority
            and tuple(getattr(session.trigger, f.name) for f in fields(session.trigger)) == p['trigger']
            and session.permit.trigger is session.trigger and session.owner_identity == p['arm'],
            'recovery_trigger_mismatch')
    entry = session.authority._permits.get(session.permit.identity)
    require(entry is not None and entry[0] is session.permit and entry[1] == 'consumed'
            and (session.permit.identity, session.permit.max_intents,
                 session.permit.max_actions, session.permit.max_ticks) == p['permit'], 'recovery_permit_unconfirmed')


def admitted_snapshot(session, acquisition):
    """Read existing RND-021 diagnostics, never admit/seal/prepare here."""
    require(acquisition._session_id == session.session_id and acquisition._session_ref() is session,
            'acquisition_session')
    envelopes = acquisition.envelopes
    require(len(envelopes) <= MAX_TRANSITIONS, 'transition_budget')
    rows = []
    retained = session.components.short_memory.snapshot()
    for e in envelopes:
        t = e.transition
        from clc.experience.bounded_native_acquisition import _digest
        require(any(t is r for r in retained) and e.session_id == session.session_id,
                'evidence_not_retained')
        require(e.execution_occurrence_id == t.execution_occurrence_id
                and e.evidence.source_transition_id == t.transition_id
                and e.evidence_id == e.evidence.evidence_id
                and e.evidence.context_window is t.before_sensory_window
                and e.evidence.action_frame is t.action_frame
                and e.source_id == session.delivery.VISUAL_SOURCE
                and e.evidence_digest == _digest(t), 'admitted_provenance')
        before = next((r for r in session.records if r.tick == t.action_tick), None)
        after = next((r for r in session.records if r.tick == t.observation_tick), None)
        require(before is not None and before.execution is not None and after is not None
                and after.recent is t and before.observation is t.before_sensory_window
                and after.observation is t.after_sensory_window
                and before.execution.execution_occurrence_id == t.execution_occurrence_id
                and before.execution.action_frame is t.action_frame, 'admitted_execution_binding')
        require(all(any(event is actual.event and actual.stage == 'native_admitted'
                        for actual in session.delivery.journal) for event in e.sensor_events)
                and tuple(event.delivery_event_id for event in e.sensor_events) == e.sensor_event_ids,
                'admitted_sensor_journal')
        row = transition_row(t, session.session_id, e.evidence_id)
        row = (*row[:7], row[7] + (e.source_id, e.evidence_digest, e.sensor_event_ids), row[8])
        require(row[5] == effect(e.evidence.observed_effect), 'admitted_effect')
        rows.append(row)
    return tuple(rows)


class DiagnosticOwner:
    """Passive trusted capture with fault containment and a first-failure latch.

    Native calls are OUTSIDE diagnostic try blocks. Failure stops diagnostics
    for this owner, never ordinary execution. Only scalar reports survive.
    """
    def __init__(self, session, *, experiment, probes=()):
        scalars((experiment, probes))
        require(type(experiment) is str and 1 <= len(experiment) <= 128
                and len(probes) <= MAX_TARGETS, 'owner_scope')
        for pid, ctx, act in probes:
            validate_pair(ctx, act)
        path = Path(session.components.retriever.store_path).resolve()
        temp = Path(tempfile.gettempdir()).resolve()
        require(path.is_relative_to(temp) and path != temp, 'isolated_capture_required')
        require(not path.is_relative_to(Path(__file__).resolve().parents[1]), 'checkout_capture_forbidden')
        self._session = weakref.ref(session)
        self.experiment, self.probes = experiment, probes
        self.inputs = self.results = ()
        self.failure = self.native_failure = None
        self.reason, self._active = 'ready', False
        # Prevalidated scalar-only template: failure reporting must not depend on
        # assess(), digest(), formatting, or a possibly failing public constructor.
        self._failure_template = Assessment(f'{experiment}:failure', '0' * 64, 'PRE',
            'BLOCKED', 'UNKNOWN', 'INSUFFICIENT_EVIDENCE_TO_ASSESS', 'diagnostic_failed')

    def _latch(self, reason, origin, *, phase='PRE'):
        if self.failure is not None and (origin != 'native' or self.native_failure is not None):
            return self.failure
        if not (type(reason) is str and 1 <= len(reason) <= 96
                and all(c.islower() or c == '_' for c in reason)):
            reason = 'diagnostic_failed' if origin == 'diagnostic' else 'native_exception'
        values = {f.name: getattr(self._failure_template, f.name) for f in fields(self._failure_template)}
        values.update(reason=reason, failure_origin=origin, phase=phase,
                      identity=f'{self.experiment}:failure:{origin}:{phase}',
                      input_fingerprint=hashlib.sha256((self.experiment + ':' + reason + ':' + origin).encode()).hexdigest(),
                      findings=(('E6', 'FACT', reason, ()),))
        # Known exact built-ins copied from the prevalidated template plus bounded
        # fixed reasons. No exception, arbitrary serialization or callbacks.
        report = object.__new__(type(self._failure_template))
        for name, value in values.items():
            object.__setattr__(report, name, value)
        if origin == 'native' and self.native_failure is None:
            self.native_failure = report
        if self.failure is None:
            self.failure = report
            self.reason = report.reason
        return self.failure

    def _diagnostic(self, stage, operation):
        if self.failure is not None:
            return self.failure
        try:
            return operation()
        except BaseException as error:
            reason = error.args[0] if type(error) is DiagnosticInvalid and len(error.args) == 1 else 'diagnostic_failed_' + stage
            return self._latch(reason, 'diagnostic', phase='POST_OBSERVATION' if stage in ('terminal', 'post') else 'PRE')

    def _capture(self, query, retrieval, activated, selected, raw, cfg):
        s = self._session()
        require(s is not None, 'session_unavailable')
        require(len(self.inputs) < MAX_EVENTS, 'assessment_event_budget')
        require(type(retrieval) is NFPExpSMRetrievalResult, 'retrieval_type')
        c = s.components
        now = bounded_read(c.retriever.store_path)
        report = s.stop_report()
        constraints = (('lifecycle', 'open' if s.heart.admission_open else 'stop'),
                       ('policy', 'unknown'), ('guard', 'unknown'),
                       ('pending', 'unresolved' if report.pending or report.unresolved_occurrences else 'clear'),
                       ('execution', 'uncertain' if report.in_flight or report.synchronization_blocked else 'clear'),
                       ('persistence', 'unknown'), ('budget', 'available'))
        window = query.current_context
        require(type(retrieval.reason) is str, 'retrieval_reason_type')
        require(type(retrieval.candidates) is tuple and len(retrieval.candidates) <= MAX_RECORDS,
                'candidate_budget')
        require(type(activated) is tuple and len(activated) <= MAX_RECORDS, 'activation_budget')
        observations, bindings = timeline_snapshot(s, window)
        current = observations[-1]
        scope = observation_scope(self.experiment, current)
        x = AssessmentInput(f'{self.experiment}:assessment:{len(self.inputs)}',
            scope, 'PRE', str(Path(c.retriever.store_path).resolve()), raw.decode('utf-8'),
            hashlib.sha256(raw).hexdigest(), True, raw == now and cfg == config(c),
            cfg, digest(cfg), context(window),
            (retrieval.status.value, retrieval.reason[:MAX_TEXT], tuple(candidate(v) for v in retrieval.candidates)),
            tuple(activation(v) for v in activated), selection(selected), constraints,
            retained=tuple(transition_row(t, s.session_id) for t in c.short_memory.snapshot()),
            probes=self.probes, selection_scope=scope, assessment_tick=window.end_tick,
            selection_cutoff=window.end_tick,
            observation_context=current[4], observations=observations,
            selection_observation=current, execution_bindings=bindings, guard_results=guard_snapshot(s),
            decisions=decision_snapshot(s))
        before = dict(c.selector.id_gen._counters), dict(c.activation.id_gen._counters)
        result = assess(x)
        require(before == (dict(c.selector.id_gen._counters), dict(c.activation.id_gen._counters)),
                'diagnostic_changed_production_ids')
        require(type(result) is type(self._failure_template)
                and result.input_fingerprint == input_digest(x), 'diagnostic_result_binding')
        self.inputs += (x,)
        if not result.integrity_verified:
            result = self._latch(result.reason, 'diagnostic')
        self.results += (result,)
        self.reason = result.reason
        return result

    @contextmanager
    def observe(self):
        require(not self._active, 'capture_reentry')
        s = self._session()
        require(s is not None, 'session_unavailable')
        c, state = s.components, {}
        self._active = True
        @contextmanager
        def wrap(obj, name, replacement):
            had, previous, original = name in vars(obj), vars(obj).get(name), getattr(obj, name)
            setattr(obj, name, replacement(original))
            try:
                yield
            finally:
                if had:
                    setattr(obj, name, previous)
                else:
                    delattr(obj, name)
        def retrieve(original):
            def call(query, configuration):
                def prepare():
                    state.clear()
                    state.update(query=query, raw=bounded_read(c.retriever.store_path), cfg=config(c))
                self._diagnostic('snapshot', prepare)
                result = original(query, configuration)  # native exceptions propagate
                state['retrieval'] = result
                return result
            return call
        def activate(original):
            def call(candidates):
                result = original(candidates)             # native exceptions propagate
                state['activated'] = result
                return result
            return call
        def select(original):
            def call(candidates):
                result = original(candidates)             # native exceptions propagate
                def capture():
                    return self._capture(state['query'], state['retrieval'], state['activated'], result,
                                         state['raw'], state['cfg'])
                self._diagnostic('assessment', capture)
                return result
            return call
        try:
            with ExitStack() as stack:
                if self.failure is None:
                    stack.enter_context(wrap(c.retriever, 'retrieve', retrieve))
                    stack.enter_context(wrap(c.activation, 'activate_native', activate))
                    stack.enter_context(wrap(c.selector, 'select_native', select))
                yield self
        except BaseException:
            # No diagnostic operation escapes its own boundary. This is the
            # existing experiment/native exception path, with identity intact.
            self._latch('native_exception', 'native')
            raise
        finally:
            self._active = False
            state.clear()

    def terminal(self, owner=None):
        if self.failure is not None:
            return self.failure
        def capture():
            s = self._session()
            require(s is not None, 'session_unavailable')
            if self.inputs:
                result = assess(terminal_snapshot(self.inputs[-1], s, owner))
                if not result.integrity_verified:
                    return self._latch(result.reason, 'diagnostic', phase='POST_OBSERVATION')
                return result
            return self._latch('no_admitted_observation', 'diagnostic', phase='POST_OBSERVATION')
        return self._diagnostic('terminal', capture)

    def assess_post(self, session, acquisition, *, lineage=None):
        def capture():
            require(self.inputs, 'pre_assessment_unavailable')
            result = assess(post_observation(self.inputs[-1], session, acquisition, lineage=lineage))
            return result if result.integrity_verified else self._latch(result.reason, 'diagnostic', phase='POST_OBSERVATION')
        return self._diagnostic('post', capture)


def post_observation(pre, session, acquisition, *, lineage=None):
    """Detached observational supplement; preserves original PRE verbatim."""
    from dataclasses import replace
    require(type(pre) is AssessmentInput and pre.phase == 'PRE'
            and assess(pre).integrity_verified, 'post_pre_invalid')
    if pre.scope[1] != session.session_id:
        check_recovery_lineage(pre, session, lineage)
    else:
        require(lineage is None and str(Path(session.components.retriever.store_path).resolve())
                == pre.store_identity, 'post_session_store_mismatch')
    rows = admitted_snapshot(session, acquisition)
    s = session.stop_report()
    require(not s.pending and not s.unresolved_occurrences and not s.in_flight
            and not s.synchronization_blocked and s.heart_tick == s.world_tick, 'post_outcome_uncertain')
    require(bounded_read(session.components.retriever.store_path).decode('utf-8') == pre.store_text
            and config(session.components) == pre.configuration, 'post_baseline_changed')
    require(session.records and context(session.records[0].observation) == pre.current_context,
            'post_declared_context_mismatch')
    observations, bindings = timeline_snapshot(session)
    latest = observations[-1]
    admitted = {row[0]: row for row in rows}
    retained = tuple(admitted.get(t.execution_occurrence_id, transition_row(t, session.session_id))
                     for t in session.components.short_memory.snapshot())
    # Selection remains the explicitly labelled original PRE selection state.
    constraints = dict(pre.constraints)
    constraints.update(lifecycle='open' if session.heart.admission_open else 'stop',
                       pending='clear', execution='clear',
                       guard=guard_status(tuple(r.execution for r in session.records if r.execution is not None)),
                       budget='exhausted' if s.heart_tick >= session.heart.max_ticks else 'available')
    return replace(pre, identity=f'{pre.scope[0]}:post:{session.session_id}', phase='POST_OBSERVATION',
                   scope=observation_scope(pre.scope[0], latest), assessment_tick=s.heart_tick,
                   observation_context=latest[4], observations=observations, execution_bindings=bindings,
                   guard_results=guard_snapshot(session), decisions=decision_snapshot(session),
                   evidence=rows, retained=retained, evidence_complete=len(rows) == len(retained),
                   lineage=lineage.snapshot if lineage is not None else (),
                   parent_input_fingerprint=input_digest(pre),
                   constraints=tuple((k, constraints[k]) for k in CONSTRAINT_KEYS),
                   grouping_policy=(acquisition._grouper.config.context_similarity_threshold,
                                    acquisition._grouper.config.action_similarity_threshold,
                                    acquisition._grouper.config.effect_similarity_threshold,
                                    acquisition._grouper.config.min_support),
                   history_scope='admitted_current_recovery_session')


def compare(pre_input, pre_result, post_input, post_result):
    require(type(pre_input) is AssessmentInput and type(post_input) is AssessmentInput
            and type(pre_result) is Assessment and type(post_result) is Assessment, 'comparison_types')
    require(pre_input.phase == 'PRE' and post_input.phase == 'POST_OBSERVATION'
            and pre_input.scope[0] == post_input.scope[0]
            and pre_input.store_fingerprint == post_input.store_fingerprint
            and pre_input.store_identity == post_input.store_identity
            and post_input.parent_input_fingerprint == input_digest(pre_input)
            and post_input.selection_scope == pre_input.scope
            and post_input.selection_cutoff == pre_input.assessment_tick
            and pre_result.integrity_verified and post_result.integrity_verified
            and (post_input.scope[1] == pre_input.scope[1] or
                 (post_input.lineage and dict(post_input.lineage)['pre_fingerprint'] == input_digest(pre_input)
                  and dict(post_input.lineage)['pre_identity'] == pre_input.identity))
            and pre_result.input_fingerprint == input_digest(pre_input)
            and post_result.input_fingerprint == input_digest(post_input), 'comparison_binding')
    result = []
    for target in pre_result.targets:
        rows = tuple(r for r in post_input.evidence if r[3:5] == target[1:3])
        unique = {r[0]: r for r in rows}
        effects = tuple(dict.fromkeys(r[5] for r in unique.values()))
        result.append((target[0], len(unique), effects,
                       tuple(g[3:6] for g in post_result.support if g[:2] == target[1:3]),
                       'observed_only_no_utility_claim'))
    scalars(tuple(result))
    return tuple(result)


def terminal_snapshot(pre, session, owner=None):
    """Historical selection snapshot plus current authoritative terminal facts.

    This does not present the PRE store as a new current-store read. It exposes
    denial/uncertainty and genuine evaluator disagreement after execution.
    """
    from dataclasses import replace
    require(pre.scope[1] == session.session_id, 'terminal_session_binding')
    report = session.stop_report()
    values = dict(pre.constraints)
    state = report.heart_state.value
    values['lifecycle'] = 'open' if session.heart.admission_open else 'pause' if state == 'paused' else 'stop'
    values['pending'] = 'unresolved' if report.pending or report.unresolved_occurrences else 'clear'
    values['execution'] = 'uncertain' if report.in_flight or report.synchronization_blocked else 'clear'
    values['budget'] = 'exhausted' if report.heart_tick >= session.heart.max_ticks else 'available'
    executions = tuple(r.execution for r in session.records if r.execution is not None)
    values['guard'] = guard_status(executions)
    if executions:
        last = executions[-1]
        if 'failed' in last.status.value and 'tracking' in last.status.value:
            values['execution'] = 'uncertain'
    disagreements = ()
    if owner is not None:
        require(owner._session() is session, 'terminal_owner_binding')
        if owner.state == 'denied_by_policy':
            values['policy'] = 'denied'
        if owner.state in ('persistence_uncertain', 'create_uncertain', 'readback_unresolved'):
            values['persistence'] = 'uncertain'
        if owner.evaluation is not None and owner.evaluation.status.value == 'miss':
            ev = owner.evaluation.evidence
            t = next((t for t in session.components.short_memory.snapshot()
                      if t.execution_occurrence_id == ev.execution_occurrence_id), None)
            require(t is not None and ev.actual_effect.source_transition_id == t.transition_id,
                    'terminal_disagreement_binding')
            disagreements = ((ev.source_experience_id, ev.execution_occurrence_id, t.transition_id,
                              effect(ev.predicted_effect), effect(ev.actual_effect),
                              ev.agreement_threshold, ev.effect_similarity),)
    observations, bindings = timeline_snapshot(session)
    latest = observations[-1]
    return replace(pre, identity=pre.identity + ':terminal', phase='POST_OBSERVATION',
                   scope=observation_scope(pre.scope[0], latest), assessment_tick=report.heart_tick,
                   observation_context=latest[4], observations=observations, execution_bindings=bindings,
                   guard_results=guard_snapshot(session), decisions=decision_snapshot(session),
                   parent_input_fingerprint=input_digest(pre),
                   retained=tuple(transition_row(t, session.session_id) for t in session.components.short_memory.snapshot()),
                   constraints=tuple((k, values[k]) for k in CONSTRAINT_KEYS), disagreements=disagreements)


LEFT_CONTEXT = ('visual', (1, 3), ((1., 0., 0.),))
CENTER_CONTEXT = ('visual', (1, 3), ((0., 1., 0.),))
RIGHT_ACTION = ('action', (2,), native.RIGHT)
LEFT_ACTION = ('action', (2,), native.LEFT)
DEFAULT_PROBES = (('left-right-observation', LEFT_CONTEXT, RIGHT_ACTION),)


@contextmanager
def allocation_trace(generator):
    """Explicit experiment instrumentation in BOTH parity arms, no extra IDs."""
    had, previous, original = 'next' in vars(generator), vars(generator).get('next'), generator.next
    calls = []
    def next_id(prefix):
        result = original(prefix)
        calls.append((prefix, result))
        return result
    generator.next = next_id
    try:
        yield calls
    finally:
        if had:
            generator.next = previous
        else:
            del generator.next


def trajectory(root, pair, *, observed, arm='MIXED', episodes=5):
    """S0/S1 driver. Feedback remains exclusively the closed native owner path."""
    root = native.temporary_root(root)
    require(type(observed) is bool and arm in ('CENTER', 'MIXED')
            and type(episodes) is int and 1 <= episodes <= MAX_EVENTS, 'trajectory_bounds')
    root.mkdir(parents=True, exist_ok=False)
    path = root / 'store.json'
    path.write_bytes(pair.store_bytes)
    inputs, results, semantic, disagreements = (), (), [], ()
    experiment = str(native.uuid4())
    for i in range(episodes):
        column = 1 if arm == 'CENTER' else (1, 0, 2)[i % 3]
        records = tuple(native.authoritative_record(path, r.record_id)[0] for r in pair.records)
        session = native.make_episode(root, path, column=column)
        owner = native.NativeShadowEpisode(session, root=root, acquired_records=records,
                     column=column, experiment=experiment, arm=arm, ordinal=i)
        diagnostic = DiagnosticOwner(session, experiment=f'{experiment}:{i}', probes=DEFAULT_PROBES) if observed else None
        traces = {}
        with ExitStack() as stack:
            allocation_order = stack.enter_context(allocation_trace(session.components.selector.id_gen))
            # Same passive call accounting in both arms; S0 has no assessor.
            for obj, name, key in ((session.components.retriever, 'retrieve', 'retrieval'),
                                  (session.components.activation, 'activate_native', 'activation'),
                                  (session.components.selector, 'select_native', 'selection')):
                stack.enter_context(native._observe_once(obj, name, traces, key))
            if diagnostic is not None:
                stack.enter_context(diagnostic.observe())
            owner.observe()
        if diagnostic is not None:
            inputs += diagnostic.inputs
            results += diagnostic.results or ((diagnostic.failure,) if diagnostic.failure is not None else ())
        require(all(key in traces and traces[key][1] is not None for key in ('retrieval', 'activation'))
                and 'selection' in traces, 'invalid_trajectory_terminal')
        if owner.evaluation is not None:
            owner.apply()
            owner.deliver()
            ev = owner.evaluation.evidence
            if owner.evaluation.status.value == 'miss':
                t, = session.components.short_memory.snapshot()
                disagreements += ((owner.selected_source, ev.execution_occurrence_id,
                                    t.transition_id, effect(ev.predicted_effect), effect(ev.actual_effect),
                                    ev.agreement_threshold, ev.effect_similarity),)
        retrieval = traces['retrieval'][1]
        c = session.components
        ids = tuple(sorted(c.selector.id_gen._counters.items()))
        # Independent arms allocate the same next production ID after assessment.
        downstream_id = c.selector.id_gen.next('rnd029_parity_sentinel')
        state = native.authoritative_record(path, pair.records[0].record_id)[1]
        receipts = (state.native_feedback_receipts or {}).get('by_event_key', {})
        for key, receipt in receipts.items():
            require(key == native._sha256_json(receipt['event_key']), 'receipt_binding')
        semantic.append((column, retrieval.status.value, retrieval.reason,
            tuple(candidate(v) for v in retrieval.candidates),
            tuple(activation(v) for v in traces['activation'][1]), selection(traces['selection'][1]),
            ids, downstream_id, owner.physical_calls, owner.executed_action,
            owner.context_values, owner.actual_values,
            owner.evaluation.status.value if owner.evaluation else None,
            tuple((r.record_id, native.metrics(native.authoritative_record(path, r.record_id)[0]))
                  for r in pair.records),
            tuple(sorted((v['source_experience_id'], v['classification'], v['applied_record_id'])
                         for v in receipts.values())),
            owner.state, owner.terminal_category,
            (session.heart.tick, c.world.current_tick, len(session.records),
             len(c.short_memory), len(session.delivery.journal))))
        semantic[-1] += (tuple(allocation_order) + (('rnd029_parity_sentinel', downstream_id),),)
        if owner.state not in ('confirmed_applied', 'reconciled_applied'):
            break
    terminal = 'no_selection' if arm == 'MIXED' and len(semantic) == 5 else 'budget_complete'
    valid = (all(row[15] in ('confirmed_applied', 'reconciled_applied') for row in semantic[:-1])
             and (semantic[-1][15] == 'no_selection' if terminal == 'no_selection' else
                  semantic[-1][15] in ('confirmed_applied', 'reconciled_applied')))
    require(valid, 'invalid_trajectory_terminal')
    return dict(inputs=inputs, results=results, semantic=tuple(semantic), valid=valid,
                terminal=terminal, store_bytes=path.read_bytes(), disagreements=disagreements)


def recovery_case(root, snapshot, *, commands):
    """Independent experimental driver; authority never enters assess() data.

    Uses the RND-028 recovery owner and the same RND-021 calls as its acquire()
    driver, split at sealed evidence so POST exists strictly before prepare/CREATE.
    """
    from scenarios import bounded_epistemic_recovery as recovery
    from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
    from clc.experience.expsm_native_create import NFPExpSMCreateWriter
    from clc.runtime.memory_mutation_policy import policy_for_profile
    from dataclasses import replace
    root = native.temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    path = root / 'store.json'
    path.write_bytes(snapshot)
    terminal = native.make_episode(root, path, column=0)
    records = tuple(native.authoritative_record(path, sid)[0] for sid in ('1', '2'))
    owner = native.NativeShadowEpisode(terminal, root=root, acquired_records=records,
             column=0, experiment=str(native.uuid4()), arm='MIXED', ordinal=4)
    diagnostic = DiagnosticOwner(terminal, experiment=str(native.uuid4()), probes=DEFAULT_PROBES)
    with diagnostic.observe():
        owner.observe()
    pre_input, = diagnostic.inputs
    pre, = diagnostic.results
    pre_hash = digest(tuple(getattr(pre, f.name) for f in fields(pre)))
    # PRE is now immutable and complete before the separately invoked authority.
    trigger = recovery.detect(terminal, owner, pre_input.scope[0])
    authority = recovery.ExperimentalAuthority()
    permit = authority.issue(trigger, owner=trigger.owner, commands=commands, opt_in=True)
    session = recovery.recovery_session(root, path, authority, trigger, permit, owner=trigger.owner)
    lineage = bind_recovery(pre_input, terminal, session)
    session.run()
    require(session.state == 'budget_complete' and not session._unresolved
            and not session._acquisition_attempted, 'incomplete_recovery')
    # Explicit experiment acquisition, never performed by DiagnosticOwner/assess.
    session._acquisition_attempted = True
    writer = NFPExpSMCreateWriter(path, policy_for_profile('mutating_memory', memory_root=root,
                                                         memory_is_temporary=True))
    acquisition = BoundedNativeAcquisition(session, isolated_root=root, writer=writer)
    for t in session.components.short_memory.snapshot():
        require(acquisition.admit(t).status == 'admitted', 'recovery_admission')
    acquisition.seal()
    post_input = post_observation(pre_input, session, acquisition, lineage=lineage)
    post = assess(post_input)
    comparison = compare(pre_input, pre, post_input, post)
    require(not acquisition.attempted and acquisition.request is None, 'post_before_create')
    supported = tuple(c for c in acquisition.candidates if c.support_count >= 2)
    create = readback = record_id = None
    after_input = after = None
    actual = ()
    if supported:
        require(len(supported) == 1, 'supported_group_count')
        request = acquisition.prepare(supported[0].candidate_id)
        require(request is not None, 'proposal_denied')
        old_ids = recovery.novelty(path, request, trigger.store)
        old = tuple(native.authoritative_record(path, sid)[0] for sid in old_ids)
        created = acquisition.create(test_owner_authorized=True)
        require(created is not None and created.status.value == 'created'
                and acquisition.readback.status.value == 'confirmed_persisted', 'create_unconfirmed')
        require(old == tuple(native.authoritative_record(path, sid)[0] for sid in old_ids),
                'old_records_changed')
        create, readback, record_id = created.status.value, acquisition.readback.status.value, created.record_id
        ordinary = native.make_episode(root, path, column=0)
        after_owner = DiagnosticOwner(ordinary, experiment=pre_input.scope[0], probes=DEFAULT_PROBES)
        with after_owner.observe():
            ordinary.run()
        after_input = replace(after_owner.inputs[0], phase='POST_ACQUISITION')
        after = assess(after_input)
        actual = tuple(transition_row(t, ordinary.session_id) for t in ordinary.components.short_memory.snapshot())
    require(pre_hash == digest(tuple(getattr(pre, f.name) for f in fields(pre))), 'pre_changed')
    return dict(pre_input=pre_input, pre=pre, post_input=post_input, post=post, comparison=comparison,
                after_input=after_input, after=after, create=create, readback=readback, record=record_id,
                physical=session.physical_calls, supports=tuple(c.support_count for c in acquisition.candidates),
                actual=actual, pre_unchanged=True)


def experiment(root):
    root = native.temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    pair = native.acquire_pair(root / 'acquisition')
    control = trajectory(root / 'S0', pair, observed=False)
    observed = trajectory(root / 'S1', pair, observed=True)
    require(control['valid'] and observed['valid'] and control['semantic'] == observed['semantic'],
            'production_semantic_divergence')
    r2 = recovery_case(root / 'R2', observed['store_bytes'], commands=(native.RIGHT,))
    r3 = recovery_case(root / 'R3', observed['store_bytes'], commands=(native.RIGHT, native.LEFT, native.RIGHT))
    return dict(parity=True, terminal_validity=True, production_id_parity=True,
                S2=observed['results'][-1], R2=r2, R3=r3,
                unknown=('counterfactual_outcomes', 'expected_information_gain', 'general_utility', 'optimality'))


if __name__ == '__main__':
    from dataclasses import asdict
    with tempfile.TemporaryDirectory(prefix='rnd029-experiment-') as directory:
        result = experiment(Path(directory) / 'run')
        # Bounded report; full snapshot text stays out of routine console output.
        report = dict(parity=result['parity'], production_id_parity=result['production_id_parity'],
                      S2=asdict(result['S2']), unknown=result['unknown'])
        for name in ('R2', 'R3'):
            arm = result[name]
            report[name] = {key: arm[key] for key in ('physical', 'supports', 'create', 'readback', 'record',
                                                    'comparison', 'pre_unchanged')}
            report[name].update(PRE=asdict(arm['pre']), POST=asdict(arm['post']),
                                POST_ACQUISITION=asdict(arm['after']) if arm['after'] else None)
        print(json.dumps(report, ensure_ascii=False, indent=2))
