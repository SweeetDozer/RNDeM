"""Single-use protected target admission for the validation domain.

Owners are the existing serialized NativeDeliverySessions. Provisioning an
issuer is an explicit composition decision. This path does not dispatch motor
work, stage fulfillment, or issue operational authority.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
from threading import Lock
import time
from uuid import uuid4
from weakref import ReferenceType, ref

from clc.experience.expsm_representation import SerializedNFPContextV1, canonical_json
from clc.experience.qualified_energy_projection import StagedEnergyTarget
from clc.runtime.native_bounded_delivery import DeliveryEvent, Port
from clc.thought.current_stage_energy_assessment import ConsideredActionSource, CurrentStageEnergyAssessment
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer


@dataclass(frozen=True, eq=False)
class ProtectedTargetLane:
    session_id: str
    owner_id: str
    preparation_occurrence: str
    preparation_authorization: str
    preparation_consequence: str
    event: DeliveryEvent
    target: StagedEnergyTarget
    action_source: ConsideredActionSource
    task: str
    criterion: str
    task_assessment: str
    regulation_event: str
    pressure: float


@dataclass(frozen=True, eq=False)
class PairedTargetCommitment:
    attempt_id: str
    lanes: tuple[ProtectedTargetLane, ProtectedTargetLane]
    query_bytes: bytes
    sha256: str


@dataclass(frozen=True, eq=False)
class TargetValidationAuthorization:
    authorization_id: str
    reserved_occurrence_id: str
    commitment: PairedTargetCommitment
    lane: ProtectedTargetLane
    expires_at: float


@dataclass(frozen=True, eq=False)
class ProtectedTargetHandoff:
    authorization: TargetValidationAuthorization


@dataclass(frozen=True, eq=False)
class TargetAdmissionWitness:
    """Consumed validation admission. Its occurrence ID is reserved, never applied."""

    handoff: ProtectedTargetHandoff
    native_authority = False


def _encode(attempt_id, lanes):
    return canonical_json({
        'protocol': 'protected-target-validation-v1',
        'attempt_id': attempt_id,
        'lanes': [asdict(lane) for lane in lanes],
    }).encode('utf-8')


@dataclass(frozen=True)
class _PausedVisual:
    pause: object
    components: ReferenceType
    delivery: ReferenceType
    previous: ReferenceType
    event: DeliveryEvent


class ProtectedTargetAdmission:
    """One paused sample, paired commitment, grant, handoff and admission per owner."""

    def __init__(self, session, issuer):
        if type(issuer) is not object:
            raise TypeError('independent target issuer capability required')
        self._session = ref(session)
        self._issuer = issuer
        self._visual = None
        self._assessment = None
        self._manager = None
        self._regulation = None
        self._lane = None
        self._pair = None
        self._grant = None
        self._grant_binding = None
        self._handoff = None
        self._terminal = False
        self._admitted = False
        self._lock = Lock()

    @contextmanager
    def _mutation(self):
        if not self._lock.acquire(blocking=False):
            raise ValueError('target validation already in progress')
        try:
            yield
        finally:
            self._lock.release()

    def _offer_visual(self, session, event):
        pause = session.heart.pause_identity
        if self._terminal or pause is None or event is None or event.port is not Port.SENSORY:
            return
        if self._visual is not None:
            self.cancel()
        elif session.records:
            self._visual = _PausedVisual(
                pause, ref(session.components), ref(session.delivery), ref(session.records[-1]), event,
            )

    def _end_pause(self):
        if self._visual is not None:
            self.cancel()

    def cancel(self):
        self._terminal = True
        self._visual = self._assessment = self._manager = self._regulation = None
        self._lane = self._grant = self._grant_binding = self._handoff = None

    def _require_visual(self):
        session = self._session()
        visual = self._visual
        if (self._terminal or session is None or visual is None or session.target_validation is not self
                or session.heart.pause_identity is not visual.pause
                or session.components is not visual.components() or session.delivery is not visual.delivery()
                or session.ingress is not None or session._bootstrap_retirement is None
                or not session.advisory_exploration_eligible()):
            raise ValueError('live protected target pause unavailable')

        previous = visual.previous()
        tick = session.heart.tick
        manager = session.components.context_manager
        event = visual.event
        if (not session.records or session.records[-1] is not previous or previous.tick + 1 != tick
                or previous.advancement != 'idle' or previous.execution is not None or previous.expired is not None
                or previous.observation is None or previous.observation.end_tick != previous.tick
                or manager.current_external_sensory_window is not previous.observation
                or session.components.system_state.mode != 'active'):
            raise ValueError('settled ordinary target boundary unavailable')
        if (event.session_id != session.session_id or event.port is not Port.SENSORY
                or event.source_id != session.delivery.VISUAL_SOURCE or event.stream_id != session.delivery.VISUAL_STREAM
                or event.admission_tick != tick or event.execution_occurrence_id is not None
                or type(event.payload) is not VisualFieldSnapshot or event.payload.active_tick != tick
                or event.source_sequence != event.payload.snapshot_id or event.source_sequence in session._seen_snapshots
                or not any(trace.event is event and trace.stage == 'delivered'
                           and trace.detail == 'native_visual_consumer' for trace in session.delivery.journal)):
            raise ValueError('original protected target delivery unavailable')
        return session, visual

    def _describe(self, assessment, session, visual):
        if (not isinstance(assessment, CurrentStageEnergyAssessment) or assessment._session is not session
                or assessment._delivery is not visual.event or not callable(getattr(assessment, 'cancel', None))):
            raise ValueError('exact live protected assessment required')
        assessment._require_current_inputs()
        source = assessment.considered_source
        if type(source) is not ConsideredActionSource:
            raise ValueError('target requires the exact considered action')
        target = assessment.target_for(source.identity)
        manager = assessment._regulatory_manager()
        regulation = CurrentStageEnergyAssessment._regulation(assessment)
        if (type(target) is not StagedEnergyTarget or target.pre is not assessment._window
                or target.event_ref != visual.event.delivery_event_id or target.stage_ref != source.stage_ref
                or target.action_id != source.identity or target.action is not source.action
                or manager is session.components.context_manager or manager.current_external_sensory_window is not target.pre
                or manager.pending_causal_transition is not None or manager.current_action_frame is not None
                or target.pre.end_tick != session.heart.tick
                or VisualFieldTransducer().transduce(visual.event.payload, frame_id=target.pre.frames[0].frame_id)
                != target.pre.frames[0]
                or visual.event.native_refs != (target.pre.frames[0].provenance_ref,)
                or regulation.status != 'active' or regulation.signal.source is not target.pre.frames[0]
                or type(assessment._task_id) is not str or not 0 < len(assessment._task_id) <= 256):
            raise ValueError('target observation or task applicability mismatch')
        return source, target, manager, regulation

    def bind_assessment(self, assessment):
        """Read this owner's live Stage B scope, without sampling or granting."""
        with self._mutation():
            session, visual = self._require_visual()
            if self._lane is not None:
                raise ValueError('target assessment already bound')
            source, target, manager, regulation = self._describe(assessment, session, visual)
            assessed = CurrentStageEnergyAssessment.assess(assessment, target, ())
            retirement = session._bootstrap_retirement
            prep = session._bootstrap_policy.authorization
            self._lane = ProtectedTargetLane(
                session.session_id, prep.test_owner_id, retirement.occurrence_id, prep.authorization_id,
                retirement.consequence().delivery_event_id, visual.event, target, source, assessment._task_id,
                assessment._criterion, assessed.assessment.task_assessment, regulation.event.op_id, regulation.pressure,
            )
            self._assessment = ref(assessment)
            self._manager = ref(manager)
            self._regulation = regulation
            return self._lane

    def _require_lane(self):
        try:
            return self._validate_bound_lane()
        except (ValueError, TypeError, OSError):
            self.cancel()
            raise

    def _validate_bound_lane(self):
        session, visual = self._require_visual()
        assessment = self._assessment() if self._assessment is not None else None
        lane = self._lane
        if lane is None or assessment is None:
            raise ValueError('live bound target assessment unavailable')
        source, target, manager, regulation = self._describe(assessment, session, visual)
        if (lane.session_id != session.session_id or lane.event is not visual.event
                or source is not lane.action_source or target.pre is not lane.target.pre or target != lane.target
                or manager is not self._manager() or assessment._task_id != lane.task
                or assessment._criterion != lane.criterion or regulation.event is not self._regulation.event
                or regulation.pattern is not self._regulation.pattern or regulation.pressure != lane.pressure):
            raise ValueError('bound target assessment changed')
        return session, lane, assessment

    def _require_commitment(self, commitment):
        if (type(commitment) is not PairedTargetCommitment
                or self._pair is None or self._pair[0]() is not commitment):
            raise ValueError('original paired target commitment required')
        if (not any(lane is self._lane for lane in commitment.lanes)
                or commitment.sha256 != self._pair[1]
                or _encode(commitment.attempt_id, commitment.lanes) != commitment.query_bytes
                or sha256(commitment.query_bytes).hexdigest() != commitment.sha256):
            self.cancel()
            raise ValueError('original paired target commitment required')

    def authorize(self, capability, commitment):
        """Issue a separate, expiring single-use grant in the validation domain."""
        with self._mutation():
            if capability is not self._issuer or self._grant is not None:
                raise ValueError('independent target validation authorization denied')
            self._require_commitment(commitment)
            _, lane, _ = self._require_lane()
            self._grant = TargetValidationAuthorization(
                str(uuid4()), str(uuid4()), commitment, lane, time.monotonic() + 30.,
            )
            self._grant_binding = (
                self._grant.authorization_id, self._grant.reserved_occurrence_id, commitment, lane,
                self._grant.expires_at,
            )
            return self._grant

    def _require_grant(self, authorization):
        if type(authorization) is not TargetValidationAuthorization or authorization is not self._grant:
            raise ValueError('live independent target validation authorization required')
        if ((authorization.authorization_id, authorization.reserved_occurrence_id, authorization.commitment,
             authorization.lane, authorization.expires_at) != self._grant_binding
                or authorization.lane is not self._lane or time.monotonic() >= authorization.expires_at):
            self.cancel()
            raise ValueError('live independent target validation authorization required')
        self._require_commitment(authorization.commitment)

    def handoff(self, authorization):
        """Bind an exact grant to the held pause without sampling or advancing."""
        with self._mutation():
            if self._handoff is not None:
                raise ValueError('protected target handoff already constructed')
            self._require_grant(authorization)
            self._require_lane()
            self._handoff = ProtectedTargetHandoff(authorization)
            return self._handoff

    def admit(self, handoff):
        """Consume the native validation slot and end the advisory scope."""
        with self._mutation():
            if self._admitted:
                raise ValueError('protected target handoff already consumed')
            if type(handoff) is not ProtectedTargetHandoff or handoff is not self._handoff:
                raise ValueError('original protected target handoff required')
            self._require_grant(handoff.authorization)
            _, _, assessment = self._require_lane()
            if self._terminal or self._handoff is not handoff:
                raise ValueError('original protected target handoff required')
            self._admitted = True
            self.cancel()
            assessment.cancel()
            return TargetAdmissionWitness(handoff)


def commit_target_pair(attempt_id, first, second):
    """Commit exactly two simultaneous live lanes before either can authorize."""
    if (type(attempt_id) is not str or not 0 < len(attempt_id) <= 128
            or type(first) is not ProtectedTargetAdmission or type(second) is not ProtectedTargetAdmission
            or first is second):
        raise ValueError('two independent live target owners and a bounded attempt ID required')
    with first._mutation(), second._mutation():
        if first._pair is not None or second._pair is not None:
            raise ValueError('target pair already committed')
        session_a, lane_a, _ = first._require_lane()
        session_b, lane_b, _ = second._require_lane()
        if (session_a is session_b or session_a.components.world is session_b.components.world
                or lane_a.session_id == lane_b.session_id or lane_a.owner_id == lane_b.owner_id
                or lane_a.preparation_occurrence == lane_b.preparation_occurrence
                or lane_a.preparation_consequence == lane_b.preparation_consequence
                or lane_a.preparation_authorization == lane_b.preparation_authorization
                or lane_a.event.delivery_event_id == lane_b.event.delivery_event_id
                or lane_a.target.action == lane_b.target.action or lane_a.criterion != lane_b.criterion
                or lane_a.target.pre.end_tick != lane_b.target.pre.end_tick
                or SerializedNFPContextV1.from_window(lane_a.target.pre)
                != SerializedNFPContextV1.from_window(lane_b.target.pre)):
            raise ValueError('target pair owners, PRE or query disagree')
        lanes = (lane_a, lane_b)
        raw = _encode(attempt_id, lanes)
        commitment = PairedTargetCommitment(attempt_id, lanes, raw, sha256(raw).hexdigest())
        first._pair = second._pair = (ref(commitment), commitment.sha256)
        return commitment
