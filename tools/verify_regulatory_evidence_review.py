"""RND-034/T permanent isolated tests; fixtures and logs under /tmp."""
from pathlib import Path
import sys,tempfile,unittest,json,gc,weakref,hashlib
from unittest.mock import patch
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scenarios import regulatory_evidence_review as t
m=t.m;c=m.c;g=t.g
class ReviewTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir='/tmp',prefix='rnd034t-');self.addCleanup(self.tmp.cleanup);self.n=0
 def case(self,preserve=False):
  self.n+=1;original=c.begin;owners=[]
  def begin(*a,**k):
   v=original(*a,**k);owner=m.RegulatoryAdmissionHandoff(v[3]);owners.append(owner);return v
  with patch.object(c,'begin',new=begin):v=c.trajectory(Path(self.tmp.name)/str(self.n),preserve=preserve)
  owner=owners[0];handoff=owner.handoff(v[-1].candidate_id);self.assertEqual(handoff.status,'DIAGNOSTIC_REVIEW_READY',handoff.reason)
  reviewer=t.RegulatoryEvidenceReviewer(owner);self.assertIsNone(reviewer._failure)
  return v,owner,reviewer,handoff.review_input
 def ready(self,x):
  result=x[2].review(x[3].identity);self.assertEqual(result.decision,'RETAINABLE_OBSERVATION',result.reasons);self.assertEqual(result.authority,'NONE');return result
 def invalid(self,x):self.assertEqual(x[2].review(x[3].identity).decision,'SOURCE_INVALID')
 def mutate(self,field,value):
  x=self.case();record=x[3];candidate=list(record.candidate_values);source=list(candidate[g.CANDIDATE_FIELDS.index('source_payload')]);source=[(k,value if k==field else v) for k,v in source];candidate[g.CANDIDATE_FIELDS.index('source_payload')]=tuple(source);object.__setattr__(record,'candidate_values',tuple(candidate));self.invalid(x)
 def test_P1_relief(self):
  x=self.case();r=self.ready(x);e=dict(dict(zip(g.CANDIDATE_FIELDS,r.source[1]))['source_payload']);self.assertEqual((dict(e['action_pre'])['fatigue'],dict(e['post'])['fatigue']),(.64,.56));self.assertEqual(x[1]._reads,2);self.assertEqual(x[0][3]._reads,4)
 def test_P2_neutral(self):
  x=self.case(True);r=self.ready(x);self.assertEqual(dict(zip(g.CANDIDATE_FIELDS,r.source[1]))['classification'],'NO_RELIEF');self.assertEqual(r.action_utility,'NOT_EVALUATED')
 def test_P3_adverse_fixture(self):
  x=self.case();candidate=list(x[3].candidate_values);d=dict(zip(g.CANDIDATE_FIELDS,candidate));e=dict(d['source_payload']);e['post']=tuple((k,.70 if k=='fatigue' else v) for k,v in e['post']);d['source_payload']=tuple((k,e[k]) for k in c.source._RF)
  status,delta,relief,cross=c.classify_fatigue_transition(.64,.70);d.update(classification=status,raw_delta=delta,deviation_relief=relief,threshold_crossed=cross)
  d['evidence_digest']=hashlib.sha256(c.source.scalar(tuple(e[k] for k in c.source._RF))).hexdigest()
  binding=list(d['admission_binding']);binding[5]=d['evidence_digest'];d['admission_binding']=tuple(binding)
  values=tuple(d[k] for k in g.CANDIDATE_FIELDS)
  self.assertEqual(t.policy_kernel(values)[0],'RETAINABLE_OBSERVATION')
  self.assertEqual(t.RegulatoryEvidenceReviewer(None).review('fixture').decision,'SOURCE_INVALID')
 def test_P4_incomplete_fixture(self):
  x=self.case();d=dict(zip(g.CANDIDATE_FIELDS,x[3].candidate_values));d['source_payload']=tuple((k,v) for k,v in d['source_payload'] if k!='post');out=t.policy_kernel(tuple(d[k] for k in g.CANDIDATE_FIELDS));self.assertEqual(out[0],'INSUFFICIENT_EVIDENCE');self.assertEqual(x[2]._outputs,())
 def test_P5_untrusted_format(self):self.assertEqual(t.RegulatoryEvidenceReviewer(None).review('x').decision,'SOURCE_INVALID')
 def test_N01_foreign_matching_ids(self):
  foreign=self.case();self.assertEqual(foreign[2].review(foreign[3]).decision,'SOURCE_INVALID')
  a=self.case();b=self.case();object.__setattr__(b[3],'identity',a[3].identity);r=a[2].review(b[3].identity);self.assertEqual(r.decision,'RETAINABLE_OBSERVATION');self.assertEqual(r.source[1],a[3].candidate_values);self.assertNotEqual(r.source[1],b[3].candidate_values)
 def test_N02_G_without_M(self):
  x=self.case();self.assertEqual(t.RegulatoryEvidenceReviewer(g.RegulatoryExperienceRecordV1(x[3].candidate_values)).review(x[3].identity).decision,'SOURCE_INVALID')
 def test_N03_terminal_M(self):
  x=self.case();x[1].terminal();self.invalid(x)
 def test_N04_first_failure(self):
  x=self.case();first=x[2].review(object());self.assertEqual(x[2].review(x[3].identity).decision,first.decision)
 def test_N05_missing_criterion(self):self.mutate('criterion','')
 def test_N06_missing_POST(self):self.mutate('post',())
 def test_N07_horizon(self):self.mutate('horizon','other')
 def test_N08_predicted_POST(self):self.mutate('post_event',('PREDICTED',))
 def test_N09_origin(self):self.mutate('origin','GENUINE_NATIVE_OBSERVATION')
 def test_N10_causal(self):
  x=self.case();values=list(x[3].candidate_values);values[g.CANDIDATE_FIELDS.index('causal_attribution')]='PROVEN';object.__setattr__(x[3],'candidate_values',tuple(values));self.invalid(x)
 def test_N11_symbolic_core(self):
  x=self.case();self.assertEqual(x[2].review({'core_chain':{}}).decision,'SOURCE_INVALID')
 def test_N12_metrics(self):
  x=self.case();self.assertEqual(x[2].review({'support_count':2,'confidence':1,'valence':1}).decision,'SOURCE_INVALID')
 def test_N13_neutral_utility(self):
  x=self.case(True);r=self.ready(x);self.assertFalse(hasattr(r,'utility'));self.assertEqual(r.action_utility,'NOT_EVALUATED')
 def test_N14_duplicate(self):
  x=self.case();self.ready(x);r=x[2].review(x[3].identity);self.assertEqual(r.decision,'POLICY_INELIGIBLE');self.assertEqual(len(x[2]._occurrences),1);self.assertEqual(x[1]._reads,2);self.assertEqual(x[0][3]._reads,4);self.assertEqual(r.evidence_admission,'UNASSESSED')
 def test_N15_distinct_occurrences(self):
  a=self.case();b=self.case();ra=self.ready(a);rb=self.ready(b);self.assertNotEqual(ra.source[1],rb.source[1])
 def test_N16_confounders(self):self.mutate('confounders',())
 def test_N17_policy_version(self):
  x=self.case();self.assertEqual(t.RegulatoryEvidenceReviewer(x[1],policy_version=2).review(x[3].identity).decision,'REVIEW_BLOCKED')
 def test_N18_result_mutation(self):
  x=self.case();r=self.ready(x);object.__setattr__(r,'authority','FORGED');self.assertEqual(x[2].readback(r.identity).decision,'SOURCE_INVALID')
 def test_N19_permit(self):
  from clc.experience.expsm_native_create import NFPExpSMCreationRequestValidator,ExpSMCreateStatus
  x=self.case();r=self.ready(x);self.assertEqual(NFPExpSMCreationRequestValidator.validate(r)[0],ExpSMCreateStatus.UNSUPPORTED_REPRESENTATION)
 def test_N20_resource(self):
  x=self.case();x[2]._bytes=1048576;self.assertEqual(x[2].review(x[3].identity).decision,'REVIEW_BLOCKED');self.assertFalse(x[2]._outputs)
 def test_reentry(self):
  x=self.case();original=t.policy_kernel;inner=[]
  def callback(values):inner.append(x[2].review(x[3].identity));return original(values)
  with patch.object(t,'policy_kernel',new=callback):r=x[2].review(x[3].identity)
  self.assertEqual(r.decision,'REVIEW_BLOCKED');self.assertEqual(inner[0].decision,'REVIEW_BLOCKED');self.assertFalse(x[2]._outputs)
 def test_invalidation(self):
  x=self.case();original=t.policy_kernel
  def callback(values):x[0][2].failed=True;return original(values)
  with patch.object(t,'policy_kernel',new=callback):r=x[2].review(x[3].identity)
  self.assertEqual(r.decision,'SOURCE_INVALID');self.assertFalse(x[2]._outputs)
 def test_hooks(self):
  calls=[]
  class Meta(type):
   def __eq__(cls,other):calls.append('type');raise RuntimeError()
  class Bad(metaclass=Meta):
   def hook(self,*a):calls.append('hook');raise RuntimeError()
   __repr__=__eq__=__hash__=__str__=hook
  x=self.case();self.assertEqual(x[2].review(Bad()).decision,'SOURCE_INVALID');self.assertEqual(calls,[])
 def test_GC(self):
  x=self.case();r=self.ready(x);reviewer=x[2];ref=weakref.ref(x[1]);del x;gc.collect();self.assertIsNone(ref());self.assertEqual(reviewer.readback(r.identity).decision,'SOURCE_INVALID')
 def test_passivity(self):
  from clc.consolidation.memory_write_review_module import MemoryWriteReviewModule
  from clc.consolidation.memory_draft_writer import MemoryDraftWriter
  from clc.consolidation.draft_commit_gate import DraftCommitGate
  from clc.consolidation.expsm_commit_writer import ExpSMCommitWriter
  from contextlib import ExitStack
  x=self.case()
  with ExitStack() as stack:
   traps=[stack.enter_context(patch.object(cls,'run',side_effect=AssertionError('forbidden'))) for cls in (MemoryWriteReviewModule,MemoryDraftWriter,DraftCommitGate,ExpSMCommitWriter,c.source.InternalActionExecutor)]
   selector=stack.enter_context(patch.object(c.source.DecisionSelector,'select',side_effect=AssertionError('selection')))
   ids=stack.enter_context(patch.object(x[0][0]['ids'],'next',side_effect=AssertionError('native ID')))
   self.ready(x);self.assertFalse(any(p.called for p in traps));self.assertFalse(ids.called);self.assertFalse(selector.called)
 def test_interruption(self):
  x=self.case()
  with patch.object(t,'policy_kernel',side_effect=RuntimeError('diagnostic fault')):r=x[2].review(x[3].identity)
  self.assertEqual(r.decision,'REVIEW_BLOCKED');self.assertFalse(x[2]._outputs)
 def test_aliases(self):
  x=self.case();r=self.ready(x)
  with self.assertRaises(Exception):r.decision='FORGED'
  copied=replace(r);self.assertEqual(copied.authority,'NONE');self.assertIs(x[2].readback(r.identity),r)
 def test_expired(self):
  x=self.case();x[2]._born-=61;self.assertEqual(x[2].review(x[3].identity).decision,'REVIEW_BLOCKED')
 def test_caller_storage_hook(self):
  x=self.case();calls=[]
  class D(dict):
   def __len__(self):calls.append('len');raise RuntimeError()
  obj=x[0][3].readback(x[0][-1].candidate_id);object.__setattr__(obj,'__dict__',D(vars(obj)))
  self.invalid(x);self.assertEqual(calls,[])
 def test_final_serialization_invalidation(self):
  x=self.case();original=g._canonical;fired=[]
  def fault(value):
   if type(value) is tuple and len(value)==15 and type(value[0]) is str and value[0].startswith('regulatory-review:') and not fired:
    fired.append(True);x[0][2].failed=True
   return original(value)
  with patch.object(g,'_canonical',new=fault):r=x[2].review(x[3].identity)
  self.assertEqual(fired,[True]);self.assertEqual(r.decision,'SOURCE_INVALID');self.assertEqual(x[0][3]._reads,4);self.assertFalse(x[2]._outputs)
 def test_invalid_policy_GC(self):
  class Bad:pass
  bad=Bad();ref=weakref.ref(bad);reviewer=t.RegulatoryEvidenceReviewer(None,policy_version=bad);del bad;gc.collect()
  self.assertIsNone(ref());self.assertEqual(reviewer.review('x').decision,'REVIEW_BLOCKED')
 def test_failure_policy_metadata(self):
  r=t.RegulatoryEvidenceReviewer(None,policy_version=2).review('x')
  self.assertEqual(r.context[0],t.CONFIG);self.assertEqual(r.reasons,('UNSUPPORTED_POLICY',))
 def test_readback_reentry(self):
  x=self.case();original=t.policy_kernel;inner=[]
  def fault(values):inner.append(x[2].readback('unknown'));return original(values)
  with patch.object(t,'policy_kernel',new=fault):r=x[2].review(x[3].identity)
  self.assertEqual(inner[0].decision,'REVIEW_BLOCKED');self.assertEqual(r.decision,'REVIEW_BLOCKED');self.assertFalse(x[2]._outputs)
 def test_final_storage_classification(self):
  x=self.case();original=g._canonical;fired=[];calls=[]
  class D(dict):
   def __len__(self):calls.append('len');raise RuntimeError()
  def fault(value):
   if type(value) is tuple and len(value)==15 and type(value[0]) is str and value[0].startswith('regulatory-review:') and not fired:
    fired.append(True);obj=next(o for o,raw in reversed(x[0][3]._outputs) if type(o) is c.RegulatoryActionExperienceCandidate);object.__setattr__(obj,'__dict__',D(vars(obj)))
   return original(value)
  with patch.object(g,'_canonical',new=fault):r=x[2].review(x[3].identity)
  self.assertEqual(fired,[True]);self.assertEqual(calls,[]);self.assertEqual(r.decision,'SOURCE_INVALID');self.assertFalse(x[2]._outputs)
# V: each negative records decision, hook counters and lifecycle state in logs.
def _v_record(self,x,result,hooks,expected,outputs):
 self.assertEqual(result.decision,expected,result.reasons)
 self.assertEqual(hooks,[])
 self.assertEqual(len(x[2]._outputs),outputs)
 print('V_STATE '+json.dumps(dict(test=self.id(),expected=expected,actual=result.decision,
  hooks=hooks,source_failed=x[0][2].failed,owner_failure=x[1]._failure,
  reviewer_failure=x[2]._failure,reason=result.reasons,outputs=len(x[2]._outputs),
  occurrences=len(x[2]._occurrences),Mreads=x[1]._reads,Creads=x[0][3]._reads)),flush=True)

def _v_replay(mode):
 def test(self):
  x=self.case();r=self.ready(x);hooks=[]
  class Poison:
   def hook(self,*args):hooks.append(mode);raise RuntimeError('unexpected hook')
   __eq__=__hash__=__iter__=__len__=__getitem__=hook
  class Tuple(tuple):
   __iter__=Poison.hook
   __len__=Poison.hook
   __getitem__=Poison.hook
  class String(str):
   __eq__=Poison.hook
   __hash__=Poison.hook
  value={'eq':(Poison(),),'getitem':Poison(),'hash':(Poison(),),
   'iter':Tuple(r.source),'len':Tuple(r.source),'string':(String(r.source[0]),)+r.source[1:],
   'nested':(r.source[0],(Poison(),))+r.source[2:], 'mutable':list(r.source)}.get(mode)
  object.__setattr__(r,'source',value)
  if mode=='nested':x[0][2].failed=True
  out=x[2].review(x[3].identity);_v_record(self,x,out,hooks,'SOURCE_INVALID',1)
  again=x[2].review(x[3].identity);self.assertEqual(again.reasons,out.reasons);self.assertEqual(hooks,[])
 return test
for _mode in ('eq','getitem','hash','iter','len','string','nested','mutable'):
 setattr(ReviewTests,'test_V_R_'+_mode,_v_replay(_mode))

def _v_clock(operation):
 def test(self):
  import inspect
  x=self.case();prior=self.ready(x) if operation!='review' else None
  original=t.time.monotonic;hits=[]
  def clock():
   frame=inspect.currentframe().f_back
   if frame.f_code.co_name=='_guard' and frame.f_back.f_code.co_name=='_source_check' and frame.f_back.f_locals.get('healthy') is True and not hits:
    hits.append('after_source_check');x[0][2].failed=True
   return original()
  with patch.object(t.time,'monotonic',new=clock):
   out=x[2].readback(prior.identity) if operation=='readback' else x[2].review(x[3].identity)
  self.assertEqual(hits,['after_source_check']);_v_record(self,x,out,[],'SOURCE_INVALID',int(prior is not None))
  self.assertFalse(x[2]._active);self.assertEqual(x[2].review(x[3].identity).reasons,out.reasons)
 return test
for _mode in ('review','duplicate','readback'):
 setattr(ReviewTests,'test_V_L_clock_'+_mode,_v_clock(_mode))

def _v_terminal(self):
 x=self.case();x[1].terminal();out=x[2].review(object());_v_record(self,x,out,[],'SOURCE_INVALID',0)
 self.assertEqual(x[2].review(x[3].identity).reasons,out.reasons)
ReviewTests.test_V_X_malformed_terminal=_v_terminal

def _v_nested_final(self):
 x=self.case();original=t.time.monotonic;hits=[]
 def clock():
  import inspect
  frame=inspect.currentframe().f_back
  if frame.f_code.co_name=='_guard' and frame.f_back.f_code.co_name=='_source_check' and frame.f_back.f_locals.get('healthy') is True and not hits:
   hits.append(x[2].terminal())
  return original()
 with patch.object(t.time,'monotonic',new=clock):out=x[2].review(x[3].identity)
 self.assertEqual(len(hits),1);_v_record(self,x,out,[],'REVIEW_BLOCKED',0)
 self.assertEqual(out.reasons,('REENTRY',));self.assertEqual(x[2].review(x[3].identity).reasons,out.reasons)
ReviewTests.test_V_L_final_nested_failure=_v_nested_final

def _v_modified_ids(self):
 x=self.case();values=list(x[3].candidate_values);values[g.CANDIDATE_FIELDS.index('causal_attribution')]='PROVEN'
 object.__setattr__(x[3],'candidate_values',tuple(values));out=x[2].review(x[3].identity)
 _v_record(self,x,out,[],'SOURCE_INVALID',0)
ReviewTests.test_V_X_modified_source_same_ids=_v_modified_ids

def _v_utility(self):
 x=self.case(True);r=self.ready(x);object.__setattr__(r,'action_utility','INVENTED')
 _v_record(self,x,x[2].review(x[3].identity),[],'SOURCE_INVALID',1)
ReviewTests.test_V_X_neutral_invented_utility=_v_utility

def _v_bounds(self):
 x=self.case();out=x[2].review('x'*2048);_v_record(self,x,out,[],'SOURCE_INVALID',0)
 self.assertEqual(x[1]._reads,0);self.assertEqual(x[0][3]._reads,2)
ReviewTests.test_V_X_overflow_no_reads=_v_bounds

def _v_lookup_clock(field):
 def test(self):
  import inspect
  x=self.case();prior=self.ready(x);hits=[];fired=[];original=t.time.monotonic
  class Poison:
   def hook(self,*args):hits.append(field);raise RuntimeError('unexpected callback')
   __eq__=__getitem__=__iter__=__len__=hook
  def clock():
   frame=inspect.currentframe().f_back
   if frame.f_code.co_name=='_guard' and frame.f_locals.get('self') is x[2] and frame.f_back.f_code.co_name=='_borrow' and 'obj' in frame.f_back.f_locals and not fired:
    fired.append(True);object.__setattr__(prior,field,(Poison(),) if field=='source' else Poison())
   return original()
  with patch.object(t.time,'monotonic',new=clock):out=x[2].review(x[3].identity)
  self.assertEqual(fired,[True]);_v_record(self,x,out,hits,'SOURCE_INVALID',1)
 return test
for _field in ('source','context','identity'):
 setattr(ReviewTests,'test_V_R_post_validation_clock_'+_field,_v_lookup_clock(_field))

# X: finalization fault scenarios; all sources/positive controls are genuine.
def _x_record(self,x,result,hooks,expected,outputs,historical=None):
 self.assertEqual(result.decision,expected,result.reasons);self.assertEqual(hooks,[])
 self.assertEqual(len(x[2]._outputs),outputs);self.assertFalse(x[2]._active)
 if historical is not None:self.assertIsNot(result,historical)
 print('X_STATE '+json.dumps(dict(test=self.id(),expected=expected,actual=result.decision,
  source_identity=x[0][3].identity,owner_identity=x[1].identity,owner_closed=x[1]._closed,
  owner_failure=x[1]._failure,reviewer_failure=x[2]._failure,reason=result.reasons,
  hooks=hooks,outputs=len(x[2]._outputs),occurrences=len(x[2]._occurrences),
  returned_historical=result is historical,Mreads=x[1]._reads,Creads=x[0][3]._reads)),flush=True)
 first=result.reasons;again=x[2].review(x[3].identity)
 self.assertEqual(again.reasons,first);self.assertEqual(again.decision,result.decision)
 self.assertEqual(hooks,[]);self.assertEqual(len(x[2]._outputs),outputs)

def _x_source_final(mode):
 def test(self):
  import inspect
  x=self.case();prior=self.ready(x) if mode in ('combined','replay','M_terminal') else None
  original=t.time.monotonic;fired=[];hooks=[]
  class Trap:
   def hook(self,*args):hooks.append(mode);raise RuntimeError('unexpected hook')
   __eq__=__hash__=__iter__=__len__=__getitem__=hook
  class Storage(dict):
   __len__=Trap.hook;__iter__=Trap.hook;__getitem__=Trap.hook
  def clock():
   f=inspect.currentframe().f_back
   if f.f_code.co_name=='_guard' and f.f_locals.get('self') is x[1] and f.f_back.f_code.co_name=='_borrow' and f.f_back.f_back.f_code.co_name=='_source_check' and f.f_back.f_back.f_locals.get('healthy') is True and 'actual_observer' in f.f_back.f_locals and not fired:
    fired.append(True)
    if mode in ('M_input','combined'):
     values=list(x[3].candidate_values);values[g.CANDIDATE_FIELDS.index('causal_attribution')]='PROVEN'
     object.__setattr__(x[3],'candidate_values',tuple(values))
     if mode=='combined':object.__setattr__(prior,'source',Trap())
    elif mode in ('C_candidate','replay','source_storage'):
     candidate=next(obj for obj,raw in x[0][3]._outputs if type(obj) is c.RegulatoryActionExperienceCandidate)
     if mode=='source_storage':object.__setattr__(candidate,'__dict__',Storage(vars(candidate)))
     else:object.__setattr__(candidate,'classification','FORGED')
    elif mode=='event_payload':object.__setattr__(x[0][0]['memory'].events[-1],'source_module','changed_after_validation')
    elif mode=='tone_alias':x[0][0]['memory'].tone_state=replace(x[0][0]['memory'].tone_state)
    elif mode=='registration':object.__setattr__(x[0][3]._registration,'identity','changed_binding')
    elif mode=='nested_terminal':x[2].terminal()
    else:x[1].terminal()
   return original()
  with patch.object(t.time,'monotonic',new=clock):
   result=x[2].readback(prior.identity) if mode in ('combined','M_terminal') else x[2].review(x[3].identity)
  self.assertEqual(fired,[True]);expected='REVIEW_BLOCKED' if mode=='nested_terminal' else 'SOURCE_INVALID'
  _x_record(self,x,result,hooks,expected,int(prior is not None),prior)
  if mode=='nested_terminal':self.assertEqual(result.reasons,('REENTRY',))
 return test
for _mode in ('M_input','C_candidate','event_payload','tone_alias','registration','source_storage','nested_terminal','combined','replay','M_terminal'):
 setattr(ReviewTests,'test_X_final_source_'+_mode,_x_source_final(_mode))

def _x_readback_mutation(field):
 def test(self):
  import inspect
  x=self.case();prior=self.ready(x);original=t.time.monotonic;fired=[];hooks=[]
  class Trap:
   def hook(self,*args):hooks.append(field);raise RuntimeError('unexpected hook')
   __eq__=__hash__=__iter__=__len__=__getitem__=hook
  def clock():
   f=inspect.currentframe().f_back
   if f.f_code.co_name=='_guard' and f.f_locals.get('self') is x[2] and f.f_back.f_code.co_name=='_source_check' and f.f_back.f_locals.get('healthy') is True and not fired:
    fired.append(True);object.__setattr__(prior,field,Trap() if field=='source' else 'FORGED')
   return original()
  with patch.object(t.time,'monotonic',new=clock):result=x[2].readback(prior.identity)
  self.assertEqual(fired,[True]);_x_record(self,x,result,hooks,'SOURCE_INVALID',1,prior)
 return test
for _field in ('authority','source','decision'):
 setattr(ReviewTests,'test_X_W_readback_'+_field,_x_readback_mutation(_field))

def _x_pending_projection(self):
 import inspect
 x=self.case();original=g._canonical;fired=[]
 def serialize(value):
  frame=inspect.currentframe().f_back
  while frame and not (frame.f_code.co_name=='review' and frame.f_locals.get('self') is x[2]):frame=frame.f_back
  if frame and type(value) is tuple and len(value)==15 and type(value[0]) is str and value[0].startswith('regulatory-review:') and not fired:
   fired.append(True);object.__setattr__(frame.f_locals['result'],'authority','FORGED_DURING_PROJECTION')
  return original(value)
 with patch.object(g,'_canonical',new=serialize):result=x[2].review(x[3].identity)
 self.assertEqual(fired,[True]);_x_record(self,x,result,[],'SOURCE_INVALID',0)
ReviewTests.test_X_pending_output_projection=_x_pending_projection

def _x_fault_final_view(self):
 x=self.case();original=t._boundary_view;calls=[]
 def allocation(*args):
  calls.append(True)
  if len(calls)==2:raise MemoryError('final-view allocation fault')
  return original(*args)
 with patch.object(t,'_boundary_view',new=allocation):result=x[2].review(x[3].identity)
 self.assertEqual(len(calls),2);_x_record(self,x,result,[],'REVIEW_BLOCKED',0)
 self.assertEqual((x[2]._bytes,x[2]._nodes),(0,0))
ReviewTests.test_X_final_view_allocation_fault=_x_fault_final_view

def _x_readback_reentry(self):
 import inspect
 x=self.case();prior=self.ready(x);original=t.time.monotonic;inner=[]
 def clock():
  f=inspect.currentframe().f_back
  if f.f_code.co_name=='_guard' and f.f_locals.get('self') is x[2] and f.f_back.f_code.co_name=='_source_check' and f.f_back.f_locals.get('healthy') is True and not inner:
   inner.append(None);inner[0]=x[2].readback(prior.identity)
  return original()
 with patch.object(t.time,'monotonic',new=clock):result=x[2].readback(prior.identity)
 self.assertEqual(inner[0].reasons,('REENTRY',));_x_record(self,x,result,[],'REVIEW_BLOCKED',1,prior)
 self.assertEqual(result.reasons,inner[0].reasons)
ReviewTests.test_X_readback_reentry_final=_x_readback_reentry

def _x_canonical_alias(self):
 x=self.case();prior=self.ready(x);saved=t.payload(prior);raw=x[2]._outputs[0][1]
 self.assertIs(type(raw),bytes);self.assertIs(x[2].readback(prior.identity),prior)
 self.assertEqual(t.payload(prior),saved);self.assertEqual(x[2]._outputs[0][1],raw)
 object.__setattr__(prior,'source',prior.source[:3]+(('altered_nested_digest',),))
 result=x[2].readback(prior.identity);_x_record(self,x,result,[],'SOURCE_INVALID',1,prior)
 self.assertIs(x[2]._outputs[0][1],raw);self.assertIsNot(prior.source,saved[2])
 self.assertEqual((saved[4],saved[11],saved[12]),('RETAINABLE_OBSERVATION','NONE','NOT_EVALUATED'))
ReviewTests.test_X_nested_output_canonical_alias=_x_canonical_alias

def _x_GC_final(self):
 import inspect
 x=self.case();holder=[x[0]];owner,reviewer,record=x[1:];identity=x[0][3].identity
 ref=weakref.ref(x[0][3]);del x;original=t.time.monotonic;fired=[]
 def clock():
  f=inspect.currentframe().f_back
  if f.f_code.co_name=='_guard' and f.f_locals.get('self') is reviewer and f.f_back.f_code.co_name=='_source_check' and f.f_back.f_locals.get('healthy') is True and not fired:
   fired.append(True);holder.clear();gc.collect()
  return original()
 with patch.object(t.time,'monotonic',new=clock):result=reviewer.review(record.identity)
 self.assertEqual(fired,[True]);self.assertIsNone(ref());self.assertEqual(result.decision,'SOURCE_INVALID')
 self.assertFalse(reviewer._outputs);self.assertFalse(reviewer._active)
 print('X_STATE '+json.dumps(dict(test=self.id(),expected='SOURCE_INVALID',actual=result.decision,
  source_identity=identity,owner_identity=owner.identity,source_collected=True,hooks=[],
  outputs=len(reviewer._outputs),occurrences=len(reviewer._occurrences),reason=result.reasons)),flush=True)
ReviewTests.test_X_GC_finalization=_x_GC_final

def _x_bound_inspection(self):
 import inspect
 x=self.case();original=t.time.monotonic;fired=[];hooks=[];patcher=[]
 def unexpected(*args):hooks.append('get_referents');raise RuntimeError('unexpected dynamic inspection')
 def clock():
  f=inspect.currentframe().f_back
  if f.f_code.co_name=='_guard' and f.f_locals.get('self') is x[1] and f.f_back.f_code.co_name=='_borrow' and f.f_back.f_back.f_code.co_name=='_source_check' and f.f_back.f_back.f_locals.get('healthy') is True and 'actual_observer' in f.f_back.f_locals and not fired:
   fired.append(True);patcher.append(patch.object(m.gc,'get_referents',new=unexpected));patcher[0].start()
  return original()
 try:
  with patch.object(t.time,'monotonic',new=clock):result=x[2].review(x[3].identity)
 finally:
  if patcher:patcher[0].stop()
 self.assertEqual(fired,[True]);self.assertEqual(hooks,[])
 self.assertEqual(result.decision,'RETAINABLE_OBSERVATION');self.assertEqual(result.authority,'NONE')
 self.assertEqual(len(x[2]._outputs),1)
 print('X_STATE '+json.dumps(dict(test=self.id(),expected='RETAINABLE_OBSERVATION',actual=result.decision,
  source_identity=x[0][3].identity,hooks=hooks,outputs=len(x[2]._outputs))),flush=True)
ReviewTests.test_X_bound_inspection_primitive=_x_bound_inspection

def full_suite_inventory(root):
 """Collect actual source/class/method identities, including inherited suites.

 Two legacy entrypoints explicitly select only their locally declared methods;
 do the same here instead of adding their inherited B2 cases again.
 """
 import ast,importlib,inspect
 root=Path(root).resolve();suite=unittest.TestSuite();rows=[];seen=set();modules=[]
 for path in sorted((root/'tools').glob('verify_*.py')):
  tree=ast.parse(path.read_text())
  imports_unittest=any(
   isinstance(node,ast.Import) and any(item.name=='unittest' for item in node.names)
   or isinstance(node,ast.ImportFrom) and node.module=='unittest'
   for node in ast.walk(tree))
  if not imports_unittest:continue
  module=importlib.import_module('tools.'+path.stem);found=False
  for cls in tuple(vars(module).values()):
   if not isinstance(cls,type) or not issubclass(cls,unittest.TestCase):continue
   location=inspect.getsourcefile(cls)
   if location is None or Path(location).resolve()!=path.resolve():continue
   names=unittest.defaultTestLoader.getTestCaseNames(cls)
   if path.stem in ('verify_multitick_internal_work','verify_minimal_dar_admission'):
    names=[name for name in names if name in vars(cls)]
   for name in names:
    key=(str(path.relative_to(root)),cls.__qualname__,name)
    if key in seen:continue
    seen.add(key);found=True;test=cls(name);suite.addTest(test)
    rows.append(dict(id=test.id(),key=key))
  if found:modules.append('tools.'+path.stem)
 return suite,dict(count=len(rows),modules=modules,tests=rows)

if __name__=='__main__':
 if '--full' not in sys.argv:unittest.main()
 else:
  import argparse
  parser=argparse.ArgumentParser(description='Full isolated suite with source identity audit')
  parser.add_argument('--full',action='store_true');parser.add_argument('--identities',type=Path,required=True)
  args=parser.parse_args();root=Path(__file__).resolve().parents[1]
  if not root.is_relative_to('/tmp') or not args.identities.resolve().is_relative_to('/tmp'):
   parser.error('Run --full from a disposable /tmp copy with an identity output under /tmp')
  suite,inventory=full_suite_inventory(root)
  args.identities.write_text(json.dumps(inventory,indent=2))
  print('FULL UNIQUE',inventory['count'],'MODULES',len(inventory['modules']),flush=True)
  result=unittest.TextTestRunner(verbosity=2).run(suite)
  sys.exit(not result.wasSuccessful())

