"""RND-034/T: finite diagnostic retention review, never write authorization."""
from dataclasses import dataclass, fields, replace
from gc import get_referents as _referents
import hashlib
from pathlib import Path
import time
from types import MappingProxyType, MethodType
from uuid import uuid4
import weakref
from scenarios import regulatory_persistence_admission as m

g=m.g
POLICY='REGULATORY_OBSERVATION_RETENTION'
CONFIG=(POLICY,1,'homeostasis:fatigue:branch',1,.6,'EXPERIMENTAL_REGULATORY_EVIDENCE_ONLY')
PIN='cd4f4d8bd43c0622ee86cbbac3fb2621c9470d0f47f7235a14ee35f1307bd6b0'
METHODS=tuple((name,value) for name,value in vars(m.RegulatoryAdmissionHandoff).items() if callable(value) and not name.startswith('__'))

@dataclass(frozen=True,slots=True)
class RegulatoryEvidenceReviewV1:
    identity: str
    reviewer: str
    source: tuple
    context: tuple
    decision: str
    evidence_admission: str
    predicates: tuple
    reasons: tuple
    unresolved: tuple=('CAUSAL_ATTRIBUTION_UNKNOWN','INDEPENDENCE_UNKNOWN','UTILITY_NOT_EVALUATED')
    schema: str='RND034_REGULATORY_EVIDENCE_REVIEW'
    schema_version: int=1
    authority: str='NONE'
    action_utility: str='NOT_EVALUATED'
    persisted: bool=False
    terminal: bool=True

_REVIEW_FIELDS=tuple(f.name for f in fields(RegulatoryEvidenceReviewV1))

def _immutable_payload(result):
    m._need(type(result) is RegulatoryEvidenceReviewV1)
    values=tuple(object.__getattribute__(result,name) for name in _REVIEW_FIELDS)
    # Canonical JSON alone cannot distinguish a tuple from an equal list.
    # Reject mutable/subclass storage in a pure bounded walk before serializers.
    budget=[0]
    def immutable(value,depth=0):
        budget[0]+=1
        m._need(depth<=24 and budget[0]<=30000,'SOURCE_INVALID')
        kind=type(value)
        if kind is tuple:
            m._need(len(value)<=30000-budget[0],'SOURCE_INVALID')
            for item in value:immutable(item,depth+1)
        else:
            m._need(value is None or kind is str or kind is bool or kind is int or kind is float,'SOURCE_INVALID')
    immutable(values)
    return values

def payload(result):
    values=_immutable_payload(result)
    g._scan(values)
    return values

def policy_kernel(values):
    """Tentative predicate data only; never an authenticated issued result.

    Fixtures may exercise this function but cannot enter reviewer membership.
    """
    g._scan(values)
    m._need(type(values) is tuple and len(values)==len(g.CANDIDATE_FIELDS))
    candidate=dict(zip(g.CANDIDATE_FIELDS,values));e=dict(candidate['source_payload'])
    if any(k not in e for k in ('criterion','criterion_version','threshold','action_pre','post','horizon')):
        return 'INSUFFICIENT_EVIDENCE','INCOMPLETE',(),('MISSING_REQUIRED_MEASUREMENT',)
    g._validate(values)
    checks=(('criterion',e['criterion']==CONFIG[2] and e['criterion_version']==1 and e['threshold']==.6),
            ('complete',e['complete'] and not e['missing']),
            ('origin',e['origin'] in (m.c.source.g.COMPOSITION,m.c.source.g.CONTROLLED)),
            ('observed_lineage',all(bool(e[k]) for k in ('decision','execution','effects','applications','consumptions','post_event'))),
            ('uncertainty',candidate['causal_attribution']=='CAUSAL_ATTRIBUTION_UNKNOWN' and candidate['independently_validated_occurrences']=='UNKNOWN'),
            ('experimental_scope',bool(e['memory_scope']) and bool(e['horizon']) and bool(e['context'])))
    return ('RETAINABLE_OBSERVATION' if all(v for k,v in checks) else 'POLICY_INELIGIBLE','VALID',checks,('SCOPED_OBSERVATIONAL_RETENTION_ONLY',))

# Private compatibility witness for the exact validation graph of pinned M/C.
# It proves stability across original validation, never source authority by shape.
_VALUE_LAYOUTS=tuple((cls,tuple(f.name for f in fields(cls)),False) for cls in
    m.c._TYPES+(m.c.source.RegulatoryExperienceReceipt,m.c.source.CaptureReport,
                m.c.source.g.ContextOperation,m.c.source.g.ToneState)) + tuple(
    (cls,tuple(f.name for f in fields(cls)),True) for cls in
    (m.DiagnosticReviewInput,m.HandoffResult,RegulatoryEvidenceReviewV1))
_M_STATE=('identity','_born','_source','_authority','_observer','_memory',
    '_registration','_registered_at','_source_identity','_failure','_closed',
    '_inflight','_calls','_reads','_bytes','_nodes','_last_source_reads',
    '_last_source_calls','_last_clock','_records','_outputs')
_C_STATE=('identity','_authority','_registration','_started','_calls','_reads',
    '_bytes','_nodes','_admissions','_records','_outputs','_failure_reason','_failure','_terminal')
_A_STATE=('identity','epoch','_entry','_ingress_ref','_registered_at','failed')
_O_STATE=('identity','session','scope','failure','_active','_issued','_reports',
    '_frontier','_memory','_collection','_last_tone','_tone_ref','_clock')
_T_STATE=('identity','_born','_owner','_source_identity','_source_born','_failure',
    '_reason','_closed','_active','_calls','_bytes','_nodes','_outputs','_occurrences','_version')

def _namespace(obj):
    data=object.__getattribute__(obj,'__dict__')
    m._need(type(data) is dict and len(data)<=128,'SOURCE_INVALID')
    for name in data:
        m._need(type(name) is str and len(name)<=1024,'SOURCE_INVALID')
    return data

def _boundary_view(reviewer,owner,result):
    """Bounded callback-free projection; no serializers, clocks or native calls.

    Only exact data types and fields read by the pinned validation graph enter.
    Snapshots contain scalars/IDs, not strong source refs or caller-owned objects.
    The same graph is compared after ALL fallible work; private state/code is
    trusted and arbitrary concurrent mutation is outside the serialized contract.
    """
    seen={};nodes=0;size=0
    def visit(value,depth=0):
        nonlocal nodes,size
        nodes+=1
        m._need(nodes<=30000 and depth<=24,'SOURCE_INVALID')
        kind=type(value)
        if value is None:return ('none',)
        if kind is bool:return ('bool',value)
        if kind is str or kind is bytes:
            m._need(len(value)<=(1024 if kind is str else 131072),'SOURCE_INVALID')
            size+=len(value);m._need(size<=1048576,'SOURCE_INVALID')
            return ('str' if kind is str else 'bytes',value)
        if kind is int:
            m._need(value.bit_length()<=128,'SOURCE_INVALID');return ('int',value)
        if kind is float:return ('float',value.hex())
        if kind is weakref.ReferenceType:return ('weak',id(value),id(value()))
        if kind is m.c.source.g.OperationMarker:
            return ('marker',id(value),visit(object.__getattribute__(value,'_value_'),depth+1))
        identity=id(value)
        if identity in seen:return ('alias',seen[identity])
        seen[identity]=len(seen)
        if kind is tuple or kind is list:
            m._need(len(value)<=30000-nodes,'SOURCE_INVALID')
            return ('tuple' if kind is tuple else 'list',identity,
                    tuple(visit(item,depth+1) for item in value))
        if kind is dict or kind is MappingProxyType:
            data=value
            if kind is MappingProxyType:
                refs=_referents(value)
                m._need(len(refs)==1 and type(refs[0]) is dict,'SOURCE_INVALID');data=refs[0]
            m._need(len(data)<=128,'SOURCE_INVALID')
            # Validate ALL keys before any dict indexing or equality.
            for key in data:m._need(type(key) is str and len(key)<=1024,'SOURCE_INVALID')
            return ('dict' if kind is dict else 'proxy',identity,id(data),
                    tuple((key,visit(item,depth+1)) for key,item in data.items()))
        layout=next(((names,slots) for cls,names,slots in _VALUE_LAYOUTS if kind is cls),None)
        m._need(layout is not None,'SOURCE_INVALID');names,slots=layout
        if slots:
            values=tuple(object.__getattribute__(value,name) for name in names)
        else:
            data=_namespace(value)
            m._need(len(data)==len(names) and all(key in names for key in data),'SOURCE_INVALID')
            values=tuple(data[name] for name in names)
        return ('record',identity,tuple(visit(item,depth+1) for item in values))
    def state(obj,cls,names):
        m._need(type(obj) is cls,'SOURCE_INVALID');data=_namespace(obj)
        return (id(obj),id(data),tuple(data),
                tuple((key,id(value)) for key,value in data.items() if key not in names),
                tuple((name,visit(data[name])) for name in names))
    m._need(type(owner) is m.RegulatoryAdmissionHandoff,'SOURCE_INVALID')
    data=_namespace(owner);roots=[]
    for name,cls in (('_source',m.c.RegulatoryEvidenceIngress),
                     ('_authority',m.c.RegulatoryIngressAuthority),
                     ('_observer',m.c.source.CaptureOwner),('_memory',m.c.source.g.ContextMemory)):
        ref=data[name];m._need(type(ref) is weakref.ReferenceType,'SOURCE_INVALID')
        obj=ref();m._need(type(obj) is cls,'SOURCE_INVALID');roots.append(obj)
    source,authority,observer,memory=roots
    observation=_namespace(observer);grounding=observation['grounding']
    attempts=observation['_attempts']
    m._need(type(attempts) is tuple and len(attempts)<=m.c.source.MAX_CAPTURES,'SOURCE_INVALID')
    return (state(owner,m.RegulatoryAdmissionHandoff,_M_STATE),
        state(source,m.c.RegulatoryEvidenceIngress,_C_STATE),
        state(authority,m.c.RegulatoryIngressAuthority,_A_STATE),
        state(observer,m.c.source.CaptureOwner,_O_STATE),('attempts',id(attempts),len(attempts)),
        state(grounding,m.c.source.g.GroundingOwner,('failure',)),
        state(memory,m.c.source.g.ContextMemory,('events','tone_state')),
        state(reviewer,RegulatoryEvidenceReviewer,_T_STATE),visit(result))

class RegulatoryEvidenceReviewer:
    """Trusted composition enrolls exact original M owner; locators are not credentials."""
    def __init__(self,owner,*,policy_version=1):
        self.identity='regulatory-reviewer:'+str(uuid4());self._owner=lambda:None
        self._born=time.monotonic();self._failure=None;self._reason='';self._closed=False;self._active=False
        self._calls=0;self._bytes=0;self._nodes=0;self._outputs=();self._occurrences=()
        self._source_identity='';self._source_born=0.;self._version=1 if type(policy_version) is int and policy_version==1 else None
        self._reserves=tuple(RegulatoryEvidenceReviewV1('',self.identity,(),(CONFIG,self._version),
            decision,'INVALID' if decision=='SOURCE_INVALID' else 'UNASSESSED',(),('TERMINAL_FAILURE',))
            for decision in ('SOURCE_INVALID','REVIEW_BLOCKED'))
        try:
            m._need(type(policy_version) is int and policy_version==1,'UNSUPPORTED_POLICY')
            m._need(type(owner) is m.RegulatoryAdmissionHandoff,'SOURCE_INVALID')
            m._storage(owner);self._methods(owner)
            g._scan((owner.identity,owner._born))
            m._need(owner._failure is None and not owner._closed,'SOURCE_INVALID')
            self._source_identity=owner.identity;self._source_born=owner._born;self._owner=weakref.ref(owner)
        except Exception:
            self._failure='REVIEW_BLOCKED' if type(policy_version) is not int or policy_version!=1 else 'SOURCE_INVALID'
            self._reason='UNSUPPORTED_POLICY' if self._failure=='REVIEW_BLOCKED' else 'SOURCE_INVALID'
    @staticmethod
    def _methods(owner):
        m._need(hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()==PIN,'DEPENDENCY_CHANGED')
        for name,original in METHODS:
            method=getattr(owner,name)
            if isinstance(original,staticmethod):
                m._need(method is original.__func__,'DEPENDENCY_CHANGED')
            else:
                m._need(type(method) is MethodType and method.__self__ is owner and method.__func__ is original,'DEPENDENCY_CHANGED')
    def _guard(self):
        m._need(not self._closed,'OWNER_CLOSED')
        m._need(time.monotonic()-self._born<=60,'OWNER_EXPIRED')
        m._need(time.monotonic()-self._source_born<=60,'SOURCE_INVALID')
        m._need(self._failure is None,'FIRST_FAILURE')
    def _failure_result(self,decision,reason):
        if self._failure is None:self._failure=decision;self._reason=reason
        template=next(r for r in self._reserves if r.decision==self._failure)
        return replace(template,reasons=(self._reason or reason,))
    def _borrow(self):
        self._guard();owner=self._owner()
        m._need(type(owner) is m.RegulatoryAdmissionHandoff,'SOURCE_INVALID')
        m._storage(owner);self._methods(owner)
        g._scan((owner.identity,owner._born))
        m._need(owner.identity==self._source_identity and owner._born==self._source_born,'SOURCE_INVALID')
        m._need(owner._failure is None and not owner._closed,'SOURCE_INVALID')
        # Validate every caller-visible result before lookup/index/equality.
        # Slotted exact results have no caller-replaceable __dict__; scan rejects
        # nested subclasses before invoking their protocol methods.
        validated=[]
        try:
            m._need(type(self._outputs) is tuple and len(self._outputs)<=8)
            for entry in self._outputs:
                m._need(type(entry) is tuple and len(entry)==2)
                obj,raw=entry
                m._need(type(raw) is bytes)
                values=_immutable_payload(obj)
                m._need(m._raw(values)[0]==raw)
                validated.append((obj,values))
        except Exception:
            raise m.Invalid('SOURCE_INVALID') from None
        self._guard()
        # Serializers/clock may have changed caller-visible fields. This final
        # projection check is pure: exact immutable builtins only, no callbacks
        # between it and the caller's lookup. Equality cannot dispatch user code.
        for obj,values in validated:
            m._need(_immutable_payload(obj)==values,'SOURCE_INVALID')
        return owner
    def _source_check(self,owner):
        # Original M source-health validation may reject any malformed retained
        # C data. That is source invalidity, not a retention-policy failure.
        self._guard();healthy=False
        try:
            owner._borrow();healthy=True
        except Exception:
            pass
        self._guard()  # preserve an independent first reviewer failure
        m._need(healthy,'SOURCE_INVALID')
        # Recheck original M after the T clock; M has clocks of its own.
        # _finalize brackets this entire dependency window with pure views.
        # Returning here alone is not a complete source/output content cutoff.
        try:
            owner._borrow()
        except Exception:
            raise m.Invalid('SOURCE_INVALID') from None
        m._need(owner._failure is None and not owner._closed,'SOURCE_INVALID')
        m._need(not self._closed and self._active,'OWNER_CLOSED')
        m._need(self._failure is None,'FIRST_FAILURE')
    def _finalize(self,owner,result,expected):
        m._need(_immutable_payload(result)==expected,'SOURCE_INVALID')
        before=_boundary_view(self,owner,result)
        self._source_check(owner)
        # All clocks, codecs, dependency I/O and callbacks are now finished.
        # These exact-type projections/equality cannot dispatch caller methods.
        m._need(_boundary_view(self,owner,result)==before,'SOURCE_INVALID')
        m._need(_immutable_payload(result)==expected,'SOURCE_INVALID')
        m._need(owner._failure is None and not owner._closed,'SOURCE_INVALID')
        m._need(not self._closed and self._active,'OWNER_CLOSED')
        m._need(self._failure is None,'FIRST_FAILURE')

    def _read(self,owner,identity):
        before=owner._reads;result=owner.readback(identity)
        self._guard()
        m._need(type(result) is m.HandoffResult and result.status=='DIAGNOSTIC_REVIEW_READY','SOURCE_INVALID')
        m._need(owner._reads==before+1,'SOURCE_INVALID')
        record=result.review_input;m._input_payload(record)
        return record,(before,owner._reads)
    def _duplicate(self,previous):
        # Same-policy replay adds no source reads or support. Report only the
        # previous evidence cutoff, not newly authenticated observation status.
        previous=RegulatoryEvidenceReviewV1(*_immutable_payload(previous))
        result=replace(previous,identity='regulatory-review:'+str(uuid4()),
            decision='POLICY_INELIGIBLE',evidence_admission='UNASSESSED',predicates=(),
            reasons=('DUPLICATE_REVIEW',),context=previous.context+(('HISTORICAL_CUTOFF_ONLY',),))
        expected=_immutable_payload(result)
        raw,nodes=m._raw(expected)
        total_bytes=self._bytes+len(raw);total_nodes=self._nodes+nodes
        m._need(total_bytes<=1048576 and total_nodes<=30000,'RESOURCE_LIMIT')
        outputs=self._outputs+((result,raw),)
        owner=self._borrow();self._finalize(owner,result,expected)
        m._need(owner._failure is None and not owner._closed,'SOURCE_INVALID')
        m._need(self._failure is None,'FIRST_FAILURE')
        self._outputs=outputs;self._bytes=total_bytes;self._nodes=total_nodes
        return result
    def review(self,identity):
        if self._failure:return self._failure_result(self._failure,'FIRST_FAILURE')
        entered=False
        try:
            m._need(not self._active,'REENTRY');self._active=True;entered=True;self._guard()
            m._need(self._calls<8,'CALL_LIMIT');self._calls+=1
            m._need(type(identity) is str and 0<len(identity)<=1024,'SOURCE_INVALID')
            self._borrow()  # safe canonical boundary precedes ALL replay access
            previous=next((r for r,raw in self._outputs if r.source[0]==identity),None)
            if previous is not None:return self._duplicate(previous)
            owner=self._borrow();first,step1=self._read(owner,identity)
            original=m._raw(m._input_payload(first))[0];occurrence=first.candidate['occurrence']
            duplicate=occurrence in self._occurrences
            if duplicate:
                decision,admission,checks,reasons='POLICY_INELIGIBLE','VALID',(),('DUPLICATE_REVIEW',)
            else:
                m._need(len(self._occurrences)<4,'SLOT_LIMIT')
                decision,admission,checks,reasons=policy_kernel(first.candidate_values)
            self._guard()
            context=(CONFIG,hashlib.sha256(m._raw(CONFIG)[0]).hexdigest(),self.identity,self._source_identity,step1,
                     ('lease',self._born,self._source_born,min(self._born,self._source_born)+60),
                     ('applicability',CONFIG[-1],first.evidence['memory_scope'],first.evidence['context'],first.evidence['horizon']))
            result=RegulatoryEvidenceReviewV1('regulatory-review:'+str(uuid4()),self.identity,
                (first.identity,first.candidate_values,first.binding,hashlib.sha256(original).hexdigest()),context,decision,admission,checks,reasons)
            # Final read steps are predictable only after the actual read; precompute
            # invariant representation now and serialize the complete result below.
            owner=self._borrow();second,step2=self._read(owner,identity)
            m._need(m._raw(m._input_payload(second))[0]==original,'SOURCE_INVALID')
            result=RegulatoryEvidenceReviewV1(result.identity,result.reviewer,result.source,context+(step2,),decision,admission,checks,reasons)
            expected=_immutable_payload(result)
            raw,nodes=m._raw(expected)
            total_bytes=self._bytes+len(raw);total_nodes=self._nodes+nodes
            m._need(total_bytes<=1048576 and total_nodes<=30000,'RESOURCE_LIMIT')
            outputs=self._outputs+((result,raw),);occurrences=self._occurrences if duplicate else self._occurrences+(occurrence,)
            # Serialization may fault/reenter: source health is checked afterwards.
            owner=self._borrow();self._finalize(owner,result,expected)
            m._need(owner._failure is None and not owner._closed,'SOURCE_INVALID')
            m._need(self._failure is None,'FIRST_FAILURE')
            self._outputs=outputs;self._occurrences=occurrences;self._bytes=total_bytes;self._nodes=total_nodes
            return result
        except Exception as exc:
            code=exc.args[0] if type(exc) is m.Invalid and exc.args and type(exc.args[0]) is str else 'EVALUATION_FAULT'
            return self._failure_result('SOURCE_INVALID' if code in ('SOURCE_INVALID','SOURCE_TERMINAL','OWNER_SEALED','SOURCE_UNAVAILABLE') else 'REVIEW_BLOCKED',code)
        finally:
            if entered:self._active=False
    def readback(self,identity):
        if self._failure:return self._failure_result(self._failure,'FIRST_FAILURE')
        entered=False
        try:
            m._need(not self._active,'REENTRY');self._active=True;entered=True
            m._need(self._calls<8,'CALL_LIMIT');self._calls+=1
            self._borrow()
            m._need(type(identity) is str and len(identity)<=1024,'SOURCE_INVALID')
            result=next((r for r,raw in self._outputs if r.identity==identity),None)
            m._need(result is not None,'SOURCE_INVALID');owner=self._borrow()
            expected=_immutable_payload(result);self._finalize(owner,result,expected)
            return result
        except Exception as exc:
            code=exc.args[0] if type(exc) is m.Invalid and exc.args and type(exc.args[0]) is str else 'EVALUATION_FAULT'
            blocked=code in ('REENTRY','CALL_LIMIT','OWNER_CLOSED','OWNER_EXPIRED','FIRST_FAILURE','EVALUATION_FAULT')
            return self._failure_result('REVIEW_BLOCKED' if blocked else 'SOURCE_INVALID',code)
        finally:
            if entered:self._active=False
    def terminal(self):
        if self._active:return self._failure_result('REVIEW_BLOCKED','REENTRY')
        self._closed=True
