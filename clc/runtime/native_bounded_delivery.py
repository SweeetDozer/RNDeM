"""Session-local bounded delivery for B2; no cognitive or persistence authority.

The sole native consumer is fed by this owner's direct world.snapshot() producer.
Caller-supplied source names never authenticate evidence for a pending execution.
All calls are serialized. Producer callbacks must themselves return in bounded time.
"""
from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from enum import Enum
from functools import partial
import time
from typing import Callable
from uuid import uuid4
from weakref import ReferenceType, ref

from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionResult
from clc.actuation.synthetic_exploration import ExploratoryIntent, SyntheticExplorationPolicy
from clc.patterns import NFPFrame
from clc.runtime.heart import HeartState
from clc.runtime.native_heart_session import NativeHeartComponents, NativeHeartSession, NativeHeartTick
from clc.patterns import NFPWindow
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer


class Port(str, Enum):
    SENSORY = 'sensory'
    CONSEQUENCE = 'execution_consequence'
    CONTROL = 'diagnostics_control'


class FactualExecutionPolicyError(ValueError):
    """Recorded policy provenance is invalid or ambiguous."""


class Control(str, Enum):
    TICK = 'tick'
    PAUSE = 'pause'
    STOP = 'stop'
    OVERLOAD = 'overload'
    DELIVERY_FAILURE = 'delivery_failure'


@dataclass(frozen=True)
class DeliveryLimits:
    sensory_capacity: int = 8
    control_capacity: int = 4
    dispatch_budget: int = 8
    journal_capacity: int = 32
    max_values: int = 4096

    def __post_init__(self):
        for name, value in vars(self).items():
            if type(value) is not int or value < 1:
                raise ValueError(f'{name} must be a positive integer')
        # One control plus one protected observation must fit every dispatch.
        if self.dispatch_budget < 2:
            raise ValueError('dispatch_budget must reserve control + visual slots')


@dataclass(frozen=True)
class DeliveryEvent:
    session_id: str
    source_id: str
    stream_id: str
    delivery_event_id: str
    port: Port
    source_sequence: int | None
    source_timestamp: float | None
    admission_tick: int
    admission_order: int
    native_refs: tuple[str, ...]
    execution_occurrence_id: str | None
    payload: VisualFieldSnapshot | NFPFrame | Control


@dataclass(frozen=True)
class DeliveryResult:
    event: DeliveryEvent | None
    status: str


@dataclass(frozen=True)
class DeliveryTrace:
    event: DeliveryEvent | None
    stage: str
    detail: str = ''


class BoundedNativeDelivery:
    """Three explicit ports, with a single private authoritative visual slot.

    accept() is the optional producer port, open only inside the Heart sensor
    callback. dispatch() delivers optional payloads to a bounded observer journal.
    The owner alone can supply the reserved visual slot. There is no ACTION port,
    caller-provided critical bit, ID registry, retry or persistence mechanism.
    """

    VISUAL_SOURCE = 'owned-synthetic-world'
    VISUAL_STREAM = 'visual'

    def __init__(self, session_id: str, limits: DeliveryLimits):
        self.session_id = session_id
        self.limits = limits
        self.journal: deque[DeliveryTrace] = deque(maxlen=limits.journal_capacity)
        self.counts: Counter[str] = Counter()
        self._sensory: deque[DeliveryEvent] = deque()
        self._control: deque[DeliveryEvent] = deque()
        self._visual: DeliveryEvent | None = None
        self._tick: int | None = None
        self._order = 0
        self._closed = False

    @property
    def depths(self) -> tuple[int, int, int]:
        return len(self._sensory), len(self._control), int(self._visual is not None)

    def _trace(self, event: DeliveryEvent | None, stage: str, detail: str = ''):
        self.counts[stage] += 1
        self.journal.append(DeliveryTrace(event, stage, detail))

    def _begin(self, tick: int):
        if self._closed or self._tick is not None:
            raise RuntimeError('delivery lifecycle is closed or reentrant')
        self._tick = tick

    def _end(self):
        self._tick = None

    def _event(self, source: str, stream: str, port: Port, payload,
               sequence=None, timestamp=None, occurrence=None) -> DeliveryEvent:
        if self._tick is None:
            raise RuntimeError('admission requires an open Heart tick')
        self._order += 1
        refs = ()
        if isinstance(payload, VisualFieldSnapshot):
            refs = (f'sensor_snapshot:{payload.snapshot_id:06d}',)
        elif isinstance(payload, NFPFrame):
            refs = (payload.frame_id, payload.provenance_ref) if payload.provenance_ref else (payload.frame_id,)
        return DeliveryEvent(self.session_id, source, stream, str(uuid4()), port,
                             sequence, timestamp, self._tick, self._order, refs,
                             occurrence, payload)

    def accept(self, payload: VisualFieldSnapshot | NFPFrame | Control, *,
               source_id: str, stream_id: str, source_sequence: int | None = None,
               source_timestamp: float | None = None) -> DeliveryResult:
        """Optional delivery only; naming the owned producer cannot grant access."""
        if self._closed or self._tick is None:
            self._trace(None, 'rejected', 'port_not_open')
            return DeliveryResult(None, 'port_not_open')
        if any(not isinstance(x, str) or not x.strip() or len(x) > 128
               for x in (source_id, stream_id)):
            raise ValueError('source/stream must be nonempty strings of at most 128 characters')
        if source_sequence is not None and (type(source_sequence) is not int or source_sequence < 0):
            raise ValueError('sequence must be a nonnegative integer')
        if source_timestamp is not None:
            import math
            if type(source_timestamp) not in (int, float) or not math.isfinite(source_timestamp):
                raise ValueError('timestamp must be finite')
        if not isinstance(payload, (VisualFieldSnapshot, NFPFrame, Control)):
            raise TypeError('only snapshot, NFPFrame or typed control is supported')
        if isinstance(payload, (VisualFieldSnapshot, NFPFrame)):
            if len(payload.values) > self.limits.max_values:
                self._trace(None, 'rejected', 'payload_limit')
                return DeliveryResult(None, 'payload_limit')
            if isinstance(payload, NFPFrame) and any(len(x) > 256 for x in (payload.frame_id, payload.provenance_ref or '')):
                raise ValueError('native references exceed delivery limit')
        if source_id == self.VISUAL_SOURCE:
            self._trace(None, 'rejected', 'reserved_source')
            return DeliveryResult(None, 'reserved_source')
        port = Port.CONTROL if isinstance(payload, Control) else Port.SENSORY
        other_queue = self._sensory if port is Port.CONTROL else self._control
        if any(e.source_id == source_id and e.stream_id == stream_id for e in other_queue):
            self._trace(None, 'rejected', 'stream_port_conflict')
            return DeliveryResult(None, 'stream_port_conflict')
        event = self._event(source_id, stream_id, port, payload, source_sequence, source_timestamp)
        queue = self._control if port is Port.CONTROL else self._sensory
        capacity = self.limits.control_capacity if port is Port.CONTROL else self.limits.sensory_capacity
        if len(queue) >= capacity:
            self._trace(event, 'rejected', 'overflow')
            return DeliveryResult(event, 'overflow')
        queue.append(event)
        self._trace(event, 'accepted')
        return DeliveryResult(event, 'accepted')

    def _reserve_visual(self, snapshot: VisualFieldSnapshot, pending) -> DeliveryResult:
        """Called only with an actual sample of this owner's execution world."""
        port = Port.CONSEQUENCE if pending is not None else Port.SENSORY
        event = self._event(self.VISUAL_SOURCE, self.VISUAL_STREAM, port, snapshot,
                            sequence=snapshot.snapshot_id,
                            occurrence=pending.execution_occurrence_id if pending is not None else None)
        if self._visual is not None or len(snapshot.values) > self.limits.max_values:
            self._trace(event, 'required_failure', 'protected_slot_or_payload_limit')
            return DeliveryResult(event, 'required_delivery_failed')
        self._visual = event
        self._trace(event, 'accepted')
        return DeliveryResult(event, 'accepted')

    def _dispatch(self, owner: NativeHeartSession) -> DeliveryEvent | None:
        budget = self.limits.dispatch_budget
        if self._control:
            event = self._control.popleft()
            self._trace(event, 'delivered', 'lifecycle_consumer')
            if event.payload is Control.STOP:
                owner.stop()
            elif event.payload is Control.PAUSE:
                owner.pause()
            budget -= 1
        visual = self._visual
        self._visual = None
        if visual is not None:
            pending = owner.components.context_manager.pending_causal_transition
            # A routing string never supplies this binding: the producer is the
            # exact same owned world used by coordinator, sampled after open(T).
            valid = visual.payload.active_tick == self._tick
            if pending is not None:
                valid = valid and (visual.execution_occurrence_id == pending.execution_occurrence_id
                                   and self._tick == pending.expected_observation_tick)
            if not valid:
                self._trace(visual, 'required_failure', 'tick_or_pending_binding')
                owner.stop()
                visual = None
            else:
                self._trace(visual, 'delivered', 'native_visual_consumer')
            budget -= 1
        while budget and self._sensory:
            self._trace(self._sensory.popleft(), 'delivered', 'observer_only')
            budget -= 1
        return visual

    def close(self):
        for queue in (self._sensory, self._control):
            while queue:
                self._trace(queue.popleft(), 'cancelled', 'terminal_stop')
        if self._visual is not None:
            self._trace(self._visual, 'cancelled', 'terminal_stop')
            self._visual = None
        self._closed = True


@dataclass(frozen=True)
class _BootstrapRetirement:
    owner_session: ReferenceType
    session_id: str
    occurrence_id: str
    policy: ReferenceType
    execution: ReferenceType
    diagnostic: ReferenceType
    settlement: ReferenceType
    consequence: ReferenceType


class NativeDeliverySession(NativeHeartSession):
    """B2 adapter: direct owned-world sampling, optional observer/control ingress.

    No external payload can become native present. The fixed producer/consumer
    binding is established by exclusive ownership of components.world, rather than
    inferred from mutable event metadata. Sampling may be disabled for a tick;
    no substitute observation is manufactured. B2's finite max_ticks bounds its
    existing records, snapshot IDs and unresolved-occurrence bookkeeping.
    """

    def __init__(self, components: NativeHeartComponents, *, max_ticks: int,
                 limits: DeliveryLimits = DeliveryLimits(),
                 ingress: Callable[[int, BoundedNativeDelivery], None] | None = None,
                 sample_enabled: Callable[[int], bool] | None = None,
                 initial_tick: int = 0, exploration_config=None,
                 exploration_authorization=None, exploration_body_port=None,
                 fulfillment_owner=None, fulfillment_staging=False, fulfillment_occurrences=1,
                 target_validation_issuer=None):
        if target_validation_issuer is not None and type(target_validation_issuer) is not object:
            raise TypeError('independent target issuer capability required')
        if type(fulfillment_occurrences) is not int or fulfillment_occurrences not in (1, 2):
            raise ValueError('one or two bounded fulfillment occurrences required')
        if fulfillment_occurrences == 2 and (not fulfillment_staging or max_ticks < 4 or limits.journal_capacity < 16):
            raise ValueError('continuation requires explicit staging, four ticks and sixteen journal slots')
        if type(fulfillment_staging) is not bool:
            raise TypeError('explicit staging boolean required')
        if fulfillment_staging and (fulfillment_owner is not None or exploration_config is not None
                                    or exploration_authorization is not None or exploration_body_port is not None):
            raise ValueError('staging starts without fulfillment or bootstrap authority')
        if components.context_manager.pending_causal_transition is not None:
            raise ValueError('cannot bind an execution started outside this delivery session')
        if (fulfillment_owner is not None or fulfillment_staging) and (ingress is not None or limits.journal_capacity < 8):
            raise ValueError('fulfillment requires exclusive ingress and eight journal slots')
        super().__init__(components, max_ticks=max_ticks, initial_tick=initial_tick,
                         sensor=self._sample_and_dispatch,
                         exploration_config=exploration_config,
                         exploration_authorization=exploration_authorization,
                         exploration_body_port=exploration_body_port,
                         fulfillment_owner=fulfillment_owner)
        self.delivery = BoundedNativeDelivery(self.session_id, limits)
        self._bootstrap_policy = (self.exploration
                                  if type(self.exploration) is SyntheticExplorationPolicy else None)
        self._latest_bootstrap_execution: ReferenceType | None = None
        self._bootstrap_retirement: _BootstrapRetirement | None = None
        self.ingress = ingress
        self.sample_enabled = sample_enabled
        self._delivered_visual: DeliveryEvent | None = None
        self._fulfillment_observing = False
        self.fulfillment_provenance = None
        self._fulfillment_staging = fulfillment_staging
        self._staged_request = None
        self._staged_request_registered_at = None
        self._trusted_staged_assessment = None
        self._staged_energy_source = None
        self._staged_energy_state = None
        self._operational_grant_owner = None
        self._staged_event = None
        self._fulfillment_occurrences = fulfillment_occurrences
        self._completed_fulfillment = ()
        self._retired_fulfillment_policy = None
        self._continuation_acquisition = None
        self._target_validation = None
        if target_validation_issuer is not None:
            from clc.runtime.protected_target_handoff import ProtectedTargetAdmission
            self._target_validation = ProtectedTargetAdmission(self, target_validation_issuer)

    @property
    def target_validation(self):
        """Independently provisioned admission boundary in the validation domain."""
        target = self._target_validation
        return target if target is not None and target._session() is self else None

    def factual_execution_policy(self, execution):
        """Resolve a recorded occurrence in its owning policy, including retired policies."""
        if (type(execution) is not NFPRememberedActionExecutionResult
                or type(execution.execution_occurrence_id) is not str):
            return None
        occurrence = execution.execution_occurrence_id
        records = [row for row in self.records if row.execution is not None
                   and row.execution.execution_occurrence_id == occurrence]
        if len(records) != 1 or records[0].execution is not execution:
            return None

        active = self.fulfillment_owner._policy if self.fulfillment_owner is not None else None
        policies = (self._bootstrap_policy, self._retired_fulfillment_policy,
                    active)
        matches = []
        for policy in policies:
            if policy is None or policy.session_id != self.session_id:
                continue
            diagnostics = policy.diagnostics
            if type(diagnostics) is not tuple or len(diagnostics) > 64:
                raise FactualExecutionPolicyError('factual execution policy diagnostics unavailable')
            matches.extend((policy, entry) for entry in diagnostics
                           if isinstance(entry.intent, ExploratoryIntent)
                           and type(entry.intent.session_id) is str and entry.intent.session_id == self.session_id
                           and entry.execution_occurrence_id == occurrence)
        if len(matches) > 1:
            raise FactualExecutionPolicyError('ambiguous factual execution policy')
        if not matches:
            return None
        policy, diagnostic = matches[0]
        if execution.exploratory_intent is not None and diagnostic.intent is not execution.exploratory_intent:
            return None
        if policy is self._bootstrap_policy:
            authorization = policy._installed_authorization
            if authorization is None or policy.authorization is not authorization:
                raise FactualExecutionPolicyError('original bootstrap authorization unavailable')
            retired = authorization._retirement
            if retired is not None and retired.session_id == self.session_id and retired.occurrence_id == occurrence:
                if (retired.policy() is not policy or retired.execution() is not execution
                        or retired.diagnostic() is not diagnostic):
                    raise FactualExecutionPolicyError('original retired bootstrap policy provenance unavailable')
        return policy

    def _retired_bootstrap_origin_matches(self, transition, execution, record, event):
        policy = self._bootstrap_policy
        authorization = policy._installed_authorization if policy is not None else None
        retired = authorization._retirement if authorization is not None else None
        if (retired is None or retired.session_id != self.session_id
                or retired.occurrence_id != transition.execution_occurrence_id):
            return True
        return (retired.execution() is execution and retired.settlement() is record
                and retired.consequence() is event)

    def retire_bootstrap_exploration(self, *, session_id, owner, pause_identity, authorization, execution):
        """Retire one settled bootstrap phase at the same owner's live pause.

        The caller supplies identity, while native records prove execution and
        resolution. All operations use the existing serialized owner contract.
        """
        from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionStatus as Status
        from clc.experience.bounded_native_acquisition import BoundedNativeFactualHandoff

        policy = self._bootstrap_policy
        manager = self.components.context_manager
        if (type(session_id) is not str or session_id != self.session_id
                or self.delivery.session_id != self.session_id
                or owner is not self.components.world or owner is not self.time_adapter.world
                or policy is None or self.exploration is not policy or policy.session_id != self.session_id
                or authorization is None or authorization is not policy._installed_authorization
                or authorization is not policy.authorization):
            raise ValueError('bootstrap retirement scope mismatch')
        if authorization.retired:
            raise ValueError('bootstrap authorization already retired')
        if (self.heart.state is not HeartState.PAUSED or pause_identity is None
                or self.heart.pause_identity is not pause_identity or self.heart._inside_step
                or self.heart._boundary_request is not None or self._inside_pulse or self._in_flight
                or self._fulfillment_observing or self.fulfillment_owner is not None
                or self._fulfillment_staging or self._staged_observation is not None
                or self._unresolved or manager.pending_causal_transition is not None
                or manager.current_action_frame is not None
                or self.time_adapter.blocked or self.time_adapter._open_tick is not None
                or owner.current_tick != self.heart.tick or self.delivery._closed
                or self.delivery._tick is not None or any(self.delivery.depths)
                or not self.records or not policy._settled_for_retirement(owner)):
            raise ValueError('settled bootstrap retirement boundary unavailable')

        settlement = self.records[-1]
        transition = settlement.recent
        if (transition is None or settlement.tick + 1 != self.heart.tick
                or settlement.advancement != 'idle' or settlement.execution is not None
                or settlement.expired is not None
                or manager.current_external_sensory_window is not settlement.observation):
            raise ValueError('original bootstrap consequence has not settled')
        if (execution is None or self._latest_bootstrap_execution is None
                or self._latest_bootstrap_execution() is not execution
                or self.factual_execution_policy(execution) is not policy):
            raise ValueError('original bootstrap execution unavailable')
        receipt = policy.execution_receipt
        intent = execution.exploratory_intent
        if (intent is None or receipt is None or receipt.intent_id != intent.intent_id
                or receipt.execution_occurrence_id != transition.execution_occurrence_id
                or execution.execution_occurrence_id != transition.execution_occurrence_id
                or not (receipt.guard_passed and receipt.apply_entry and receipt.apply_returned
                        and receipt.pending_registered and execution.guard_passed)
                or receipt.result_status != Status.ACTION_EXECUTED_OBSERVATION_PENDING.value):
            raise ValueError('bootstrap apply is unconfirmed')

        validation = BoundedNativeFactualHandoff(self)
        status = validation._payload_status(transition)
        if status is not None:
            raise ValueError(status)
        events = validation._binding(transition, self)
        if isinstance(events, str):
            raise ValueError(events)
        consequence = events[1]
        if (consequence is not self._delivered_visual
                or not any(trace.stage == 'causal_observed' and trace.event is consequence
                           and trace.detail == transition.transition_id for trace in self.delivery.journal)):
            raise ValueError('original bootstrap consequence delivery unavailable')
        provenance = validation._exploratory_binding(execution, transition, self)
        if isinstance(provenance, str):
            raise ValueError(provenance)
        diagnostic = next(entry for entry in policy.diagnostics if entry.intent is intent)
        retirement = _BootstrapRetirement(ref(self), self.session_id, transition.execution_occurrence_id,
                                          ref(policy), ref(execution), ref(diagnostic),
                                          ref(settlement), ref(consequence))
        authorization._retire(retirement)
        self._bootstrap_retirement = retirement
        return transition.execution_occurrence_id

    def advisory_exploration_eligible(self) -> bool:
        """Whether exploration ownership permits an advisory-only assessment.

        A retired phase still needs its original live-owner factual proof.
        This predicate creates no stage, samples no input and grants no authority.
        """
        policy = self._bootstrap_policy
        retired = self._bootstrap_retirement
        if policy is None:
            return self.exploration is None and retired is None
        authorization = policy._installed_authorization
        if (type(retired) is not _BootstrapRetirement or retired.owner_session() is not self
                or self.exploration is not policy
                or authorization is None or policy.authorization is not authorization
                or authorization._retirement is not retired or retired.policy() is not policy
                or retired.session_id != self.session_id or policy.session_id != self.session_id
                or self.delivery.session_id != self.session_id):
            return False

        manager = self.components.context_manager
        world = self.components.world
        if (world is not policy._world_ref() or world is not self.time_adapter.world
                or self.heart.pause_identity is None or world.current_tick != self.heart.tick
                or self.heart._inside_step or self.heart._boundary_request is not None
                or self._inside_pulse or self._in_flight or self._unresolved
                or manager.pending_causal_transition is not None or manager.current_action_frame is not None
                or self.time_adapter.blocked or self.time_adapter._open_tick is not None
                or self.delivery._closed or self.delivery._tick is not None or any(self.delivery.depths)
                or self.fulfillment_owner is not None or self._fulfillment_staging or self._fulfillment_observing
                or self.fulfillment_provenance is not None or self._completed_fulfillment
                or self._staged_observation is not None or self._staged_event is not None
                or self._staged_request is not None or self._operational_grant_owner is not None
                or policy._awaiting is not None or policy._blocked
                or policy.diagnostic_recovery_failed or policy.diagnostic_projection_failed):
            return False

        settlement = retired.settlement()
        execution = retired.execution()
        consequence = retired.consequence()
        if (settlement is None or settlement.recent is None or execution is None or consequence is None
                or settlement.tick >= self.heart.tick or settlement.recent.execution_occurrence_id != retired.occurrence_id
                or self._latest_bootstrap_execution is None or self._latest_bootstrap_execution() is not execution
                or not any(trace.stage == 'causal_observed' and trace.event is consequence
                           and trace.detail == settlement.recent.transition_id for trace in self.delivery.journal)):
            return False

        from clc.experience.bounded_native_acquisition import BoundedNativeFactualHandoff
        validation = BoundedNativeFactualHandoff(self)
        transition = settlement.recent
        if validation._payload_status(transition) is not None:
            return False
        events = validation._binding(transition, self)
        if isinstance(events, str) or events[1] is not consequence:
            return False
        provenance = validation._exploratory_binding(execution, transition, self)
        return provenance is not None and not isinstance(provenance, str)

    def stage_fulfillment_continuation(self, acquisition, handoff):
        """One explicit same-session continuation, with no action or time advance.

        The latest genuine T+1 is already the current observation. Reuse its
        identity, not a sampled/relabelled copy. Caller must first admit/capture
        that fact and release the consumed attempt's resource. New assessment,
        request, grant and lease are independent subsequent boundaries.
        """
        import weakref
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition, BoundedNativeFactualHandoff
        owner, provenance = self.fulfillment_owner, self.fulfillment_provenance
        manager = self.components.context_manager
        if (self._fulfillment_occurrences != 2 or self._completed_fulfillment
                or self.heart.state is not HeartState.PAUSED or provenance is None
                or self._inside_pulse or self._in_flight or self._fulfillment_observing
                or self._unresolved or self.time_adapter.blocked or self.delivery._closed
                or manager.pending_causal_transition is not None
                or self.components.world.current_tick != self.heart.tick
                or owner is None or not owner.terminal or not owner.spent
                or owner.attempts != 1 or owner.confirmed_occurrences != 1
                or owner.outcome != 'confirmed_pending' or owner.lease or owner._lease is not None
                or not owner._lease_released
                or type(acquisition) is not BoundedNativeAcquisition
                or acquisition._session_ref() is not self or not acquisition._live()
                or acquisition.state != 'admitting' or len(acquisition.envelopes) != 1
                or self.heart.max_ticks - len(self.records) < 2
                or type(handoff) is not BoundedNativeFactualHandoff or handoff._session_ref() is not self
                or handoff.capture_stop_reason is not None or not self.records):
            raise ValueError('settled same-owner continuation boundary unavailable')
        record = self.records[-1]
        transition = record.recent
        if (transition is None or transition.execution_occurrence_id != provenance.occurrence_id
                or record.tick != self.heart.tick or record.execution is not None
                or manager.current_external_sensory_window is not record.observation
                or not any(e.transition is transition for e in acquisition.envelopes)
                or not any(e.transition is transition for e in handoff.readout(current_tick=self.heart.tick).observations)
                or isinstance(acquisition._binding(transition, self), str)):
            raise ValueError('current factual admission required for continuation')
        execution = next((r.execution for r in self.records if r.tick == transition.action_tick), None)
        if execution is None or isinstance(acquisition._exploratory_binding(execution, transition, self), str):
            raise ValueError('original fulfillment policy provenance unavailable')
        events = [j.event for j in self.delivery.journal if j.stage == 'native_admitted'
                  and j.detail == record.observation.window_id and j.event is not None]
        if len(events) != 1 or events[0].delivery_event_id != provenance.delivery_event_id:
            raise ValueError('current consequence provenance unavailable')
        self._completed_fulfillment = (provenance,)
        self._retired_fulfillment_policy = self.exploration
        self._continuation_acquisition = weakref.ref(acquisition)
        self.fulfillment_owner = None
        self.exploration = None
        self.fulfillment_provenance = None
        self._operational_grant_owner = None
        self._staged_request = None
        self._staged_request_registered_at = None
        self._trusted_staged_assessment = None
        self._staged_observation = record.observation
        self._staged_event = events[0]
        self._fulfillment_staging = True
        return record.observation

    def stage_fulfillment_observation(self):
        """Admit one owned observation without a pulse, action or world advance.

        The returned window is sensory data only; it grants no authority and
        does not establish an epistemic request or its evidence provenance.
        """
        manager = self.components.context_manager
        tick = self.heart.tick
        if (not self._fulfillment_staging or self.heart.state is not HeartState.READY
                or self._staged_observation is not None or self._staged_event is not None
                or self.records or self._inside_pulse or self._in_flight or self._unresolved
                or manager.current_external_sensory_window is not None
                or manager.pending_causal_transition is not None
                or self.components.world.current_tick != tick or self.heart.max_ticks < 2):
            raise ValueError('fulfillment staging boundary unavailable')
        self.start()
        try:
            self._delivered_visual = None
            snapshot = self._sample_and_dispatch(tick)
            event = self._delivered_visual
            if (not self.heart.admission_open or snapshot is None or event is None
                    or event.port is not Port.SENSORY or snapshot.active_tick != tick
                    or snapshot.snapshot_id in self._seen_snapshots
                    or self.components.world.current_tick != tick):
                raise RuntimeError('staged_observation_unavailable')
            frame = VisualFieldTransducer().transduce(snapshot, frame_id=f'{self.session_id}:visual:{tick}')
            window = NFPWindow(f'{self.session_id}:window:{tick}', (frame,))
            if manager.observe_external_sensory_window(window) is not None:
                raise RuntimeError('staging_cannot_complete_pending')
            self._seen_snapshots.add(snapshot.snapshot_id)
            self.delivery._trace(event, 'native_admitted', window.window_id)
            self._staged_observation = window
            self._staged_event = event
            self.heart.pause()
            return window
        except BaseException:
            self.time_adapter.block()
            self.heart.stop('fulfillment_staging_failed; no_retry')
            raise

    def staged_request_provenance(self):
        """Identity to bind an externally assessed request to this exact stage."""
        if self._staged_observation is None or self._staged_event is None:
            raise ValueError('no staged observation')
        return f'staged:{self.session_id}:{self._staged_observation.window_id}:{self.heart.tick}'

    def register_staged_request(self, request):
        """Register, without authorizing, the exact externally assessed request.

        Assessment and source-certificate truth are the trusted external
        experiment owner's responsibility, not validated by this method.
        """
        from clc.actuation.epistemic_fulfillment import EpistemicRequest
        if type(request) is not EpistemicRequest:
            raise ValueError('staged request invalid')
        self._register_staged_request(request)

    def _staged_request_applicable(self, request):
        window = self._staged_observation
        return (self._fulfillment_staging and self.heart.state is HeartState.PAUSED
                and window is not None and self._staged_event is not None
                and request.provenance == self.staged_request_provenance()
                and request.context_values == window.frames[0].values
                and window.end_tick == self.heart.tick
                and self._staged_event.admission_tick == self.heart.tick
                and self.components.context_manager.current_external_sensory_window is window
                and self.components.world.current_tick == self.heart.tick
                and self.components.context_manager.pending_causal_transition is None
                and not self._unresolved)

    def _register_staged_request(self, request):
        if (self._staged_request is not None or not self._staged_request_applicable(request)
                or time.monotonic() >= request.expires_at):
            raise ValueError('staged request invalid')
        self._staged_request = request
        self._staged_request_registered_at = time.monotonic()

    def register_staged_energy_request(self, assessment, target, relationships, *,
                                       alternative_class_complete=False, observations=(),
                                       fixture_qualification=None):
        """Assess live inputs and register a material need in the existing stage slot."""
        from clc.thought.current_stage_energy_assessment import CurrentStageEnergyAssessment, MaterialEnergyRequest
        if type(assessment) is not CurrentStageEnergyAssessment or assessment._session is not self:
            raise ValueError('owned current-stage ENERGY assessment required')
        existing = self._staged_request
        if existing is not None and self.staged_energy_request_status(existing) != 'registered':
            raise ValueError('stage already has a request')
        project = partial(assessment.assess, target, relationships,
                          alternative_class_complete=alternative_class_complete,
                          observations=observations, fixture_qualification=fixture_qualification)
        source = project()
        result = source.assessment
        requirement = result.information_requirement
        if (source.regulation.status != 'active' or result.knowledge != 'conflicting'
                or result.task_assessment != 'material_uncertainty' or requirement is None):
            return None
        if existing is not None:
            if self.staged_energy_request_status(existing) == 'registered' and source == existing.source:
                return existing
            raise ValueError('stage already has a different request')
        request = MaterialEnergyRequest(str(uuid4()), time.monotonic() + 30., source)
        self._register_staged_request(request)
        self._staged_energy_source = project
        self._staged_energy_state = 'registered'
        return request

    def staged_energy_request_status(self, request):
        """Read the tracked disposition, revalidating a live request's sources."""
        state = self._staged_energy_state
        if request is None or request is not self._staged_request:
            return None
        if state != 'registered':
            return state
        if time.monotonic() >= request.expires_at:
            return self._end_staged_energy_request('expired')
        if not self._staged_request_applicable(request):
            return self._end_staged_energy_request('invalidated')
        try:
            current = self._staged_energy_source()
        except (ValueError, TypeError, OSError):
            return self._end_staged_energy_request('invalidated')
        if time.monotonic() >= request.expires_at:
            return self._end_staged_energy_request('expired')
        if (current.delivery is not request.source.delivery
                or current.regulation.event is not request.source.regulation.event
                or current != request.source or not self._staged_request_applicable(request)):
            return self._end_staged_energy_request('invalidated')
        return state

    def _end_staged_energy_request(self, state):
        # Keep the exact registered identity in the bounded stage slot.
        self._staged_energy_source = None
        self._staged_energy_state = state
        return state

    def cancel_staged_energy_request(self, request):
        """Cancel the exact tracked registration without making its slot reusable."""
        if self.staged_energy_request_status(request) != 'registered':
            return False
        self._end_staged_energy_request('cancelled')
        return True

    def invalidate_staged_energy_task(self, task_id):
        """End applicability when the session owner ends the declared task."""
        request = self._staged_request
        if request is None or request.task_id != task_id or self.staged_energy_request_status(request) != 'registered':
            return False
        self._end_staged_energy_request('invalidated')
        return True

    def _register_trusted_staged_request(self, assessment, request):
        """Register only the exact result of an owned assessment, never metadata."""
        from clc.experience.trusted_staged_assessment import TrustedStagedAssessment
        if (type(assessment) is not TrustedStagedAssessment
                or not assessment._valid_for(self, request, registering=True)):
            raise ValueError('trusted assessment binding invalid')
        self.register_staged_request(request)
        self._trusted_staged_assessment = assessment

    def is_trusted_staged_request(self, request):
        """Revalidate exact origin and current applicability; confers no authority."""
        from clc.experience.trusted_staged_assessment import TrustedStagedAssessment
        assessment = self._trusted_staged_assessment
        return (type(assessment) is TrustedStagedAssessment
                and self._staged_request is request
                and assessment._valid_for(self, request, registering=False))

    def attach_staged_fulfillment(self, owner, *, body_port=None):
        """Attach one later grant for the exact registered request; no action."""
        import time
        from clc.actuation.epistemic_fulfillment import ExperimentalFulfillmentOwner, FulfillmentPolicy
        window = self._staged_observation
        if (not self._fulfillment_staging or self.heart.state is not HeartState.PAUSED
                or self.fulfillment_owner is not None or window is None or self._staged_request is None
                or type(owner) is not ExperimentalFulfillmentOwner or owner.grant is None
                or owner.grant.request is not self._staged_request or owner._policy is not None
                or owner._issued_at is None or owner._issued_at < self._staged_request_registered_at
                or owner.cancelled or owner.terminal or owner.spent or not owner.lease or owner._lease is None
                or (self._completed_fulfillment and
                    not self.is_trusted_staged_request(owner.grant.request))
                or time.monotonic() >= owner.grant.request.expires_at
                or owner.assessment is None or owner.assessment is not owner._issued_assessment
                or owner.assessment.grant is not owner.grant
                or owner.assessment.session_id != self.session_id
                or owner.assessment.tick != self.heart.tick
                or owner.assessment.context_values != window.frames[0].values
                or time.monotonic() >= owner.assessment.expires_at
                or not all(x is True for x in (owner.assessment.relevant, owner.assessment.applicable,
                                                owner.assessment.protective, owner.assessment.operational,
                                                owner.relevant, owner.applicable, owner.protective, owner.operational))
                or window.end_tick != self.heart.tick
                or self._staged_event is None or self._staged_event.admission_tick != self.heart.tick
                or self.components.world.current_tick != self.heart.tick
                or self.components.context_manager.current_external_sensory_window is not window
                or self.components.context_manager.pending_causal_transition is not None or self._unresolved):
            raise ValueError('staged fulfillment attachment denied')
        policy = FulfillmentPolicy(owner, self, body_port)
        self.exploration = policy
        self.fulfillment_owner = owner
        self._fulfillment_staging = False
        self.heart.resume()

    def _complete_fulfillment_observation(self):
        """Terminal owned T+1 sampling without another Heart/world advancement."""
        from clc.actuation.epistemic_fulfillment import FulfillmentObservationProvenance
        owner = self.fulfillment_owner
        manager = self.components.context_manager
        tick = self.heart.tick
        pending = manager.pending_causal_transition
        if (self._fulfillment_observing or self._inside_pulse or self._in_flight
                or not self.heart.admission_open or self.time_adapter.blocked
                or self.components.world.current_tick != tick or owner is None
                or owner.outcome != 'confirmed_pending' or not owner.terminal
                or pending is None or pending.expected_observation_tick != tick
                or pending.execution_occurrence_id != owner.occurrence_id
                or owner.occurrence_id not in self._unresolved):
            self.time_adapter.block()
            self.heart.stop('fulfillment_observation_boundary_invalid; no_retry')
            raise RuntimeError('fulfillment_observation_boundary_invalid')
        self._fulfillment_observing = True
        try:
            self._delivered_visual = None
            snapshot = self._sample_and_dispatch(tick)
            event = self._delivered_visual
            if (not self.heart.admission_open or snapshot is None or event is None
                    or snapshot.active_tick != tick or snapshot.snapshot_id in self._seen_snapshots
                    or event.port is not Port.CONSEQUENCE
                    or event.execution_occurrence_id != owner.occurrence_id):
                raise RuntimeError('fulfillment_observation_unavailable')
            frame = VisualFieldTransducer().transduce(snapshot, frame_id=f'{self.session_id}:visual:{tick}')
            observation = NFPWindow(f'{self.session_id}:window:{tick}', (frame,))
            recent = manager.observe_external_sensory_window(observation)
            if recent is None or recent.execution_occurrence_id != owner.occurrence_id:
                raise RuntimeError('fulfillment_observation_mismatch')
            self._seen_snapshots.add(snapshot.snapshot_id)
            self.components.short_memory.remember(recent, current_tick=tick)
            self._unresolved.remove(recent.execution_occurrence_id)
            self.exploration.observe(recent)
            record = NativeHeartTick(tick, observation, recent, None, None, 'none',
                                     'fulfillment_observation_delivered', ())
            self.records.append(record)
            self.delivery._trace(event, 'native_admitted', observation.window_id)
            self.delivery._trace(event, 'causal_observed', recent.transition_id)
            execution = next((r.execution for r in self.records
                              if r.tick == recent.action_tick and r.execution is not None), None)
            before_events = [j.event for j in self.delivery.journal
                if j.stage == 'native_admitted' and j.detail == recent.before_sensory_window.window_id
                and j.event is not None]
            if (execution is None or execution.execution_occurrence_id != owner.occurrence_id
                    or execution.action_frame is not recent.action_frame
                    or execution.before_context_at_T is not recent.before_sensory_window
                    or execution.pending_transition is not pending
                    or execution.exploratory_intent is None
                    or self.exploration._grant is not owner.grant
                    or execution.exploratory_intent.authorization_id != owner.grant.grant_id
                    or len(before_events) != 1
                    or before_events[0].session_id != self.session_id
                    or before_events[0].source_id != self.delivery.VISUAL_SOURCE
                    or before_events[0].admission_tick != recent.action_tick
                    or VisualFieldTransducer().transduce(before_events[0].payload,
                        frame_id=recent.before_sensory_window.frames[0].frame_id)
                       != recent.before_sensory_window.frames[0]):
                raise RuntimeError('fulfillment_provenance_mismatch')
            self.fulfillment_provenance = FulfillmentObservationProvenance(
                owner.grant.request.request_id, owner.grant.grant_id,
                execution.exploratory_intent.intent_id, self.session_id, owner.occurrence_id,
                recent.action_frame.frame_id, recent.before_sensory_window.window_id,
                observation.window_id, recent.transition_id, before_events[0].delivery_event_id,
                event.delivery_event_id, tick)
            self.diagnostic = 'fulfillment_observation_delivered'
            # Keep the source alive and clocks aligned for the existing factual
            # handoff, which refuses capture after STOP. Further pulses require
            # opt-in settled continuation and a fresh independently granted request.
            self.heart.pause()
            return record
        except BaseException:
            self.time_adapter.block()
            self.heart.stop('fulfillment_observation_failed; no_retry')
            raise
        finally:
            self._fulfillment_observing = False

    def _sample_and_dispatch(self, tick):
        d = self.delivery
        d._begin(tick)
        try:
            if self.ingress is not None:
                self.ingress(tick, d)
            # Never deliver old pending as if sampled at T+2. B2 expiration owns
            # overdue relations; no native observation is admitted on that pulse.
            pending = self.components.context_manager.pending_causal_transition
            if pending is not None and tick > pending.expected_observation_tick:
                d._trace(None, 'missing_observation', 'pending_overdue; expire_in_B2')
            elif self.sample_enabled is None or self.sample_enabled(tick):
                snapshot = self.components.world.snapshot()
                result = d._reserve_visual(snapshot, pending)
                if result.status != 'accepted':
                    self.heart.stop('required_delivery_failed; no_retry')
                    # Preserve the undelivered slot for close() diagnostics.
                    return None
            self._delivered_visual = d._dispatch(self)
            if self._target_validation is not None:
                self._target_validation._offer_visual(self, self._delivered_visual)
            return self._delivered_visual.payload if self._delivered_visual is not None else None
        finally:
            d._end()

    def _pulse(self, tick):
        self._delivered_visual = None
        try:
            super()._pulse(tick)
            event = self._delivered_visual
            if event is not None and self.records and self.records[-1].tick == tick:
                record = self.records[-1]
                if (self._bootstrap_policy is not None and self.exploration is self._bootstrap_policy
                        and record.execution is not None and record.execution.exploratory_intent is not None):
                    self._latest_bootstrap_execution = ref(record.execution)
                if record.observation is not None:
                    self.delivery._trace(event, 'native_admitted', record.observation.window_id)
                    if record.recent is not None:
                        self.delivery._trace(event, 'causal_observed', record.recent.transition_id)
                    # B2 queries exactly once for a fresh observation while its
                    # lifecycle gate is open. No transport-level decision occurs.
                    if record.diagnostic != 'no_new_input':
                        self.delivery._trace(event, 'retrieval_used')
        except BaseException:
            self.delivery._trace(self._delivered_visual, 'delivery_failure', 'B2_pulse_failed; no_retry')
            raise
        finally:
            if self.heart.state is HeartState.STOPPED:
                self.delivery.close()

    def stop(self):
        result = super().stop()
        if hasattr(self, 'delivery'):
            # During a pulse stop is deferred by Heart; current safe boundary
            # processing is still owned by B2. Queue cancellation follows pulse.
            if self.heart.state is HeartState.STOPPED:
                if self._staged_energy_state == 'registered':
                    state = 'expired' if time.monotonic() >= self._staged_request.expires_at else 'invalidated'
                    self._end_staged_energy_request(state)
                if self._target_validation is not None:
                    self._target_validation._end_pause()
                self.delivery.close()
        return result

    def resume(self):
        if self._fulfillment_staging or self.fulfillment_provenance is not None:
            raise ValueError('fulfillment observation boundary is terminal')
        if self._target_validation is not None:
            self._target_validation._end_pause()
        return super().resume()

    def step(self):
        try:
            if self._fulfillment_staging:
                raise ValueError('fulfillment staging has no execution authority')
            if self.fulfillment_provenance is not None:
                return None
            if (self.fulfillment_owner is not None and self.fulfillment_owner.terminal
                    and self.fulfillment_owner.outcome == 'confirmed_pending'):
                return self._complete_fulfillment_observation()
            previous = self.records[-1] if self._completed_fulfillment and self.records else None
            result = super().step()
            # The preceding T+1 and this action share one genuine sensory tick.
            # Preserve its recent transition while adding this tick's execution;
            # acquisition requires a unique record per tick, not a duplicate.
            if (previous is not None and len(self.records) >= 2
                    and self.records[-2] is previous and self.records[-1].tick == previous.tick):
                from dataclasses import replace
                current = self.records[-1]
                if current.observation is not previous.observation or current.recent is not None:
                    self.time_adapter.block()
                    self.heart.stop('continuation_record_conflict; no_retry')
                    raise RuntimeError('continuation_record_conflict')
                result = replace(current, recent=previous.recent)
                self.records[-2:] = [result]
            return result
        finally:
            if self.heart.state is HeartState.STOPPED:
                self.delivery.close()

    def run(self, **pacing):
        if self._fulfillment_staging:
            raise ValueError('fulfillment staging has no execution authority')
        if self.fulfillment_owner is not None:
            if self.fulfillment_provenance is not None:
                return tuple(self.records)
            if pacing:
                raise ValueError('fulfillment requires explicit unpaced boundaries')
            self.start()
            while self.heart.state is HeartState.RUNNING:
                self.step()
            return tuple(self.records)
        try:
            return super().run(**pacing)
        finally:
            if self.heart.state is HeartState.STOPPED:
                self.delivery.close()
