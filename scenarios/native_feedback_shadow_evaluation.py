"""RND-027 finite trusted experiment. Explicit invocation, temporary stores only.

The owner exclusively owns native dependencies; the observer receives scalar
snapshots, never execution or persistence capabilities. No durable recovery.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from copy import deepcopy
from dataclasses import dataclass, fields, replace
import json
import math
from pathlib import Path
import tempfile
from uuid import UUID, uuid4
import weakref

from clc.expsm.nfp_native_feedback_apply import (
    NFPFeedbackApplyWriter, NFPFeedbackApplyStatus, NativeFeedbackEventKeyV1,
    _canonical, _sha256_json, _evidence_digest_payload,
    reconcile_nfp_feedback_readback_failure,
)
from clc.expsm.nfp_native_feedback import NFPFeedbackEvaluator, NFPFeedbackEvaluationConfig
from clc.expsm.nfp_feedback_target import NFPFeedbackTargetCore
from clc.expsm.nfp_operational_retrieval import (
    NFPExpSMRetrievalResult, NFPExpSMRetrievalStatus, NFPExpSMRetrievalCandidate,
    ActivatedNFPExpSMCandidate,
)
from clc.experience.expsm_representation import NFPExpSMRecordV1
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionStatus
from clc.runtime.memory_mutation_policy import policy_for_profile
from clc.runtime.native_bounded_delivery import NativeDeliverySession, DeliveryLimits, Control, Port
from clc.transduction import VisualFieldTransducer
from scenarios.support.synthetic_closed_loop_visual_world import SyntheticClosedLoopVisualWorld
from scenarios.native_outcome_feedback_loop import (
    _bounded_reason, _exception_reason, authoritative_record,
)
from scenarios.native_competing_experience_selection import (
    make_session as training_session,
    temporary_root, AcquisitionTrace, AcquiredPair, EMPTY, RIGHT, LEFT,
    RETRIEVAL_THRESHOLD, AGREEMENT_THRESHOLD, DEFAULT_SELECTOR,
    BoundedNativeAcquisition, NFPExpSMCreateWriter,
)
from scenarios.evidence_confidence_diagnostic_bench import Model, ForecastMetrics

MAX_EPISODES = 64
MODEL_NAMES = ('M1', 'M2', 'M3', 'M3_alpha20')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def scalar_tree(value, depth=0, count=None):
    """Reject subclasses and live objects without invoking their formatting."""
    count = [0] if count is None else count
    count[0] += 1
    require(depth <= 16 and count[0] <= 4096, 'scalar_tree_budget')
    kind = type(value)
    if kind is tuple:
        require(len(value) <= 256, 'tuple_budget')
        for item in value:
            scalar_tree(item, depth + 1, count)
    elif kind is str:
        require(1 <= len(value) <= 256, 'string_budget')
    elif kind is float:
        require(math.isfinite(value), 'nonfinite_scalar')
    else:
        require(kind in (int, bool, type(None)), 'non_scalar')


def freeze(value):
    value = _canonical(value)
    def convert(item):
        if type(item) is dict:
            return tuple((k, convert(v)) for k, v in sorted(item.items()))
        if type(item) is list:
            return tuple(convert(v) for v in item)
        return item
    result = convert(value)
    scalar_tree(result)
    return result


def thaw(value):
    if type(value) is tuple:
        if value and all(type(p) is tuple and len(p) == 2 and type(p[0]) is str for p in value):
            return {k: thaw(v) for k, v in value}
        return [thaw(v) for v in value]
    return value


def metrics(record):
    o = record.operational
    return (o.hits, o.misses, o.confidence, o.repeatability)


def core_snapshot(record):
    return freeze(NFPFeedbackTargetCore.from_record(record))


def uuid_text(value):
    require(type(value) is str and str(UUID(value, version=4)) == value, 'invalid_uuid')


@dataclass(frozen=True)
class ShadowEvent:
    experiment: str
    arm: str
    session: str
    source: str
    core: tuple
    core_digest: str
    occurrence: str
    transition: str
    frame: str
    action_tick: int
    observation_tick: int
    context: tuple
    actual_values: tuple
    action: tuple
    predicted: tuple
    actual_effect: tuple
    outcome: str
    similarity: float
    threshold: float
    evidence: tuple
    evidence_digest: str
    event_key: str
    receipt: tuple
    receipt_digest: str
    pre: tuple
    post: tuple
    post_record: tuple
    confirmation: str
    ordinal: int
    source_ordinal: int
    eligible: tuple
    selected_activation: float
    forecasts: tuple
    rankings: tuple
    identity: str

    def __post_init__(self):
        self.validate()

    def payload(self):
        return {f.name: getattr(self, f.name) for f in fields(self) if f.name != 'identity'}

    def validate(self):
        scalar_tree(tuple(getattr(self, f.name) for f in fields(self)))
        for name in ('experiment', 'arm', 'session', 'source', 'occurrence', 'transition',
                     'frame', 'core_digest', 'evidence_digest', 'event_key',
                     'receipt_digest', 'outcome', 'confirmation', 'identity'):
            require(type(getattr(self, name)) is str, 'string_field_type')
        for name in ('action_tick', 'observation_tick', 'ordinal', 'source_ordinal'):
            require(type(getattr(self, name)) is int, 'integer_field_type')
        for name in ('similarity', 'threshold', 'selected_activation'):
            require(type(getattr(self, name)) is float, 'float_field_type')
        for name in ('core', 'context', 'actual_values', 'action', 'predicted', 'actual_effect',
                     'evidence', 'receipt', 'pre', 'post', 'post_record', 'eligible',
                     'forecasts', 'rankings'):
            require(type(getattr(self, name)) is tuple, 'tuple_field_type')
        uuid_text(self.experiment)
        uuid_text(self.session)
        uuid_text(self.occurrence)
        require(self.confirmation in ('confirmed_applied', 'reconciled_applied'), 'unconfirmed_event')
        require(self.outcome in ('hit', 'miss') and self.threshold == AGREEMENT_THRESHOLD,
                'invalid_classification')
        require(self.action_tick == 0 and self.observation_tick == 1, 'tick_binding')
        require(0 <= self.ordinal < MAX_EPISODES and 1 <= self.source_ordinal <= MAX_EPISODES,
                'event_budget')
        require(len(self.context) == len(self.actual_values) == len(self.predicted)
                == len(self.actual_effect) == 3 and len(self.action) == 2, 'tensor_budget')
        require(all(type(v) is float for row in (self.context, self.actual_values, self.action,
                                                self.predicted, self.actual_effect) for v in row),
                'tensor_scalar_type')
        require(self.context in ((0., 1., 0.), (1., 0., 0.), (0., 0., 1.)), 'context_domain')
        require(len(self.pre) == len(self.post) == 4, 'metric_shape')
        for row in (self.pre, self.post):
            require(all(type(v) is int and 0 <= v <= MAX_EPISODES for v in row[:2])
                    and all(type(v) is float and 0 <= v <= 1 for v in row[2:]), 'metric_domain')
        y = int(self.outcome == 'hit')
        require(self.post[:2] == (self.pre[0] + y, self.pre[1] + 1 - y), 'metric_delta')
        evidence, receipt, core, post = map(thaw, (self.evidence, self.receipt, self.core, self.post_record))
        require(self.core_digest == _sha256_json(core), 'core_digest')
        require(self.evidence_digest == _sha256_json(evidence), 'evidence_digest')
        require(self.receipt_digest == _sha256_json(receipt), 'receipt_digest')
        key = NativeFeedbackEventKeyV1(self.source, self.occurrence)
        require(self.event_key == _sha256_json(key), 'event_key_binding')
        require(evidence['source_experience_id'] == self.source
                and evidence['execution_occurrence_id'] == self.occurrence
                and evidence['target_core'] == core
                and evidence['action_frame_id'] == self.frame
                and evidence['action_tick'] == self.action_tick
                and evidence['classification'] == self.outcome
                and evidence['effect_similarity'] == self.similarity
                and evidence['agreement_threshold'] == self.threshold, 'evidence_binding')
        require(tuple(evidence['predicted_effect']['delta_values']) == self.predicted
                and tuple(evidence['actual_effect']['delta_values']) == self.actual_effect
                and evidence['predicted_effect'] == core['effect'], 'effect_binding')
        require(self.actual_effect == tuple(b - a for a, b in zip(self.context, self.actual_values)),
                'actual_delta_binding')
        similarity = 1 - sum(abs(a - b) for a, b in zip(self.predicted, self.actual_effect)) / 6
        require(math.isclose(self.similarity, similarity, abs_tol=1e-12)
                and (self.outcome == 'hit') == (self.similarity >= self.threshold), 'classifier_binding')
        require(receipt['event_key'] == key.to_json_data()
                and receipt['evidence_digest'] == self.evidence_digest
                and receipt['source_experience_id'] == receipt['applied_record_id'] == self.source
                and receipt['execution_occurrence_id'] == self.occurrence
                and receipt['classification'] == self.outcome
                and receipt['post_update_record_fingerprint'] == _sha256_json(post), 'receipt_binding')
        require(tuple(post[k] for k in ('hits', 'misses', 'confidence', 'repeatability')) == self.post,
                'post_record_metrics')
        require(post['record_kind'] == core['record_kind']
                and post['representation_version'] == core['representation_version']
                and post.get('created_at_world') == core['created_at_world']
                and post['context_pattern']['modality'] == core['context']['modality']
                and post['context_pattern']['topology']['shape'] == core['context']['topology']
                and [f['values'] for f in post['context_pattern']['frames']] == core['context']['frames']
                and all({**post[pattern], 'topology': post[pattern]['topology']['shape']} == core[k]
                        for pattern, k in (('action_pattern', 'action'), ('effect_pattern', 'effect')))
                and all(post['creation_metadata'][k] == core[k] for k in (
                    'source_support_count', 'source_proposal_id', 'created_active_tick', 'initialization_profile')),
                'post_record_core')
        require(tuple(core['action']['values']) == self.action, 'action_binding')
        require(self.identity == _sha256_json(self.payload()), 'event_identity')


def confirmed_event(**values):
    """Trusted owner adapter only; this is not authentication for hostile Python."""
    scalar_tree(tuple(values.values()))
    return ShadowEvent(**values, identity=_sha256_json(values))


class ShadowObserver:
    """No native dependencies, callbacks, writer, session or world references.

    One state pointer contains models AND processed immutable events. A failure
    while preparing copies cannot publish a partial update or a dedup marker.
    """
    def __init__(self, experiment, arm, sources):
        scalar_tree((experiment, arm, sources))
        uuid_text(experiment)
        require(type(arm) is str and type(sources) is tuple and len(sources) == 2, 'observer_scope')
        require(len({sid for sid, core in sources}) == 2, 'distinct_sources')
        self.experiment, self.arm, self.sources = experiment, arm, sources
        self._state = ({sid: {name: Model(name, oracle=False) for name in MODEL_NAMES}
                        for sid, core in sources}, ())
        self.state, self.reason = 'ready', ''

    @property
    def events(self):
        return self._state[1]

    def forecasts(self):
        return tuple((sid, name, model.predict(), model.std())
                     for sid, core in self.sources for name, model in self._state[0][sid].items())

    def rankings(self, eligible):
        ids = tuple(sid for sid, core in self.sources if any(row[0] == sid for row in eligible))
        require(len(ids) <= 2 and len(eligible) == len(ids), 'eligible_sources')
        return tuple((name, max(ids, key=lambda sid: self._state[0][sid][name].predict())
                      if ids else None) for name in MODEL_NAMES)

    def snapshot(self):
        return tuple((sid, name, freeze(model.snapshot()))
                     for sid, core in self.sources for name, model in self._state[0][sid].items())

    def summaries(self, events=None):
        events = self.events if events is None else events
        result = {}
        groups = ('all',) + tuple('source:' + sid for sid, _ in self.sources) + ('context:0', 'context:1', 'context:2')
        for group in groups:
            selected = [e for e in events if group == 'all' or group == 'source:' + e.source
                        or group == 'context:' + str(e.context.index(1.))]
            rows = {}
            for name in MODEL_NAMES:
                metric = ForecastMetrics(True)
                for e in selected:
                    _, _, prediction, std = next(r for r in e.forecasts if r[:2] == (e.source, name))
                    metric.add(prediction, int(e.outcome == 'hit'), std)
                rows[name] = metric.summary()
            result[group] = rows
        return result

    def accept(self, event):
        require(self.state == 'ready', 'observer_terminal')
        try:
            require(type(event) is ShadowEvent, 'event_type')
            event.validate()
            require((event.experiment, event.arm) == (self.experiment, self.arm), 'scope_mismatch')
            require((event.source, event.core) in self.sources, 'source_core_mismatch')
            for previous in self.events:
                if previous.event_key == event.event_key or previous.occurrence == event.occurrence:
                    require(previous == event, 'event_conflict')
                    return False
            require(event.ordinal == len(self.events) < MAX_EPISODES, 'event_order')
            own = tuple(e for e in self.events if e.source == event.source)
            require(event.source_ordinal == len(own) + 1, 'source_order')
            if own:
                require(event.pre == own[-1].post, 'pre_metric_continuity')
            else:
                require(event.pre == (0, 0, .5, .5), 'nonzero_initial_history')
            require(event.forecasts == self.forecasts(), 'pre_event_forecast_mismatch')
            require(event.rankings == self.rankings(event.eligible), 'ranking_mismatch')
            require(len(event.eligible) <= 2 and len({r[0] for r in event.eligible}) == len(event.eligible),
                    'eligibility_budget')
            for sid, similarity, activation in event.eligible:
                require(type(sid) is str and type(similarity) is type(activation) is float
                        and 0 <= similarity <= 1 and DEFAULT_SELECTOR <= activation <= 1, 'eligibility_domain')
            require(any(sid == event.source and activation == event.selected_activation
                        for sid, similarity, activation in event.eligible), 'selected_not_eligible')
            models = deepcopy(self._state[0])
            for name in MODEL_NAMES:
                model = models[event.source][name]
                model.update(event.source_ordinal - 1, int(event.outcome == 'hit'))
                require((model.h, model.m) == event.post[:2], 'model_counts')
                scalar_tree(freeze(model.snapshot()))
            events = self.events + (event,)
            scalar_tree(freeze(self.summaries(events)['all']))
            self._state = (models, events)  # sole publication, including exact dedup
            return True
        except BaseException:
            self.state, self.reason = 'stopped', 'observer_update_failed'
            raise


def acquire_pair(root, *, mirrored=False):
    """Two empty training readers, two owners, one isolated CREATE destination.

    No owner is re-entered after uncertainty; caller must stop on any exception.
    Local proposal counters are deliberately not used as cross-session identities.
    """
    root = temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    destination = root / 'competition.json'
    destination.write_bytes(EMPTY)
    writer = NFPExpSMCreateWriter(destination, policy_for_profile(
        'mutating_memory', memory_root=root, memory_is_temporary=True))
    records, traces = [], []
    require(type(mirrored) is bool, 'mirror_type')
    for name in (('B', 'A') if mirrored else ('A', 'B')):
        session, path = training_session(root / ('training-' + name), training=name)
        owner = BoundedNativeAcquisition(session, isolated_root=root, writer=writer)
        session.run()
        retained = session.components.short_memory.snapshot()
        if len(retained) != 3 or path.read_bytes() != EMPTY:
            raise ValueError('three genuine transitions from empty reader required')
        if [owner.admit(t).status for t in retained] != ['admitted'] * 3:
            raise ValueError('full retained set must be admitted')
        if sorted(c.support_count for c in owner.candidates) != [1, 2]:
            raise ValueError('exact support 2/1 required')
        owner.seal()
        supported = next(c for c in owner.candidates if c.support_count == 2)
        if owner.prepare(supported.candidate_id) is None:
            raise ValueError('conflict-free supported proposal required')
        result = owner.create(test_owner_authorized=True)
        if (result is None or result.status.value != 'created'
                or owner.readback.status.value != 'confirmed_persisted'
                or owner.readback.record != result.record):
            raise ValueError('CREATE not authoritatively confirmed; no retry')
        record, state = authoritative_record(destination, result.record_id)
        expected_action = RIGHT if name == 'A' else LEFT
        expected_effect = (0., -1., 1.) if name == 'A' else (1., -1., 0.)
        if (record != result.record or record.context.frames != ((0., 1., 0.),)
                or record.action.values != expected_action
                or record.effect.delta_values != expected_effect
                or len(state.experience) != len(records) + 1
                or any(authoritative_record(destination, r.record_id)[0] != r for r in records)):
            raise ValueError('independent acquired semantics or prior record changed')
        records.append(record)
        traces.append(AcquisitionTrace(session.session_id, owner.request.request_id,
            tuple(e.execution_occurrence_id for e in owner.envelopes),
            tuple(e.evidence.evidence_id for e in owner.envelopes),
            tuple(c.support_count for c in owner.candidates),
            tuple(e.exploratory_provenance for e in owner.envelopes),
            result.status.value, owner.readback.status.value))
    if (records[0].record_id == records[1].record_id
            or traces[0].session_id == traces[1].session_id
            or traces[0].request_id == traces[1].request_id
            or set(traces[0].occurrences) & set(traces[1].occurrences)
            or set(traces[0].evidence_ids) & set(traces[1].evidence_ids)
            or any(p is None for t in traces for p in t.exploratory_provenance)):
        raise ValueError('independent provenance required')
    return AcquiredPair(tuple(records), destination.read_bytes(), tuple(traces))


@contextmanager
def _observe_once(obj, name, traces, key):
    """Preserve pre-existing instance wrappers as well as native class methods."""
    had_instance_value = name in vars(obj)
    previous = vars(obj).get(name)
    original = getattr(obj, name)
    def observed(*args, **kwargs):
        require(key not in traces, 'episode_call_budget')
        traces[key] = (args, None)
        result = original(*args, **kwargs)
        traces[key] = (args, result)
        return result
    setattr(obj, name, observed)
    try:
        yield
    finally:
        if had_instance_value:
            setattr(obj, name, previous)
        else:
            delattr(obj, name)


class _EpisodeBoundaryStop(Exception):
    """Owner-local unwind before activation/selection; never stored in diagnostics."""


class NativeShadowEpisode:
    """One run, one evaluation, at most one APPLY and one reconciliation.

    Requires a live, exclusively owned, fresh isolated session until observe().
    Thereafter only bounded typed evidence and scalar diagnostics survive.
    No external evidence argument, history, retry loop, or strong session ref.
    """

    def __init__(self, session, *, root, acquired_records, feedback_enabled=True,
                 profile='mutating_memory', column=1, experiment=None, arm='CENTER',
                 ordinal=0, observer=None):
        root = temporary_root(root)
        require(type(column) is int and column in (0, 1, 2), 'column_domain')
        require(type(ordinal) is int and 0 <= ordinal < MAX_EPISODES, 'episode_budget')
        uuid_text(experiment)
        scalar_tree(arm)
        require(type(arm) is str, 'arm_type')
        require(observer is None or type(observer) is ShadowObserver, 'observer_type')
        if observer is not None:
            require((observer.experiment, observer.arm) == (experiment, arm), 'observer_scope')
        self.experiment, self.arm, self.ordinal = experiment, arm, ordinal
        self.column, self.observer = column, observer
        self.forecast_rows = self.ranking_rows = self.eligible = ()
        self.event = None
        self.delivery_attempted = False
        self.session_id = session.session_id
        temporary = Path(tempfile.gettempdir()).resolve()
        if root == temporary or not root.is_relative_to(temporary):
            raise ValueError('dedicated temporary root required')
        c = session.components
        paths = (c.retriever.store_path, c.activation.expsm_path,
                 c.activation.pattern_registry.manifest_path,
                 c.context_manager.memory.pattern_registry.manifest_path,
                 c.coordinator.mode_action_guard.pattern_registry.manifest_path)
        if any(not Path(p).resolve().is_relative_to(root) for p in paths):
            raise ValueError('all dependencies must be isolated')
        if (session.exploration is not None or session.records or c.world.current_tick != 0
                or c.world.hidden_position != (0, column) or c.world.shape != (1, 3)
                or c.context_manager.pending_causal_transition is not None or len(c.short_memory) != 0
                or c.short_memory.max_entries != 8
                or c.short_memory.max_age_ticks != 10 or session.heart.max_ticks != 2
                or c.retrieval_config.context_similarity_threshold != RETRIEVAL_THRESHOLD
                or c.selector.decision_threshold != DEFAULT_SELECTOR
                or session.delivery.journal.maxlen != 128):
            raise ValueError('fresh bounded non-exploratory session required')
        self.path = Path(c.retriever.store_path)
        if (type(acquired_records) is not tuple or len(acquired_records) != 2
                or any(not isinstance(r, NFPExpSMRecordV1) for r in acquired_records)
                or len({r.record_id for r in acquired_records}) != 2):
            raise ValueError('two distinct acquired records required')
        self._records = {r.record_id: r for r in acquired_records}
        expected_effects = {RIGHT: (0., -1., 1.), LEFT: (1., -1., 0.)}
        if ({r.action.values for r in acquired_records} != {RIGHT, LEFT}
                or any(r.context.frames != ((0., 1., 0.),)
                       or r.context.topology != (1, 3)
                       or r.action.topology != (2,)
                       or r.effect.delta_values != expected_effects[r.action.values]
                       or r.creation_metadata.source_support_count != 2
                       for r in acquired_records)):
            raise ValueError('acquired center/right and center/left pair required')
        for source_id, expected in self._records.items():
            record, state = authoritative_record(self.path, source_id)
            if record != expected or set(state.experience) != set(self._records):
                raise ValueError('exact acquired pair required')
        self._pre_receipts = freeze(state.native_feedback_receipts or {})
        require(c.retriever.store_path == c.activation.expsm_path, 'shared_store_required')
        if observer is not None:
            require(observer.sources == tuple((r.record_id, core_snapshot(r)) for r in acquired_records),
                    'observer_source_order')
            require(observer.state == 'ready' and ordinal == len(observer.events), 'observer_history_order')
            for record in acquired_records:
                own = tuple(e for e in observer.events if e.source == record.record_id)
                require(metrics(record) == (own[-1].post if own else (0, 0, .5, .5)),
                        'observer_history_continuity')
        self._session = weakref.ref(session)
        self._source = None  # established only from the real selected chain
        self.retrieval_order = self.activation_order = self.scores = ()
        self.context_values = self.actual_values = self.executed_action = None
        self.execution_occurrence_id = None
        self._enabled = feedback_enabled
        self._writer = NFPFeedbackApplyWriter(self.path, policy_for_profile(
            profile, memory_root=root, memory_is_temporary=True))
        self.state = 'new'
        self.reason = ''
        self.evaluation = self.result = self.recovery = self.readback = None
        self.activation = self.context_similarity = self.selected_source = None
        self.physical_calls = 0
        self.attempted = False
        self.retrieval_status = self.retrieval_category = 'not_run'
        self.retrieval_reason = 'not_run'
        self.candidate_count = None
        self.candidate_chain = self.activation_chain = 'not_checked'
        self.stop_stage = self.terminal_category = 'none'
        self._retrieval_bindings = ()

    def _terminal(self, state, stage, category, diagnostic=None):
        """Latch stable semantics before admitting incidental diagnostic text."""
        if self.terminal_category != 'none':
            return
        self.state, self.stop_stage, self.terminal_category = state, stage, category
        if not self.reason:
            self.reason = category
            try:
                safe = _bounded_reason(diagnostic, category)
                if type(safe) is str and 1 <= len(safe) <= 256:
                    self.reason = safe
            except BaseException:
                pass  # diagnostics cannot replace the first terminal result

    def _boundary_stop(self, state, stage, category, diagnostic=None):
        self._terminal(state, stage, category, diagnostic)
        raise _EpisodeBoundaryStop()

    def _candidate_check(self, condition, category, *, stage='retrieval'):
        if not condition:
            if stage == 'retrieval':
                self.candidate_chain = category
            else:
                self.activation_chain = category
            self._boundary_stop('candidate_chain_failed', stage, category)

    def _check_retrieval(self, result):
        if (type(result) is not NFPExpSMRetrievalResult
                or type(result.status) is not NFPExpSMRetrievalStatus):
            self.retrieval_status = self.retrieval_category = 'invalid_result'
            self._boundary_stop('retrieval_failed', 'retrieval', 'invalid_retrieval_result')
        self.retrieval_status = result.status.value
        self.candidate_count = len(result.candidates) if type(result.candidates) is tuple else None
        if result.status not in (NFPExpSMRetrievalStatus.OK, NFPExpSMRetrievalStatus.NO_COMPARABLE_RECORDS):
            self.retrieval_category = 'retrieval_failure'
            self._terminal('retrieval_failed', 'retrieval', 'retrieval_' + result.status.value, result.reason)
            self.retrieval_reason = self.reason
            raise _EpisodeBoundaryStop()
        self.retrieval_category = ('successful' if result.status is NFPExpSMRetrievalStatus.OK else 'empty_match')
        self.retrieval_reason = _bounded_reason(result.reason, 'no_retrieval_diagnostic')
        self._candidate_check(type(result.candidates) is tuple, 'invalid_candidate_container')
        if result.status is NFPExpSMRetrievalStatus.NO_COMPARABLE_RECORDS:
            self._candidate_check(not result.candidates, 'invalid_empty_result')
            self.candidate_chain = 'valid_empty'
            return
        self._candidate_check(len(result.candidates) == 2, 'invalid_candidate_count')
        self._candidate_check(all(type(c) is NFPExpSMRetrievalCandidate for c in result.candidates),
                              'invalid_candidate_type')
        self._candidate_check(all(type(c.source_experience_id) is str
                                  and c.source_experience_id in self._records for c in result.candidates),
                              'invalid_candidate_source')
        self._candidate_check({c.source_experience_id for c in result.candidates} == set(self._records),
                              'mixed_candidate_sources')
        self._candidate_check(all(type(c.candidate_id) is str and 1 <= len(c.candidate_id) <= 256
                                  for c in result.candidates)
                              and len({c.candidate_id for c in result.candidates}) == 2,
                              'invalid_candidate_identity')
        for c in result.candidates:
            record = self._records[c.source_experience_id]
            self._candidate_check(c.target_core == NFPFeedbackTargetCore.from_record(record)
                                  and c.action == record.action and c.effect == record.effect
                                  and c.creation_provenance == record.creation_metadata
                                  and (c.hits, c.misses, c.confidence, c.repeatability) == metrics(record),
                                  'invalid_candidate_provenance')
            self._candidate_check(type(c.context_similarity) is float
                                  and math.isclose(c.context_similarity, 1. if self.column == 1 else 1 / 3,
                                                   abs_tol=1e-12), 'invalid_candidate_context')
        self._retrieval_bindings = tuple((c.candidate_id, c.source_experience_id) for c in result.candidates)
        self.candidate_chain = 'valid'

    @contextmanager
    def _retrieval_boundary(self, retriever, traces):
        """Do not return failed/unvalidated results to native activation."""
        original = retriever.retrieve
        def retrieve(*args, **kwargs):
            require('retrieval' not in traces, 'episode_call_budget')
            traces['retrieval'] = (args, None)
            try:
                result = original(*args, **kwargs)
            except BaseException:
                self.retrieval_status = 'exception'
                self.retrieval_category = 'retrieval_exception'
                self._terminal('retrieval_failed', 'retrieval', 'retrieval_exception')
                raise
            traces['retrieval'] = (args, result)
            self._check_retrieval(result)
            return result
        # The shared wrapper preserves any pre-existing instance override.
        with _observe_once(retriever, 'retrieve', {}, 'restore'):
            retriever.retrieve = retrieve
            yield

    def _check_activation(self, candidates):
        self._candidate_check(type(candidates) is tuple and len(candidates) <= 2,
                              'invalid_activation_container', stage='activation')
        bindings = dict(self._retrieval_bindings)
        seen = set()
        for a in candidates:
            self._candidate_check(type(a) is ActivatedNFPExpSMCandidate,
                                  'invalid_activation_type', stage='activation')
            self._candidate_check(type(a.source_experience_id) is str
                                  and a.source_experience_id in self._records
                                  and bindings.get(a.retrieval_candidate_id) == a.source_experience_id
                                  and a.source_experience_id not in seen,
                                  'invalid_activation_source', stage='activation')
            record = self._records[a.source_experience_id]
            self._candidate_check(a.target_core == NFPFeedbackTargetCore.from_record(record)
                                  and a.action == record.action and a.effect == record.effect
                                  and (a.hits, a.misses, a.confidence, a.repeatability) == metrics(record)
                                  and type(a.context_similarity) is float
                                  and math.isclose(a.context_similarity, 1. if self.column == 1 else 1 / 3,
                                                   abs_tol=1e-12),
                                  'invalid_activation_provenance', stage='activation')
            seen.add(a.source_experience_id)
        self.activation_chain = 'valid'

    def _stop(self, reason):
        self.state = 'stopped'
        if not self.reason:
            self.reason = _bounded_reason(reason)

    def observe(self):
        if self.state != 'new':
            return self.evaluation
        self.state = 'observing'
        session = self._session()
        if session is None:
            self._stop('session_released_before_binding')
            return None
        c = session.components
        traces = {}
        try:
            from contextlib import ExitStack
            with ExitStack() as stack:
                stack.enter_context(self._retrieval_boundary(c.retriever, traces))
                for obj, name, key in (
                    (c.activation, 'activate_native', 'activation'),
                    (c.selector, 'select_native', 'selection'),
                    (c.coordinator, 'execute', 'execution'),
                    (c.world, 'apply_actuator_signal', 'physical'),
                ):
                    stack.enter_context(_observe_once(obj, name, traces, key))
                stack.enter_context(self._pre_execution(c.selector))
                session.run()
            self.physical_calls = int('physical' in traces)
            self._bind_and_evaluate(session, traces)
        except _EpisodeBoundaryStop:
            self.physical_calls = int('physical' in traces)
            # Native session unwound without activation/action after a failed
            # retrieval. Scalar terminal semantics were latched at the boundary.
            return None
        except BaseException as exc:
            if self.state == 'observing':
                self.state = 'stopped'
            if self.terminal_category == 'none':
                self.stop_stage, self.terminal_category = 'observation', 'observation_exception'
            self.physical_calls = int('physical' in traces)
            if not self.reason:
                self.reason = 'observation_exception'
                try:
                    self.reason = _bounded_reason(_exception_reason(exc, self.reason), self.reason)
                except BaseException:
                    pass  # even a failed diagnostic helper cannot replace exc
            raise  # original error/traceback, never replace it with a recovery error
        return self.evaluation

    def _bind_and_evaluate(self, session, traces):
        def require(condition, reason):
            if not condition:
                raise ValueError(reason)

        require(len(session.records) <= 2, 'tick_budget')
        require('selection' in traces, 'no_selection_call')
        selected = traces['selection'][1]
        if selected is None:
            require(self.candidate_chain in ('valid', 'valid_empty')
                    and self.activation_chain == 'valid', 'unvalidated_no_selection')
            self._terminal('no_selection', 'selection',
                           'no_comparable_records' if self.candidate_chain == 'valid_empty'
                           else 'no_eligible_selection')
            return
        self.selected_source = selected.source_experience_id
        self.activation = selected.activation
        self.context_similarity = selected.context_similarity
        require('execution' in traces, 'unexecuted_selection')
        request = traces['execution'][0][0]
        execution = traces['execution'][1]
        require(request.selected is selected, 'unselected_action')
        retrieved = traces['retrieval'][1].candidates
        activated = traces['activation'][1]
        require(len(retrieved) == 2 and 1 <= len(activated) <= 2, 'candidate_budget_or_chain')
        require({c.source_experience_id for c in retrieved} == set(self._records), 'candidate_sources')
        require({a.source_experience_id for a in activated} <= set(self._records), 'activation_sources')
        for c in retrieved:
            a = next((a for a in activated if a.retrieval_candidate_id == c.candidate_id), None)
            record = self._records[c.source_experience_id]
            require(c.target_core == NFPFeedbackTargetCore.from_record(record)
                    and c.action == record.action and c.effect == record.effect
                    and (c.hits, c.misses, c.confidence, c.repeatability) == metrics(record),
                    'candidate_record_chain')
            expected_similarity = 1. if self.column == 1 else 1 / 3
            require(math.isclose(c.context_similarity, expected_similarity, abs_tol=1e-12),
                    'context_similarity')
            if a is not None:
                require(c.target_core == a.target_core and c.source_experience_id == a.source_experience_id
                        and c.action == a.action and c.effect == a.effect
                        and c.context_similarity == a.context_similarity
                        and (a.hits, a.misses, a.confidence, a.repeatability) == metrics(record),
                        'activation_record_chain')
        require(selected.source_experience_id in self._records, 'source_mismatch')
        self._source = self._records[selected.source_experience_id]
        candidate = next(c for c in retrieved if c.source_experience_id == self._source.record_id)
        active = next(a for a in activated if a.source_experience_id == self._source.record_id)
        self.retrieval_order = tuple(c.source_experience_id for c in retrieved)
        self.activation_order = tuple(a.source_experience_id for a in activated)
        self.scores = tuple((a.source_experience_id, a.activation) for a in activated)
        core = NFPFeedbackTargetCore.from_record(self._source)
        require(candidate.source_experience_id == active.source_experience_id
                == selected.source_experience_id == execution.source_experience_id
                == self._source.record_id, 'source_mismatch')
        require(candidate.candidate_id == active.retrieval_candidate_id
                == selected.retrieval_candidate_id
                and active.activation_id == selected.activation_id, 'selection_chain')
        require(selected.context_similarity == active.context_similarity
                and selected.activation == active.activation
                and selected.confidence == active.confidence
                and selected.repeatability == active.repeatability
                and selected.viability == active.viability, 'selected_metrics_chain')
        require(candidate.target_core == active.target_core == selected.target_core
                == execution.target_core == core, 'target_core_mismatch')
        require(candidate.effect == selected.effect == execution.predicted_effect
                == self._source.effect and selected.action == self._source.action,
                'expected_provenance_mismatch')
        require(execution.exploratory_intent is None, 'exploration_not_off')
        if (execution.status is not NFPRememberedActionExecutionStatus.ACTION_EXECUTED_OBSERVATION_PENDING
                or execution.detail or not execution.guard_passed):
            self._stop('ineligible_execution: ' + _bounded_reason(execution.status.value))
            return
        retained = session.components.short_memory.snapshot()
        require(len(retained) <= 1, 'retention_budget')
        if not retained:
            self._stop('missing_retained_actual_t_plus_1')
            return
        t = retained[0]
        before, after = session.records
        p = execution.pending_transition
        require(before.execution is execution and after.recent is t
                and before.advancement == 'actuator' and self.physical_calls == 1,
                'execution_not_confirmed')
        require(traces['physical'][0][0] is execution.actuator_signal
                and execution.actuator_signal.values == selected.action.values
                and execution.actuator_signal.active_tick == t.action_tick,
                'physical_signal_mismatch')
        require(not session.stop_report().synchronization_blocked
                and session.heart.tick == session.components.world.current_tick,
                'uncertain_execution')
        require(p is not None and t.execution_occurrence_id == execution.execution_occurrence_id
                == p.execution_occurrence_id and p.transition_id == t.transition_id
                and t.action_frame is execution.action_frame is p.action_frame
                and execution.before_context_at_T is t.before_sensory_window
                is p.before_sensory_window is before.observation
                and after.observation is t.after_sensory_window
                and t.action_frame.values == selected.action.values
                and t.action_tick == request.selection_context_end_tick
                == t.before_sensory_window.end_tick
                and t.observation_tick == t.action_tick + 1, 'occurrence_transition_mismatch')
        for tick, window in ((t.action_tick, t.before_sensory_window),
                             (t.observation_tick, t.after_sensory_window)):
            events = [j.event for j in session.delivery.journal
                      if j.stage == 'native_admitted' and j.detail == window.window_id]
            require(len(events) == 1 and events[0] is not None, 'missing_sensor_provenance')
            e = events[0]
            require(e.session_id == session.session_id
                    and e.source_id == session.delivery.VISUAL_SOURCE
                    and e.stream_id == session.delivery.VISUAL_STREAM
                    and e.admission_tick == e.payload.active_tick == tick
                    and e.source_sequence == e.payload.snapshot_id
                    and e.source_timestamp is None
                    and len(window.frames) == 1
                    and VisualFieldTransducer().transduce(
                        e.payload, frame_id=window.frames[0].frame_id) == window.frames[0],
                    'owned_sensor_mismatch')
            if tick == t.observation_tick:
                require(e.port is Port.CONSEQUENCE
                        and e.execution_occurrence_id == t.execution_occurrence_id,
                        'sensor_occurrence_mismatch')
        self.context_values = t.before_sensory_window.frames[0].values
        self.actual_values = t.after_sensory_window.frames[0].values
        self.executed_action = t.action_frame.values
        self.execution_occurrence_id = execution.execution_occurrence_id
        self.transition_id = t.transition_id
        self.evaluation = NFPFeedbackEvaluator.evaluate(
            execution, t, NFPFeedbackEvaluationConfig(AGREEMENT_THRESHOLD))
        if self.evaluation.evidence is not None:
            self.state = 'evaluated'
        else:
            self._stop('feedback_evaluation_ineligible')

    def apply(self):
        if self.state != 'evaluated' or self.attempted:
            return self.result
        if not self._enabled:
            self.state = 'feedback_disabled'
            return None
        self.attempted = True  # latch before any writer entry, including exceptions
        self.state = 'applying'
        try:
            result = self._writer.apply(self.evaluation.evidence)
            # Keep authoritative fields unchanged; admit diagnostic text only.
            self.result = replace(result, reason=_bounded_reason(result.reason))
            if self.result.status is NFPFeedbackApplyStatus.READBACK_FAILED:
                self.state = 'persistence_uncertain'
                recovery = reconcile_nfp_feedback_readback_failure(self.path, self.result)
                self.recovery = replace(recovery, reason=_bounded_reason(recovery.reason))
                self.state = self.recovery.status.value
                if self.state == 'reconciled_applied':
                    self._confirm()
                elif not self.reason:
                    self.reason = self.recovery.reason
            elif self.result.status is NFPFeedbackApplyStatus.UPDATED:
                self._confirm()
                self.state = 'confirmed_applied'
            elif self.result.status is NFPFeedbackApplyStatus.WRITE_FAILED:
                # Existing reconciliation accepts READBACK_FAILED only. Do not
                # relabel this result or trust retry_safe after possible replace.
                self.state = 'persistence_uncertain'
                if not self.reason:
                    self.reason = 'WRITE_FAILED; no retry; reconciliation API inapplicable'
            else:
                self.state = self.result.status.value
                if not self.reason:
                    self.reason = self.result.reason
        except BaseException as exc:
            # APPLY/reconciliation may have changed storage. Never re-enter.
            self.state = 'persistence_uncertain'
            if not self.reason:
                self.reason = 'persistence_exception'
                try:
                    self.reason = _bounded_reason(_exception_reason(exc, self.reason), self.reason)
                except BaseException:
                    pass
            raise
        return self.result

    def _check_other_records(self):
        for source_id, expected in self._records.items():
            record, state = authoritative_record(self.path, source_id)
            if set(state.experience) != set(self._records):
                raise ValueError('competition inventory changed')
            if source_id != self._source.record_id and record != expected:
                raise ValueError('feedback changed unselected record')

    @contextmanager
    def _pre_execution(self, selector):
        """Same native call/result; capture scalar forecasts before coordinator entry."""
        original = selector.select_native
        def select(candidates):
            self._check_activation(candidates)
            selected = original(candidates)
            if selected is None and candidates:
                self._boundary_stop('selection_failed', 'selection', 'unexpected_no_selection')
            self.eligible = tuple((c.source_experience_id, c.context_similarity, c.activation)
                                  for c in candidates if c.activation >= DEFAULT_SELECTOR)
            if self.observer is not None:
                self.forecast_rows = self.observer.forecasts()
                self.ranking_rows = self.observer.rankings(self.eligible)
            return selected
        selector.select_native = select
        try:
            yield
        finally:
            selector.select_native = original

    def _confirm(self):
        record, state = authoritative_record(self.path, self._source.record_id)
        r = self.result
        receipt = (state.native_feedback_receipts or {}).get('by_event_key', {}).get(r.event_key_digest)
        expected_evidence = _sha256_json(_evidence_digest_payload(self.evaluation.evidence))
        require(record == r.intended_record and r.previous_record == self._source
                and NFPFeedbackTargetCore.from_record(record) == NFPFeedbackTargetCore.from_record(self._source)
                and r.event_key == NativeFeedbackEventKeyV1(self._source.record_id, self.execution_occurrence_id)
                and r.event_key_digest == _sha256_json(r.event_key)
                and r.evidence_digest == expected_evidence
                and receipt is not None
                and receipt['evidence_digest'] == expected_evidence
                and receipt['event_key'] == r.event_key.to_json_data()
                and receipt['source_experience_id'] == self._source.record_id
                and receipt['applied_record_id'] == self._source.record_id
                and receipt['execution_occurrence_id'] == self.execution_occurrence_id
                and receipt['applied_at_world'] == record.updated_at_world
                and receipt['classification'] == self.evaluation.status.value
                and receipt['post_update_record_fingerprint'] == _sha256_json(record.to_json_data())
                and state.native_feedback_receipts['execution_occurrence_index'].get(
                    self.execution_occurrence_id) == r.event_key_digest, 'fresh_authoritative_readback_mismatch')
        previous = thaw(self._pre_receipts) or {}
        old_by_key = previous.get('by_event_key', {})
        old_index = previous.get('execution_occurrence_index', {})
        ledger = state.native_feedback_receipts
        require(len(ledger['by_event_key']) == len(old_by_key) + 1
                and len(ledger['execution_occurrence_index']) == len(old_index) + 1
                and all(ledger['by_event_key'].get(k) == v for k, v in old_by_key.items())
                and all(ledger['execution_occurrence_index'].get(k) == v for k, v in old_index.items()),
                'receipt_history_changed')
        if r.status is NFPFeedbackApplyStatus.UPDATED:
            require(record == r.record, 'updated_record_mismatch')
        else:
            require(record == self.recovery.record and receipt == r.intended_receipt,
                    'recovery_record_mismatch')
        self._check_other_records()
        self.readback = record

    def deliver(self):
        if self.observer is None or self.delivery_attempted:
            return self.event
        if self.state not in ('confirmed_applied', 'reconciled_applied'):
            return None
        self.delivery_attempted = True
        try:
            # Recheck authoritative state immediately before scalar delivery.
            self._confirm()
            evidence = self.evaluation.evidence
            _, state = authoritative_record(self.path, self._source.record_id)
            receipt = state.native_feedback_receipts['by_event_key'][self.result.event_key_digest]
            # Transition identity was authenticated while session was live.
            core = core_snapshot(self._source)
            self.event = confirmed_event(
                experiment=self.experiment, arm=self.arm, session=self.session_id,
                source=self._source.record_id, core=core, core_digest=_sha256_json(thaw(core)),
                occurrence=self.execution_occurrence_id, transition=self.transition_id,
                frame=evidence.action_frame_id, action_tick=evidence.action_tick, observation_tick=1,
                context=self.context_values, actual_values=self.actual_values,
                action=self.executed_action, predicted=evidence.predicted_effect.delta_values,
                actual_effect=evidence.actual_effect.delta_values,
                outcome=evidence.classification.value, similarity=evidence.effect_similarity,
                threshold=evidence.agreement_threshold, evidence=freeze(_evidence_digest_payload(evidence)),
                evidence_digest=self.result.evidence_digest, event_key=self.result.event_key_digest,
                receipt=freeze(receipt), receipt_digest=_sha256_json(receipt),
                pre=metrics(self._source), post=metrics(self.readback),
                post_record=freeze(self.readback.to_json_data()), confirmation=self.state,
                ordinal=self.ordinal, source_ordinal=sum(metrics(self._source)[:2]) + 1,
                eligible=self.eligible, selected_activation=self.activation,
                forecasts=self.forecast_rows, rankings=self.ranking_rows)
            require(self.observer.accept(self.event), 'unexpected_duplicate_delivery')
        except BaseException:
            self.state, self.reason = 'observer_failed', 'shadow_delivery_failed_after_confirmed_apply'
            raise
        return self.event


def make_episode(root, store_path, *, column=1, mode='active', sample_enabled=None):
    """Fresh ordinary components pointing to the SAME accumulated temporary store."""
    root, store_path = temporary_root(root), Path(store_path).resolve()
    require(store_path.is_relative_to(root) and store_path.is_file(), 'store_confinement')
    require(type(column) is int and column in (0, 1, 2), 'column_domain')
    template, _ = training_session(root / ('session-' + str(uuid4())),
                                   mode=mode, sample_enabled=sample_enabled)
    c = replace(template.components, world=SyntheticClosedLoopVisualWorld(
        shape=(1, 3), initial_row=0, initial_column=column))
    c.retriever.store_path = store_path
    c.activation.expsm_path = store_path
    def ingress(tick, delivery):
        if tick == 1:
            delivery.accept(Control.PAUSE, source_id='rnd027-owner', stream_id='control')
    return NativeDeliverySession(c, max_ticks=2, ingress=ingress,
                                 limits=DeliveryLimits(journal_capacity=128), sample_enabled=sample_enabled)


def trajectory(root, pair, *, arm='CENTER', observed=True, mirrored=False, episodes=64):
    root = temporary_root(root)
    require(type(episodes) is int and 1 <= episodes <= MAX_EPISODES, 'trajectory_budget')
    require(arm in ('CENTER', 'MIXED') and type(observed) is bool and type(mirrored) is bool,
            'trajectory_configuration')
    require(type(pair) is AcquiredPair and len(pair.records) == 2, 'acquisition_required')
    root.mkdir(parents=True, exist_ok=False)
    path = root / 'competition.json'
    path.write_bytes(pair.store_bytes)  # complete authoritative fixture copy only
    initial = tuple(authoritative_record(path, r.record_id)[0] for r in pair.records)
    require(initial == pair.records and all(metrics(r) == (0, 0, .5, .5) for r in initial),
            'zero_feedback_baseline')
    experiment = str(uuid4())
    observer = ShadowObserver(experiment, arm, tuple((r.record_id, core_snapshot(r)) for r in initial)) if observed else None
    m0 = {r.record_id: Model('M0') for r in initial}
    rows, occurrences = [], set()
    terminal = 'budget_complete'
    for i in range(episodes):
        column = 1 if arm == 'CENTER' else (1, 0, 2)[i % 3]
        column = 2 - column if mirrored else column
        records = tuple(authoritative_record(path, r.record_id)[0] for r in initial)
        session = make_episode(root, path, column=column)
        owner = NativeShadowEpisode(session, root=root, acquired_records=records,
                                    column=column, experiment=experiment, arm=arm,
                                    ordinal=i, observer=observer)
        owner.observe()
        if owner.evaluation is not None:
            owner.apply()
        if owner.state in ('confirmed_applied', 'reconciled_applied'):
            sid = owner.selected_source
            require(owner.execution_occurrence_id not in occurrences, 'duplicate_occurrence')
            occurrences.add(owner.execution_occurrence_id)
            oracle = m0[sid]
            before = records[next(j for j, r in enumerate(records) if r.record_id == sid)]
            require(metrics(oracle.record) == metrics(before), 'm0_pre_parity')
            expected_activation = .55 * owner.context_similarity + .20 * min(before.operational.confidence, .75) + .15 * before.operational.repeatability + .10 * (before.operational.hits + 1) / (before.operational.hits + before.operational.misses + 2)
            require(math.isclose(owner.activation, expected_activation, abs_tol=1e-12), 'm0_activation_parity')
            oracle.update(i, int(owner.evaluation.status.value == 'hit'))
            require(metrics(oracle.record) == metrics(owner.readback), 'm0_post_parity')
            owner.deliver()
        row = dict(episode=i, column=column, selected=owner.selected_source,
                   action=owner.executed_action, before=owner.context_values, actual=owner.actual_values,
                   outcome=owner.evaluation.status.value if owner.evaluation else None,
                   physical_calls=owner.physical_calls, state=owner.state,
                   retrieval_status=owner.retrieval_status,
                   retrieval_category=owner.retrieval_category,
                   retrieval_reason=owner.retrieval_reason,
                   candidate_count=owner.candidate_count, candidate_chain=owner.candidate_chain,
                   activation_chain=owner.activation_chain,
                   stop_stage=owner.stop_stage if owner.stop_stage != 'none' else (
                       'none' if owner.state in ('confirmed_applied', 'reconciled_applied')
                       else 'apply' if owner.attempted else 'execution_observation'),
                   terminal_category=owner.terminal_category if owner.terminal_category != 'none' else (
                       'none' if owner.state in ('confirmed_applied', 'reconciled_applied') else owner.state),
                   diagnostic_reason=owner.reason,
                   scores=owner.scores, eligible=owner.eligible,
                   forecasts=owner.forecast_rows, rankings=owner.ranking_rows,
                   metrics=tuple((r.record_id, metrics(authoritative_record(path, r.record_id)[0])) for r in initial),
                   receipt_count=len((authoritative_record(path, initial[0].record_id)[1].native_feedback_receipts or {}).get('by_event_key', {})))
        rows.append(row)
        if owner.state not in ('confirmed_applied', 'reconciled_applied'):
            terminal = owner.state
            break
    # Authoritative ledger semantic validation for BOTH controls, independent of observer.
    state = authoritative_record(path, initial[0].record_id)[1]
    ledger = state.native_feedback_receipts or {}
    receipts = ledger.get('by_event_key', {})
    require(len(receipts) == len(occurrences) == len(ledger.get('execution_occurrence_index', {})),
            'receipt_occurrence_count')
    for key, receipt in receipts.items():
        require(key == _sha256_json(receipt['event_key'])
                and ledger['execution_occurrence_index'][receipt['execution_occurrence_id']] == key
                and receipt['source_experience_id'] in m0, 'receipt_ledger_binding')
    return dict(arm=arm, mirrored=mirrored, observed=observed, rows=rows, terminal=terminal,
                episode_budget=episodes,
                terminal_category='budget_complete' if terminal == 'budget_complete' else rows[-1]['terminal_category'],
                stop_stage='budget' if terminal == 'budget_complete' else rows[-1]['stop_stage'],
                occurrences=len(occurrences), observer=observer,
                receipts=freeze(receipts), m0_parity=True,
                receipt_semantics=tuple(sorted((r['source_experience_id'], r['classification'],
                                                r['applied_record_id']) for r in receipts.values())))


def semantic_trajectory(result):
    # Incidental path/exception text is diagnostic only. Stable failure category,
    # native status, candidate-chain result and stop stage MUST survive projection.
    rows = [{k: v for k, v in row.items() if k not in (
                'forecasts', 'rankings', 'retrieval_reason', 'diagnostic_reason')}
            for row in result['rows']]
    return (rows, result['terminal'], result['terminal_category'], result['stop_stage'],
            result['occurrences'], result['receipt_semantics'])


def valid_terminal(result):
    """Successful experiment termination is independent of S1/S2 equality."""
    rows = result['rows']
    if not 1 <= len(rows) <= result['episode_budget'] <= MAX_EPISODES:
        return False
    confirmed = ('confirmed_applied', 'reconciled_applied')
    if result['terminal'] == 'budget_complete':
        return (len(rows) == result['episode_budget'] == result['occurrences']
                and result['terminal_category'] == 'budget_complete' and result['stop_stage'] == 'budget'
                and all(row['state'] in confirmed for row in rows))
    if result['terminal'] != 'no_selection':
        return False
    last = rows[-1]
    empty = last['retrieval_status'] == NFPExpSMRetrievalStatus.NO_COMPARABLE_RECORDS.value
    return (all(row['state'] in confirmed for row in rows[:-1])
            and result['occurrences'] == len(rows) - 1 and last['state'] == 'no_selection'
            and last['retrieval_status'] in (
                NFPExpSMRetrievalStatus.OK.value, NFPExpSMRetrievalStatus.NO_COMPARABLE_RECORDS.value)
            and last['retrieval_category'] == ('empty_match' if empty else 'successful')
            and last['candidate_count'] == (0 if empty else 2)
            and last['candidate_chain'] == ('valid_empty' if empty else 'valid')
            and last['activation_chain'] == 'valid'
            and last['stop_stage'] == result['stop_stage'] == 'selection'
            and last['terminal_category'] == result['terminal_category'] == (
                'no_comparable_records' if empty else 'no_eligible_selection')
            and last['selected'] is last['action'] is last['outcome'] is None
            and last['physical_calls'] == 0 and last['eligible'] == ())


def validate_behavioral_parity(control, shadow):
    require(valid_terminal(control) and valid_terminal(shadow), 'invalid_terminal_outcome')
    require(semantic_trajectory(control) == semantic_trajectory(shadow), 'behavioral_divergence')
    return True


def experiment(root, episodes=64):
    root = temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    results = {}
    for mirrored in (False, True):
        pair = acquire_pair(root / ('acq-mirror' if mirrored else 'acq-normal'), mirrored=mirrored)
        for arm in ('CENTER', 'MIXED'):
            label = ('MIRROR_' if mirrored else '') + arm
            control = trajectory(root / (label + '-S1'), pair, arm=arm, observed=False,
                                 mirrored=mirrored, episodes=episodes)
            shadow = trajectory(root / (label + '-S2'), pair, arm=arm, observed=True,
                                mirrored=mirrored, episodes=episodes)
            validate_behavioral_parity(control, shadow)
            observer = shadow['observer']
            counts = {}
            for e in observer.events:
                key = f'{e.source}/context-{e.context.index(1.)}/{e.outcome}'
                counts[key] = counts.get(key, 0) + 1
            results[label] = dict(parity=True, terminal=shadow['terminal'], episodes=len(shadow['rows']),
                terminal_category=shadow['terminal_category'], stop_stage=shadow['stop_stage'],
                confirmed=len(observer.events), distribution=counts, m0_parity=shadow['m0_parity'],
                rows=shadow['rows'], metrics=observer.summaries(), models=observer.snapshot(),
                ranking_disagreements={name: sum(dict(e.rankings)[name] != e.source for e in observer.events)
                                       for name in MODEL_NAMES},
                ranking_accuracy=None, selection_regret=None,
                acquired=tuple((r.record_id, r.action.values) for r in pair.records),
                acquisition=tuple(freeze(t) for t in pair.traces))
    return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, help='new dedicated /tmp directory')
    parser.add_argument('--episodes', type=int, default=64)
    args = parser.parse_args()
    result = experiment(args.root, args.episodes)
    (Path(args.root) / 'results.json').write_text(json.dumps(result, indent=2, allow_nan=False))
    print(json.dumps({k: {p: v for p, v in r.items() if p not in ('rows', 'metrics', 'models', 'acquisition')}
                      for k, r in result.items()}))


if __name__ == '__main__':
    main()
