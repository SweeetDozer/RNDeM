"""Nonphysical continuation controls; all completed actions are injected fixtures.

Actual assessor, trusted registration, grant validation domain, policy, T+1,
source binding, admission, grouping and CREATE/readback interfaces. Never issues
operational grants or calls world apply/idle. Synthetic clocks are injected state,
not a world execution witness. No E-R1 evidence is loaded.
"""
import json
import sys
import time
import unittest
from dataclasses import replace
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.verify_trusted_epistemic_projection import ProjectionTests
from clc.experience.trusted_staged_assessment import TrustedStagedAssessment
from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition,BoundedNativeFactualHandoff
from clc.experience.expsm_native_create import NFPExpSMCreateWriter
from clc.runtime.memory_mutation_policy import policy_for_profile
from clc.runtime.native_bounded_delivery import NativeDeliverySession
from clc.runtime.native_heart_session import NativeHeartSession,NativeHeartTick
from clc.actuation.epistemic_fulfillment import ExperimentalFulfillmentOwner,EpistemicRequest
from clc.actuation.synthetic_exploration import OwnedBodyExplorationBinding,ExploratoryExecutionReceipt
from clc.actuation.motor import ActionTransducer
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionResult as Execution,NFPRememberedActionExecutionStatus as Status
from clc.patterns import NFPFrame,PatternModality,PatternOrigin,PatternTopology
from clc.transduction import VisualFieldSnapshot
from clc.field.active_context_field import ActiveContextField
from clc.field.field_updater import FieldUpdater
from clc.homeostasis.experimental_body_energy import assess_body_energy
from clc.homeostasis.homeostasis_module import HomeostasisModule

class ContinuationTests(ProjectionTests):
    def setUp(self):
        if self._testMethodName == 'test_real_assessor_no_request_prevents_continuation_action':
            self.visible_energy_after=1.
        super().setUp()

    def ready(self, occurrences=2):
        cert,base,_=super().ready()
        components=base.components
        tick=0
        if getattr(self,'shared_preparation_world',False):
            components=replace(components,world=self.source.components.world);tick=self.source.heart.tick
        s=NativeDeliverySession(components,max_ticks=4,initial_tick=tick,fulfillment_staging=True,
                                fulfillment_occurrences=occurrences,limits=base.delivery.limits)
        # Use a fresh manager so the sole initial observation is native staging.
        s.components=replace(s.components,context_manager=self.session(base.components.retriever.store_path,tick).components.context_manager)
        s.stage_fulfillment_observation()
        self.addCleanup(s.stop)
        field=self.field(s)
        self.fixture_applies=0;self.fixture_idles=0
        def apply_trap(*a,**k): self.fixture_applies+=1;raise AssertionError('apply forbidden')
        def idle_trap(*a,**k): self.fixture_idles+=1;raise AssertionError('idle forbidden')
        s.components.world.apply_actuator_signal=apply_trap;s.components.world.advance_idle=idle_trap
        self.fwriter=NFPExpSMCreateWriter(s.components.retriever.store_path,
            policy_for_profile('mutating_memory',memory_root=self.root,memory_is_temporary=True))
        acq=BoundedNativeAcquisition(s,isolated_root=self.root,writer=self.fwriter)
        handoff=BoundedNativeFactualHandoff(s,capture_authorized=True)
        return cert,s,field,acq,handoff

    def field(self,s):
        w=s.components.context_manager.current_external_sensory_window;m=s.components.context_manager
        home=HomeostasisModule(m.memory.id_gen,m.memory.pattern_registry)
        m.ops_pool.extend(home.run_body_energy(s.heart.tick,assess_body_energy(w,s.heart.tick),enabled=True));m.apply_pending()
        if not hasattr(s,'fixture_field'):
            s.fixture_field=ActiveContextField();s.fixture_updater=FieldUpdater(m.memory.pattern_registry)
        f=s.fixture_field
        f.decay_all(s.heart.tick)
        s.fixture_updater.update_from_memory(s.heart.tick,m.memory,f)
        return f

    def assess(self,cert,s,field,predicate='P1'):
        assessment=TrustedStagedAssessment(cert,s,field,predicate=predicate)
        return assessment,assessment.assess_and_register()

    def attach(self,s,request):
        cap=object();owner=ExperimentalFulfillmentOwner('inert-'+str(uuid4()),cap,validation_only=True)
        self.addCleanup(owner.release_resource)
        self.assertIsNotNone(owner.issue(cap,request))
        self.assertTrue(owner.admit_resource())
        owner.relevant=owner.applicable=owner.protective=owner.operational=True
        self.assertIsNotNone(owner.attest(cap,owner.grant,session_id=s.session_id,
            context_values=request.context_values,tick=s.heart.tick,expires_at=request.expires_at,
            relevant=True,applicable=True,protective=True,operational=True))
        body=OwnedBodyExplorationBinding.bind(s.components.world,sensory_shape=(1,3),legal_commands=(request.action,))
        s.attach_staged_fulfillment(owner,body_port=body)
        return owner,cap

    def completed_fixture(self,s,owner,after_values=(0.,.7,0.)):
        """Inject a completed apply receipt/record; T+1 then uses production step.

        No coordinator apply or execution is claimed for the injected occurrence.
        Policy admission/reservation and all ensuing factual checks are real.
        """
        tick=s.heart.tick;w=s._staged_observation;policy=s.exploration
        intent=policy.issue(w,tick=tick,pending=None,unresolved=False)
        self.assertIsNotNone(intent);self.assertTrue(policy.admit(intent,w,s.components.world))
        occurrence=str(uuid4())
        action=NFPFrame(str(uuid4()),PatternModality.ACTION,PatternOrigin.ACTION_GENERATED,
                        PatternTopology((2,)),intent.command,tick)
        policy.bind_execution(intent,occurrence);policy.pass_guard(intent)
        pending=s.components.context_manager.observe_action_frame(action,execution_occurrence_id=occurrence)
        policy.confirm_pending(intent)
        execution=Execution(Status.ACTION_EXECUTED_OBSERVATION_PENDING,action_frame=action,before_context_at_T=w,
            actuator_signal=ActionTransducer().transduce(action),pending_transition=pending,
            execution_occurrence_id=occurrence,exploratory_intent=intent,guard_passed=True)
        receipt=ExploratoryExecutionReceipt(intent.intent_id,occurrence,True,True,True,True,execution.status.value)
        owner.settle(receipt,execution,advanced=True)
        record=NativeHeartTick(tick,w,None,None,execution,'actuator','SYNTHETIC completed apply fixture')
        # Same-tick record assembly is also tested independently through step().
        if s.records and s.records[-1].tick==tick:
            record=replace(record,recent=s.records[-1].recent);s.records[-1]=record
        else:s.records.append(record)
        s._staged_observation=None;s._unresolved.add(occurrence)
        # Explicit synthetic clock state, never world.advance or Heart.step.
        s.heart._tick=tick+1;s.components.world.current_tick=tick+1
        s.components.world.snapshot=lambda:VisualFieldSnapshot((1,3),after_values,tick+1,1000+tick)
        follow=s.step()
        self.assertEqual(follow.advancement,'none');self.assertEqual(s.heart.state.value,'paused')
        return follow.recent

    def first(self,occurrences=2):
        cert,s,field,a,h=self.ready(occurrences)
        assessment,request=self.assess(cert,s,field);self.assertIsNotNone(request)
        owner,cap=self.attach(s,request)
        t=self.completed_fixture(s,owner)
        self.assertEqual(h.capture(t).status,'captured_fact');self.assertEqual(a.admit(t).status,'admitted')
        return cert,s,a,h,owner,cap,t,assessment

    def continue_first(self):
        cert,s,a,h,owner,cap,t,old=self.first()
        owner.release_resource();w=s.stage_fulfillment_continuation(a,h)
        self.assertIs(w,t.after_sensory_window)
        return cert,s,a,h,owner,cap,t,old,self.field(s)

    def test_positive_two_distinct_supports_create_and_readback(self):
        cert,s,a,h,old,cap,first,prior,field=self.continue_first()
        envelope=a.envelopes[0];assessment,request=self.assess(cert,s,field)
        self.assertIsNot(request,prior.request);self.assertTrue(s.is_trusted_staged_request(request))
        live=[e for e in assessment.input_packet['evidence'] if first.execution_occurrence_id in e['occurrences']]
        self.assertEqual(len(live),1);self.assertEqual(live[0]['support'],1)
        new,_=self.attach(s,request);self.assertIsNot(old.grant,new.grant)
        second=self.completed_fixture(s,new)
        self.assertEqual(h.capture(second).status,'captured_fact');self.assertEqual(a.admit(second).status,'admitted')
        self.assertIs(a.envelopes[0],envelope);self.assertEqual(a.candidates[0].support_count,2)
        self.assertNotEqual(first.execution_occurrence_id,second.execution_occurrence_id)
        self.assertNotEqual(first.transition_id,second.transition_id)
        self.assertEqual(a.admit(first).status,'duplicate');self.assertEqual(a.candidates[0].support_count,2)
        self.assertNotIsInstance(a._binding(first,s),str)
        self.assertNotIsInstance(a._exploratory_binding(s.records[0].execution,first,s),str)
        self.assertEqual([r.tick for r in s.records],[0,1,2]);self.assertIs(s.records[1].recent,first)
        a.seal();self.assertIsNotNone(a.prepare(a.candidates[0].candidate_id));self.assertIsNone(a.create())
        self.assertEqual(a.create(test_owner_authorized=True).status.value,'created')
        self.assertEqual(a.readback.status.value,'confirmed_persisted')
        self.assertEqual(a.readback.record.creation_metadata.source_support_count,2)
        self.assertEqual(a.readback.record,a.create_result.record)
        new.release_resource();h.close_capture();before=(s.heart.tick,s.components.world.current_tick);s.stop()
        self.assertEqual(before,(s.heart.tick,s.components.world.current_tick));self.assertTrue(s.delivery._closed)
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))
        self.assertEqual((old.attempts,new.attempts),(1,1))
        with self.assertRaises(ValueError):s.stage_fulfillment_continuation(a,h)
        print('synthetic integration: two distinct scoped occurrences, support2, created, confirmed_persisted; zero apply/idle calls')

    def test_release_and_factual_admission_required(self):
        cert,s,a,h,owner,cap,t,_=self.first()
        with self.assertRaises(ValueError):s.stage_fulfillment_continuation(a,h)
        owner.release_resource();other=BoundedNativeAcquisition(s,isolated_root=self.root,writer=self.fwriter)
        with self.assertRaises(ValueError):s.stage_fulfillment_continuation(other,h)
        s.stage_fulfillment_continuation(a,h)
        self.assertEqual(a.candidates[0].support_count,1);self.assertFalse(owner.lease)
        self.assertTrue(owner.spent);self.assertTrue(owner.terminal);self.assertEqual(owner.attempts,1)
        self.assertFalse(owner.admit_resource());self.assertIsNone(owner.issue(cap,owner.grant.request))

    def test_continuation_itself_has_no_execution_authority(self):
        cert,s,a,h,old,cap,t,prior,f=self.continue_first()
        with self.assertRaises(ValueError):s.step()
        with self.assertRaises(ValueError):s.run()
        with self.assertRaises(ValueError):s.resume()
        with self.assertRaises(ValueError):s.attach_staged_fulfillment(old)
        self.assertFalse(s.is_trusted_staged_request(prior.request))
        self.assertIsNone(s.fulfillment_owner);self.assertIsNone(s._operational_grant_owner)
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))

    def test_fresh_authentic_request_required_even_for_validation_grant(self):
        cert,s,a,h,old,cap,t,prior,f=self.continue_first();w=s._staged_observation
        manual=EpistemicRequest('manual',s.staged_request_provenance(),'task','gap',w.frames[0].values,(1.,0.),time.monotonic()+30)
        s.register_staged_request(manual)
        self.assertFalse(s.is_trusted_staged_request(manual))
        with self.assertRaises(ValueError):self.attach(s,manual)
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))

    def test_real_assessor_no_request_prevents_continuation_action(self):
        # P1 full ordering can be uncertain while P0 winner is invariant.
        cert,s,a,h,old,cap,t,prior,f=self.continue_first()
        assessment,request=self.assess(cert,s,f,predicate='P0')
        self.assertIsNone(request);self.assertEqual(assessment.result['status'],'A')
        self.assertIsNone(s._staged_request)
        with self.assertRaises(ValueError):s.step()
        self.assertEqual(a.candidates[0].support_count,1)

    def test_stale_modified_and_cross_session_requests_rejected(self):
        cert,s,a,h,old,cap,t,prior,f=self.continue_first();assessment,req=self.assess(cert,s,f)
        self.assertFalse(s.is_trusted_staged_request(replace(req)))
        self.assertFalse(s.is_trusted_staged_request(replace(req,action=(0.,0.))))
        other=self.session(s.components.retriever.store_path,1,True);other.stage_fulfillment_observation()
        with self.assertRaises(ValueError):other._register_trusted_staged_request(assessment,req)
        with patch('clc.experience.trusted_staged_assessment.time.monotonic',return_value=req.expires_at+1):
            self.assertFalse(s.is_trusted_staged_request(req))
        self.assertEqual(a.candidates[0].support_count,1)

    def test_single_occurrence_default_stays_terminal(self):
        _,s,a,h,owner,_,_,_=self.first(occurrences=1);owner.release_resource()
        with self.assertRaises(ValueError):s.stage_fulfillment_continuation(a,h)
        with self.assertRaises(ValueError):s.resume()
        self.assertIsNone(s.step());s.stop();self.assertTrue(s.delivery._closed)

    def test_stopped_uncertain_or_expired_owner_cannot_continue(self):
        for variant in ('stopped','unresolved','expired','sealed'):
            with self.subTest(variant=variant):
                # Each source fixture owns a fresh isolated store/certificate.
                ProjectionTests.setUp(self)
                _,s,a,h,owner,_,_,_=self.first();owner.release_resource()
                if variant=='stopped':s.stop()
                elif variant=='unresolved':s._unresolved.add('synthetic-unresolved')
                elif variant=='expired':a._deadline=0
                else:a.seal()
                with self.assertRaises(ValueError):s.stage_fulfillment_continuation(a,h)
                self.assertEqual(a.candidates[0].support_count,1)

    def test_changed_context_fails_closed_without_extrapolation(self):
        cert,s,f,a,h=self.ready();assessment,req=self.assess(cert,s,f);owner,_=self.attach(s,req)
        t=self.completed_fixture(s,owner,after_values=(0.,.6,0.));h.capture(t);a.admit(t);owner.release_resource()
        s.stage_fulfillment_continuation(a,h)
        with self.assertRaisesRegex(ValueError,'certificate context mismatch'):self.assess(cert,s,self.field(s))
        self.assertIsNone(s._staged_request)

    def test_second_validation_attempt_reaches_guard_but_cannot_apply(self):
        cert,s,a,h,old,cap,t,prior,f=self.continue_first();assessment,req=self.assess(cert,s,f)
        owner,_=self.attach(s,req)
        with self.assertRaisesRegex(RuntimeError,'fulfillment_validation_only'):s.step()
        self.assertEqual((owner.attempts,owner.possible_occurrences),(1,0))
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0));self.assertEqual(a.candidates[0].support_count,1)

    def test_shared_preparation_world_uses_retained_verified_lineage(self):
        self.shared_preparation_world=True
        cert,s,a,h,old,cap,first,prior,f=self.continue_first()
        self.assertIs(s.components.world,self.source.components.world)
        self.assertEqual((self.source.heart.tick,s.heart.tick),(8,9))
        # The preparation session is intentionally not relabelled to tick9.
        self.assertEqual(self.owners[0]._binding(self.transitions[0],self.source),'uncertain_world_time')
        _,req=self.assess(cert,s,f);self.assertIsNotNone(req)
        new,_=self.attach(s,req);second=self.completed_fixture(s,new)
        self.assertEqual(h.capture(second).status,'captured_fact');self.assertEqual(a.admit(second).status,'admitted')
        self.assertEqual(a.candidates[0].support_count,2)
        self.assertEqual((self.source.heart.tick,s.heart.tick),(8,10))
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))

    def test_shared_preparation_retention_age_is_not_extended(self):
        self.shared_preparation_world=True
        self.source.components.short_memory._max_age_ticks=7
        cert,s,a,h,old,cap,t,prior,f=self.continue_first()
        with self.assertRaisesRegex(ValueError,'original preparation lineage changed or expired'):self.assess(cert,s,f)
        self.assertIsNone(s._staged_request)

    def test_changed_retained_preparation_lineage_still_rejected(self):
        self.shared_preparation_world=True
        cert,s,a,h,old,cap,t,prior,f=self.continue_first()
        self.source.records[0]=replace(self.source.records[0],diagnostic='changed fixture')
        with self.assertRaisesRegex(ValueError,'original preparation lineage changed'):self.assess(cert,s,f)
        self.assertIsNone(s._staged_request)

    def test_duplicate_changed_occurrence_and_incompatible_second_fact(self):
        cert,s,a,h,old,cap,first,prior,f=self.continue_first()
        self.assertEqual(a.admit(first).status,'duplicate');self.assertEqual(a.candidates[0].support_count,1)
        _,req=self.assess(cert,s,f);new,_=self.attach(s,req)
        second=self.completed_fixture(s,new,after_values=(0.,.6,0.))
        self.assertEqual(a.admit(second).status,'admitted')
        self.assertEqual([c.support_count for c in a.candidates],[1,1])
        a.seal();self.assertIsNone(a.prepare(a.candidates[0].candidate_id))
        self.assertEqual(a.state,'stopped_effect_conflict');self.assertIsNone(a.create(test_owner_authorized=True))
        # A separate owner also cannot gain support by changing a reserved occurrence.
        other=BoundedNativeAcquisition(s,isolated_root=self.root,writer=self.fwriter)
        self.assertEqual(other.admit(first).status,'admitted')
        self.assertEqual(other.admit(replace(first,transition_id='changed-fixture')).status,'stopped_occurrence_conflict')
        self.assertEqual(other.candidates[0].support_count,1)

    def test_unrelated_acquisition_owner_and_foreign_handoff_rejected(self):
        cert,s,a,h,old,cap,first,prior=self.first();old.release_resource()
        other_session=self.session(s.components.retriever.store_path,1)
        foreign=BoundedNativeAcquisition(other_session,isolated_root=self.root,writer=self.fwriter)
        self.assertNotEqual(s.session_id,other_session.session_id)
        self.assertEqual(foreign.admit(first).status,'transition_not_retained')
        with self.assertRaises(ValueError):s.stage_fulfillment_continuation(foreign,h)
        foreign_h=BoundedNativeFactualHandoff(other_session,capture_authorized=True)
        with self.assertRaises(ValueError):s.stage_fulfillment_continuation(a,foreign_h)
        self.assertEqual(a.candidates[0].support_count,1);self.assertFalse(foreign.envelopes)

    def test_support1_cannot_create_and_budget_is_explicit(self):
        _,s,a,h,owner,_,_,_=self.first();owner.release_resource()
        a.seal();self.assertIsNone(a.prepare(a.candidates[0].candidate_id))
        self.assertIsNone(a.create(test_owner_authorized=True))
        for count in (True,0,3):
            with self.assertRaises(ValueError):NativeDeliverySession(s.components,max_ticks=4,fulfillment_staging=True,fulfillment_occurrences=count)
        with self.assertRaises(ValueError):NativeDeliverySession(s.components,max_ticks=2,fulfillment_staging=True,fulfillment_occurrences=2)

    def test_same_object_request_mutation_and_missing_live_acquisition_rejected(self):
        cert,s,a,h,old,cap,t,prior,f=self.continue_first();_,req=self.assess(cert,s,f)
        original=req.action
        object.__setattr__(req,'action',(0.,0.))
        self.assertFalse(s.is_trusted_staged_request(req))
        object.__setattr__(req,'action',original)
        self.assertTrue(s.is_trusted_staged_request(req))
        a._deadline=0
        self.assertFalse(s.is_trusted_staged_request(req))
        with self.assertRaises(ValueError):self.attach(s,req)
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))

    def test_shared_tick_identity_conflict_stops_without_apply(self):
        cert,s,a,h,old,cap,t,prior,f=self.continue_first();_,req=self.assess(cert,s,f);self.attach(s,req)
        previous=s.records[-1]
        def conflicting_pulse(inner):
            current=replace(previous,observation=replace(previous.observation,window_id='wrong'),recent=None)
            inner.records.append(current);return current
        with patch.object(NativeHeartSession,'step',conflicting_pulse):
            with self.assertRaisesRegex(RuntimeError,'continuation_record_conflict'):s.step()
        self.assertTrue(s.delivery._closed);self.assertEqual(s.heart.state.value,'stopped')
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))

    def test_shared_tick_record_assembly_through_step(self):
        # Narrow pulse-output fixture only: test step's record integration without
        # invoking apply. Main positive witness uses actual continuation/assessor.
        cert,s,a,h,old,cap,t,prior,f=self.continue_first();_,req=self.assess(cert,s,f);self.attach(s,req)
        previous=s.records[-1]
        def pulse_output(inner):
            current=NativeHeartTick(previous.tick,previous.observation,None,None,None,'none','synthetic pulse output')
            inner.records.append(current);return current
        with patch.object(NativeHeartSession,'step',pulse_output):result=s.step()
        self.assertEqual(len(s.records),2);self.assertIs(result.recent,t)
        self.assertEqual([r.tick for r in s.records],[0,1])

if __name__=='__main__':
    names=[n for n in ContinuationTests.__dict__ if n.startswith('test_')]
    result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(ContinuationTests(n) for n in names))
    raise SystemExit(not result.wasSuccessful())
