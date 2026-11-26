"""Opt-in, single-attempt experimental inquiry authority.

The external owner supplies the meaning and truth of the four independent
admission decisions. This is not a source of autonomous goals or write access.
The trust boundary is an exclusively owned, synchronous Python session; it is
not a security boundary against hostile Python or process reconstruction.
"""
from dataclasses import dataclass
import math
import time
from uuid import uuid4

from clc.actuation.synthetic_exploration import (
    SyntheticExplorationAuthorization, SyntheticExplorationConfig, SyntheticExplorationPolicy,
)


def _text(value):
    if type(value) is not str or not 0 < len(value) <= 128:
        raise ValueError('bounded nonempty identity required')


@dataclass(frozen=True)
class EpistemicRequest:
    request_id: str
    provenance: str
    task_id: str
    gap_id: str
    context_values: tuple
    action: tuple
    expires_at: float

    def __post_init__(self):
        for value in (self.request_id, self.provenance, self.task_id, self.gap_id):
            _text(value)
        if (type(self.context_values) is not tuple or not 1 <= len(self.context_values) <= 4096
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in self.context_values)):
            raise ValueError('bounded finite observable context required')
        SyntheticExplorationConfig('fulfillment-validation', (self.action,))
        if type(self.expires_at) not in (float, int) or not math.isfinite(self.expires_at):
            raise ValueError('finite expiry required')


@dataclass(frozen=True)
class ExperimentalFulfillmentGrant:
    grant_id: str
    issuer_id: str
    request: EpistemicRequest
    validation_only: bool


@dataclass(frozen=True)
class ExperimentalAssessment:
    """External attestation for one grant, session, sensory context and tick."""
    grant: ExperimentalFulfillmentGrant
    session_id: str
    context_values: tuple
    tick: int
    expires_at: float
    relevant: bool
    applicable: bool
    protective: bool
    operational: bool


@dataclass(frozen=True)
class FulfillmentObservationProvenance:
    """Session-local correlation, not an acquisition envelope or write permit."""
    request_id: str
    grant_id: str
    intent_id: str
    session_id: str
    occurrence_id: str
    action_frame_id: str
    before_window_id: str
    after_window_id: str
    transition_id: str
    before_delivery_event_id: str
    delivery_event_id: str
    observation_tick: int


class ExperimentalFulfillmentOwner:
    """One grant, one leased attempt. Exact objects and no ledger eviction.

    Only an explicitly trusted caller holding issuer_capability may issue. The
    decision flags and lease are external experimental declarations, not a
    native risk or resource model. No method writes memory or applies actions.
    """
    def __init__(self, issuer_id, issuer_capability, *, validation_only):
        _text(issuer_id)
        if issuer_capability is None:
            raise ValueError('issuer capability required')
        if type(validation_only) is not bool:
            raise ValueError('explicit validation domain required')
        self.issuer_id = issuer_id
        self._issuer = issuer_capability
        self._validation_only = validation_only
        self.grant = None
        self._issued_grant = None
        self._grant_scope = None
        self.lease = False
        self._lease = None
        self._lease_released = False
        self.assessment = None
        self._issued_assessment = None
        self.relevant = self.applicable = self.protective = self.operational = False
        self.cancelled = False
        self.spent = False
        self.attempts = 0
        self.possible_occurrences = 0
        self.confirmed_occurrences = 0
        self.occurrence_id = None
        self.terminal = False
        self.outcome = 'unissued'
        self._policy = None
        self._issued_at = None
        self._trusted_session = None
        self._trusted_assessment = None

    def __copy__(self):
        raise TypeError('fulfillment owner is noncopyable')

    def __deepcopy__(self, memo):
        raise TypeError('fulfillment owner is noncopyable')

    def issue(self, capability, request, *, session=None):
        if (capability is not self._issuer or capability is request
                or type(request) is not EpistemicRequest or self.grant is not None
                or self.cancelled or self.terminal or self.spent):
            return None
        remaining = request.expires_at - time.monotonic()
        if not 0 < remaining <= 60:
            return None
        if not self._validation_only:
            from clc.runtime.native_bounded_delivery import NativeDeliverySession
            if (type(session) is not NativeDeliverySession or session._operational_grant_owner is not None
                    or not session.is_trusted_staged_request(request)):
                return None
            self._trusted_session = session
            self._trusted_assessment = session._trusted_staged_assessment
            session._operational_grant_owner = self
        self.grant = ExperimentalFulfillmentGrant(str(uuid4()), self.issuer_id, request, self._validation_only)
        self._issued_grant = self.grant
        self._grant_scope = (self.grant.grant_id, self.grant.issuer_id, self.grant.request, self.grant.validation_only)
        self._issued_at = time.monotonic()
        self.outcome = 'issued'
        return self.grant

    def admit_resource(self):
        if self.lease or self.terminal or self._lease_released or not self._grant_valid(self.grant):
            return False
        self._lease = object()
        self.lease = True
        return True

    def release_resource(self):
        self.lease = False
        self._lease = None
        self._lease_released = True

    def attest(self, capability, grant, *, session_id, context_values, tick,
               expires_at, relevant, applicable, protective, operational):
        """Install one externally issued, bounded and context-specific assessment."""
        if (capability is not self._issuer or not self._grant_valid(grant) or self.assessment is not None
                or self.spent or self.terminal or self.cancelled):
            return None
        if not grant.validation_only and (not self._trusted_valid(active=False)
                or self._trusted_session.session_id != session_id or self._trusted_session.heart.tick != tick):
            return None
        _text(session_id)
        if (type(context_values) is not tuple or context_values != grant.request.context_values
                or type(tick) is not int or tick < 0
                or type(expires_at) not in (int, float) or not math.isfinite(expires_at)
                or not time.monotonic() < expires_at <= grant.request.expires_at
                or any(type(v) is not bool for v in (relevant, applicable, protective, operational))):
            return None
        self.assessment = ExperimentalAssessment(grant, session_id, context_values, tick,
            expires_at, relevant, applicable, protective, operational)
        self._issued_assessment = self.assessment
        return self.assessment

    def cancel(self):
        self.cancelled = True

    def _grant_valid(self, grant):
        return (grant is not None and grant is self.grant and grant is self._issued_grant
                and (grant.grant_id, grant.issuer_id, grant.request, grant.validation_only) == self._grant_scope)

    def _trusted_valid(self, *, active):
        session, assessment, grant = self._trusted_session, self._trusted_assessment, self.grant
        return (session is not None and assessment is not None and grant is not None
                and session._operational_grant_owner is self
                and session._trusted_staged_assessment is assessment
                and session._staged_request is grant.request
                and assessment._valid_for(session, grant.request, registering=False, active=active))

    def permitted(self, grant, context, *, tick, pending, unresolved):
        assessment = self.assessment
        if (not self._grant_valid(grant) or (not grant.validation_only and not self._trusted_valid(active=True))
                or self.terminal or self.cancelled
                or self._policy is None or assessment is None or assessment is not self._issued_assessment
                or assessment.grant is not grant
                or assessment.session_id != self._policy.session_id or assessment.tick != tick
                or time.monotonic() >= assessment.expires_at
                or not all(x is True for x in (assessment.relevant, assessment.applicable,
                                                assessment.protective, assessment.operational))
                or not self.lease or self._lease is None or not all(x is True for x in
                    (self.relevant, self.applicable, self.protective, self.operational))
                or time.monotonic() >= grant.request.expires_at
                or context is None or context.end_tick != tick or len(context.frames) != 1
                or context.frames[0].values != grant.request.context_values
                or context.frames[0].values != assessment.context_values
                or pending is not None or unresolved):
            return False
        return True

    def reserve(self, grant, context, *, tick, pending, unresolved):
        if self.spent or not self.permitted(grant, context, tick=tick, pending=pending, unresolved=unresolved):
            return False
        self.spent = True
        self.attempts = 1
        self.outcome = 'reserved'
        return True

    def settle(self, receipt, result=None, *, advanced=False):
        """Keep uncertainty once apply may have been entered; never reset spent."""
        if self.terminal:
            return
        self.terminal = True
        if receipt is not None and receipt.apply_entry:
            self.possible_occurrences = 1
            if receipt.apply_returned and advanced:
                self.confirmed_occurrences = 1
            self.outcome = 'confirmed_pending' if self.confirmed_occurrences and receipt.pending_registered else 'uncertain'
        else:
            self.outcome = 'denied_before_apply'


class FulfillmentPolicy(SyntheticExplorationPolicy):
    """One externally scoped action via the existing guarded coordinator."""
    def __init__(self, owner, session, body_port=None):
        if type(owner) is not ExperimentalFulfillmentOwner or owner._policy is not None or not owner._grant_valid(owner.grant):
            raise ValueError('unique issued experimental owner required; operational fulfillment requires verified request origin')
        if owner.grant.validation_only is not True and (owner._trusted_session is not session
                or not owner._trusted_valid(active=False)):
            raise ValueError('operational fulfillment requires verified request origin')
        self.owner = owner
        self.session = session
        grant = owner.grant
        self._grant = grant
        config = SyntheticExplorationConfig(grant.grant_id, (grant.request.action,), 1, 1)
        auth = SyntheticExplorationAuthorization(owner.issuer_id, grant.grant_id, grant.grant_id)
        super().__init__(config, auth, session.session_id, session.components.world, body_port=body_port)
        owner._policy = self

    def issue(self, context, *, tick, pending, unresolved):
        if (self.owner.spent or not self.session.heart.admission_open
                or self.session.heart.max_ticks - len(self.session.records) < 2
                or not self.owner.permitted(self._grant, context, tick=tick,
                                            pending=pending, unresolved=unresolved)):
            return None
        return super().issue(context, tick=tick, pending=pending, unresolved=unresolved)

    def admit(self, intent, context, world):
        session = self.session
        if (not session.heart.admission_open or not self.owner.reserve(self._grant, context,
                tick=session.heart.tick, pending=session.components.context_manager.pending_causal_transition,
                unresolved=session._unresolved)):
            return False
        return super().admit(intent, context, world)

    def bind_execution(self, intent, occurrence):
        super().bind_execution(intent, occurrence)
        self.owner.occurrence_id = occurrence

    def enter_apply(self, intent):
        s = self.session
        c = s.components
        if (not s.heart.admission_open or c.system_state.mode != 'active'
                or c.world.current_tick != s.heart.tick
                or self._context_ref is None
                or self._context_ref() is not c.context_manager.current_external_sensory_window
                or intent.context_tick != s.heart.tick
                or intent.command != self._grant.request.action
                or self.owner.occurrence_id is None
                or not self.owner.permitted(self._grant, c.context_manager.current_external_sensory_window,
                    tick=s.heart.tick, pending=c.context_manager.pending_causal_transition,
                    unresolved=s._unresolved)
                or self.execution_receipt is None
                or self.execution_receipt.execution_occurrence_id != self.owner.occurrence_id
                or self.execution_receipt.intent_id != intent.intent_id):
            raise RuntimeError('fulfillment_final_gate_denied')
        # Validation grants exercise the real routing and checks but can never
        # enter the world boundary, even when every other check succeeds.
        if self._grant.validation_only:
            raise RuntimeError('fulfillment_validation_only')
        super().enter_apply(intent)

    def finish(self, intent, result):
        try:
            super().finish(intent, result)
        finally:
            self.owner.settle(self.execution_receipt, result,
                advanced=self.session.components.world.current_tick == intent.context_tick + 1)

    def recover_interruption(self, intent):
        try:
            return super().recover_interruption(intent)
        finally:
            self.owner.settle(self.execution_receipt,
                advanced=self.session.components.world.current_tick == intent.context_tick + 1)
