"""RND042/C bounded factual handoff behavioral contracts; all stores temporary."""
from pathlib import Path
from dataclasses import replace,FrozenInstanceError
import sys,json,tempfile,unittest,weakref,gc,ast
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from clc.action.decision_selector import DecisionSelector
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionCoordinator
from clc.actuation.synthetic_exploration import OwnedBodyExplorationBinding,SyntheticExplorationConfig,SyntheticExplorationAuthorization
from clc.context.context_memory import ContextMemory
from clc.context.context_memory_manager import ContextMemoryManager
from clc.context.context_ops_pool import ContextOpsPool
from clc.context.short_memory import ShortMemory
from clc.core.ids import IdGenerator
from clc.core.pattern_registry import PatternRegistry
from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition,BoundedNativeFactualHandoff,FactualRetentionLimits,HistoricalFactualReadout
from clc.experience.expsm_native_create import NFPExpSMCreateWriter
from clc.experience.evidence import ExperienceEvidenceComparison
from clc.expsm.expsm_activation_module import ExpSMActivationModule
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetriever,NFPExpSMRetrievalConfig
from clc.runtime.memory_mutation_policy import policy_for_profile
from clc.runtime.native_bounded_delivery import NativeDeliverySession,DeliveryLimits
from clc.runtime.native_heart_session import NativeHeartComponents
from clc.system.mode_action_guard import ModeActionGuard
from clc.system.system_state import SystemState
from clc.transduction import VisualFieldSnapshot

class NumericPort:
    """Owned deterministic source with genuine hidden-phase conflicting effects."""
    def __init__(self):self.current_tick=0;self.serial=0;self.applies=[];self.idles=0
    def snapshot(self):
        self.serial+=1
        return VisualFieldSnapshot((1,3),((.2,.3,.2,.4)[self.current_tick%4],.4,.6),self.current_tick,self.serial)
    def apply_actuator_signal(self,signal):
        if signal.active_tick!=self.current_tick or signal.values!=(0.,0.):raise ValueError('invalid neutral actuator')
        self.applies.append(signal);self.current_tick+=1
    def advance_idle(self,*,expected_tick):
        if expected_tick!=self.current_tick:raise ValueError('invalid idle tick')
        self.idles+=1;self.current_tick+=1

def make_runtime(root,*,world=None,actions=10,max_ticks=13,ingress=None,sample_enabled=None):
    root.mkdir();path=root/'ExpSM.json';path.write_text(json.dumps({'experience':{},'reflexes':{}}));ids=IdGenerator();registry=PatternRegistry(root/'manifest.json');world=NumericPort() if world is None else world
    c=NativeHeartComponents(world,ContextMemoryManager(ContextMemory(ids,registry),ContextOpsPool()),NFPExpSMRetriever(path),NFPExpSMRetrievalConfig(1.),ExpSMActivationModule(ids,registry,path),DecisionSelector(ids),NFPRememberedActionExecutionCoordinator(ids,ModeActionGuard(registry)),ShortMemory(8,10),SystemState(mode='active'))
    s=NativeDeliverySession(c,max_ticks=max_ticks,limits=DeliveryLimits(journal_capacity=1024),ingress=ingress,sample_enabled=sample_enabled,exploration_config=SyntheticExplorationConfig('factual-fixed',((0.,0.),),actions,actions),exploration_authorization=SyntheticExplorationAuthorization('factual-owner','explicit-bootstrap','factual-fixed'),exploration_body_port=OwnedBodyExplorationBinding.bind(world,sensory_shape=(1,3),legal_commands=((0.,0.),)))
    writer=NFPExpSMCreateWriter(path,policy_for_profile('mutating_memory',memory_root=root,memory_is_temporary=True));owner=BoundedNativeAcquisition(s,isolated_root=root,writer=writer)
    return dict(session=s,owner=owner,writer=writer,path=path)

class NativeFactualHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='rnd042c-test-');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.serial=0
    def case(self,**options):
        self.serial+=1;return make_runtime(self.root/str(self.serial),**options)
    def first(self,**options):
        x=self.case(**options);s=x['session'];h=BoundedNativeFactualHandoff(s,capture_authorized=True);s.start();s.step();s.step();return x,h,s.records[1].recent
    def test_default_off_equivalence(self):
        arms=[]
        for disabled in (False,True):
            x=self.case();s=x['session'];o=x['owner'];h=BoundedNativeFactualHandoff(s) if disabled else None;rows=[];s.start()
            while s.heart.admission_open:
                r=s.step()
                if r.recent:
                    status=o.admit(r.recent).status
                    if h:self.assertEqual(h.capture(r.recent).status,'capture_disabled')
                else:status=None
                rows.append((r.tick,r.observation.frames[0].values,r.execution is not None,r.advancement,status))
            if h:self.assertEqual(h.capture_call_count,0);self.assertFalse(h.readout(current_tick=s.heart.tick).observations)
            arms.append(rows)
        self.assertEqual(*arms)
    def test_single_genuine_fact_without_operational_inflation(self):
        x,h,t=self.first(actions=1);o=x['owner'];a=o.admit(t);self.assertEqual(a.status,'admitted');self.assertEqual(h.capture(t).status,'captured_fact');read=h.readout(current_tick=1);self.assertEqual(len(read.observations),1);self.assertIs(read.observations[0].transition,t);self.assertEqual(o.candidates[0].support_count,1);self.assertIsNone(o.request);self.assertFalse(o.attempted)
    def test_capture_continues_after_terminal_acquisition(self):
        x=self.case(actions=10);s=x['session'];o=x['owner'];h=BoundedNativeFactualHandoff(s,capture_authorized=True);statuses=[];captures=[];s.start()
        while s.heart.admission_open:
            r=s.step()
            if r.recent:statuses.append(o.admit(r.recent).status);captures.append(h.capture(r.recent).status)
        self.assertEqual(statuses,['admitted']*8+['stopped_evidence_budget']*2);self.assertEqual(captures,['captured_fact']*10);self.assertEqual(len(o.envelopes),8);self.assertEqual(o.state,'stopped_evidence_budget');self.assertFalse(o.attempted)
    def test_duplicate_after_factual_eviction_is_not_reinserted(self):
        x=self.case(actions=3,max_ticks=6);s=x['session'];h=BoundedNativeFactualHandoff(s,capture_authorized=True,limits=FactualRetentionLimits(capacity=1,dedup_entries=3));s.start();s.step();s.step();t=s.records[1].recent;self.assertEqual(h.capture(t).status,'captured_fact');s.step();self.assertEqual(h.capture(s.records[2].recent).status,'captured_fact');before=h.readout(current_tick=2);self.assertEqual(h.capture(t).status,'duplicate');self.assertEqual(h.readout(current_tick=2),before);self.assertEqual(h.dedup_count,2)
    def test_missing_and_incompatible_packet_are_rejected(self):
        x,h,t=self.first();self.assertEqual(h.capture(None).status,'invalid_transition');self.assertEqual(h.capture(t.before_sensory_window).status,'invalid_transition');self.assertFalse(h.readout(current_tick=1).observations)
    def test_foreign_and_detached_source_are_rejected(self):
        x,h,t=self.first();y,hy,foreign=self.first();self.assertEqual(h.capture(foreign).status,'transition_not_retained');self.assertEqual(h.capture(replace(t)).status,'transition_not_retained');self.assertEqual(h.dedup_count,0)
    def test_missing_sensor_provenance_is_not_fabricated(self):
        x,h,t=self.first();x['session'].delivery.journal.clear();self.assertEqual(h.capture(t).status,'sensor_provenance_unavailable');self.assertEqual(h.dedup_count,0)
    def test_actual_conflicting_consequences_remain_separate(self):
        x=self.case(actions=3,max_ticks=6);s=x['session'];h=BoundedNativeFactualHandoff(s,capture_authorized=True);s.start()
        for _ in range(4):
            r=s.step()
            if r.recent:self.assertEqual(h.capture(r.recent).status,'captured_fact')
        observations=h.readout(current_tick=3).observations;self.assertEqual(len(observations),3);q=ExperienceEvidenceComparison.compare(observations[0].evidence,observations[2].evidence);self.assertEqual((q.context_similarity,q.action_similarity),(1.,1.));self.assertLess(q.effect_similarity,1.);self.assertNotEqual(observations[0].execution_occurrence_id,observations[2].execution_occurrence_id)
    def test_capacity_and_age_are_existing_finite_shortmemory_rules(self):
        x=self.case(actions=3,max_ticks=9);s=x['session'];h=BoundedNativeFactualHandoff(s,capture_authorized=True,limits=FactualRetentionLimits(capacity=2,max_age_ticks=3));s.start()
        for _ in range(8):
            r=s.step()
            if r.recent:h.capture(r.recent)
            read=h.readout(current_tick=r.tick)
            if r.tick==3:self.assertEqual(len(read.observations),2)
            if r.tick==6:self.assertEqual(len(read.observations),1)
        self.assertFalse(read.observations);self.assertEqual(h.dedup_count,3)
    def test_dedup_budget_stops_without_new_storage(self):
        x=self.case(actions=3,max_ticks=6);s=x['session'];h=BoundedNativeFactualHandoff(s,capture_authorized=True,limits=FactualRetentionLimits(capacity=1,dedup_entries=2));s.start();statuses=[]
        for _ in range(4):
            r=s.step()
            if r.recent:statuses.append(h.capture(r.recent).status)
        self.assertEqual(statuses,['captured_fact','captured_fact','stopped_dedup_budget']);self.assertEqual(h.dedup_count,2);self.assertEqual(len(h.readout(current_tick=3).observations),1)
    def test_capture_call_budget_is_finite(self):
        x,h,t=self.first();h=BoundedNativeFactualHandoff(x['session'],capture_authorized=True,limits=FactualRetentionLimits(capture_calls=2));self.assertEqual(h.capture(None).status,'invalid_transition');self.assertEqual(h.capture(None).status,'invalid_transition');self.assertEqual(h.capture(t).status,'stopped_capture_budget');self.assertEqual(h.capture_call_count,2)
    def test_historical_readout_has_no_operational_authority(self):
        x,h,t=self.first();h.capture(t);read=h.readout(current_tick=1);self.assertIsInstance(read,HistoricalFactualReadout)
        with self.assertRaises(FrozenInstanceError):read.scope='live'
        self.assertEqual(x['owner'].admit(read).status,'invalid_transition');self.assertFalse(x['owner'].envelopes);self.assertFalse(x['owner'].attempted);self.assertEqual(json.loads(x['path'].read_text())['experience'],{})
        tree=ast.parse((ROOT/'clc/experience/bounded_native_acquisition.py').read_text());cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='BoundedNativeFactualHandoff');calls={n.func.attr for n in ast.walk(cls) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)};self.assertFalse(calls&{'admit','prepare','create','select_native','execute','apply_actuator_signal'})
    def test_completed_source_capture_stays_closed_historical_readout_survives(self):
        x,h,t=self.first(actions=1);h.capture(t);s=x['session'];s.stop();self.assertEqual(h.capture(t).status,'source_closed');s.resume();self.assertEqual(h.capture(t).status,'source_closed');self.assertEqual(len(h.readout(current_tick=2).observations),1)
    def test_source_session_world_owner_release_and_finite_historical_expiry(self):
        x,h,t=self.first(actions=1);h.capture(t);sw=weakref.ref(x['session']);ww=weakref.ref(x['session'].components.world);ow=weakref.ref(x['owner']);del x;gc.collect();self.assertIsNone(sw());self.assertIsNone(ww());self.assertIsNone(ow());self.assertEqual(len(h.readout(current_tick=49).observations),1);self.assertEqual(h.capture(t).status,'source_unavailable');self.assertFalse(h.readout(current_tick=50).observations)
    def test_negative_fixture_uuid_error_is_distinct_from_source_rejection(self):
        x,h,t=self.first()
        with self.assertRaises(ValueError):replace(t,execution_occurrence_id='incompatible')
        self.assertEqual(h.capture_call_count,0);self.assertEqual(h.capture(replace(t)).status,'transition_not_retained')
    def test_monotonic_readout_and_capture_order(self):
        x=self.case(actions=3,max_ticks=6);s=x['session'];h=BoundedNativeFactualHandoff(s,capture_authorized=True);s.start();s.step();s.step();t=s.records[1].recent;s.step();self.assertEqual(h.capture(s.records[2].recent).status,'captured_fact');self.assertEqual(h.capture(t).status,'nonchronological_transition')
        for tick in (1,True,-1,99):
            with self.assertRaises(ValueError):h.readout(current_tick=tick)
    def test_explicit_close_does_not_erase_history(self):
        x,h,t=self.first();h.capture(t);self.assertEqual(h.close_capture(),'capture_closed');self.assertEqual(h.capture(t).status,'capture_closed');self.assertEqual(len(h.readout(current_tick=1).observations),1)
    def test_limits_and_authorization_are_explicit(self):
        for options in ({'capacity':0},{'capacity':9,'dedup_entries':8},{'dedup_entries':65},{'capture_calls':129},{'max_values':4097},{'max_age_ticks':True}):
            with self.assertRaises(ValueError):FactualRetentionLimits(**options)
        x=self.case()
        with self.assertRaises(TypeError):BoundedNativeFactualHandoff(x['session'],capture_authorized='yes')

if __name__=='__main__':unittest.main(verbosity=2)
