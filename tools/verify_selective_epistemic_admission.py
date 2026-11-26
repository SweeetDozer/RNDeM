"""Synthetic source and inert world. No actuator or world advancement calls."""
import sys
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.verify_trusted_staged_assessment import BindingTests
from clc.actuation.epistemic_fulfillment import ExperimentalFulfillmentOwner, EpistemicRequest, FulfillmentPolicy
from clc.actuation.synthetic_exploration import OwnedBodyExplorationBinding
from clc.runtime.native_heart_session import NativeHeartSession

class AdmissionTests(BindingTests):
    def setUp(self):
        if self._testMethodName == 'test_actual_no_request_cannot_issue':
            self.visible_energy_after=1.
        super().setUp()

    def staged(self):
        assessment, session=self.assessment(); request=assessment.assess_and_register()
        self.assertIsNotNone(request)
        return assessment,session,request

    def issue(self,session,request):
        cap=object(); owner=ExperimentalFulfillmentOwner('fixture-issuer',cap,validation_only=False)
        grant=owner.issue(cap,request,session=session)
        self.assertIsNotNone(grant)
        return owner,grant,cap

    def attach(self,session,owner,grant,cap):
        self.assertTrue(owner.admit_resource())
        owner.relevant=owner.applicable=owner.protective=owner.operational=True
        self.assertIsNotNone(owner.attest(cap,grant,session_id=session.session_id,
            context_values=grant.request.context_values,tick=session.heart.tick,
            expires_at=grant.request.expires_at,relevant=True,applicable=True,protective=True,operational=True))
        body=OwnedBodyExplorationBinding.bind(session.components.world,sensory_shape=(1,3),legal_commands=(grant.request.action,))
        session.attach_staged_fulfillment(owner,body_port=body)

    def test_positive_actual_assessor_to_nonexecuting_admission(self):
        assessment,s,request=self.staged(); before=self.path.read_bytes(); window=s._staged_observation
        self.assertEqual(assessment.result['status'],'B'); self.assertIsNone(s.fulfillment_owner)
        owner,grant,cap=self.issue(s,request)
        self.assertFalse(owner.lease)
        self.attach(s,owner,grant,cap)
        policy=s.exploration
        self.assertTrue(owner.permitted(grant,window,tick=s.heart.tick,pending=None,unresolved=False))
        intent=policy.issue(window,tick=s.heart.tick,pending=None,unresolved=False)
        self.assertIsNotNone(intent)
        self.assertTrue(policy.admit(intent,window,s.components.world))
        self.assertFalse(policy.admit(intent,window,s.components.world))
        self.assertEqual((owner.attempts,owner.possible_occurrences),(1,0))
        self.assertEqual(s.components.world.current_tick,0); self.assertEqual(before,self.path.read_bytes())

    def test_direct_manual_forged_no_request_and_untrusted_issuer(self):
        _,s,request=self.staged();cap=object();owner=ExperimentalFulfillmentOwner('test',cap,validation_only=False)
        self.assertIsNone(owner.issue(object(),request,session=s))
        self.assertIsNone(owner.issue(cap,request))
        self.assertIsNone(owner.issue(cap,replace(request),session=s))
        self.assertIsNone(owner.issue(cap,None,session=s))
        other=self.session(s.components.retriever.store_path,0,True);w=other.stage_fulfillment_observation()
        manual=EpistemicRequest('manual',other.staged_request_provenance(),'task','candidate-2',w.frames[0].values,request.action,time.monotonic()+20)
        other.register_staged_request(manual)
        self.assertIsNone(owner.issue(cap,manual,session=other))
        self.assertIsNone(other._trusted_staged_assessment)

    def test_cross_session_and_duplicate_grant_denied(self):
        _,s,request=self.staged(); other=self.session(s.components.retriever.store_path,0,True)
        other.stage_fulfillment_observation();cap=object();o=ExperimentalFulfillmentOwner('first',cap,validation_only=False)
        self.assertIsNone(o.issue(cap,request,session=other))
        grant=o.issue(cap,request,session=s);self.assertIsNotNone(grant)
        cap2=object();second=ExperimentalFulfillmentOwner('second',cap2,validation_only=False)
        self.assertIsNone(second.issue(cap2,request,session=s));self.assertIsNone(o.issue(cap,request,session=s))
        with self.assertRaises(ValueError): NativeHeartSession(other.components,max_ticks=2,fulfillment_owner=o)

    def test_mutated_same_object_and_stale_source_denied(self):
        assessment,s,request=self.staged();cap=object();o=ExperimentalFulfillmentOwner('test',cap,validation_only=False)
        original=request.action
        object.__setattr__(request,'action',(0.,0.))
        self.assertIsNone(o.issue(cap,request,session=s))
        object.__setattr__(request,'action',original)
        assessment._preparation._owners[0]._deadline=0
        self.assertIsNone(o.issue(cap,request,session=s))

    def test_actual_no_request_cannot_issue(self):
        assessment,s=self.assessment(predicate='P0')
        self.assertIsNone(assessment.assess_and_register())
        self.assertIsNone(assessment.result['request'])
        cap=object();o=ExperimentalFulfillmentOwner('test',cap,validation_only=False)
        self.assertIsNone(o.issue(cap,assessment.request,session=s))

    def test_forged_grant_and_post_issue_scope_change(self):
        _,s,request=self.staged();owner,grant,cap=self.issue(s,request)
        owner.grant=replace(grant)
        self.assertFalse(owner.admit_resource())
        self.assertIsNone(owner.attest(cap,owner.grant,session_id=s.session_id,context_values=request.context_values,
            tick=0,expires_at=request.expires_at,relevant=True,applicable=True,protective=True,operational=True))
        owner.grant=grant
        original_issuer=grant.issuer_id
        object.__setattr__(grant,'issuer_id','modified')
        self.assertFalse(owner.admit_resource())
        object.__setattr__(grant,'issuer_id',original_issuer)
        self.attach(s,owner,grant,cap)
        object.__setattr__(request,'gap_id','modified')
        self.assertFalse(owner.permitted(grant,s._staged_observation,tick=0,pending=None,unresolved=False))

    def test_resource_and_independent_veto(self):
        _,s,request=self.staged(); owner,grant,cap=self.issue(s,request)
        self.assertFalse(owner.permitted(grant,s._staged_observation,tick=0,pending=None,unresolved=False))
        self.attach(s,owner,grant,cap); window=s._staged_observation
        owner.protective=False
        self.assertFalse(owner.permitted(grant,window,tick=0,pending=None,unresolved=False))
        owner.protective=True;owner.operational=False
        self.assertFalse(owner.permitted(grant,window,tick=0,pending=None,unresolved=False))

    def test_expiry_and_cancel(self):
        _,s,request=self.staged();owner,grant,cap=self.issue(s,request);self.attach(s,owner,grant,cap)
        with patch('clc.actuation.epistemic_fulfillment.time.monotonic',return_value=request.expires_at+1):
            self.assertFalse(owner.permitted(grant,s._staged_observation,tick=0,pending=None,unresolved=False))
        owner.cancel()
        self.assertFalse(owner.permitted(grant,s._staged_observation,tick=0,pending=None,unresolved=False))

    def test_final_preapply_rechecks_changed_context(self):
        _,s,request=self.staged(); owner,grant,cap=self.issue(s,request);self.attach(s,owner,grant,cap)
        p=s.exploration;w=s._staged_observation;intent=p.issue(w,tick=0,pending=None,unresolved=False)
        self.assertTrue(p.admit(intent,w,s.components.world));occ=str(uuid4());p.bind_execution(intent,occ)
        receipt=p._new_execution_receipt(intent);receipt.execution_occurrence_id=occ
        s.components.context_manager.observe_external_sensory_window(replace(w,window_id='changed'))
        with self.assertRaisesRegex(RuntimeError,'fulfillment_final_gate_denied'):p.enter_apply(intent)
        self.assertFalse(receipt.apply_entry);self.assertEqual(s.components.world.current_tick,0)

    def test_revalidation_after_staged_window_consumed(self):
        _,s,request=self.staged(); owner,grant,cap=self.issue(s,request);self.attach(s,owner,grant,cap)
        window=s._staged_observation
        # Mirrors the session's handoff during its first pulse; no pulse runs.
        s._staged_observation=None
        self.assertTrue(owner.permitted(grant,window,tick=0,pending=None,unresolved=False))
        self.assertEqual(s.components.world.current_tick,0)

    def test_cancel_before_attachment_is_terminal_for_this_grant(self):
        _,s,request=self.staged();owner,grant,cap=self.issue(s,request)
        self.assertTrue(owner.admit_resource())
        owner.relevant=owner.applicable=owner.protective=owner.operational=True
        self.assertIsNotNone(owner.attest(cap,grant,session_id=s.session_id,context_values=request.context_values,
            tick=0,expires_at=request.expires_at,relevant=True,applicable=True,protective=True,operational=True))
        owner.cancel()
        with self.assertRaises(ValueError):s.attach_staged_fulfillment(owner)
        self.assertEqual(owner.attempts,0)

if __name__=='__main__':
    names=[n for n in AdmissionTests.__dict__ if n.startswith('test_')]
    result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(AdmissionTests(n) for n in names))
    raise SystemExit(not result.wasSuccessful())
