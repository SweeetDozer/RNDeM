"""Behavioral contracts for the generic opt-in activation hook; fixtures are not acquired evidence."""
from pathlib import Path
from dataclasses import replace
import sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from clc.core.ids import IdGenerator
from clc.core.pattern_registry import PatternRegistry
from clc.expsm.expsm_activation_module import ExpSMActivationModule
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetrievalCandidate
from clc.action.decision_selector import DecisionSelector
from clc.experience.expsm_representation import SerializedNFPActionV1,SerializedObservedEffectV1

def candidate(identity,similarity=1.,confidence=.5,repeatability=.5,hits=0,misses=0):
 return NFPExpSMRetrievalCandidate('query:'+identity,identity,similarity,SerializedNFPActionV1('action',(2,),(0.,0.)),SerializedObservedEffectV1('visual',(1,3),(0.,-.01,0.)),hits,misses,confidence,repeatability)

class NativePreBudgetTransformTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='native-pre-budget-');self.root=Path(self.temp.name);self.count=0
  self.inputs=tuple(candidate(str(i)) for i in range(1,6))
 def tearDown(self):self.temp.cleanup()
 def module(self):
  self.count+=1;p=self.root/str(self.count);p.mkdir()
  return ExpSMActivationModule(IdGenerator(),PatternRegistry(p/'manifest.json'),p/'store.json')
 def test_default_formula_and_stable_original_top_three(self):
  values=tuple(candidate(i) for i in ('8','2','9','1','4'));out=self.module().activate_native(values)
  self.assertEqual([a.source_experience_id for a in out],['8','2','9']);self.assertTrue(all(a.activation==.775 for a in out))
 def test_identity_hook_equals_default_complete_packets(self):
  self.assertEqual(self.module().activate_native(self.inputs),self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda x:x))
 def test_hook_runs_before_budget_and_native_selector_consumes_promotion(self):
  seen=[]
  def transform(xs):
   seen.extend(xs);return tuple(replace(x,activation=.95) if i==4 else x for i,x in enumerate(xs))
  out=self.module().activate_native(self.inputs,experimental_pre_budget_transform=transform)
  self.assertEqual(len(seen),5);self.assertEqual(len(out),3);self.assertEqual(out[0].source_experience_id,'5')
  selected=DecisionSelector(IdGenerator()).select_native(out);self.assertEqual(selected.source_experience_id,'5');self.assertEqual(selected.activation,.95)
 def test_hook_never_receives_below_activation_threshold(self):
  low=candidate('low',0.,0.,0.,0,100);seen=[]
  def transform(xs):seen.extend(xs);return xs
  out=self.module().activate_native((*self.inputs,low),experimental_pre_budget_transform=transform)
  self.assertNotIn('low',[x.source_experience_id for x in seen]);self.assertEqual(len(out),3)
 def test_insertion_cannot_resurrect_or_fabricate_candidate(self):
  def transform(xs):return (*xs,replace(xs[0],source_experience_id='excluded',activation=1.))
  with self.assertRaises(ValueError):self.module().activate_native(self.inputs,experimental_pre_budget_transform=transform)
 def test_deleting_candidate_is_rejected(self):
  with self.assertRaises(ValueError):self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda x:x[:-1])
 def test_reordering_is_rejected_even_with_equal_scores(self):
  with self.assertRaises(ValueError):self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda x:tuple(reversed(x)))
 def test_action_effect_target_and_lineage_replacement_rejected(self):
  changes=[dict(action=SerializedNFPActionV1('action',(2,),(1.,1.))),dict(effect=SerializedObservedEffectV1('visual',(1,3),(0.,0.,0.))),dict(target_core='forged'),dict(source_experience_id='other'),dict(retrieval_candidate_id='other'),dict(context_similarity=.9)]
  for change in changes:
   with self.subTest(change=change):
    with self.assertRaises(ValueError):self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda xs:(replace(xs[0],**change),*xs[1:]))
 def test_invalid_activation_rejected(self):
  for bad in (float('nan'),float('inf'),-.01,1.01,True,'1',None):
   with self.subTest(bad=bad):
    with self.assertRaises(ValueError):self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda xs:(replace(xs[0],activation=bad),*xs[1:]))
 def test_empty_eligibility_cannot_be_populated(self):
  foreign=self.module().activate_native(self.inputs)[0]
  with self.assertRaises(ValueError):self.module().activate_native((),experimental_pre_budget_transform=lambda xs:(foreign,))
 def test_empty_identity_hook_is_legal_and_called_once(self):
  calls=[]
  def transform(xs):calls.append(xs);return xs
  self.assertEqual(self.module().activate_native((),experimental_pre_budget_transform=transform),());self.assertEqual(calls,[()])
 def test_updated_equal_scores_retain_original_order_and_budget(self):
  out=self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda xs:tuple(replace(x,activation=.8) for x in xs))
  self.assertEqual([x.source_experience_id for x in out],['1','2','3']);self.assertTrue(all(x.activation==.8 for x in out))
 def test_callback_failure_propagates(self):
  def transform(xs):raise RuntimeError('controlled callback failure')
  with self.assertRaisesRegex(RuntimeError,'controlled callback failure'):self.module().activate_native(self.inputs,experimental_pre_budget_transform=transform)
 def test_wrong_return_type_or_packet_rejected(self):
  with self.assertRaises(ValueError):self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda xs:list(xs))
  with self.assertRaises(TypeError):self.module().activate_native(self.inputs,experimental_pre_budget_transform=lambda xs:(object(),*xs[1:]))

if __name__=='__main__':unittest.main()
