"""Synthetic source lineage only; no world execution or genuine certificate."""
import json
import sys
import tempfile
import unittest
import subprocess
from pathlib import Path
from uuid import uuid4
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from clc.action.decision_selector import DecisionSelector
from clc.actuation.motor import ActionTransducer
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionCoordinator, NFPRememberedActionExecutionResult as Execution, NFPRememberedActionExecutionStatus as Status
from clc.context.causal_transition import PendingCausalTransition, RecentCausalTransition
from clc.context.context_memory import ContextMemory
from clc.context.context_memory_manager import ContextMemoryManager
from clc.context.context_ops_pool import ContextOpsPool
from clc.context.short_memory import ShortMemory
from clc.core.ids import IdGenerator
from clc.core.pattern_registry import PatternRegistry
from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
from clc.experience.expsm_native_create import NFPExpSMCreateWriter
from clc.experience.expsm_representation import SerializedObservedEffectV1
from clc.experience.trusted_epistemic_projection import TrustedEpistemicPreparation, ProjectionError
from clc.expsm.expsm_activation_module import ExpSMActivationModule
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetriever, NFPExpSMRetrievalConfig
from clc.field.active_context_field import ActiveContextField
from clc.field.field_updater import FieldUpdater
from clc.homeostasis.experimental_body_energy import assess_body_energy
from clc.homeostasis.homeostasis_module import HomeostasisModule
from clc.patterns import NFPFrame, NFPWindow, PatternModality, PatternOrigin, PatternTopology
from clc.runtime.memory_mutation_policy import policy_for_profile
from clc.runtime.native_bounded_delivery import NativeDeliverySession, DeliveryLimits, DeliveryEvent, DeliveryTrace, Port
from clc.runtime.native_heart_session import NativeHeartComponents, NativeHeartTick
from clc.system.mode_action_guard import ModeActionGuard
from clc.system.system_state import SystemState
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer

class InertWorld:
    def __init__(self, tick): self.current_tick = tick
    def snapshot(self): return VisualFieldSnapshot((1,3), (0., .7, 0.), self.current_tick, 999)
    def apply_actuator_signal(self, *args): raise AssertionError('world apply forbidden')
    def advance_idle(self, *args): raise AssertionError('world advance forbidden')

class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='projection-fixture-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root/'store.json'
        self.path.write_text(json.dumps(dict(experience={}, reflexes={})))
        self.source = self.session(self.path, 8)
        self.writer = NFPExpSMCreateWriter(self.path, policy_for_profile('mutating_memory', memory_root=self.root, memory_is_temporary=True))
        self.owners = tuple(BoundedNativeAcquisition(self.source, isolated_root=self.root, writer=self.writer) for _ in range(2))
        self.transitions = []
        # Explicitly synthetic fixture records. No world method produces these.
        for i in range(4):
            tick = i*2; action_values = ((0.,0.),(1.,0.))[i//2]; occurrence = str(uuid4())
            before_snap = VisualFieldSnapshot((1,3), (0.,.7,0.), tick, tick+1)
            after_snap = VisualFieldSnapshot((1,3), (0.,getattr(self, 'visible_energy_after', .65) if i<2 else .66,0.), tick+1, tick+2)
            before = NFPWindow('before-'+str(i), (VisualFieldTransducer().transduce(before_snap, frame_id='b'+str(i)),))
            after = NFPWindow('after-'+str(i), (VisualFieldTransducer().transduce(after_snap, frame_id='a'+str(i)),))
            action = NFPFrame('action-'+str(i), PatternModality.ACTION, PatternOrigin.ACTION_GENERATED, PatternTopology((2,)), action_values, tick)
            pending = PendingCausalTransition('transition-'+str(i), before, action, tick, tick+1, occurrence)
            recent = RecentCausalTransition(pending.transition_id, before, action, after, tick, tick+1, occurrence)
            signal = ActionTransducer().transduce(action)
            execution = Execution(Status.ACTION_EXECUTED_OBSERVATION_PENDING, source_experience_id='fixture-prior', action_frame=action, before_context_at_T=before, predicted_effect=SerializedObservedEffectV1('visual',(1,3),(0.,0.,0.)), actuator_signal=signal, pending_transition=pending, execution_occurrence_id=occurrence)
            self.source.records.extend((NativeHeartTick(tick,before,None,None,execution,'actuator','synthetic'), NativeHeartTick(tick+1,after,recent,None,None,'idle','synthetic')))
            self.source.components.short_memory.remember(recent, current_tick=8)
            for snap, window, port, occ in ((before_snap,before,Port.SENSORY,None),(after_snap,after,Port.CONSEQUENCE,occurrence)):
                event=DeliveryEvent(self.source.session_id,self.source.delivery.VISUAL_SOURCE,self.source.delivery.VISUAL_STREAM,'event-'+str(snap.snapshot_id),port,snap.snapshot_id,None,snap.active_tick,0,(),occ,snap)
                self.source.delivery.journal.append(DeliveryTrace(event,'native_admitted',window.window_id))
            self.transitions.append(recent)
        for index, owner in enumerate(self.owners):
            admitted = [owner.admit(t) for t in self.transitions]
            self.assertTrue(all(a.status=='admitted' for a in admitted), [a.status for a in admitted])
            owner.seal(); self.assertIsNotNone(owner.prepare(admitted[index*2].candidate_id))
            self.assertEqual(owner.create(test_owner_authorized=True).status.value, 'created')
        self.window = self.transitions[0].before_sensory_window

    def session(self,path,tick,staging=False):
        ids=IdGenerator(); reg=PatternRegistry(self.root/('manifest-'+str(tick)+'.json'))
        manager=ContextMemoryManager(ContextMemory(ids,reg),ContextOpsPool())
        c=NativeHeartComponents(InertWorld(tick),manager,NFPExpSMRetriever(path),NFPExpSMRetrievalConfig(1.),ExpSMActivationModule(ids,reg,path),DecisionSelector(ids,decision_threshold=.35),NFPRememberedActionExecutionCoordinator(ids,ModeActionGuard(reg)),ShortMemory(16,32),SystemState(mode='active'))
        return NativeDeliverySession(c,max_ticks=4,initial_tick=tick,limits=DeliveryLimits(journal_capacity=128),fulfillment_staging=staging)

    def ready(self):
        certificate=TrustedEpistemicPreparation(self.source,self.owners,self.window,(1.,0.))
        data=json.loads(self.path.read_text()); del data['experience'][self.owners[1].readback.record.record_id]
        path=self.root/'partial.json';path.write_text(json.dumps(data))
        stage=self.session(path,0,True); w=stage.stage_fulfillment_observation(); m=stage.components.context_manager
        home=HomeostasisModule(m.memory.id_gen,m.memory.pattern_registry)
        m.ops_pool.extend(home.run_body_energy(0,assess_body_energy(w,0),enabled=True));m.apply_pending()
        field=ActiveContextField();FieldUpdater(m.memory.pattern_registry).update_from_memory(0,m.memory,field)
        return certificate,stage,field

    def test_positive_and_no_withheld_outcome(self):
        cert,s,f=self.ready(); packet=cert.project(s,f,predicate='P1')
        self.assertEqual(set(packet),{'context','regulation','task','resources','actions','evidence'})
        self.assertEqual(len(packet['actions']),2);self.assertEqual(len(packet['evidence']),1)
        hidden=self.owners[1].proposal
        text=json.dumps(packet)
        for v in (*hidden.supporting_evidence_ids, *(e.execution_occurrence_id for e in self.owners[1].envelopes if e.evidence_id in hidden.supporting_evidence_ids)):
            self.assertNotIn(v,text)
        self.assertNotIn(str(self.owners[1].readback.record.effect.delta_values[1]),text)
        self.assertTrue(all(a['baseline_certified'] and a['eligible'] for a in packet['actions']))
        assessor=ROOT.parent/'RND_Artifacts/RND-049/B/assessor.py'
        result=subprocess.run([sys.executable,'-I','-B',str(assessor)],input=json.dumps(packet),text=True,capture_output=True,check=True,timeout=10)
        self.assertIn(json.loads(result.stdout)['status'], ('A','B'))

    def test_rejects_unsupported_owner_and_missing_lineage(self):
        with self.assertRaises(ProjectionError): TrustedEpistemicPreparation(self.source,(object(),self.owners[1]),self.window,(1.,0.))
        self.owners[0].proposal=replace(self.owners[0].proposal,support_count=1)
        with self.assertRaises(ProjectionError): TrustedEpistemicPreparation(self.source,self.owners,self.window,(1.,0.))

    def test_rejects_stale_source(self):
        cert,s,f=self.ready()
        self.owners[0]._deadline=0
        with self.assertRaises(ProjectionError):cert.project(s,f,predicate='P1')

    def test_rejects_mismatched_context(self):
        cert,s,f=self.ready()
        other=self.session(s.components.retriever.store_path,0,True)
        other.components.world.snapshot=lambda: VisualFieldSnapshot((1,3),(0.,.6,0.),0,888)
        other.stage_fulfillment_observation()
        with self.assertRaises(ProjectionError):cert.project(other,f,predicate='P1')

    def test_missing_envelope_rejected(self):
        owner=self.owners[0]
        owner._envelopes.pop(owner.envelopes[0].execution_occurrence_id)
        with self.assertRaises(ProjectionError): TrustedEpistemicPreparation(self.source,self.owners,self.window,(1.,0.))

    def test_baseline_cannot_be_asserted_by_caller(self):
        # The source activation and readback must agree; arbitrary record edits
        # do not certify either the requested baseline or eligibility.
        owner=self.owners[0]
        owner.readback=replace(owner.readback,record=replace(owner.readback.record,
            operational=replace(owner.readback.record.operational, confidence=0.)))
        with self.assertRaises(ProjectionError): TrustedEpistemicPreparation(self.source,self.owners,self.window,(1.,0.))

    def test_unowned_native_candidate_is_not_certified(self):
        data=json.loads(self.path.read_text())
        data['experience']['99']=dict(next(iter(data['experience'].values())))
        self.path.write_text(json.dumps(data))
        with self.assertRaises(ProjectionError): TrustedEpistemicPreparation(self.source,self.owners,self.window,(1.,0.))

    def test_source_baseline_change_after_certificate_rejected(self):
        cert,s,f=self.ready()
        data=json.loads(self.path.read_text())
        data['experience'][self.owners[0].readback.record.record_id]['confidence']=0.
        self.path.write_text(json.dumps(data))
        with self.assertRaises(ProjectionError):cert.project(s,f,predicate='P1')

    def test_withheld_record_must_be_absent_from_current_store(self):
        cert,s,f=self.ready()
        s.components.retriever.store_path.write_text(self.path.read_text())
        with self.assertRaises(ProjectionError):cert.project(s,f,predicate='P1')

    def test_current_pressure_must_be_native_and_committed(self):
        cert,s,f=self.ready()
        s.components.context_manager.memory.events.clear()
        with self.assertRaises(ProjectionError):cert.project(s,f,predicate='P1')

if __name__ == '__main__': unittest.main(verbosity=2)
