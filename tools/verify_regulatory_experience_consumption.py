"""AF behavioral tests, genuine AA acquisition; all stores under /tmp."""
from pathlib import Path
import sys,tempfile,unittest,json,shutil,inspect
from dataclasses import replace
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scenarios import regulatory_experience_consumption as f

class ConsumptionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(prefix='rnd034af-tests-',dir='/tmp');cls.root=Path(cls.tmp.name)
  cls.main=f.acquire(cls.root/'main');cls.other=f.acquire(cls.root/'other',.34)
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def arm(self,**kwargs):
  return f.run_arm(Path(tempfile.mkdtemp(prefix='rnd034af-arm-',dir='/tmp')),**kwargs)
 def test_genuine_acquisition_empty_to_fresh_readback(self):
  self.assertTrue(self.main['initially_empty']);self.assertTrue(self.main['source_collected']);self.assertTrue(self.main['fresh_readback'])
  store=f.fresh_store(self.main['path']);self.assertEqual(len(store['records']),2)
  for expected,record in zip(self.main['records'],store['records']):
   e=dict(dict(zip(f.t.g.CANDIDATE_FIELDS,record['review'][2][1]))['source_payload']);self.assertEqual(e,dict(expected['receipt']));self.assertEqual(len(e),37)
 def test_empty_control(self):
  row=self.arm(enabled=True);self.assertFalse(row['consumer']['consumed']);self.assertFalse(row['consumer']['contributed']);self.assertEqual(row['candidates_before'],row['candidates_after'])
 def test_native_baseline_not_weakened(self):
  baseline=self.arm(baseline=True);self.assertEqual(baseline['selected_name'],'action_reduce_load');self.assertAlmostEqual(baseline['pre']['fatigue'],.64);self.assertAlmostEqual(baseline['post']['fatigue'],.56);self.assertTrue(baseline['configuration']['field_updater'])
 def test_disabled_parity(self):
  empty=self.arm(enabled=True,preserve_activation=1.);disabled=self.arm(path=self.main['path'],enabled=False,preserve_activation=1.)
  self.assertEqual((empty['pre'],empty['candidates_before'],empty['selected'],empty['post']),(disabled['pre'],disabled['candidates_before'],disabled['selected'],disabled['post']));self.assertFalse(disabled['consumer']['consumed'])
 def test_actual_ordinary_selector_and_execution(self):
  row=self.arm(path=self.main['path'],enabled=True,preserve_activation=1.)
  self.assertTrue(row['consumer']['consumed']);self.assertTrue(row['consumer']['contributed']);self.assertIsNotNone(row['selector_result']);self.assertTrue(row['executed']);self.assertTrue(row['effects']);self.assertTrue(row['applied_updates']);self.assertTrue(row['guard'])
 def test_matched_changed_decision_and_actual_post(self):
  k0=self.arm(enabled=True,preserve_activation=1.);k1=self.arm(path=self.main['path'],enabled=True,preserve_activation=1.)
  self.assertEqual(k0['pre'],k1['pre']);self.assertEqual(k0['candidates_before'],k1['candidates_before'])
  self.assertNotEqual(k0['selected'],k1['selected']);self.assertAlmostEqual(k0['post']['fatigue'],.64);self.assertAlmostEqual(k1['post']['fatigue'],.56)
  self.assertLess(k1['post']['stability'],k0['post']['stability'])  # tradeoff, not global utility
 def test_contribution_without_decision_change_is_reported(self):
  k0=self.arm(enabled=True);k1=self.arm(path=self.main['path'],enabled=True)
  self.assertTrue(k1['consumer']['contributed']);self.assertEqual((k0['selected'],k0['post']),(k1['selected'],k1['post']))
 def test_contribution_is_before_selection(self):
  original=f.native.DecisionSelector.select;seen=[]
  def select(instance,tick,field,*args):
   seen.append(any(c.source_metadata.get('regulatory_policy')==f.POLICY for c in field.get_top_candidates(20)));return original(instance,tick,field,*args)
  with patch.object(f.native.DecisionSelector,'select',new=select):row=self.arm(path=self.main['path'],enabled=True)
  self.assertEqual(seen,[True]);self.assertLess(row['sequence'].index('regulatory_consumer'),row['sequence'].index('ordinary_selector'))
 def test_irrelevant_genuine_selector_context(self):
  empty=self.arm(enabled=True,preserve_activation=1.);other=self.arm(path=self.other['path'],enabled=True,preserve_activation=1.)
  self.assertTrue(other['consumer']['consumed']);self.assertFalse(other['consumer']['contributed']);self.assertTrue(all('MODE_OR_SELECTOR' in r['reasons'] for r in other['consumer']['details']));self.assertEqual((empty['selected'],empty['post'],empty['candidates_after']),(other['selected'],other['post'],other['candidates_after']))
 def test_far_context_no_transfer(self):
  row=self.arm(path=self.main['path'],enabled=True,fatigue=.84);self.assertTrue(row['consumer']['consumed']);self.assertFalse(row['consumer']['contributed']);self.assertTrue(all('LOCAL_CONTEXT' in r['reasons'] for r in row['consumer']['details']))
 def test_neutral_no_global_negative_reward(self):
  row=self.arm(path=self.main['path'],enabled=True);details=row['consumer']['details'];neutral=[d for d in details if d['historical_pre']['fatigue']==d['historical_post']['fatigue']];self.assertEqual(len(neutral),1);self.assertEqual(neutral[0]['fraction'],0);self.assertTrue(all(d['delta']>=0 for d in row['consumer']['deltas']))
 def test_existing_confidence_risk_cost_unchanged(self):
  row=self.arm(path=self.main['path'],enabled=True);before={r['pattern_id']:r for r in row['candidates_before']};after={r['pattern_id']:r for r in row['candidates_after']};self.assertEqual(set(before),set(after))
  for action in before:
   for key in ('confidence','risk','cost'):self.assertEqual(before[action]['score_breakdown'].get(key, before[action]['score_breakdown'].get('base_confidence') if key=='confidence' else before[action]['score_breakdown'].get(key+'_penalty')),after[action]['score_breakdown'].get(key,after[action]['score_breakdown'].get('base_confidence') if key=='confidence' else after[action]['score_breakdown'].get(key+'_penalty')))
 def test_corrupt_store_rejected_no_contribution(self):
  path=self.root/'corrupt.json';data=json.loads(Path(self.main['path']).read_text());data['records'][0]['review'][4]='FORGED';path.write_text(json.dumps(data));row=self.arm(path=str(path),enabled=True);self.assertEqual(row['consumer']['status'],'REJECTED');self.assertFalse(row['consumer']['contributed']);self.assertEqual(row['candidates_before'],row['candidates_after'])
 def test_duplicate_stored_occurrence_rejected(self):
  data=json.loads(Path(self.main['path']).read_text());data['records'].append(data['records'][0]);path=self.root/'duplicate.json';path.write_text(json.dumps(data));row=self.arm(path=str(path),enabled=True);self.assertEqual(row['consumer']['status'],'REJECTED');self.assertEqual(row['candidates_before'],row['candidates_after'])
 def fixture(self,**kwargs):
  defaults=dict(record='fixture-record',occurrence='fixture-occurrence',action='arbitrary-action',criterion=f.Criterion('fixture:pressure','pressure',1,.6,'lower'),pre=(('pressure',.8),),post=(('pressure',.5),),mode='active',selector=(.35,2),horizon=f.HORIZON,origin='CONTRACT_FIXTURE_NOT_NATIVE')
  defaults.update(kwargs);return f.Observation(**defaults)
 def test_identifier_invariance_contract_fixture(self):
  observation=self.fixture();a,_=f.assess((observation,),{'pressure':.8},observation.criterion);renamed=replace(observation,record='unrelated-record-id',action='unrelated-action-id',occurrence='unrelated-occurrence');b,_=f.assess((renamed,),{'pressure':.8},renamed.criterion);self.assertEqual(a['arbitrary-action'],b['unrelated-action-id']);self.assertEqual(a['arbitrary-action'],1.)
 def test_second_criterion_upper_contract_fixture(self):
  criterion=f.Criterion('fixture:stability','stability',1,.6,'upper');o=self.fixture(criterion=criterion,pre=(('stability',.4),),post=(('stability',.7),));support,_=f.assess((o,),{'stability':.4},criterion);self.assertEqual(support[o.action],1.)
 def test_duplicate_fixture_no_amplification(self):
  o=self.fixture();a,_=f.assess((o,),{'pressure':.8},o.criterion);b,details=f.assess((o,o),{'pressure':.8},o.criterion);self.assertEqual(a,b);self.assertIn('DUPLICATE_OCCURRENCE',details[-1]['reasons'])
 def test_same_decision_consumption_idempotent_contract_fixture(self):
  o=self.fixture(post=(('pressure',.7),));field=f.native.ActionCandidateField(f.native.g.IdGenerator());field.propose(o.action,.2,34,confidence=.5,urgency=.1)
  with patch.object(f,'fresh_store',return_value={}),patch.object(f,'project',return_value=(o,)):
   first=f.RegulatoryConsumer().consume('CONTRACT_FIXTURE',field,{'pressure':.8},34,enabled=True,criterion=o.criterion);snapshot=field.debug_snapshot()
   second=f.RegulatoryConsumer().consume('CONTRACT_FIXTURE',field,{'pressure':.8},34,enabled=True,criterion=o.criterion)
  self.assertTrue(first['contributed']);self.assertFalse(second['contributed']);self.assertEqual(field.debug_snapshot(),snapshot)
 def test_independent_same_action_max_not_sum(self):
  o=self.fixture(post=(('pressure',.7),));a,_=f.assess((o,),{'pressure':.8},o.criterion);b,_=f.assess((o,replace(o,occurrence='another')),{'pressure':.8},o.criterion);self.assertEqual(a,b)
 def test_criterion_version_horizon_mismatch_fixture(self):
  o=self.fixture();support,details=f.assess((replace(o,criterion=replace(o.criterion,version=2)),replace(o,occurrence='second',horizon='LONGER')),{'pressure':.8},o.criterion);self.assertEqual(support,{});self.assertFalse(any(r['relevant'] for r in details))
 def test_native_guard_remains_authoritative(self):
  row=self.arm(path=self.main['path'],enabled=True,selection_mode='consolidation',execution_mode='active');self.assertFalse(row['executed']);self.assertTrue(any(e.get('reason')=='blocked_by_mode_action_guard' for e in row['effects']));self.assertEqual(row['pre'],row['post'])
 def test_no_production_writers(self):
  from clc.consolidation.memory_write_review_module import MemoryWriteReviewModule
  from clc.consolidation.memory_draft_writer import MemoryDraftWriter
  from clc.consolidation.draft_commit_gate import DraftCommitGate
  from clc.consolidation.expsm_commit_writer import ExpSMCommitWriter
  with ExitStack() as stack:
   mocks=[stack.enter_context(patch.object(cls,'run',side_effect=AssertionError('production writer'))) for cls in (MemoryWriteReviewModule,MemoryDraftWriter,DraftCommitGate,ExpSMCommitWriter)]
   self.arm(path=self.main['path'],enabled=True);self.assertTrue(all(mock.call_count==0 for mock in mocks))
 def test_policy_parameters_not_action_names(self):
  source=inspect.getsource(f.assess)+inspect.getsource(f.RegulatoryConsumer);self.assertNotIn('reduce_load',source);self.assertNotIn('preserve_integrity',source);self.assertNotIn('P1',source);self.assertEqual((f.PRE_BAND,f.OTHER_BAND),(.04,.05))

if __name__=='__main__':unittest.main()
