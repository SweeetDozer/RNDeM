"""C-R1 inert fault-detection and freshness tests, never a physical witness.

Frozen-object mutations are explicit fault injections, not ordinary assignment.
Actual projector/assessor/request and isolated operational-domain test permits
are exercised; no world apply/idle is entered. Historical C evidence is untouched.
"""
import json,sys,unittest
from pathlib import Path
from dataclasses import replace
from uuid import uuid4
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_bounded_fulfillment_continuation import ContinuationTests,Status
from clc.actuation.epistemic_fulfillment import ExperimentalFulfillmentOwner
from clc.actuation.synthetic_exploration import OwnedBodyExplorationBinding
from clc.runtime.native_bounded_delivery import DeliveryTrace

class IntegrityTests(ContinuationTests):
    def contour(self):
        self.shared_preparation_world=True
        cert,s,a,h,old,cap,t,prior,f=self.continue_first()
        self.assertEqual((self.source.heart.tick,s.heart.tick),(8,9))
        self.live_contour=(a,h,old,prior)  # acquisition ownership must remain alive
        return cert,s,f

    def mutate_status(self):
        object.__setattr__(self.source.records[0].execution,'status',Status.GUARD_DENIED)

    def assert_no_authority(self,cert,s,f):
        with self.assertRaises(ValueError):self.assess(cert,s,f)
        self.assertIsNone(s._staged_request);self.assertIsNone(s._trusted_staged_assessment)
        self.assertFalse(s.is_trusted_staged_request(None))
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))

    def operational_test_owner(self,s,req,*,attach=False):
        cap=object();o=ExperimentalFulfillmentOwner('isolated-integrity-test',cap,validation_only=False)
        self.addCleanup(o.release_resource)
        grant=o.issue(cap,req,session=s);self.assertIsNotNone(grant)
        if attach:
            self.assertTrue(o.admit_resource());o.relevant=o.applicable=o.protective=o.operational=True
            self.assertIsNotNone(o.attest(cap,grant,session_id=s.session_id,context_values=req.context_values,
                tick=s.heart.tick,expires_at=req.expires_at,relevant=True,applicable=True,protective=True,operational=True))
            body=OwnedBodyExplorationBinding.bind(s.components.world,sensory_shape=(1,3),legal_commands=(req.action,))
            s.attach_staged_fulfillment(o,body_port=body)
        return o,grant,cap

    def test_unchanged_shared_world_actual_assessor_and_immutable_values(self):
        cert,s,f=self.contour();saved=cert._source_content_json
        self.assertIs(type(saved),str);self.assertTrue(cert._retained_source_unchanged(s.heart.tick))
        owner,req=self.assess(cert,s,f);self.assertIsNotNone(req);self.assertTrue(s.is_trusted_staged_request(req))
        self.assertEqual(owner.result['status'],'B');self.assertEqual((self.source.heart.tick,s.heart.tick),(8,9))
        self.assertEqual(saved,cert._source_content_json)
        self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))

    def test_live_world_and_irrelevant_diagnostics_are_not_frozen(self):
        cert,s,f=self.contour()
        object.__setattr__(self.source.records[0],'diagnostic','non-evidential diagnostic update')
        self.source.delivery.journal.append(DeliveryTrace(None,'observer_note','non-evidential'))
        # Target already advanced its shared fixture world8->9 without changing source Heart8.
        _,req=self.assess(cert,s,f);self.assertIsNotNone(req);self.assertTrue(s.is_trusted_staged_request(req))

    def test_initial_certification_rejects_invalid_source_content(self):
        self.mutate_status()
        with self.assertRaises(ValueError):self.ready()

    def test_original_binding_only_waives_shared_world_equality(self):
        cert,s,f=self.contour();owner=self.owners[0];t=self.transitions[0]
        self.assertEqual(owner._binding(t,self.source),'uncertain_world_time')
        self.assertIsInstance(owner._source_binding(t,self.source,require_world_sync=False),tuple)
        self.mutate_status()
        self.assertEqual(owner._source_binding(t,self.source,require_world_sync=False),'world_apply_not_confirmed')
        self.assert_no_authority(cert,s,f)

    def test_equal_json_status_string_still_requires_native_binding(self):
        cert,s,f=self.contour();execution=self.source.records[0].execution
        object.__setattr__(execution,'status',execution.status.value)
        # JSON values alone do not authenticate enum/type/source binding.
        self.assertTrue(cert._retained_source_unchanged(s.heart.tick))
        self.assert_no_authority(cert,s,f)

    def test_owner_deadline_cannot_be_extended(self):
        cert,s,f=self.contour();self.owners[0]._deadline+=60
        self.assert_no_authority(cert,s,f)

    def test_missing_source_transition_rejected(self):
        cert,s,f=self.contour();self.source.components.short_memory._entries=()
        self.assert_no_authority(cert,s,f)

    def test_missing_sensor_lineage_rejected(self):
        cert,s,f=self.contour();self.source.delivery.journal.clear()
        self.assert_no_authority(cert,s,f)

    def test_unrelated_source_owner_rejected(self):
        cert,s,f=self.contour();foreign=self.session(s.components.retriever.store_path,8)
        self.owners[0]._session_ref=lambda:foreign
        self.assert_no_authority(cert,s,f)

    def test_unrelated_world_rejected(self):
        cert,s,f=self.contour();foreign=self.session(s.components.retriever.store_path,8)
        self.source.components=replace(self.source.components,world=foreign.components.world)
        self.assert_no_authority(cert,s,f)

    def test_unrelated_session_cannot_register_or_receive_existing_request(self):
        cert,s,f=self.contour();assessment,req=self.assess(cert,s,f)
        foreign=self.session(s.components.retriever.store_path,9,True);foreign.stage_fulfillment_observation()
        with self.assertRaises(ValueError):foreign._register_trusted_staged_request(assessment,req)
        self.assertFalse(foreign.is_trusted_staged_request(req))

    def test_source_owner_deadline_still_applies(self):
        cert,s,f=self.contour();self.owners[0]._deadline=0
        self.assert_no_authority(cert,s,f)

    def test_authoritative_readback_still_applies(self):
        cert,s,f=self.contour();data=json.loads(self.path.read_text())
        data['experience'].pop(self.owners[0].readback.record.record_id)
        self.path.write_text(json.dumps(data));self.assert_no_authority(cert,s,f)

    def test_withheld_outcomes_and_private_snapshot_not_in_packet(self):
        cert,s,f=self.contour();assessment,req=self.assess(cert,s,f);packet=assessment.input_packet
        hidden=self.owners[1];text=json.dumps(packet)
        for envelope in hidden.envelopes:
            if envelope.evidence_id in hidden.proposal.supporting_evidence_ids:
                self.assertNotIn(envelope.evidence_id,text);self.assertNotIn(envelope.execution_occurrence_id,text)
        self.assertNotIn(str(hidden.readback.record.effect.delta_values[1]),text)
        self.assertEqual(set(packet),{'context','regulation','task','resources','actions','evidence'})
        self.assertNotIn('source_content_json',text);self.assertIsNotNone(req)

    def test_mutation_between_assessor_and_registration_is_rejected(self):
        cert,s,f=self.contour();register=s._register_trusted_staged_request
        def changed(assessment,request):
            self.mutate_status();return register(assessment,request)
        with patch.object(s,'_register_trusted_staged_request',changed):self.assert_no_authority(cert,s,f)

    def test_registered_request_loses_trust_after_content_change_and_cannot_issue(self):
        cert,s,f=self.contour();assessment,req=self.assess(cert,s,f);self.assertTrue(s.is_trusted_staged_request(req))
        self.mutate_status();self.assertFalse(s.is_trusted_staged_request(req))
        cap=object();o=ExperimentalFulfillmentOwner('denied-isolated-test',cap,validation_only=False)
        self.assertIsNone(o.issue(cap,req,session=s))

    def test_content_change_after_issue_prevents_attestation_and_attachment(self):
        cert,s,f=self.contour();_,req=self.assess(cert,s,f);o,grant,cap=self.operational_test_owner(s,req)
        self.mutate_status()
        # Resource allocation is independent and carries no action authority.
        self.assertTrue(o.admit_resource())
        self.assertIsNone(o.attest(cap,grant,session_id=s.session_id,context_values=req.context_values,
            tick=s.heart.tick,expires_at=req.expires_at,relevant=True,applicable=True,protective=True,operational=True))
        with self.assertRaises(ValueError):s.attach_staged_fulfillment(o)
        self.assertEqual(o.attempts,0)

    def test_content_change_after_attachment_prevents_reservation(self):
        cert,s,f=self.contour();_,req=self.assess(cert,s,f);o,grant,_=self.operational_test_owner(s,req,attach=True)
        w=s._staged_observation;self.mutate_status()
        self.assertIsNone(s.exploration.issue(w,tick=s.heart.tick,pending=None,unresolved=False))
        self.assertFalse(o.reserve(grant,w,tick=s.heart.tick,pending=None,unresolved=False))
        self.assertEqual(o.attempts,0)

    def test_content_change_after_reservation_denies_final_apply_gate(self):
        cert,s,f=self.contour();_,req=self.assess(cert,s,f);o,_,_=self.operational_test_owner(s,req,attach=True)
        p=s.exploration;w=s._staged_observation;intent=p.issue(w,tick=s.heart.tick,pending=None,unresolved=False)
        self.assertTrue(p.admit(intent,w,s.components.world));occ=str(uuid4());p.bind_execution(intent,occ)
        receipt=p._new_execution_receipt(intent);receipt.execution_occurrence_id=occ
        self.mutate_status()
        with self.assertRaisesRegex(RuntimeError,'fulfillment_final_gate_denied'):p.enter_apply(intent)
        self.assertFalse(receipt.apply_entry);self.assertEqual((self.fixture_applies,self.fixture_idles),(0,0))
        self.assertEqual(o.attempts,1);self.assertTrue(o.spent)

# Each named case is a distinct permanent test; all use a new isolated contour.
def mutation_case(selector,field,value):
    def test(self):
        cert,s,f=self.contour();target=selector(self)
        identity=id(target);saved=cert._source_content_json
        object.__setattr__(target,field,value)
        self.assertEqual(id(target),identity);self.assertEqual(cert._source_content_json,saved)
        self.assertFalse(cert._retained_source_unchanged(s.heart.tick))
        self.assert_no_authority(cert,s,f)
    return test

execution=lambda x:x.source.records[0].execution
sensor=lambda x:x.owners[0].envelopes[0].sensor_events[0]
MUTATIONS={
 'execution_status':(execution,'status',Status.GUARD_DENIED),
 'execution_error':(execution,'detail','injected error'),
 'execution_source':(execution,'source_experience_id','unrelated'),
 'execution_occurrence':(execution,'execution_occurrence_id',str(uuid4())),
 'execution_intent':(execution,'exploratory_intent','invalid intent'),
 'nested_prediction':(lambda x:execution(x).predicted_effect,'delta_values',(0.,.9,0.)),
 'action_command':(lambda x:execution(x).action_frame,'values',(1.,1.)),
 'action_identity':(lambda x:execution(x).action_frame,'frame_id','different'),
 'actuator_values':(lambda x:execution(x).actuator_signal,'values',(1.,1.)),
 'actuator_tick':(lambda x:execution(x).actuator_signal,'active_tick',99),
 'actuator_source':(lambda x:execution(x).actuator_signal,'source_frame_ref','different'),
 'pending_identity':(lambda x:execution(x).pending_transition,'transition_id','different'),
 'pending_occurrence':(lambda x:execution(x).pending_transition,'execution_occurrence_id',str(uuid4())),
 'pending_time':(lambda x:execution(x).pending_transition,'expected_observation_tick',99),
 'advancement':(lambda x:x.source.records[0],'advancement','idle'),
 'nested_observation_values':(lambda x:x.source.records[0].observation.frames[0],'values',(0.,.1,0.)),
 'sensor_payload_values':(lambda x:sensor(x).payload,'values',(0.,.1,0.)),
 'sensor_payload_tick':(lambda x:sensor(x).payload,'active_tick',99),
 'sensor_snapshot_identity':(lambda x:sensor(x).payload,'snapshot_id',99),
 'delivery_session':(sensor,'session_id','unrelated'),
 'delivery_source':(sensor,'source_id','unrelated'),
 'delivery_stream':(sensor,'stream_id','unrelated'),
 'delivery_identity':(sensor,'delivery_event_id','different'),
 'delivery_sequence':(sensor,'source_sequence',99),
 'delivery_admission_time':(sensor,'admission_tick',99),
 'delivery_occurrence':(lambda x:x.owners[0].envelopes[0].sensor_events[1],'execution_occurrence_id',str(uuid4())),
 'delivery_refs':(sensor,'native_refs',('different',)),
 'delivery_timestamp':(sensor,'source_timestamp',1.),
 'transition_identity':(lambda x:x.transitions[0],'transition_id','different'),
 'envelope_digest':(lambda x:x.owners[0].envelopes[0],'evidence_digest','different'),
 'envelope_nested_execution':(lambda x:x.owners[0].envelopes[0].execution,'status',Status.GUARD_DENIED),
 'envelope_provenance':(lambda x:x.owners[0].envelopes[0],'exploratory_provenance','different'),
}
for name,(selector,field,value) in MUTATIONS.items():
    setattr(IntegrityTests,'test_mutation_'+name,mutation_case(selector,field,value))

if __name__=='__main__':
    names=[n for n in IntegrityTests.__dict__ if n.startswith('test_')]
    result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(IntegrityTests(n) for n in names))
    raise SystemExit(not result.wasSuccessful())
