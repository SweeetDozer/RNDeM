"""Nonphysical synthetic fixture integration; no genuine source is claimed."""
import copy
import json
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.verify_trusted_epistemic_projection import ProjectionTests
from clc.actuation.epistemic_fulfillment import EpistemicRequest, ExperimentalFulfillmentOwner
from clc.experience.trusted_staged_assessment import TrustedStagedAssessment
from clc.patterns import NFPFrame, PatternModality, PatternOrigin, PatternTopology

class BindingTests(ProjectionTests):
    def setUp(self):
        if self._testMethodName == 'test_no_request_does_not_register':
            self.visible_energy_after = 1.
        super().setUp()

    def assessment(self, predicate='P1'):
        cert, session, field = self.ready()
        return TrustedStagedAssessment(cert, session, field, predicate=predicate), session

    def test_positive_actual_assessor_and_preserved_result(self):
        owner, session = self.assessment()
        source_before=self.path.read_bytes()
        partial_before=session.components.retriever.store_path.read_bytes()
        events_before=tuple(session.components.context_manager.memory.events)
        request = owner.assess_and_register()
        self.assertIsNotNone(request)
        self.assertTrue(session.is_trusted_staged_request(request))
        self.assertIs(session._staged_request, request)
        self.assertEqual(owner.result['status'], 'B')
        assessor = ROOT.parent/'RND_Artifacts/RND-049/B/assessor.py'
        result = subprocess.run([sys.executable,'-I','-S','-B',str(assessor)],input=json.dumps(owner.input_packet),text=True,capture_output=True,check=True,timeout=10)
        self.assertEqual(owner.result, json.loads(result.stdout))
        result_copy = owner.result; result_copy['status'] = 'A'
        self.assertEqual(owner.result['status'], 'B')
        packet_copy=owner.input_packet; packet_copy['actions'][0]['baseline']=0
        self.assertTrue(session.is_trusted_staged_request(request))
        self.assertEqual(source_before,self.path.read_bytes())
        self.assertEqual(partial_before,session.components.retriever.store_path.read_bytes())
        self.assertEqual(events_before,tuple(session.components.context_manager.memory.events))
        self.assertEqual(request.action, tuple(owner.result['request']['action']))
        self.assertEqual(request.gap_id, owner.result['request']['competing_identity'])
        self.assertIsNone(session.fulfillment_owner)
        self.assertIsNone(session.components.context_manager.pending_causal_transition)
        self.assertEqual(session.components.world.current_tick, 0)
        with self.assertRaises(ValueError): owner.assess_and_register()
        with self.assertRaises(ValueError): session._register_trusted_staged_request(owner,request)

    def test_no_request_does_not_register(self):
        owner, session = self.assessment(predicate='P0')
        self.assertIsNone(owner.assess_and_register())
        self.assertEqual(owner.result['status'], 'A')
        self.assertIsNone(owner.result['request'])
        self.assertIsNone(session._staged_request)
        self.assertFalse(session.is_trusted_staged_request(None))

    def test_manual_request_and_matching_metadata_do_not_confer_trust(self):
        owner, session = self.assessment()
        window = session._staged_observation
        manual = EpistemicRequest('manual', session.staged_request_provenance(),
                    'experimental.body.normalized_energy.lt_0_75.v1:P1','candidate-2',
                    window.frames[0].values,(1.,0.),time.monotonic()+30)
        session.register_staged_request(manual)
        self.assertFalse(session.is_trusted_staged_request(manual))
        with self.assertRaises(ValueError): session._register_trusted_staged_request(owner, manual)
        with self.assertRaises(ValueError): owner.assess_and_register()
        issuer = object(); grant_owner=ExperimentalFulfillmentOwner('test-owner',issuer,validation_only=False)
        self.assertIsNone(grant_owner.issue(issuer,manual))

    def test_copy_scope_and_cross_session_rejected(self):
        owner, session = self.assessment(); request=owner.assess_and_register()
        with self.assertRaises(TypeError): copy.copy(owner)
        self.assertFalse(session.is_trusted_staged_request(replace(request)))
        self.assertFalse(session.is_trusted_staged_request(replace(request,action=(0.,0.))))
        other=self.session(session.components.retriever.store_path,0,True)
        other.stage_fulfillment_observation()
        with self.assertRaises(ValueError): other._register_trusted_staged_request(owner,request)
        self.assertFalse(other.is_trusted_staged_request(request))

    def test_changed_window_or_context_invalidates_status(self):
        owner, session = self.assessment(); request=owner.assess_and_register()
        window=session._staged_observation
        session.components.context_manager.observe_external_sensory_window(replace(window,window_id='changed-window'))
        self.assertFalse(session.is_trusted_staged_request(request))

    def test_new_pending_transition_invalidates_status(self):
        owner, session = self.assessment(); request=owner.assess_and_register()
        frame=NFPFrame('pending',PatternModality.ACTION,PatternOrigin.ACTION_GENERATED,
                       PatternTopology((2,)),(1.,0.),session.heart.tick)
        session.components.context_manager.observe_action_frame(frame)
        self.assertFalse(session.is_trusted_staged_request(request))

    def test_expired_source_and_request_rejected(self):
        owner, session = self.assessment(); request=owner.assess_and_register()
        with patch('clc.experience.trusted_staged_assessment.time.monotonic', return_value=request.expires_at+1):
            self.assertFalse(session.is_trusted_staged_request(request))
        owner._preparation._owners[0]._deadline=0
        self.assertFalse(session.is_trusted_staged_request(request))
        self.assertFalse(owner._valid_for(session,replace(request,expires_at=time.monotonic()-1),registering=False))

    def test_withheld_data_absent_and_no_operational_authority(self):
        owner, session = self.assessment(); request=owner.assess_and_register()
        packet=json.dumps(owner.input_packet); result=json.dumps(owner.result)
        hidden=owner._preparation._owners[1].proposal
        for ident in hidden.supporting_evidence_ids:
            self.assertNotIn(ident,packet); self.assertNotIn(ident,result)
        for envelope in owner._preparation._owners[1].envelopes:
            if envelope.evidence_id in hidden.supporting_evidence_ids:
                self.assertNotIn(envelope.execution_occurrence_id,packet)
                self.assertNotIn(envelope.execution_occurrence_id,result)
        issuer=object(); grant_owner=ExperimentalFulfillmentOwner('test-owner',issuer,validation_only=False)
        self.assertIsNone(grant_owner.issue(issuer,request));self.assertFalse(grant_owner.admit_resource())
        self.assertIsNone(session.fulfillment_owner)
        self.assertEqual(session.components.world.current_tick,0)

    def test_changed_context_before_registration_is_denied(self):
        owner, session = self.assessment()
        register=session._register_trusted_staged_request
        def change_then_register(assessment, request):
            window=session._staged_observation
            session.components.context_manager.observe_external_sensory_window(replace(window,window_id='other'))
            return register(assessment, request)
        with patch.object(session,'_register_trusted_staged_request',side_effect=change_then_register):
            with self.assertRaises(ValueError): owner.assess_and_register()
        self.assertIsNone(owner.request)
        self.assertIsNone(session._staged_request)

if __name__ == '__main__':
    names = [n for n in BindingTests.__dict__ if n.startswith('test_')]
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(BindingTests(n) for n in names))
    raise SystemExit(not result.wasSuccessful())
