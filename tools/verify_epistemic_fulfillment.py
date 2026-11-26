"""Nonphysical native fulfillment controls. Apply/idle are trapped, never invoked."""
from dataclasses import replace
import copy
import time
import unittest
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_native_heart_b2 as fixtures
from clc.actuation.epistemic_fulfillment import (EpistemicRequest, ExperimentalFulfillmentOwner,
    ExperimentalFulfillmentGrant, FulfillmentPolicy)
from clc.actuation.motor import ActionTransducer
from clc.actuation.synthetic_exploration import ExploratoryExecutionReceipt
from clc.actuation.synthetic_exploration import ExploratoryIntent, OwnedBodyExplorationBinding
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionResult, NFPRememberedActionExecutionStatus
from clc.patterns import NFPFrame, NFPWindow, PatternModality, PatternOrigin, PatternTopology
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer
from clc.runtime.native_heart_session import NativeHeartTick
from clc.runtime.native_heart_session import NativeHeartSession
from clc.runtime.native_bounded_delivery import NativeDeliverySession, DeliveryLimits
from clc.expsm.nfp_operational_retrieval import (
    NFPExpSMRetrievalQuery, NFPExpSMRetrievalResult, NFPExpSMRetrievalStatus,
)


class FulfillmentTests(fixtures.B2Tests):
    # Override the inherited suite: unittest discovers only methods on this class
    # through an explicitly constructed suite below.
    def make_owner(self, **changes):
        cap = object()
        owner = ExperimentalFulfillmentOwner('synthetic-issuer', cap, validation_only=True)
        request = EpistemicRequest('synthetic-request', 'synthetic-provenance', 'synthetic-task',
            'synthetic-gap', (1., 0., 0., 0.), (1., 1.), time.monotonic() + 30.)
        request = replace(request, **changes)
        grant = owner.issue(cap, request)
        return owner, grant, cap, request

    def test_unverified_request_cannot_issue_operational_grant(self):
        s, calls = self.make_staged()
        window = s.stage_fulfillment_observation()
        request = self.register_stage(s, window)
        capability = object()
        owner = ExperimentalFulfillmentOwner('synthetic-operational', capability, validation_only=False)
        self.assertIsNone(owner.issue(capability, request))
        self.assertIsNone(owner.grant)
        self.assertFalse(owner.admit_resource())
        with self.assertRaises(ValueError):
            s.attach_staged_fulfillment(owner)
        self.assertEqual(owner.attempts, 0)
        self.assertEqual(calls, [])

    def test_forged_operational_grant_rejected_by_policy_and_final_permission(self):
        s, calls = self.make_staged()
        window = s.stage_fulfillment_observation()
        request = self.register_stage(s, window)
        owner = ExperimentalFulfillmentOwner('synthetic', object(), validation_only=False)
        # Fixture-only injected object: no operational issuance occurs.
        forged = ExperimentalFulfillmentGrant('forged', 'synthetic', request, False)
        owner.grant = forged
        with self.assertRaisesRegex(ValueError, 'verified request origin'):
            FulfillmentPolicy(owner, s)
        self.assertFalse(owner.permitted(forged, window, tick=s.heart.tick,
                                         pending=None, unresolved=False))
        self.assertEqual(owner.attempts, 0)
        self.assertEqual(calls, [])

    def make_session(self, owner, *, mode='active', empty=False, use_delivery=False):
        base = fixtures.B2Tests.session(self, empty=empty, mode=mode, ticks=2)
        self.calls = []
        def trap(*args, **kwargs):
            self.calls.append('forbidden_world_call')
            raise AssertionError('world advancement forbidden')
        base.components.world.apply_actuator_signal = trap
        base.components.world.advance_idle = trap
        if use_delivery:
            s = NativeDeliverySession(base.components, max_ticks=2, fulfillment_owner=owner)
        else:
            s = NativeHeartSession(base.components, max_ticks=2, sensor=base.sensor,
                                   fulfillment_owner=owner)
        owner.attest(owner._issuer, owner.grant, session_id=s.session_id,
            context_values=owner.grant.request.context_values, tick=0,
            expires_at=owner.grant.request.expires_at,
            relevant=owner.relevant, applicable=owner.applicable,
            protective=owner.protective, operational=owner.operational)
        return s

    def ready(self, owner):
        owner.relevant = owner.applicable = owner.protective = owner.operational = True
        self.assertTrue(owner.admit_resource())

    def test_issuer_request_scope_and_replay(self):
        owner, grant, cap, request = self.make_owner()
        self.assertIsNone(owner.issue(cap, request))
        other = ExperimentalFulfillmentOwner('issuer', object(), validation_only=True)
        self.assertIsNone(other.issue(request, request))
        self.assertIsNone(other.issue(object(), request))
        self.assertIsNot(grant, replace(grant))
        with self.assertRaises(TypeError): copy.copy(owner)
        with self.assertRaises(TypeError): copy.deepcopy(owner)
        self.assertIsNone(other.grant)
        self_authority = ExperimentalFulfillmentOwner('request-is-not-issuer', request, validation_only=True)
        self.assertIsNone(self_authority.issue(request, request))
        with self.assertRaises(ValueError):
            EpistemicRequest('id', 'source', 'task', 'gap', (1.,), (2., 0.), time.monotonic() + 10)
        self.assertIsNone(other.issue(other._issuer, replace(request, expires_at=time.monotonic() + 120)))

    def test_no_lease_and_false_independent_gates_stop_without_idle(self):
        for field in ('lease','relevant','applicable','protective','operational'):
            with self.subTest(field=field):
                owner, grant, _, _ = self.make_owner(); self.ready(owner)
                setattr(owner, field, False)
                s = self.make_session(owner); s.start(); record = s.step()
                self.assertEqual(record.diagnostic, 'fulfillment_denied_or_complete')
                self.assertEqual(owner.attempts, 0); self.assertEqual(self.calls, [])
                self.assertTrue(s.time_adapter.blocked)
                self.assertEqual(s.components.world.current_tick, 0)

    def test_no_grant_or_untrusted_owner_cannot_attach(self):
        owner = ExperimentalFulfillmentOwner('synthetic-issuer', object(), validation_only=True)
        with self.assertRaises(ValueError): self.make_session(owner)
        with self.assertRaises(ValueError): self.make_session(object())

    def test_expiry_cancellation_context_and_action_scope(self):
        for variant in ('expiry','cancel','context','grant_replacement'):
            with self.subTest(variant=variant):
                owner, grant, _, _ = self.make_owner(); self.ready(owner)
                s = self.make_session(owner)
                if variant == 'expiry':
                    owner.grant = replace(grant, request=replace(grant.request, expires_at=time.monotonic()-1))
                elif variant == 'cancel': owner.cancel()
                elif variant == 'context':
                    owner.grant = replace(grant, request=replace(grant.request, context_values=(0., 1., 0., 0.)))
                else: owner.grant = replace(grant)
                s.start(); s.step()
                self.assertEqual(self.calls, []); self.assertEqual(owner.attempts, 0)
                self.assertTrue(s.time_adapter.blocked)

    def test_native_remembered_candidates_reach_final_gate_no_apply(self):
        owner, grant, _, _ = self.make_owner(); self.ready(owner)
        s = self.make_session(owner, empty=False, use_delivery=True)
        class VetoAfterTransduction(ActionTransducer):
            def transduce(inner, frame):
                result = super().transduce(frame)
                owner.operational = False
                return result
        s.components.coordinator.action_transducer = VetoAfterTransduction()
        s.start()
        with self.assertRaisesRegex(RuntimeError, 'fulfillment_final_gate_denied'):
            s.step()
        query = NFPExpSMRetrievalQuery(s.components.context_manager.current_external_sensory_window)
        retrieved = s.components.retriever.retrieve(query, s.components.retrieval_config)
        self.assertGreater(len(retrieved.candidates), 0)
        self.assertEqual(owner.attempts, 1); self.assertTrue(owner.spent)
        self.assertEqual(owner.possible_occurrences, 0)
        self.assertEqual(owner.outcome, 'denied_before_apply')
        self.assertIsNotNone(owner.occurrence_id)
        self.assertEqual(self.calls, []); self.assertEqual(s.components.world.current_tick, 0)
        self.assertTrue(s.time_adapter.blocked)
        owner.release_resource(); self.assertFalse(owner.admit_resource())
        self.assertTrue(owner.spent); self.assertIsNone(s.step())

    def test_native_guard_denial_burns_attempt_no_idle(self):
        owner, _, _, _ = self.make_owner(); self.ready(owner)
        s = self.make_session(owner, mode='consolidation')
        s.start(); x = s.step()
        self.assertEqual(x.execution.status.value, 'guard_denied')
        self.assertEqual(owner.attempts, 1); self.assertEqual(owner.possible_occurrences, 0)
        self.assertEqual(owner.outcome, 'denied_before_apply')
        self.assertEqual(self.calls, []); self.assertTrue(s.time_adapter.blocked)

    def test_final_revalidation_each_independent_input(self):
        for field in ('relevant','applicable','protective','operational','lease','cancelled'):
            with self.subTest(field=field):
                owner, _, _, _ = self.make_owner(); self.ready(owner)
                s = self.make_session(owner)
                class ChangeDuringTransduction(ActionTransducer):
                    def transduce(inner, frame):
                        signal = super().transduce(frame)
                        setattr(owner, field, True if field == 'cancelled' else False)
                        return signal
                s.components.coordinator.action_transducer = ChangeDuringTransduction()
                s.start()
                with self.assertRaisesRegex(RuntimeError, 'fulfillment_final_gate_denied'):
                    s.step()
                self.assertEqual((owner.attempts, owner.possible_occurrences), (1,0))
                self.assertEqual(self.calls, [])

    def test_context_identity_and_grant_rechecked_after_transduction(self):
        for variant in ('context_identity', 'grant', 'assessment'):
            owner, grant, _, _ = self.make_owner(); self.ready(owner)
            s = self.make_session(owner)
            class ChangeAfterGuard(ActionTransducer):
                def transduce(inner, frame):
                    signal = super().transduce(frame)
                    if variant == 'grant':
                        owner.grant = replace(grant)
                    elif variant == 'assessment':
                        owner.assessment = replace(owner.assessment)
                    else:
                        manager = s.components.context_manager
                        current = manager.current_external_sensory_window
                        manager.observe_external_sensory_window(replace(current, window_id='replacement-context'))
                    return signal
            s.components.coordinator.action_transducer = ChangeAfterGuard()
            s.start()
            with self.assertRaisesRegex(RuntimeError, 'fulfillment_final_gate_denied'):
                s.step()
            self.assertEqual((owner.attempts, owner.possible_occurrences), (1, 0))
            self.assertEqual(self.calls, [])

    def test_wrong_context_does_not_reserve(self):
        owner, _, _, _ = self.make_owner(context_values=(0., 1., 0., 0.)); self.ready(owner)
        s = self.make_session(owner); s.start(); s.step()
        self.assertEqual(owner.attempts, 0)
        self.assertEqual(self.calls, [])

    def test_validation_grant_cannot_enter_world_even_when_all_gates_pass(self):
        owner, grant, _, _ = self.make_owner(); self.ready(owner)
        self.assertTrue(grant.validation_only)
        s = self.make_session(owner); s.start()
        with self.assertRaisesRegex(RuntimeError, 'fulfillment_validation_only'):
            s.step()
        self.assertEqual((owner.attempts, owner.possible_occurrences), (1, 0))
        self.assertEqual(owner.outcome, 'denied_before_apply')
        self.assertEqual(self.calls, [])

    def test_retrieval_failure_does_not_authorize(self):
        from dataclasses import replace as replace_components
        owner, _, _, _ = self.make_owner(); self.ready(owner)
        s = self.make_session(owner)
        class FailedRetrieval:
            def retrieve(self, query, config):
                return NFPExpSMRetrievalResult(NFPExpSMRetrievalStatus.STORE_INVALID)
        s.components = replace_components(s.components, retriever=FailedRetrieval())
        s.start(); record = s.step()
        self.assertEqual(record.diagnostic, 'fulfillment_retrieval_invalid')
        self.assertEqual(owner.attempts, 0)
        self.assertEqual(self.calls, [])

    def test_expiry_after_reservation_before_final_boundary(self):
        owner, _, _, _ = self.make_owner(expires_at=time.monotonic() + .2); self.ready(owner)
        s = self.make_session(owner)
        class ExpireDuringTransduction(ActionTransducer):
            def transduce(inner, frame):
                signal = super().transduce(frame)
                time.sleep(max(0., owner.grant.request.expires_at - time.monotonic()) + .01)
                return signal
        s.components.coordinator.action_transducer = ExpireDuringTransduction()
        s.start()
        with self.assertRaisesRegex(RuntimeError, 'fulfillment_final_gate_denied'):
            s.step()
        self.assertEqual((owner.attempts, owner.possible_occurrences), (1, 0))
        self.assertEqual(self.calls, [])

    def test_resource_release_does_not_restore_authority(self):
        owner, _, _, _ = self.make_owner(); self.ready(owner)
        s = self.make_session(owner, mode='consolidation'); s.start(); s.step()
        owner.release_resource(); self.assertFalse(owner.admit_resource())
        self.assertTrue(owner.spent); self.assertEqual(owner.attempts, 1)
        self.assertEqual(self.calls, [])

    def test_receipt_accounting_never_reauthorizes(self):
        for entered, returned, advanced, pending, outcome, possible, confirmed in (
                (False,False,False,False,'denied_before_apply',0,0),
                (True,False,False,False,'uncertain',1,0),
                (True,True,False,True,'uncertain',1,0),
                (True,True,True,False,'uncertain',1,1),
                (True,True,True,True,'confirmed_pending',1,1)):
            with self.subTest(entered=entered, returned=returned, advanced=advanced, pending=pending):
                owner, _, _, _ = self.make_owner()
                owner.spent = True; owner.attempts = 1
                receipt = ExploratoryExecutionReceipt('synthetic-intent', apply_entry=entered,
                    apply_returned=returned, pending_registered=pending)
                owner.settle(receipt, advanced=advanced)
                self.assertEqual((owner.outcome, owner.possible_occurrences, owner.confirmed_occurrences),
                                 (outcome, possible, confirmed))
                owner.release_resource(); self.assertFalse(owner.admit_resource())
                self.assertTrue(owner.spent)

    def test_lifecycle_control_and_missing_observation_never_advance(self):
        for missing in (False, True):
            owner, _, _, _ = self.make_owner(); self.ready(owner)
            s = self.make_session(owner)
            if missing:
                s.sensor = lambda tick: None
            else:
                sensor = s.sensor
                def stop_during_sample(tick):
                    result = sensor(tick)
                    s.heart.pause()
                    return result
                s.sensor = stop_during_sample
            s.start(); record = s.step()
            self.assertEqual(record.diagnostic, 'fulfillment_unavailable_or_cancelled')
            self.assertEqual(self.calls, [])
            self.assertEqual(owner.attempts, 0)
            self.assertTrue(s.time_adapter.blocked)

    def test_one_pulse_horizon_cannot_reserve(self):
        owner, _, _, _ = self.make_owner(); self.ready(owner)
        s = self.make_session(owner); s.heart.max_ticks = 1
        s.start(); s.step()
        self.assertEqual(owner.attempts, 0)
        self.assertEqual(self.calls, [])

    def test_distinct_mode_cannot_be_combined_with_bootstrap(self):
        from clc.actuation.synthetic_exploration import SyntheticExplorationConfig
        owner, _, _, _ = self.make_owner()
        base = fixtures.B2Tests.session(self)
        with self.assertRaises(ValueError):
            NativeHeartSession(base.components, max_ticks=2, sensor=base.sensor,
                fulfillment_owner=owner,
                exploration_config=SyntheticExplorationConfig('bootstrap', ((0., 1.),)))

    def test_assessment_issuer_binding_freshness_and_forgery(self):
        for variant in ('missing', 'forged', 'wrong_tick', 'untrusted', 'expired'):
            with self.subTest(variant=variant):
                owner, grant, cap, _ = self.make_owner(); self.ready(owner)
                s = self.make_session(owner)
                original = owner.assessment
                if variant == 'missing': owner.assessment = None
                elif variant == 'forged': owner.assessment = replace(original)
                elif variant == 'wrong_tick':
                    owner.assessment = None; owner._issued_assessment = None
                    self.assertIsNotNone(owner.attest(cap, grant, session_id=s.session_id,
                        context_values=grant.request.context_values, tick=1, expires_at=grant.request.expires_at,
                        relevant=True, applicable=True, protective=True, operational=True))
                elif variant == 'untrusted':
                    self.assertIsNone(owner.attest(object(), grant, session_id=s.session_id,
                        context_values=grant.request.context_values, tick=0, expires_at=grant.request.expires_at,
                        relevant=True, applicable=True, protective=True, operational=True))
                    owner.assessment = None
                else:
                    owner.assessment = replace(original, expires_at=time.monotonic() - 1)
                s.start(); s.step()
                self.assertEqual(owner.attempts, 0)
                self.assertEqual(self.calls, [])

    def test_released_lease_cannot_be_reacquired_before_attempt(self):
        owner, _, _, _ = self.make_owner(); self.assertTrue(owner.admit_resource())
        owner.release_resource()
        self.assertFalse(owner.admit_resource()); self.assertFalse(owner.spent)

    def test_owner_cannot_bind_two_sessions(self):
        owner, _, _, _ = self.make_owner(); self.ready(owner)
        self.make_session(owner)
        with self.assertRaisesRegex(ValueError, 'unique issued experimental owner'):
            self.make_session(owner)

    def test_pending_slot_blocks_reservation_without_world_call(self):
        owner, _, _, _ = self.make_owner(); self.ready(owner)
        s = self.make_session(owner)
        snapshot = VisualFieldSnapshot((1,4), (1.,0.,0.,0.), 0, 30)
        before = NFPWindow('test-pending-pre', (VisualFieldTransducer().transduce(snapshot, frame_id='test-pre'),))
        s.components.context_manager.observe_external_sensory_window(before)
        action = NFPFrame('test-pending-action', PatternModality.ACTION, PatternOrigin.ACTION_GENERATED,
                          PatternTopology((2,)), (1.,1.), 0)
        pending = s.components.context_manager.observe_action_frame(action, execution_occurrence_id=str(uuid4()))
        s.start(); s.step()
        self.assertIs(s.components.context_manager.pending_causal_transition, pending)
        self.assertEqual(owner.attempts, 0)
        self.assertEqual(self.calls, [])

    def test_delivery_resources_reject_short_journal_or_external_ingress(self):
        for options in ({'limits': DeliveryLimits(journal_capacity=7)}, {'ingress': lambda *_: None}):
            owner, _, _, _ = self.make_owner()
            base = fixtures.B2Tests.session(self, empty=False)
            with self.assertRaisesRegex(ValueError, 'exclusive ingress and eight journal slots'):
                NativeDeliverySession(base.components, max_ticks=2, fulfillment_owner=owner, **options)
            self.assertIsNone(owner._policy)

    def inert_pending_session(self, duplicate_snapshot=False):
        """Synthetic pending/receipt fixture: no action, world advance or evidence claim."""
        owner, grant, _, _ = self.make_owner(); self.ready(owner)
        base = fixtures.B2Tests.session(self, empty=False)
        calls = []
        class InertWorld:
            current_tick = 1
            def snapshot(inner):
                return VisualFieldSnapshot((1, 4), (0., 1., 0., 0.), 1, 0 if duplicate_snapshot else 1)
            def apply_actuator_signal(inner, signal):
                calls.append('apply'); raise AssertionError('forbidden')
            def advance_idle(inner, **kwargs):
                calls.append('idle'); raise AssertionError('forbidden')
        world = InertWorld()
        c = replace(base.components, world=world)
        binding = OwnedBodyExplorationBinding.bind(world, sensory_shape=(1,4), legal_commands=((1.,1.),))
        s = NativeDeliverySession(c, max_ticks=2, initial_tick=1,
                                  fulfillment_owner=owner, exploration_body_port=binding)
        s.start()
        pre_snapshot = VisualFieldSnapshot((1,4), (1.,0.,0.,0.), 0, 0)
        s.delivery._begin(0)
        s.delivery._reserve_visual(pre_snapshot, None)
        pre_event = s.delivery._dispatch(s)
        s.delivery._end()
        before = NFPWindow('synthetic-before', (VisualFieldTransducer().transduce(pre_snapshot, frame_id='synthetic-pre-frame'),))
        s.delivery._trace(pre_event, 'native_admitted', before.window_id)
        c.context_manager.observe_external_sensory_window(before)
        action = NFPFrame(str(uuid4()), PatternModality.ACTION, PatternOrigin.ACTION_GENERATED,
                          PatternTopology((2,)), (1.,1.), 0)
        occurrence = str(uuid4())
        intent = ExploratoryIntent(str(uuid4()), grant.grant_id, owner.issuer_id, grant.grant_id,
                                   s.session_id, before.window_id, 0, 0, (1.,1.))
        pending = c.context_manager.observe_action_frame(action, execution_occurrence_id=occurrence)
        signal = ActionTransducer().transduce(action)
        execution = NFPRememberedActionExecutionResult(
            NFPRememberedActionExecutionStatus.ACTION_EXECUTED_OBSERVATION_PENDING,
            action_frame=action, before_context_at_T=before, actuator_signal=signal,
            pending_transition=pending, execution_occurrence_id=occurrence, exploratory_intent=intent,
            guard_passed=True)
        s.records.append(NativeHeartTick(0, before, None, None, execution, 'actuator', 'synthetic-fixture', ()))
        s._seen_snapshots.add(0); s._unresolved.add(occurrence)
        owner.occurrence_id = occurrence; owner.terminal = True; owner.outcome = 'confirmed_pending'
        return s, owner, pending, calls

    def test_inert_observation_only_boundary_and_correlation(self):
        s, owner, pending, calls = self.inert_pending_session()
        record = s.step()
        self.assertEqual(calls, [])
        self.assertEqual((s.heart.tick, s.components.world.current_tick), (1, 1))
        self.assertEqual(record.advancement, 'none')
        self.assertEqual(record.recent.execution_occurrence_id, owner.occurrence_id)
        self.assertIsNone(s.components.context_manager.pending_causal_transition)
        self.assertEqual(s.fulfillment_provenance.request_id, owner.grant.request.request_id)
        self.assertEqual(s.fulfillment_provenance.grant_id, owner.grant.grant_id)
        self.assertEqual(s.fulfillment_provenance.transition_id, pending.transition_id)
        self.assertNotEqual(s.fulfillment_provenance.before_delivery_event_id,
                            s.fulfillment_provenance.delivery_event_id)
        self.assertEqual(s.heart.state.value, 'paused')
        self.assertIsNone(s.step())
        with self.assertRaisesRegex(ValueError, 'terminal'):
            s.resume()
        from clc.experience.bounded_native_acquisition import BoundedNativeFactualHandoff
        handoff = BoundedNativeFactualHandoff(s, capture_authorized=True)
        binding = handoff._binding(record.recent, s)
        self.assertIsInstance(binding, tuple)
        self.assertEqual(tuple(e.delivery_event_id for e in binding),
                         (s.fulfillment_provenance.before_delivery_event_id,
                          s.fulfillment_provenance.delivery_event_id))
        # The invented execution above has no policy-issued diagnostic and must
        # not be accepted as a genuine fulfillment source.
        self.assertEqual(handoff.capture(record.recent).status, 'exploratory_authorization_mismatch')

    def test_inert_observation_failure_keeps_pending_and_forbids_retry(self):
        s, owner, pending, calls = self.inert_pending_session(duplicate_snapshot=True)
        with self.assertRaisesRegex(RuntimeError, 'fulfillment_observation_unavailable'):
            s.step()
        self.assertEqual(calls, [])
        self.assertIs(s.components.context_manager.pending_causal_transition, pending)
        self.assertTrue(s.time_adapter.blocked)
        self.assertEqual(s.heart.state.value, 'stopped')
        self.assertIsNone(s.fulfillment_provenance)

    def test_inert_run_stops_at_observation_boundary(self):
        s, owner, _, calls = self.inert_pending_session()
        records = s.run()
        self.assertEqual(calls, [])
        self.assertEqual(records[-1].diagnostic, 'fulfillment_observation_delivered')
        self.assertEqual((s.heart.tick, s.components.world.current_tick), (1, 1))
        self.assertEqual(s.heart.state.value, 'paused')
        self.assertEqual(s.fulfillment_provenance.occurrence_id, owner.occurrence_id)

    def make_staged(self):
        base = fixtures.B2Tests.session(self, empty=False, ticks=2)
        calls = []
        def trap(*args, **kwargs):
            calls.append('forbidden-world-call')
            raise AssertionError('world advance forbidden')
        base.components.world.apply_actuator_signal = trap
        base.components.world.advance_idle = trap
        s = NativeDeliverySession(base.components, max_ticks=2, fulfillment_staging=True)
        return s, calls

    def register_stage(self, s, window):
        request = EpistemicRequest('synthetic-stage-request', s.staged_request_provenance(),
            'synthetic-task', 'synthetic-gap', window.frames[0].values, (1.,1.), time.monotonic()+30.)
        s.register_staged_request(request)
        return request

    def staged_owner(self, s, request):
        cap = object()
        owner = ExperimentalFulfillmentOwner('synthetic-issuer', cap, validation_only=True)
        grant = owner.issue(cap, request)
        owner.relevant = owner.applicable = owner.protective = owner.operational = True
        self.assertTrue(owner.admit_resource())
        self.assertIsNotNone(owner.attest(cap, grant, session_id=s.session_id,
            context_values=request.context_values, tick=s.heart.tick, expires_at=request.expires_at,
            relevant=True, applicable=True, protective=True, operational=True))
        return owner, grant

    def test_staging_owned_observation_has_no_execution_authority(self):
        s, calls = self.make_staged()
        window = s.stage_fulfillment_observation()
        self.assertIs(s.components.context_manager.current_external_sensory_window, window)
        self.assertEqual((s.heart.tick, s.components.world.current_tick), (0, 0))
        self.assertEqual(s.heart.state.value, 'paused')
        self.assertEqual(len(s.components.world.samples), 1)
        self.assertIsNone(s.fulfillment_owner)
        with self.assertRaisesRegex(ValueError, 'no execution authority'): s.step()
        with self.assertRaisesRegex(ValueError, 'no execution authority'): s.run()
        with self.assertRaises(ValueError): s.resume()
        with self.assertRaises(ValueError): s.stage_fulfillment_observation()
        self.assertEqual(calls, [])

    def test_staging_request_before_grant_and_exact_window(self):
        s, calls = self.make_staged(); window = s.stage_fulfillment_observation()
        request = self.register_stage(s, window)
        owner, grant = self.staged_owner(s, request)
        s.attach_staged_fulfillment(owner)
        with self.assertRaises(ValueError): s.attach_staged_fulfillment(owner)
        with self.assertRaisesRegex(RuntimeError, 'fulfillment_validation_only'): s.step()
        self.assertEqual(owner.attempts, 1)
        self.assertEqual(owner.possible_occurrences, 0)
        self.assertEqual(len(s.components.world.samples), 1)
        self.assertEqual(calls, [])

    def test_staging_rejects_preissued_grant_and_request_replay(self):
        s, calls = self.make_staged(); w = s.stage_fulfillment_observation()
        request = EpistemicRequest('synthetic', s.staged_request_provenance(), 'task', 'gap',
                                   w.frames[0].values, (1.,1.), time.monotonic()+30.)
        owner, grant = self.staged_owner(s, request)
        s.register_staged_request(request)
        with self.assertRaises(ValueError): s.attach_staged_fulfillment(owner)
        with self.assertRaises(ValueError): s.register_staged_request(request)
        self.assertEqual(owner.attempts, 0); self.assertEqual(calls, [])

    def test_staging_rejects_cross_session_and_stale_context(self):
        a, ca = self.make_staged(); wa = a.stage_fulfillment_observation()
        request = self.register_stage(a, wa); owner, grant = self.staged_owner(a, request)
        b, cb = self.make_staged(); wb = b.stage_fulfillment_observation()
        with self.assertRaises(ValueError): b.register_staged_request(request)
        foreign = EpistemicRequest('foreign', b.staged_request_provenance(), 'task', 'gap',
                                   wb.frames[0].values, (1.,1.), time.monotonic()+30.)
        b.register_staged_request(foreign)
        with self.assertRaises(ValueError): b.attach_staged_fulfillment(owner)
        manager = a.components.context_manager
        manager.observe_external_sensory_window(replace(wa, window_id='synthetic-changed-context'))
        with self.assertRaises(ValueError): a.attach_staged_fulfillment(owner)
        self.assertEqual(owner.attempts, 0); self.assertEqual(ca + cb, [])

    def test_staging_cancelled_and_forged_assessment_fail(self):
        for variant in ('cancelled', 'forged', 'no_lease'):
            s, calls = self.make_staged(); w = s.stage_fulfillment_observation()
            request = self.register_stage(s, w); owner, grant = self.staged_owner(s, request)
            if variant == 'cancelled': owner.cancel()
            elif variant == 'forged': owner.assessment = replace(owner.assessment)
            else: owner.release_resource()
            with self.assertRaises(ValueError): s.attach_staged_fulfillment(owner)
            self.assertEqual(owner.attempts, 0); self.assertEqual(calls, [])

    def test_staging_expiry_and_pending_conflict_do_not_execute(self):
        s, calls = self.make_staged(); w = s.stage_fulfillment_observation()
        request = EpistemicRequest('short', s.staged_request_provenance(), 'task', 'gap',
                                   w.frames[0].values, (1.,1.), time.monotonic()+.2)
        s.register_staged_request(request); owner, grant = self.staged_owner(s, request)
        time.sleep(max(0., request.expires_at - time.monotonic()) + .01)
        with self.assertRaises(ValueError): s.attach_staged_fulfillment(owner)
        self.assertEqual(owner.attempts, 0); self.assertEqual(calls, [])
        s2, calls2 = self.make_staged(); w2 = s2.stage_fulfillment_observation()
        req2 = self.register_stage(s2, w2); owner2, _ = self.staged_owner(s2, req2)
        action = NFPFrame('synthetic-pending-action', PatternModality.ACTION, PatternOrigin.ACTION_GENERATED,
                          PatternTopology((2,)), (1.,1.), 0)
        pending = s2.components.context_manager.observe_action_frame(action, execution_occurrence_id=str(uuid4()))
        with self.assertRaises(ValueError): s2.attach_staged_fulfillment(owner2)
        self.assertIs(s2.components.context_manager.pending_causal_transition, pending)
        self.assertEqual(owner2.attempts, 0); self.assertEqual(calls2, [])


if __name__ == '__main__':
    names = [name for name in FulfillmentTests.__dict__ if name.startswith('test_')]
    suite = unittest.TestSuite(FulfillmentTests(name) for name in names)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
