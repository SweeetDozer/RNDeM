"""Explicit RAM-only acquisition from an exclusively owned delivery session.

Trusted synchronous test owner, not an authentication boundary or a learner hook.
Only the existing owned-world delivery path is supported in this first pass.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import hashlib
import json
from pathlib import Path
import tempfile
import time
import weakref

from clc.actuation.motor import ActionTransducer
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionStatus as ExecutionStatus
from clc.experience.evidence import ExperienceEvidence, ExperienceEvidenceComparison, ExperienceEvidenceFactory
from clc.experience.grouping import ExperienceEvidenceGrouper, ExperienceGroupingConfig
from clc.experience.expsm_representation import ExpSMRecordCreationRequestBuilder
from clc.experience.expsm_native_create import (
    ExpSMCreateStatus, ExpSMRecoveryStatus, NFPExpSMCreateWriter,
    reconcile_expsm_readback_failure,
)
from clc.runtime.native_bounded_delivery import DeliveryEvent, FactualExecutionPolicyError, NativeDeliverySession, Port
from clc.context.causal_transition import RecentCausalTransition
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer


@dataclass(frozen=True)
class AcquisitionLimits:
    inputs: int = 16
    evidence: int = 8
    max_values: int = 4096
    max_seconds: float = 60.0

    def __post_init__(self):
        import math
        for value in (self.inputs, self.evidence, self.max_values):
            if type(value) is not int or value < 1:
                raise ValueError('positive integer budgets required')
        if type(self.max_seconds) not in (int, float) or not math.isfinite(self.max_seconds) or self.max_seconds <= 0:
            raise ValueError('positive finite lifetime required')


METADATA_CHARS = 256
MAX_INTEGER_BITS = 64
MAX_TOPOLOGY_RANK = 16


@dataclass(frozen=True)
class OccurrenceReservation:
    execution_occurrence_id: str
    evidence_digest: str


@dataclass(frozen=True)
class AcquisitionStop:
    reason: str
    execution_occurrence_id: str | None = None
    evidence_digest: str | None = None
    error_category: str | None = None


@dataclass(frozen=True)
class ExecutionProvenance:
    """Verified apply binding, without references to the complete source record."""

    status: ExecutionStatus
    source_experience_id: str | None
    execution_occurrence_id: str
    action_frame_id: str
    action_tick: int
    signal_id: int
    signal_source_frame_ref: str
    pending_transition_id: str
    source_proposal_id: str | None
    source_created_at_world: str | None


def _texts_fit(*values):
    return all(value is None or (isinstance(value, str) and len(value) <= METADATA_CHARS)
               for value in values)


def _integers_fit(*values):
    return all(value is None or (type(value) is int and 0 <= value and value.bit_length() <= MAX_INTEGER_BITS)
               for value in values)


def _bounded_identity(value):
    # Exact scalars only: str subclasses can retain arbitrary runtime graphs.
    return type(value) is str and 0 < len(value) <= METADATA_CHARS


@dataclass(frozen=True)
class ExploratoryAcquisitionProvenance:
    """Bounded audit handoff, not a new evidence or execution authority."""
    intent_id: str
    authorization_id: str
    test_owner_id: str
    configuration_id: str
    execution_occurrence_id: str
    session_id: str
    source_id: str
    transition_id: str

    def __post_init__(self):
        if not all(_bounded_identity(value) for value in (
                self.intent_id, self.authorization_id, self.test_owner_id,
                self.configuration_id, self.execution_occurrence_id,
                self.session_id, self.source_id, self.transition_id)):
            raise ValueError('provenance IDs require exact bounded built-in strings')


@dataclass(frozen=True)
class AcquisitionEnvelope:
    session_id: str
    source_id: str
    execution_occurrence_id: str
    transition_id: str
    before_window_id: str
    action_frame_id: str
    after_window_id: str
    sensor_event_ids: tuple[str, str]
    action_tick: int
    observation_tick: int
    evidence_digest: str
    evidence_id: str
    evidence: ExperienceEvidence
    transition: RecentCausalTransition
    execution: ExecutionProvenance
    sensor_events: tuple[DeliveryEvent, DeliveryEvent]
    exploratory_provenance: ExploratoryAcquisitionProvenance | None = None


@dataclass(frozen=True)
class AdmissionResult:
    status: str
    envelope: AcquisitionEnvelope | None = None
    candidate_id: str | None = None


def _digest(transition):
    # Full immutable source content, including actual endpoint and occurrence.
    return hashlib.sha256(json.dumps(asdict(transition), sort_keys=True,
                                     separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()


class _OwnedFactualSourceValidation:
    """Shared original payload/source binding; callers own their separate lifecycle.

    Extraction preserves acquisition ordering/statuses. No source validity is
    inferred from a retained historical envelope or from an occurrence ID alone.
    """

    def _payload_status(self, transition):
        if not isinstance(transition, RecentCausalTransition):
            return 'invalid_transition'
        # Check IDs before digest/asdict can copy subclass-owned nested state.
        if any(type(v) is not str for v in (
                transition.transition_id, transition.execution_occurrence_id)):
            return 'exploratory_authorization_mismatch'
        frames = (*transition.before_sensory_window.frames, transition.action_frame,
                  *transition.after_sensory_window.frames)
        if (len(transition.before_sensory_window.frames) != 1
                or len(transition.after_sensory_window.frames) != 1
                or any(len(frame.values) > self.limits.max_values for frame in frames)):
            return 'stopped_payload_budget'
        refs = (transition.transition_id, transition.execution_occurrence_id or '',
                transition.before_sensory_window.provenance_ref, transition.before_sensory_window.debug_name,
                transition.after_sensory_window.provenance_ref, transition.after_sensory_window.debug_name,
                transition.before_sensory_window.window_id, transition.after_sensory_window.window_id,
                *(value for frame in (*transition.before_sensory_window.frames, transition.action_frame,
                                      *transition.after_sensory_window.frames)
                  for value in (frame.frame_id, frame.provenance_ref or '', frame.debug_name or '')))
        if (not _texts_fit(*refs)
                or not _integers_fit(transition.action_tick, transition.observation_tick)
                or any(len(f.topology.shape) > MAX_TOPOLOGY_RANK
                       or not _integers_fit(*f.topology.shape, f.active_tick) for f in frames)):
            return 'stopped_payload_budget'
        return None

    def _binding(self, t, s):
        return self._source_binding(t, s, require_world_sync=True)

    def _source_binding(self, t, s, *, require_world_sync):
        """Original factual invariants; only a verified certificate may omit
        shared-world clock equality for its already certified historical source.
        Ordinary admission/capture always use _binding with synchronization.
        """
        c = s.components
        if s.session_id != self._session_id or s.delivery.VISUAL_SOURCE != self._source_id:
            return 'session_scope_mismatch'
        if not _integers_fit(s.heart.tick):
            return self._stop('stopped_metadata_budget')
        if not any(t is item for item in c.short_memory.snapshot()):
            return 'transition_not_retained'
        if (require_world_sync and s.heart.tick != c.world.current_tick) or s.stop_report().synchronization_blocked:
            return 'uncertain_world_time'
        if s.heart.tick - t.observation_tick > c.short_memory.max_age_ticks:
            return 'stale_transition'
        before = next((r for r in s.records if r.tick == t.action_tick), None)
        after = next((r for r in s.records if r.tick == t.observation_tick), None)
        if before is None or after is None or after.recent is not t:
            return 'missing_completed_record'
        x = before.execution
        if x is not None and not self._execution_metadata_fit(x):
            return self._stop('stopped_metadata_budget')
        # Unlike .executed (which includes tracking failure), this status is
        # returned only after world.apply returned and pending was registered.
        if (x is None or x.status is not ExecutionStatus.ACTION_EXECUTED_OBSERVATION_PENDING
                or x.detail or x.actuator_signal is None or x.pending_transition is None
                or before.advancement != 'actuator'):
            return 'world_apply_not_confirmed'
        p = x.pending_transition
        if (not t.execution_occurrence_id or x.execution_occurrence_id != t.execution_occurrence_id
                or p.execution_occurrence_id != t.execution_occurrence_id
                or p.transition_id != t.transition_id or x.action_frame is not t.action_frame
                or p.action_frame is not t.action_frame
                or x.before_context_at_T is not t.before_sensory_window
                or before.observation is not t.before_sensory_window
                or after.observation is not t.after_sensory_window
                or p.before_sensory_window is not t.before_sensory_window
                or t.action_tick != t.before_sensory_window.end_tick
                or t.observation_tick != t.action_tick + 1
                or x.actuator_signal != replace(ActionTransducer().transduce(t.action_frame), signal_id=x.actuator_signal.signal_id)):
            return 'execution_transition_mismatch'
        events = []
        for record, window in ((before, t.before_sensory_window), (after, t.after_sensory_window)):
            traces = [j for j in s.delivery.journal if j.stage == 'native_admitted'
                      and j.detail == window.window_id and j.event is not None]
            if len(traces) != 1:
                return 'sensor_provenance_unavailable'
            e = traces[0].event
            if not self._event_metadata_fit(e):
                return self._stop('stopped_metadata_budget')
            if (e.session_id != s.session_id or e.source_id != s.delivery.VISUAL_SOURCE
                    or e.stream_id != s.delivery.VISUAL_STREAM or e.admission_tick != record.tick
                    or e.payload.active_tick != record.tick
                    or e.source_sequence != e.payload.snapshot_id
                    or e.source_timestamp is not None
                    or len(window.frames) != 1
                    or VisualFieldTransducer().transduce(e.payload, frame_id=window.frames[0].frame_id) != window.frames[0]):
                return 'external_sensor_mismatch'
            events.append(e)
        if events[1].port is not Port.CONSEQUENCE or events[1].execution_occurrence_id != t.execution_occurrence_id:
            return 'sensor_occurrence_mismatch'
        if not s._retired_bootstrap_origin_matches(t, x, after, events[1]):
            return 'original_bootstrap_origin_mismatch'
        return tuple(events)

    def _exploratory_binding(self, execution, transition, session):
        from clc.actuation.synthetic_exploration import ExploratoryIntent, SyntheticExplorationPolicy
        from clc.experience.expsm_representation import SerializedObservedEffectV1
        if not all(_bounded_identity(v) for v in (session.session_id, session.delivery.VISUAL_SOURCE)):
            return 'exploratory_authorization_mismatch'
        intent = execution.exploratory_intent
        try:
            policy = session.factual_execution_policy(execution)
        except FactualExecutionPolicyError:
            return 'exploratory_authorization_mismatch'
        diagnostics = ()
        if policy is not None:
            if (not isinstance(policy, SyntheticExplorationPolicy)
                    or not _bounded_identity(policy.session_id)
                    or policy.session_id != session.session_id):
                return 'exploratory_authorization_mismatch'
            diagnostics = policy.diagnostics
            if type(diagnostics) is not tuple or len(diagnostics) > 64:
                return 'exploratory_authorization_missing'
        # Occurrence is meaningful only inside the genuine live session scope.
        # Unrelated historical sessions cannot classify this execution.
        scoped = [e for e in diagnostics
                  if isinstance(e.intent, ExploratoryIntent)
                  and type(e.intent.session_id) is str
                  and e.intent.session_id == session.session_id]
        occurrences = [e for e in scoped
                       if e.execution_occurrence_id == transition.execution_occurrence_id]
        if intent is None:
            if occurrences:
                return 'exploratory_authorization_mismatch'
            # The actual remembered materializer requires both a source and a
            # typed predicted effect. A source ID alone proves no such origin.
            if (not _bounded_identity(execution.source_experience_id)
                    or not isinstance(execution.predicted_effect, SerializedObservedEffectV1)):
                return 'exploratory_authorization_missing'
            return None
        if not isinstance(intent, ExploratoryIntent) or policy is None:
            return 'exploratory_authorization_missing'
        auth = policy.authorization
        if auth is None:
            return 'exploratory_authorization_missing'
        values = (intent.intent_id, auth.authorization_id, auth.test_owner_id,
                  auth.configuration_id, transition.execution_occurrence_id,
                  session.session_id, session.delivery.VISUAL_SOURCE, transition.transition_id)
        # Check all compared identity fields before invoking their equality.
        if not all(_bounded_identity(v) for v in (
                *values, intent.authorization_id, intent.test_owner_id,
                intent.configuration_id, intent.session_id, intent.context_window_id,
                policy.config.configuration_id)):
            return 'exploratory_authorization_mismatch'
        entries = [e for e in scoped if e.intent is intent]
        if (len(entries) != 1 or len(occurrences) != 1 or occurrences[0] is not entries[0]
                or not entries[0].admitted or not entries[0].guarded
                or not entries[0].applied or entries[0].denied or entries[0].uncertain
                or entries[0].outcome != ExecutionStatus.ACTION_EXECUTED_OBSERVATION_PENDING.value
                or execution.source_experience_id is not None
                or execution.predicted_effect is not None or execution.target_core is not None
                or intent.authorization_id != auth.authorization_id
                or intent.test_owner_id != auth.test_owner_id
                or intent.configuration_id != auth.configuration_id
                or intent.configuration_id != policy.config.configuration_id
                or intent.session_id != policy.session_id
                or intent.context_window_id != transition.before_sensory_window.window_id
                or intent.context_tick != transition.action_tick
                or intent.command != transition.action_frame.values):
            return 'exploratory_authorization_mismatch'
        return ExploratoryAcquisitionProvenance(*values)

    def _execution_metadata_fit(self, x):
        # The complete result/target_core/prediction are borrowed only during
        # validation. Only ExecutionProvenance is retained in the envelope.
        if not _texts_fit(x.source_experience_id, x.detail, x.execution_occurrence_id):
            return False
        signal = x.actuator_signal
        if signal is not None and (not _texts_fit(signal.source_frame_ref)
                                   or not _integers_fit(signal.signal_id, signal.active_tick)):
            return False
        core = x.target_core
        if core is not None and (not _texts_fit(core.record_kind, core.source_proposal_id,
                                               core.initialization_profile, core.created_at_world)
                                 or not _integers_fit(core.representation_version, core.source_support_count,
                                                      core.created_active_tick)):
            return False
        return True

    def _event_metadata_fit(self, e):
        if (not isinstance(e.payload, VisualFieldSnapshot) or not isinstance(e.port, Port)
                or len(e.native_refs) > 2):
            return False
        return (_texts_fit(e.session_id, e.source_id, e.stream_id, e.delivery_event_id,
                           e.execution_occurrence_id, *e.native_refs)
                and _integers_fit(e.source_sequence, e.admission_tick, e.admission_order,
                                  e.payload.active_tick, e.payload.snapshot_id, *e.payload.shape)
                and len(e.payload.shape) == 2 and len(e.payload.values) <= self.limits.max_values
                and e.source_timestamp is None)


class BoundedNativeAcquisition(_OwnedFactualSourceValidation):
    """One sealed evidence set, one proposal/request and at most one CREATE call.

    All dependencies must remain exclusively owned and unmodified by callers.
    Limits stop admission permanently; dedup keys are never evicted. Diagnostics
    are returned, not accumulated. Candidate count <= evidence budget; proposal,
    request, writer response and reconciliation each have capacity one.
    """

    def __init__(self, session: NativeDeliverySession, *, isolated_root: Path,
                 writer: NFPExpSMCreateWriter, limits: AcquisitionLimits = AcquisitionLimits()):
        if not isinstance(session, NativeDeliverySession):
            raise TypeError('requires owned-world NativeDeliverySession')
        if not isinstance(limits, AcquisitionLimits):
            raise TypeError('limits must be AcquisitionLimits')
        self._session_ref = weakref.ref(session)
        if not all(_bounded_identity(v) for v in (session.session_id, session.delivery.VISUAL_SOURCE)):
            raise ValueError('session scope exceeds metadata budget')
        self._session_id = session.session_id
        self._source_id = session.delivery.VISUAL_SOURCE
        self._last_admission_tick = 0
        c = session.components
        # Immutable path values only; no components, bound methods or callbacks.
        self._dependency_paths = tuple(Path(path) for path in (
            c.retriever.store_path, c.activation.expsm_path,
            c.activation.pattern_registry.manifest_path,
            c.context_manager.memory.pattern_registry.manifest_path,
            c.coordinator.mode_action_guard.pattern_registry.manifest_path,
        ))
        self._root = Path(isolated_root).resolve()
        # A deliberately narrow local experiment contract, never a production root.
        temporary = Path(tempfile.gettempdir()).resolve()
        if self._root == temporary or not self._root.is_relative_to(temporary):
            raise ValueError('isolated root must be a dedicated temporary subdirectory')
        self._writer_ref = weakref.ref(writer)
        self._check_paths(writer)
        self.limits = limits
        self._deadline = time.monotonic() + limits.max_seconds
        self._inputs = 0
        self._reservations: dict[str, OccurrenceReservation] = {}
        self._envelopes: dict[str, AcquisitionEnvelope] = {}
        self.stop_diagnostic: AcquisitionStop | None = None
        self._grouper = ExperienceEvidenceGrouper(ExperienceGroupingConfig(1., 1., 1., 2))
        self.state = 'admitting'
        self.proposal = None
        self.request = None
        self.create_result = None
        self.readback = None
        self.attempted = False

    @property
    def _writer(self):
        """Borrow for diagnostic/fault-injection callers; never cache the result."""
        return self._writer_ref()

    def _check_paths(self, writer):
        paths = (writer.transaction.store_path, writer.transaction.resolved_store_path,
                 writer.transaction.lock_path, *self._dependency_paths)
        if any(not Path(p).resolve().is_relative_to(self._root) for p in paths):
            raise ValueError('all store/registry paths must be isolated')
        if not writer.memory_mutation_policy.memory_is_temporary:
            raise ValueError('writer must explicitly declare temporary memory')

    @property
    def envelopes(self):
        return tuple(self._envelopes.values())

    @property
    def candidates(self):
        return self._grouper.candidates

    @property
    def reservations(self):
        return tuple(self._reservations.values())

    @property
    def stop_reason(self):
        return self.stop_diagnostic.reason if self.stop_diagnostic is not None else None

    def _stop(self, reason, *, occurrence=None, digest=None, error=None):
        if self.stop_diagnostic is None:
            # Fixed categories: do not retain arbitrary exception messages,
            # exception objects or traceback graphs.
            category = None
            if error is not None:
                category = next((kind.__name__ for kind in (MemoryError, OSError, ValueError,
                                TypeError, RuntimeError, KeyboardInterrupt, SystemExit)
                                if isinstance(error, kind)), 'external_exception')
            self.stop_diagnostic = AcquisitionStop(reason, occurrence, digest, category)
            self.state = reason
        return self.state

    def _live(self):
        if self.stop_diagnostic is not None:
            return False
        if time.monotonic() >= self._deadline:
            self._stop('stopped_lifetime')
            return False
        return True

    def admit(self, transition) -> AdmissionResult:
        if not self._live() or self.state != 'admitting':
            return AdmissionResult(self.state)
        if self._inputs >= self.limits.inputs:
            self._stop('stopped_input_budget')
            return AdmissionResult(self.state)
        self._inputs += 1
        # Borrow the source for this call only. Cached IDs never authenticate a
        # new occurrence after the actual source session has disappeared.
        session = self._session_ref()
        if session is None:
            self._stop('stopped_session_unavailable')
            return AdmissionResult(self.state)
        # Check a seen occurrence before source validation: a changed digest is a
        # terminal conflict even when the altered transition would fail binding.
        payload_status = self._payload_status(transition)
        if payload_status is not None:
            if payload_status.startswith('stopped_'):
                self._stop(payload_status)
                return AdmissionResult(self.state)
            return AdmissionResult(payload_status)
        digest = _digest(transition)
        occurrence = transition.execution_occurrence_id
        previous = self._reservations.get(occurrence)
        if previous is not None:
            if previous.evidence_digest != digest:
                self._stop('stopped_occurrence_conflict', occurrence=occurrence, digest=digest)
                return AdmissionResult(self.state)
            return AdmissionResult('duplicate', self._envelopes[occurrence])
        if len(self._reservations) >= self.limits.evidence:
            self._stop('stopped_evidence_budget')
            return AdmissionResult(self.state)
        binding = self._binding(transition, session)
        if isinstance(binding, str):
            return AdmissionResult(binding)
        execution = next(r.execution for r in session.records if r.tick == transition.action_tick)
        try:
            exploratory = self._exploratory_binding(execution, transition, session)
        except BaseException as error:
            self._stop('stopped_provenance_error', occurrence=occurrence, digest=digest, error=error)
            raise
        if isinstance(exploratory, str):
            return AdmissionResult(exploratory)
        projection = ExecutionProvenance(
            execution.status, execution.source_experience_id, occurrence,
            transition.action_frame.frame_id, transition.action_tick,
            execution.actuator_signal.signal_id, execution.actuator_signal.source_frame_ref,
            execution.pending_transition.transition_id,
            execution.target_core.source_proposal_id if execution.target_core is not None else None,
            execution.target_core.created_at_world if execution.target_core is not None else None,
        )
        self._reservations[occurrence] = OccurrenceReservation(occurrence, digest)
        try:
            evidence = ExperienceEvidenceFactory.build(transition)
        except BaseException as error:
            self._stop('stopped_factory_error', occurrence=occurrence, digest=digest, error=error)
            raise
        if (evidence.context_window is not transition.before_sensory_window
                or evidence.action_frame is not transition.action_frame
                or evidence.source_transition_id != transition.transition_id
                or evidence.action_tick != transition.action_tick
                or evidence.observation_tick != transition.observation_tick):
            self._stop('stopped_factory_binding', occurrence=occurrence, digest=digest)
            return AdmissionResult(self.state)
        effect = evidence.observed_effect
        if (not _texts_fit(evidence.evidence_id, evidence.source_transition_id,
                           effect.effect_id, effect.source_transition_id,
                           effect.before_endpoint_ref, effect.after_endpoint_ref)
                or len(effect.delta_values) > self.limits.max_values
                or len(effect.topology.shape) > MAX_TOPOLOGY_RANK
                or not _integers_fit(*effect.topology.shape, effect.action_tick, effect.observation_tick)):
            self._stop('stopped_metadata_budget', occurrence=occurrence, digest=digest)
            return AdmissionResult(self.state)
        if any(e.evidence_id == evidence.evidence_id for e in self.envelopes):
            self._stop('stopped_evidence_identity_collision')
            return AdmissionResult(self.state)
        envelope = AcquisitionEnvelope(
            self._session_id, self._source_id,
            occurrence, transition.transition_id, transition.before_sensory_window.window_id,
            transition.action_frame.frame_id, transition.after_sensory_window.window_id,
            tuple(e.delivery_event_id for e in binding), transition.action_tick,
            transition.observation_tick, digest, evidence.evidence_id, evidence, transition,
            projection, binding, exploratory,
        )
        try:
            grouped = self._grouper.observe(evidence)
            self._envelopes[occurrence] = envelope
            self._last_admission_tick = max(self._last_admission_tick, session.heart.tick)
        except BaseException as error:
            self._stop('stopped_grouper_error', occurrence=occurrence, digest=digest, error=error)
            raise
        return AdmissionResult('admitted', envelope, grouped.candidate_id)

    def seal(self):
        if self._live() and self.state == 'admitting':
            self.state = 'sealed'
        return self.state

    def _conflicts(self):
        items = self.envelopes
        for i, left in enumerate(items):
            for right in items[i + 1:]:
                comparison = ExperienceEvidenceComparison.compare(left.evidence, right.evidence)
                if (comparison.context_comparable and comparison.context_similarity == 1.
                        and comparison.action_comparable and comparison.action_similarity == 1.
                        and (not comparison.effect_comparable or comparison.effect_similarity != 1.)):
                    return True
        return False

    def prepare(self, candidate_id: str):
        if not self._live() or self.state != 'sealed':
            return None
        if self._conflicts():
            self._stop('stopped_effect_conflict')
            return None
        candidate = next((c for c in self.candidates if c.candidate_id == candidate_id), None)
        if candidate is None:
            return None
        try:
            self.proposal = self._grouper.make_proposal(candidate_id, current_tick=self._last_admission_tick)
        except BaseException as error:
            self._stop('stopped_proposal_error', error=error)
            raise
        if self.proposal is None:
            return None
        # Frozen proposal and support are fixed before builder. No re-entry or
        # retry can allocate another proposal if request construction fails.
        self.state = 'preparing'
        try:
            self.request = ExpSMRecordCreationRequestBuilder.build(
                self.proposal, candidate.representative_evidence,
                request_id=f'{self._session_id}:bounded-acquisition',
            )
        except BaseException as error:
            self._stop('stopped_builder_error', error=error)
            raise
        self.state = 'prepared'
        return self.request

    def create(self, *, test_owner_authorized: bool = False):
        if not self._live() or self.state != 'prepared' or self.attempted:
            return None
        if test_owner_authorized is not True:
            return None
        # Recheck complete fixed support and path confinement immediately before
        # the sole writer call. No alternate writer or automatic retry exists.
        writer = self._writer_ref()
        if writer is None:
            self._stop('stopped_writer_unavailable')
            return None
        self._check_paths(writer)
        if self._conflicts():
            self._stop('stopped_effect_conflict')
            return None
        self.attempted = True
        self.state = 'attempted'
        try:
            result = writer.create(self.request)
        except BaseException as error:
            self._stop('stopped_writer_error', error=error)
            raise
        if not _texts_fit(result.reason, result.record_id, result.attempted_record_id):
            self._stop('stopped_result_metadata_budget')
            return result
        self.create_result = result
        self.state = result.status.value
        identity = result.record_id if result.status is ExpSMCreateStatus.CREATED else result.attempted_record_id
        if identity is not None and result.status in (ExpSMCreateStatus.CREATED, ExpSMCreateStatus.READBACK_FAILED):
            try:
                readback = reconcile_expsm_readback_failure(
                    writer.transaction.store_path, identity, self.request,
                )
            except BaseException as error:
                self._stop('stopped_reconciliation_error', error=error)
                raise
            if not _texts_fit(readback.reason, readback.attempted_record_id):
                self._stop('stopped_result_metadata_budget')
                return result
            self.readback = readback
            self.state = self.readback.status.value
            if self.readback.status is ExpSMRecoveryStatus.UNRESOLVED_OR_STORE_INVALID:
                self._stop('stopped_unresolved')
        return result


@dataclass(frozen=True)
class FactualRetentionLimits:
    """Explicit experiment limits; no change to ordinary ShortMemory callers."""

    capacity: int = 8
    max_age_ticks: int = 48
    dedup_entries: int = 32
    capture_calls: int = 64
    max_values: int = 4096

    def __post_init__(self):
        for value in vars(self).values():
            if type(value) is not int or not 0 < value < 2**64:
                raise ValueError('positive bounded integer factual limits required')
        if not self.capacity <= self.dedup_entries <= 64 or self.capture_calls > 128:
            raise ValueError('capacity <= dedup <= 64 and capture calls <= 128 required')
        if self.max_values > 4096:
            raise ValueError('factual payload limit cannot exceed native4096')


@dataclass(frozen=True)
class HistoricalFactualReadout:
    """Immutable past facts, NOT a live source/admission/execution capability.

    Existing envelopes contain frozen raw values and provenance, not a session,
    writer or world reference. Their presence does not certify applicability.
    """

    observations: tuple[AcquisitionEnvelope, ...]
    current_tick: int
    scope: str = 'HISTORICAL_FACTS_ONLY_NO_OPERATIONAL_AUTHORITY'


@dataclass(frozen=True)
class FactualCaptureResult:
    status: str
    execution_occurrence_id: str | None = None


class BoundedNativeFactualHandoff(_OwnedFactualSourceValidation):
    """Opt-in same-session genuine-fact capture into existing ShortMemory.

    Explicit trusted synchronous experiment owner grants capture_authorized;
    reader may obtain only historical immutable facts. An explicit custodian
    can verify a selected live observation without invoking operational admission.
    Source is borrowed weakly only during capture. A separate ShortMemory owns
    up to capacity raw transitions; bounded matching provenance expires/evicts
    with them. Non-evicting occurrence/digest keys last only for this handoff.
    Calls after source STOP/release cannot capture, but historical readout may
    continue on a monotonic caller-owned retention clock until finite expiry.
    """

    def __init__(self, session: NativeDeliverySession, *, capture_authorized: bool = False,
                 limits: FactualRetentionLimits = FactualRetentionLimits()):
        from clc.context.short_memory import ShortMemory
        if not isinstance(session, NativeDeliverySession):
            raise TypeError('requires exclusively owned NativeDeliverySession')
        if type(capture_authorized) is not bool or not isinstance(limits, FactualRetentionLimits):
            raise TypeError('explicit bool authorization and typed limits required')
        if not all(_bounded_identity(v) for v in (session.session_id, session.delivery.VISUAL_SOURCE)):
            raise ValueError('bounded session/source identity required')
        self._session_ref = weakref.ref(session)
        self._session_id = session.session_id
        self._source_id = session.delivery.VISUAL_SOURCE
        self._authorized = capture_authorized
        self.limits = limits
        self._retention = ShortMemory(limits.capacity, limits.max_age_ticks)
        self._provenance: dict[str, AcquisitionEnvelope] = {}
        self._seen: dict[str, str] = {}
        self._calls = 0
        self._tick = 0
        self._last_capture_observation_tick = -1
        self._capture_stop: str | None = None

    @property
    def capture_stop_reason(self):
        return self._capture_stop

    @property
    def dedup_count(self):
        return len(self._seen)

    @property
    def capture_call_count(self):
        return self._calls

    def _stop(self, reason, **unused):
        if self._capture_stop is None:
            self._capture_stop = reason
        return self._capture_stop

    def close_capture(self):
        """Irreversibly close capture; no loss of still-retained historical facts."""
        return self._stop('capture_closed')

    def _prune(self, tick):
        self._retention.prune(tick)
        keep = {t.execution_occurrence_id for t in self._retention.snapshot()}
        self._provenance = {k: v for k, v in self._provenance.items() if k in keep}
        self._tick = tick

    def capture(self, transition: RecentCausalTransition) -> FactualCaptureResult:
        """Validate live original source first; historical readout cannot re-admit."""
        if not self._authorized:
            return FactualCaptureResult('capture_disabled')
        if self._capture_stop is not None:
            return FactualCaptureResult(self._capture_stop)
        if self._calls >= self.limits.capture_calls:
            return FactualCaptureResult(self._stop('stopped_capture_budget'))
        self._calls += 1
        session = self._session_ref()
        if session is None:
            return FactualCaptureResult(self._stop('source_unavailable'))
        from clc.runtime.heart import HeartState
        if session.heart.state is HeartState.STOPPED:
            return FactualCaptureResult(self._stop('source_closed'))
        status = self._payload_status(transition)
        if status is not None:
            return FactualCaptureResult(status)
        binding = self._binding(transition, session)
        if isinstance(binding, str):
            return FactualCaptureResult(binding)
        execution = next(r.execution for r in session.records if r.tick == transition.action_tick)
        exploratory = self._exploratory_binding(execution, transition, session)
        if isinstance(exploratory, str):
            return FactualCaptureResult(exploratory)
        occurrence = transition.execution_occurrence_id
        content = _digest(transition)
        previous = self._seen.get(occurrence)
        if previous is not None:
            if previous != content:
                return FactualCaptureResult(self._stop('stopped_occurrence_conflict'), occurrence)
            return FactualCaptureResult('duplicate', occurrence)
        if len(self._seen) >= self.limits.dedup_entries:
            return FactualCaptureResult(self._stop('stopped_dedup_budget'), occurrence)
        # Same boundary as native remember/prune: latest completed pulse, not
        # the next Heart tick after physical advancement has already returned.
        tick = session.records[-1].tick
        if tick < self._tick or transition.observation_tick < self._last_capture_observation_tick:
            return FactualCaptureResult('nonchronological_transition', occurrence)
        evidence = ExperienceEvidenceFactory.build(transition)
        projection = ExecutionProvenance(
            execution.status, execution.source_experience_id, occurrence,
            transition.action_frame.frame_id, transition.action_tick,
            execution.actuator_signal.signal_id, execution.actuator_signal.source_frame_ref,
            execution.pending_transition.transition_id,
            execution.target_core.source_proposal_id if execution.target_core is not None else None,
            execution.target_core.created_at_world if execution.target_core is not None else None,
        )
        envelope = AcquisitionEnvelope(
            self._session_id, self._source_id, occurrence, transition.transition_id,
            transition.before_sensory_window.window_id, transition.action_frame.frame_id,
            transition.after_sensory_window.window_id, tuple(e.delivery_event_id for e in binding),
            transition.action_tick, transition.observation_tick, content, evidence.evidence_id,
            evidence, transition, projection, binding, exploratory,
        )
        self._retention.remember(transition, current_tick=tick)
        self._seen[occurrence] = content
        self._last_capture_observation_tick = transition.observation_tick
        self._provenance[occurrence] = envelope
        self._prune(tick)
        return FactualCaptureResult('captured_fact', occurrence)

    def _current_observation(
        self, owner: BoundedNativeAcquisition, transition: RecentCausalTransition,
    ) -> tuple[AcquisitionEnvelope, int] | str:
        """Borrow an original captured and admitted fact at a serialized boundary."""
        from clc.runtime.heart import HeartState

        session = self._session_ref()
        if (session is None or owner._session_ref() is not session
                or (owner._session_id, owner._source_id) != (self._session_id, self._source_id)):
            return 'source_mismatch'
        if (not self._authorized or self._capture_stop is not None
                or session.heart.state not in (HeartState.RUNNING, HeartState.PAUSED)
                or session._inside_pulse or session.delivery._closed):
            return 'source_closed'
        if not owner._live() or owner.state != 'admitting':
            return 'owner_inactive'
        if (status := self._payload_status(transition)) is not None:
            return status
        binding = self._binding(transition, session)
        if isinstance(binding, str):
            return binding
        tick = session.records[-1].tick
        occurrence = transition.execution_occurrence_id
        row = self._provenance.get(occurrence)
        admitted = owner._envelopes.get(occurrence)
        if (tick < self._tick or tick - transition.observation_tick > self.limits.max_age_ticks
                or not any(item is transition for item in self._retention.snapshot())
                or type(row) is not AcquisitionEnvelope or type(admitted) is not AcquisitionEnvelope
                or row.transition is not transition or admitted.transition is not transition
                or row != admitted or self._seen.get(occurrence) != row.evidence_digest
                or len(row.sensor_events) != len(binding)
                or any(captured is not original for captured, original in zip(row.sensor_events, binding))):
            return 'missing_original_envelope'
        return row, tick

    def readout(self, *, current_tick: int) -> HistoricalFactualReadout:
        """Monotonic bounded historical read; never reopens the source lifecycle."""
        if not _integers_fit(current_tick) or current_tick is None:
            raise ValueError('bounded nonnegative retention tick required')
        session = self._session_ref()
        if session is not None and current_tick > session.heart.tick:
            raise ValueError('readout cannot advance beyond live source time')
        self._prune(current_tick)
        return HistoricalFactualReadout(
            tuple(self._provenance[t.execution_occurrence_id] for t in self._retention.snapshot()),
            current_tick,
        )
