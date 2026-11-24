"""RND-034/AF opt-in experimental consumption; closed runtime components unchanged."""
from dataclasses import dataclass,replace,asdict
from pathlib import Path
import json,math,subprocess,sys,os,uuid,gc,weakref
from collections.abc import Mapping
from scenarios import regulatory_experience_persistence as aa
from clc.field.field_updater import FieldUpdater
from clc.action.action_proposer import ActionProposer
from clc.action.action_scoring import score_breakdown

t=aa.t;m=t.m;c=m.c;native=c.source
POLICY='AF_LOCAL_OBSERVED_BRANCH_RELIEF_V1'
PRE_BAND=.04
OTHER_BAND=.05
HORIZON='IMMEDIATE_COMMITTED_EFFECT_CYCLE'

@dataclass(frozen=True)
class Criterion:
    identity:str='homeostasis:fatigue:branch'
    dimension:str='fatigue'
    version:int=1
    threshold:float=.6
    direction:str='lower'

@dataclass(frozen=True)
class Observation:
    record:str
    occurrence:str
    action:str
    criterion:Criterion
    pre:tuple
    post:tuple
    mode:str
    selector:tuple
    horizon:str
    origin:str


def plain(value):
    if isinstance(value,Mapping):return {k:plain(v) for k,v in value.items()}
    if type(value) in (list,tuple):return [plain(v) for v in value]
    if type(value) is native.g.ToneState:return value.as_debug_dict()
    return value
def fresh_store(path):
    """Reader child gets only a path, no expected facts or training objects."""
    run=subprocess.run([sys.executable,'-B','-m','scenarios.regulatory_experience_persistence',str(path)],cwd=Path(__file__).resolve().parents[1],env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True)
    if run.returncode:raise ValueError('FRESH_READER_REJECTED')
    value=json.loads(run.stdout)
    if value.get('status')!='RETRIEVED':raise ValueError('FRESH_READER_REJECTED')
    return value['store']


def project(store):
    """Projection of AA-validated historical data; never a new authority grant."""
    observations=[]
    for row in store['records']:
        values=row['review'];candidate=dict(zip(t.g.CANDIDATE_FIELDS,values[2][1]));e=dict(candidate['source_payload'])
        context=dict(e['context']);decision=dict(e['decision'][2]);decl=e['horizon_declaration']
        horizon=HORIZON if e['horizon']=='POST_AT_DECLARED_HORIZON:'+str(e['decision'][0][1]) and decl[4]==e['decision'][0][1] else 'UNSUPPORTED_HORIZON'
        observations.append(Observation(row['identity'],json.dumps(candidate['occurrence'],separators=(',',':')),decision['decision_pattern_id'],Criterion(e['criterion'],'fatigue',e['criterion_version'],e['threshold'],'lower'),tuple(tuple(pair) for pair in e['action_pre']),tuple(tuple(pair) for pair in e['post']),dict(context['system_state'])['mode'],tuple(context['selector_config']),horizon,e['origin']))
    return tuple(observations)


def assess(observations,current,criterion=Criterion(),mode='active',selector=(.35,2),horizon=HORIZON):
    """Generic explicit heuristic, including contract-fixture criteria/actions.

    IDs join candidates/deduplicate occurrences only; no action-specific preference.
    Fraction is measured historical branch-deficit relief, not a probability/reward.
    """
    if len(observations)>4:raise ValueError('OBSERVATION_BOUND')
    if type(criterion.version) is not int or criterion.version<1 or not math.isfinite(criterion.threshold) or not 0<=criterion.threshold<=1:raise ValueError('CRITERION_VERSION_THRESHOLD')
    if criterion.direction not in ('lower','upper'):raise ValueError('CRITERION_DIRECTION')
    if criterion.dimension not in current:raise ValueError('CURRENT_CRITERION_MISSING')
    if not all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in current.values()):raise ValueError('CURRENT_TONE')
    def deficit(v):return max(0.,v-criterion.threshold) if criterion.direction=='lower' else max(0.,criterion.threshold-v)
    seen=set();details=[];support={}
    for observation in observations:
        pre=dict(observation.pre);post=dict(observation.post)
        if not all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in tuple(pre.values())+tuple(post.values())):raise ValueError('HISTORICAL_MEASUREMENT')
        duplicate=observation.occurrence in seen;seen.add(observation.occurrence)
        reasons=[]
        if duplicate:reasons.append('DUPLICATE_OCCURRENCE')
        if observation.criterion!=criterion:reasons.append('CRITERION_VERSION_OR_THRESHOLD')
        if observation.mode!=mode or observation.selector!=selector:reasons.append('MODE_OR_SELECTOR')
        if observation.horizon!=horizon:reasons.append('HORIZON')
        if set(pre)!=set(current) or set(post)!=set(current):reasons.append('TONE_SCHEMA')
        elif abs(current[criterion.dimension]-pre[criterion.dimension])>PRE_BAND+1e-9 or any(abs(current[k]-pre[k])>OTHER_BAND+1e-9 for k in current if k!=criterion.dimension):reasons.append('LOCAL_CONTEXT')
        historical_deficit=deficit(pre[criterion.dimension]) if criterion.dimension in pre else 0.
        observed_relief=historical_deficit-deficit(post[criterion.dimension]) if criterion.dimension in post else 0.
        if criterion.dimension not in current or deficit(current[criterion.dimension])<=0:reasons.append('NO_CURRENT_BRANCH_DEFICIT')
        fraction=max(0.,min(1.,observed_relief/historical_deficit)) if historical_deficit>0 else 0.
        eligible=not reasons;value=fraction if eligible else 0.
        if eligible:support[observation.action]=max(support.get(observation.action,0.),value)
        details.append(dict(record=observation.record,occurrence=observation.occurrence,action=observation.action,relevant=eligible,reasons=reasons,historical_pre=pre,historical_post=post,historical_branch_deficit=historical_deficit,observed_branch_relief=observed_relief,observed_branch_attained=deficit(post.get(criterion.dimension,criterion.threshold))==0,fraction=value,origin=observation.origin,transfer='UNCALIBRATED_CAUSAL_UNKNOWN',active_context='NOT_FULL_CONTEXT_EQUIVALENCE'))
    return support,details

class RegulatoryConsumer:
    """Opt-in event-local candidate modulation via existing competition interface."""
    def consume(self,path,field,current,tick,*,enabled=False,criterion=Criterion(),mode='active'):
        trace=dict(policy=POLICY,available=bool(path and Path(path).is_file()),consumed=False,contributed=False,status='DISABLED',details=[],deltas=[],retrieved=[])
        if not enabled:return trace
        try:
            observations=project(fresh_store(path)) if path else ()
            trace['retrieved']=[o.record for o in observations];trace['consumed']=bool(observations)
            support,details=assess(observations,current,criterion,mode);trace['details']=details;trace['status']='PROCESSED'
            # Only currently available candidates. No substitute selector or new action.
            candidates=tuple(field.get_top_candidates(20))
            for candidate in candidates:
                amount=support.get(candidate.pattern_id,0.)
                if amount<=0:continue
                if candidate.source_metadata.get('regulatory_tick')==tick and candidate.source_metadata.get('regulatory_policy')==POLICY:continue
                before=score_breakdown(candidate)
                field.propose(candidate.pattern_id,amount,tick,confidence=candidate.confidence,urgency=max(candidate.urgency,amount),risk=candidate.risk,cost=candidate.cost,source_metadata=dict(candidate.source_metadata,regulatory_policy=POLICY,regulatory_tick=tick,regulatory_transfer='UNCALIBRATED_CAUSAL_UNKNOWN'),ttl=candidate.ttl,decay_rate=candidate.decay_rate)
                after_candidate=next(v for v in field.get_top_candidates(20) if v.pattern_id==candidate.pattern_id);after=score_breakdown(after_candidate)
                trace['deltas'].append(dict(action=candidate.pattern_id,amount=amount,before=before,after=after,delta=after['final_score']-before['final_score']))
            trace['contributed']=any(abs(d['delta'])>1e-9 for d in trace['deltas'])
        except (ValueError,KeyError,TypeError,IndexError):trace.update(status='REJECTED',consumed=False,contributed=False)
        return trace


def acquire_one(root,preserve=False,selector_threshold=.35):
    origin=native.g.CONTROLLED if preserve or selector_threshold!=.35 else native.g.COMPOSITION
    x,observer,authority,ingress=c.begin(root,origin=origin)
    x['selector'].decision_threshold=selector_threshold
    admission=m.RegulatoryAdmissionHandoff(ingress)
    with observer.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),origin=origin,horizon_tick=34):
        for tick in range(1,33):
            for op in x['neuro'].run(tick,x['memory']):x['memory'].add_event(op)
        for op in x['homeostasis'].run(33,x['memory'],x['memory'].tone_state,x['active']):x['memory'].add_event(op)
        if preserve:x['active'].activate(x['registry'].id('thought_preserve_integrity'),.95,33,'CONTROLLED_FIXTURE')
        ActionProposer(x['registry']).propose(34,x['memory'],x['active'],x['candidates'],x['state'])
        decision=x['selector'].select(34,x['candidates'],x['state'],x['guard']);x['memory'].add_event(decision)
        for op in x['executor'].run(34,x['memory'],x['state'],x['guard']):x['memory'].add_event(op)
        for op in x['neuro'].run_effects(34,x['memory']):x['memory'].add_event(op)
        receipt=observer.finish(x['memory'])
    result=ingress.admit(receipt)
    if not hasattr(result,'candidate_id'):raise ValueError(dict(ingress_reason=ingress._failure_reason,observer_failure=observer.failure,receipt_type=type(receipt).__name__,receipt_reasons=getattr(receipt,'reasons',()),selector_threshold=selector_threshold))
    handoff=admission.handoff(result.candidate_id)
    if handoff.status!='DIAGNOSTIC_REVIEW_READY':raise ValueError(handoff.reason)
    reviewer=t.RegulatoryEvidenceReviewer(admission);review=reviewer.review(handoff.review_input.identity)
    if review.decision!='RETAINABLE_OBSERVATION':raise ValueError(review.reasons)
    expected=(.64,.64 if preserve else .56)
    if (dict(receipt.action_pre)['fatigue'],dict(receipt.post)['fatigue'])!=expected:raise ValueError('ACQUISITION_MEASUREMENT')
    return (x,observer,authority,ingress,admission,reviewer,review,receipt)


def acquire(root,selector_threshold=.35):
    root=Path(root);root.mkdir(parents=True,exist_ok=True);path=root/'store.json'
    if path.exists():raise ValueError('INITIAL_STORE_NOT_EMPTY')
    cases=[acquire_one(root/'P1',False,selector_threshold),acquire_one(root/'P2',True,selector_threshold)]
    writer=aa.RegulatoryPersistenceOwner(tuple(v[5] for v in cases),str(path))
    refs=[weakref.ref(obj) for case in cases for obj in case[1:6]];records=[]
    for case in cases:
        permit=writer.authorize(case[5].identity,case[6].identity)
        result=writer.commit(permit,str(path))
        if not result.confirmed:raise ValueError(result.reason)
        records.append(dict(review=case[6].identity,record=result.record_id,source=case[3].identity,occurrence=case[7].execution,receipt=plain(tuple((k,getattr(case[7],k)) for k in native._RF)),authorization=permit.identity,origin=case[7].origin))
    del case,cases,writer;gc.collect()
    if not all(ref() is None for ref in refs):raise ValueError('SOURCE_RUNTIME_NOT_RELEASED')
    disk=fresh_store(path)
    for expected,actual in zip(records,disk['records']):
        if dict(expected['receipt'])!=dict(dict(zip(t.g.CANDIDATE_FIELDS,actual['review'][2][1]))['source_payload']):raise ValueError('FRESH_EVIDENCE_MISMATCH')
    return dict(path=str(path),initially_empty=True,records=records,source_collected=True,fresh_readback=True)


def run_arm(root,path=None,*,enabled=False,fatigue=.64,preserve_activation=0.,baseline=False,execution_mode=None,selection_mode='active'):
    x=native.setup(Path(root));memory=x['memory'];updater=FieldUpdater(x['registry'])
    if baseline:
        for tick in range(1,33):
            for op in x['neuro'].run(tick,memory):memory.add_event(op)
    else:memory.tone_state=replace(memory.tone_state,fatigue=fatigue,tension=0.)
    x['state'].mode=selection_mode
    initial=memory.tone_state.as_debug_dict()
    for op in x['homeostasis'].run(33,memory,memory.tone_state,x['active']):memory.add_event(op)
    updater.update_from_memory(33,memory,x['active'])
    if preserve_activation:x['active'].activate(x['registry'].id('thought_preserve_integrity'),preserve_activation,33,'CONTROLLED_COMPETITION')
    ActionProposer(x['registry']).propose(34,memory,x['active'],x['candidates'],x['state']);x['candidates'].decay_all(34)
    pre=memory.tone_state.as_debug_dict();before=x['candidates'].debug_snapshot()
    trace=RegulatoryConsumer().consume(path,x['candidates'],pre,34,enabled=enabled,mode=selection_mode)
    after=x['candidates'].debug_snapshot();decision=x['selector'].select(34,x['candidates'],x['state'],x['guard'])
    if decision:memory.add_event(decision)
    # Optional control changes execution guard state only, not selector result.
    if execution_mode:x['state'].mode=execution_mode
    effects=x['executor'].run(34,memory,x['state'],x['guard'])
    for op in effects:memory.add_event(op)
    updates=x['neuro'].run_effects(34,memory)
    for op in updates:memory.add_event(op)
    post=memory.tone_state.as_debug_dict();selected=decision.payload['decision_pattern_id'] if decision else None
    names={x['registry'].id(name):name for name in ('action_reduce_load','action_preserve_integrity','action_increase_attention','action_inspect_pattern')}
    return dict(evaluation_occurrence='evaluation:'+str(uuid.uuid4()),initial=initial,pre=pre,post=post,criterion=dict(identity=Criterion().identity,branch_threshold=.6,branch_satisfied=post['fatigue']<=.6,full_homeostatic_target=.15,full_target_reached=post['fatigue']<=.15),consumer=trace,candidates_before=before,candidates_after=after,selector_result=plain(decision.payload) if decision else None,selected=selected,selected_name=names.get(selected,selected),guard=plain(x['guard'].recent_candidate_audit(34)),execution_guard=plain(x['guard'].recent_events(34)),effects=[plain(op.payload) for op in effects],applied_updates=[plain(op.payload) for op in updates],executed=any(op.marker is native.g.OperationMarker.INTERNAL_ACTION_EFFECT for op in effects),sequence=['homeostasis','field_updater','action_proposer','candidate_decay','regulatory_consumer','ordinary_selector','ordinary_executor_guard','commit_effects','neuro_effects','commit_updates','actual_POST'],horizon=HORIZON,configuration=dict(selector=[.35,2],mode=selection_mode,preserve_activation=preserve_activation,field_updater=True))

if __name__=='__main__':
    command=sys.argv[1]
    if command=='arm':
        args=json.loads(sys.argv[2]);print(json.dumps(run_arm(**args),ensure_ascii=False))
    elif command=='acquire':print(json.dumps(acquire(Path(sys.argv[2]),float(sys.argv[3]) if len(sys.argv)>3 else .35),ensure_ascii=False))
