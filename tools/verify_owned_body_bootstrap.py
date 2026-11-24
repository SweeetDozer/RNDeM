"""RND-038/B: opt-in owned numeric port contract and genuine native lifecycle."""
from pathlib import Path
from dataclasses import replace
import sys,tempfile,unittest,weakref,gc
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from clc.actuation.synthetic_exploration import OwnedBodyExplorationBinding as Binding,SyntheticExplorationConfig as Config,SyntheticExplorationAuthorization as Authorization,SyntheticExplorationPolicy as Policy
from clc.runtime.native_bounded_delivery import NativeDeliverySession
from clc.transduction import VisualFieldSnapshot
from scenarios.first_native_acquired_experience_loop import make_session

class NumericPort:
    def __init__(self):self.current_tick=0;self.value=.2;self.serial=0;self.applies=[];self.idles=0
    def snapshot(self):
        self.serial+=1
        return VisualFieldSnapshot((1,3),(self.value,.4,.6),self.current_tick,self.serial)
    def apply_actuator_signal(self,signal):
        if signal.active_tick!=self.current_tick or signal.values!=(0.,1.):raise ValueError('illegal signal')
        self.applies.append(signal);self.value+=.1;self.current_tick+=1
    def advance_idle(self,*,expected_tick):
        if expected_tick!=self.current_tick:raise ValueError('bad idle')
        self.idles+=1;self.current_tick+=1

class OwnedBodyBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='rnd038b-test-');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
    def setup(self,*,authorized=True,binding=True,port=None,commands=((0.,1.),),sample_enabled=None):
        base,writer,path=make_session(self.root/'case')
        world=port or NumericPort();c=replace(base.components,world=world)
        contract=Binding.bind(world,sensory_shape=(1,3),legal_commands=((0.,1.),)) if binding else None
        session=NativeDeliverySession(c,max_ticks=2,exploration_config=Config('body',commands,1,1),exploration_authorization=Authorization('test','permit','body') if authorized else None,exploration_body_port=contract,sample_enabled=sample_enabled)
        return session,world
    def test_real_execution_and_next_tick_capture(self):
        s,w=self.setup();s.run();x=s.records[0].execution;t=s.records[1].recent
        self.assertEqual(len(w.applies),1);self.assertEqual(w.idles,1)
        self.assertEqual(s.records[0].observation.frames[0].values,(.2,.4,.6))
        self.assertEqual(t.after_sensory_window.frames[0].values,(.2+.1,.4,.6))
        self.assertEqual(t.execution_occurrence_id,x.execution_occurrence_id)
        self.assertIs(t.action_frame,x.action_frame);self.assertIsNone(x.source_experience_id);self.assertIsNone(x.predicted_effect)
        self.assertEqual(tuple(s.components.short_memory.snapshot()),(t,))
    def test_default_still_rejects_numeric_port(self):
        with self.assertRaisesRegex(ValueError,'only SyntheticClosedLoopVisualWorld'):self.setup(binding=False)
    def test_unsupported_lifecycle_rejected(self):
        with self.assertRaisesRegex(ValueError,'lifecycle'):Binding.bind(object(),sensory_shape=(1,3),legal_commands=((0.,1.),))
    def test_illegal_config_command_rejected(self):
        with self.assertRaisesRegex(ValueError,'binding'):self.setup(commands=((1.,0.),))
    def test_no_authorization_no_action(self):
        s,w=self.setup(authorized=False);s.run();self.assertEqual(w.applies,[]);self.assertTrue(all(r.execution is None for r in s.records))
    def test_wrong_observation_shape_cannot_issue(self):
        s,w=self.setup();s.exploration._body_port=Binding.bind(w,sensory_shape=(3,1),legal_commands=((0.,1.),));s.run();self.assertEqual(w.applies,[])
    def test_foreign_world_cannot_admit(self):
        s,w=self.setup()
        from clc.patterns import NFPWindow
        from clc.transduction import VisualFieldTransducer
        context=NFPWindow('fresh',(VisualFieldTransducer().transduce(w.snapshot(),frame_id='fresh'),))
        intent=s.exploration.issue(context,tick=0,pending=None,unresolved=set())
        self.assertIsNotNone(intent)
        self.assertFalse(s.exploration._body_port.supports(NumericPort(),((0.,1.),)))
        self.assertFalse(s.exploration.admit(intent,context,NumericPort()))
    def test_missing_next_observation_not_fabricated(self):
        s,w=self.setup(sample_enabled=lambda tick:tick==0);s.run();self.assertIsNone(s.records[1].recent);self.assertFalse(s.components.short_memory.snapshot());self.assertIsNotNone(s.components.context_manager.pending_causal_transition)
    def test_binding_does_not_retain_world(self):
        w=NumericPort();ref=weakref.ref(w);binding=Binding.bind(w,sensory_shape=(1,3),legal_commands=((0.,1.),));del w;gc.collect();self.assertIsNone(ref());self.assertFalse(binding.supports(None,((0.,1.),)))
    def test_bad_shape_and_command_declarations(self):
        w=NumericPort()
        for shape in ((True,3),(1,4097),(3,)):
            with self.assertRaises(ValueError):Binding.bind(w,sensory_shape=shape,legal_commands=((0.,1.),))
        with self.assertRaises(ValueError):Binding.bind(w,sensory_shape=(1,3),legal_commands=((0.,1.),(0.,1.)))

if __name__=='__main__':unittest.main()
