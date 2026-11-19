"""RND-034/M handoff regressions. All fixture roots/logs are temporary."""
from pathlib import Path
from dataclasses import replace,FrozenInstanceError
from contextlib import ExitStack
import ast,copy,gc,hashlib,json,sys,tempfile,unittest,weakref
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scenarios import regulatory_persistence_admission as m
c,g=m.c,m.g


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='rnd034m-test-',dir='/tmp')
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.serial=0

    def case(self,*,arm='isolated',**kwargs):
        self.serial+=1
        original=c.begin;owners=[]
        def root(*args,**kw):
            kw['experiment']='RND034M';kw['arm']=arm
            value=original(*args,**kw)
            owners.append(m.RegulatoryAdmissionHandoff(value[3]))
            return value
        with patch.object(c,'begin',side_effect=root):
            case=c.trajectory(self.root/str(self.serial),**kwargs)
        self.assertIsNone(owners[0]._failure)
        self.assertEqual(case[-1].status,'CANDIDATE_FORMED')
        return dict(case=case,owner=owners[0],id=case[-1].candidate_id)

    def ready(self,x,**kwargs):
        result=x['owner'].handoff(x['id'],**kwargs)
        self.assertEqual(result.status,'DIAGNOSTIC_REVIEW_READY',result.reason)
        self.assertEqual(result.stages,m.STAGES)
        self.assertEqual(result.authority,'none')
        self.assertEqual(result.review_input.review_status,'NOT_EXECUTED')
        self.assertEqual(result.review_input.authority,'none')
        self.assertEqual(result.review_input.candidate['observed_occurrences'],1)
        return result.review_input

    def blocked(self,result,reason=None):
        self.assertEqual(result.status,'TERMINAL_BLOCKED')
        self.assertIsNone(result.review_input)
        self.assertEqual(result.stages,())
        self.assertEqual(result.authority,'none')
        if reason:self.assertEqual(result.reason,reason)

    def encoded(self,x):
        candidate=x['case'][3].readback(x['id'])
        out=g.RepresentationCodec().project(candidate)
        self.assertEqual(out.status,'CONTENT_VALID_UNBOUND')
        return out.data

    def changed(self,key,value,*,source=False,preserve=False):
        x=self.case(preserve=preserve)
        obj=json.loads(self.encoded(x))
        if source:
            for pair in obj['candidate']['source_payload']:
                if pair[0]==key:pair[1]=value;break
        else:obj['candidate'][key]=value
        out=x['owner'].handoff(x['id'],encoded=json.dumps(obj).encode())
        self.blocked(out)
        return out

    def test_P1_relief(self):
        x=self.case();record=self.ready(x)
        self.assertEqual(dict(record.evidence['action_pre'])['fatigue'],.64)
        self.assertEqual(dict(record.evidence['post'])['fatigue'],.56)
        self.assertEqual(record.candidate['classification'],'RELIEF')
        self.assertEqual(record.evidence['origin'],c.source.g.COMPOSITION)
        self.assertEqual(record.candidate['causal_attribution'],'CAUSAL_ATTRIBUTION_UNKNOWN')
        self.assertTrue(record.evidence['confounders'])
        self.assertEqual(record.binding[-4:-2],((0,1),(1,2)))
        read=x['owner'].readback(record.identity)
        self.assertEqual(read.status,'DIAGNOSTIC_REVIEW_READY')
        self.assertIsNot(read.review_input,record)
        self.assertEqual(read.review_input.candidate_values,record.candidate_values)

    def test_P2_neutral(self):
        x=self.case(preserve=True);record=self.ready(x)
        self.assertEqual((dict(record.evidence['action_pre'])['fatigue'],dict(record.evidence['post'])['fatigue']),(.64,.64))
        self.assertEqual(record.candidate['classification'],'NO_RELIEF')
        self.assertEqual(record.evidence['origin'],c.source.g.CONTROLLED)
        self.assertEqual(record.candidate['independently_validated_occurrences'],'UNKNOWN')
        self.assertEqual(record.review_status,'NOT_EXECUTED')

    def test_P3_no_owner(self):
        x=self.case();decoded=g.RepresentationCodec().decode(self.encoded(x))
        self.assertEqual(decoded.record.source_binding,'NOT_REBOUND')
        owner=m.RegulatoryAdmissionHandoff(None)
        self.blocked(owner.handoff(x['id'],encoded=decoded.data),'ORIGINAL_SOURCE_REQUIRED')

    def test_P4_no_effects(self):
        from clc.consolidation.memory_write_review_module import MemoryWriteReviewModule
        from clc.consolidation.memory_draft_writer import MemoryDraftWriter
        from clc.consolidation.draft_commit_gate import DraftCommitGate
        from clc.consolidation.expsm_commit_writer import ExpSMCommitWriter
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        x=self.case()
        with ExitStack() as stack:
            traps=[stack.enter_context(patch.object(t,name,side_effect=AssertionError('forbidden entry')))
                   for t,name in [(MemoryWriteReviewModule,'run'),(MemoryDraftWriter,'run'),
                                  (DraftCommitGate,'run'),(ExpSMCommitWriter,'run'),(NFPExpSMCreateWriter,'create'),
                                  (c.source.ActionProposer,'propose'),(c.source.DecisionSelector,'select'),
                                  (c.source.InternalActionExecutor,'run')]]
            ids=stack.enter_context(patch.object(x['case'][0]['ids'],'next',side_effect=AssertionError('native ID')))
            self.ready(x)
            self.assertFalse(any(t.called for t in traps));self.assertFalse(ids.called)

    def test_N01_no_trusted_owner(self):
        x=self.case();candidate=x['case'][3].readback(x['id'])
        owner=m.RegulatoryAdmissionHandoff(candidate)
        self.blocked(owner.handoff(x['id']),'ORIGINAL_SOURCE_REQUIRED')

    def test_N02_foreign_matching_id(self):
        a=self.case();b=self.case();obj=json.loads(self.encoded(b));obj['candidate']['identity']=a['id']
        self.assertEqual(g.RepresentationCodec().decode(json.dumps(obj).encode()).status,'CONTENT_VALID_UNBOUND')
        self.blocked(a['owner'].handoff(a['id'],encoded=json.dumps(obj).encode()),'SOURCE_CONTENT_MISMATCH')

    def test_N03_foreign_session(self):
        x=self.case();obj=json.loads(self.encoded(x));candidate=obj['candidate'];view=dict(candidate['source_payload'])
        view['session']='foreign-session';candidate['source_payload']=[[k,view[k]] for k in c.source._RF]
        candidate['occurrence'][3]='foreign-session';candidate['admission_binding'][4][3]='foreign-session'
        digest=hashlib.sha256(json.dumps(tuple(view[k] for k in c.source._RF),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        candidate['evidence_digest']=digest;candidate['admission_binding'][5]=digest
        encoded=json.dumps(obj).encode()
        self.assertEqual(g.RepresentationCodec().decode(encoded).status,'CONTENT_VALID_UNBOUND')
        self.blocked(x['owner'].handoff(x['id'],encoded=encoded),'SOURCE_CONTENT_MISMATCH')

    def test_N04_terminal_owner(self):
        x=self.case();self.assertEqual(x['owner'].terminal().status,'OWNER_SEALED')
        self.blocked(x['owner'].handoff(x['id']),'OWNER_SEALED')

    def test_N05_replay(self):
        x=self.case();record=self.ready(x)
        duplicate=x['owner'].handoff(x['id'])
        self.assertEqual(duplicate.status,'DUPLICATE_HANDOFF')
        self.assertIsNone(duplicate.review_input)
        self.assertEqual(len(x['owner']._records),1)
        self.assertEqual(record.candidate['observed_occurrences'],1)

    def test_N06_checksum_no_rebinding(self):
        x=self.case();raw=self.encoded(x)
        late=m.RegulatoryAdmissionHandoff(x['case'][3])
        self.blocked(late.handoff(x['id'],encoded=raw),'PRE_CAPTURE_ENROLLMENT_REQUIRED')

    def test_N07_forged_trusted(self):
        self.changed('trusted',True)

    def test_N08_substitution_between_C_G(self):
        x=self.case();other=self.case();foreign=g.RepresentationCodec().decode(self.encoded(other))
        with patch.object(g.RepresentationCodec,'project',return_value=foreign):
            self.blocked(x['owner'].handoff(x['id']),'DEPENDENCY_CHANGED')

    def test_N09_criterion(self):
        self.changed('criterion','homeostasis:stability:branch',source=True)

    def test_N10_swapped(self):
        x=self.case();obj=json.loads(self.encoded(x));p=dict(obj['candidate']['source_payload'])
        for pair in obj['candidate']['source_payload']:
            if pair[0]=='action_pre':pair[1]=p['post']
            elif pair[0]=='post':pair[1]=p['action_pre']
        self.blocked(x['owner'].handoff(x['id'],encoded=json.dumps(obj).encode()))

    def test_N11_horizon(self):
        self.changed('horizon','POST_AT_DECLARED_HORIZON:999',source=True)

    def test_N12_origin(self):
        self.changed('origin','GENUINE_NATIVE_OBSERVATION',source=True,preserve=True)

    def test_N13_causal(self):
        self.changed('causal_attribution','PROVEN')

    def test_N14_neutral_utility(self):
        self.changed('global_utility',1,preserve=True)

    def test_N15_confounders(self):
        self.changed('confounders',[],source=True)

    def test_N16_false_independence(self):
        self.changed('observed_occurrences',2)

    def test_N17_cross_arm(self):
        a=self.case(arm='A');b=self.case(arm='B');obj=json.loads(self.encoded(b));obj['candidate']['identity']=a['id']
        self.blocked(a['owner'].handoff(a['id'],encoded=json.dumps(obj).encode()),'SOURCE_CONTENT_MISMATCH')

    def test_N18_version(self):
        x=self.case();obj=json.loads(self.encoded(x));obj['version']=2
        self.blocked(x['owner'].handoff(x['id'],encoded=json.dumps(obj).encode()),'FORMAT_INVALID')

    def test_N19_malformed_oversize(self):
        for raw in (b'{',b'x'*(m.MAX_BYTES+1)):
            x=self.case();self.blocked(x['owner'].handoff(x['id'],encoded=raw))

    def test_N20_mutated_source(self):
        x=self.case();record=self.ready(x)
        object.__setattr__(x['case'][-2],'origin','changed-source')
        self.blocked(x['owner'].readback(record.identity))

    def test_N21_permit_callback(self):
        x=self.case();record=self.ready(x)
        with self.assertRaises((AttributeError,FrozenInstanceError)):
            record.writer_callback=lambda:None
        with self.assertRaises((AttributeError,FrozenInstanceError)):
            record.permit='forged'
        self.assertFalse(hasattr(record,'write_status'))
        self.assertFalse(hasattr(record,'commit_review'))

    def test_N22_production_authorization(self):
        from clc.experience.expsm_native_create import NFPExpSMCreationRequestValidator,ExpSMCreateStatus
        x=self.case();record=self.ready(x)
        self.assertEqual(NFPExpSMCreationRequestValidator.validate(record)[0],ExpSMCreateStatus.UNSUPPORTED_REPRESENTATION)
        self.assertEqual(record.authority,'none')
        # Calling a production writer is prohibited; test its pure input gate only.

    def test_N23_failed_reentry(self):
        x=self.case();first=x['owner'].handoff(object())
        second=x['owner'].handoff(x['id']);self.blocked(second)
        self.assertEqual(first.reason,second.reason)
        self.assertEqual(x['case'][3]._reads,0)

    def test_N24_custom_hooks(self):
        calls=[]
        class Meta(type):
            def __eq__(cls,other):calls.append('meta');raise RuntimeError('hook')
            def __instancecheck__(cls,other):calls.append('instance');raise RuntimeError('hook')
            def __subclasscheck__(cls,other):calls.append('subclass');raise RuntimeError('hook')
        class Poison(metaclass=Meta):
            def hook(self,*a):calls.append('object');raise RuntimeError('hook')
            __repr__=__str__=__format__=__hash__=__eq__=__bool__=hook
        self.blocked(m.RegulatoryAdmissionHandoff(Poison()).handoff('x'))
        for field in ('id','encoded'):
            x=self.case()
            out=x['owner'].handoff(Poison()) if field=='id' else x['owner'].handoff(x['id'],encoded=Poison())
            self.blocked(out)
        x=self.case();object.__setattr__(x['case'][3]._registration,'session',Poison())
        self.blocked(x['owner'].handoff(x['id']))
        self.assertEqual(calls,[])

    def test_X01_healthy_C_seal(self):
        x=self.case();self.assertEqual(x['case'][3].terminal().status,'SEALED_IN_MEMORY_CANDIDATES')
        self.ready(x)

    def test_X02_ABA_read_counter(self):
        x=self.case();record=self.ready(x);x['case'][3]._reads=0
        self.blocked(x['owner'].readback(record.identity))

    def test_X03_output_mutation(self):
        x=self.case();record=self.ready(x)
        object.__setattr__(record,'binding',())
        self.blocked(x['owner'].readback(record.identity),'OUTPUT_MUTATED')

    def test_X04_valid_format_failed_source(self):
        x=self.case();raw=self.encoded(x);x['case'][2].failed=True
        self.blocked(x['owner'].handoff(x['id'],encoded=raw))

    def test_X05_invalidation_during_codec(self):
        x=self.case();original=g._canonical;fired=[]
        def during(value):
            if type(value) is dict and set(value)=={'schema','version','candidate'} and not fired:
                fired.append(True);x['case'][2].failed=True
            return original(value)
        with patch.object(g,'_canonical',side_effect=during):
            self.blocked(x['owner'].handoff(x['id']))
        self.assertEqual(fired,[True])

    def test_X06_source_callback_not_invoked(self):
        x=self.case()
        with patch.object(x['case'][3],'readback',side_effect=RuntimeError('unexpected callback')) as callback:
            self.blocked(x['owner'].handoff(x['id']))
            self.assertFalse(callback.called)

    def test_X07_output_poison(self):
        x=self.case();record=self.ready(x);calls=[]
        class Meta(type):
            def __eq__(cls,other):calls.append(True);raise RuntimeError('metaclass')
        class Bad(metaclass=Meta):
            def __eq__(self,other):calls.append(True);raise RuntimeError('equality')
        object.__setattr__(record,'binding',(Bad(),))
        self.blocked(x['owner'].readback(record.identity))
        self.assertEqual(calls,[])

    def test_limits_expiry(self):
        x=self.case();x['owner']._born-=61
        self.blocked(x['owner'].handoff(x['id']),'OWNER_EXPIRED')
        y=self.case();y['case'][2]._registered_at-=61
        self.blocked(y['owner'].handoff(y['id']))

    def test_limits_source_reads(self):
        x=self.case();x['case'][3]._reads=c.MAX_READS
        self.blocked(x['owner'].handoff(x['id']))

    def test_limits_owner_counters(self):
        x=self.case();x['owner']._calls=m.MAX_CALLS
        self.blocked(x['owner'].handoff(x['id']),'CALL_LIMIT')
        self.assertEqual(x['case'][3]._reads,0)
        y=self.case();y['owner']._reads=m.MAX_READS
        self.blocked(y['owner'].readback('unknown'),'READ_LIMIT')
        self.assertEqual(y['case'][3]._reads,0)

    def test_retained_budget(self):
        for field,value in (('_bytes',m.MAX_RETAINED),('_nodes',m.MAX_NODES)):
            x=self.case();setattr(x['owner'],field,value)
            self.blocked(x['owner'].handoff(x['id']))
            self.assertEqual(x['owner']._records,())

    def test_no_native_graphs_GC(self):
        x=self.case();record=self.ready(x);owner=x['owner']
        refs=[weakref.ref(x['case'][i]) for i in (1,2,3)]
        del x;gc.collect()
        self.assertTrue(all(r() is None for r in refs))
        self.blocked(owner.readback(record.identity),'SOURCE_UNAVAILABLE')

    def test_exception_GC(self):
        class Fault(Exception):pass
        x=self.case();fault=Fault('not retained');ref=weakref.ref(fault)
        with patch.object(m,'_pins',side_effect=fault):
            self.blocked(x['owner'].handoff(x['id']))
        del fault;gc.collect();self.assertIsNone(ref())

    def test_native_exception_unchanged(self):
        class NativeFault(Exception):pass
        error=NativeFault('original')
        with patch.object(c.source.InternalActionExecutor,'run',side_effect=error):
            with self.assertRaises(NativeFault) as caught:self.case()
        self.assertIs(caught.exception,error)

    def test_detached_aliases(self):
        x=self.case();record=self.ready(x);before=record.candidate_values
        view=record.evidence;view['post']=();view=record.candidate;view['classification']='FORGED'
        with self.assertRaises((AttributeError,FrozenInstanceError)):record.binding=()
        self.assertEqual(record.candidate_values,before)
        self.assertEqual(x['owner'].readback(record.identity).status,'DIAGNOSTIC_REVIEW_READY')

    def test_static_no_native_entries(self):
        tree=ast.parse(Path(m.__file__).read_text())
        forbidden={'run','create','mutation','select','propose','add_event','_review_payload'}
        for n in ast.walk(tree):
            if isinstance(n,ast.Call):
                name=n.func.attr if isinstance(n.func,ast.Attribute) else n.func.id if isinstance(n.func,ast.Name) else ''
                self.assertNotIn(name,forbidden)
                if isinstance(n.func,ast.Attribute):self.assertNotEqual(name,'next')
        self.assertFalse(any(isinstance(n,ast.ImportFrom) and n.module and n.module.startswith('clc') for n in ast.walk(tree)))


    # O: each named S/F/X case is a separate permanent regression. Storage
    # fixtures change caller-visible values only; lifecycle faults use the
    # existing diagnostic serializer seam, never a successful mock readback.
    def storage_fault(self, target='registration', *, kind='raise', x=None):
        x = self.case() if x is None else x
        calls = []
        owner = x['owner']
        class D(dict):
            def __len__(self):
                calls.append('len')
                if kind == 'reentry': owner.handoff(None)
                if kind == 'raise': raise RuntimeError('storage hook')
                return dict.__len__(self)
            def __iter__(self):
                calls.append('iter')
                return dict.__iter__(self)
            def __eq__(self, other): calls.append('eq'); return False
            def __repr__(self): calls.append('repr'); return 'D'
            def __str__(self): calls.append('str'); return 'D'
            def __format__(self, spec): calls.append('format'); return 'D'
            def __hash__(self): calls.append('hash'); return 0
        if target == 'registration': obj = x['case'][3]._registration
        elif target == 'copy': obj = x['case'][3].readback(x['id'])
        elif target == 'output': obj = x['case'][-1]
        elif target == 'receipt': obj = x['case'][-2]
        else: obj = x['case'][0]['memory'].events[0]
        object.__setattr__(obj, '__dict__', D(vars(obj)))
        calls.clear()
        out = owner.handoff(x['id'])
        self.blocked(out, 'UNSUPPORTED_STORAGE')
        self.assertEqual(calls, [])
        self.assertEqual(owner._records, ())
        self.assertEqual(owner._outputs, ())
        return x, out

    def lifecycle_fault(self, step=1, *, action='reentry', phase='envelope'):
        x = self.case(); owner = x['owner']; original = g._canonical
        fired, inner = [], []
        def fault(value):
            eligible = (type(value) is dict and set(value) == {'schema','version','candidate'})
            if phase == 'issuance':
                eligible = type(value) is tuple and len(value) == 5 and value[0] == 'DIAGNOSTIC_REVIEW_READY'
            if eligible and x['case'][3]._reads == step and not fired:
                fired.append(True)
                if action == 'invalidate': x['case'][2].failed = True
                elif action == 'mutate':
                    object.__setattr__(x['case'][3]._records[0][2], 'classification', 'CHANGED')
                    inner.append(owner.handoff(None))
                elif action == 'fail': owner._fail('FIRST_DIAGNOSTIC_FAILURE')
                else: inner.append(owner.handoff(None))
            return original(value)
        with patch.object(g, '_canonical', side_effect=fault):
            result = owner.handoff(x['id'])
        self.assertEqual(fired, [True])
        self.blocked(result)
        self.assertEqual(owner._records, ())
        self.assertEqual(owner._outputs, ())
        self.assertFalse(owner._inflight)
        for item in inner: self.blocked(item, 'REENTRY_NOT_SUPPORTED')
        return x, result

    def test_S1_constructor_registration_storage(self):
        values = c.begin(self.root/'constructor'); source = values[3]; calls = []
        class D(dict):
            def __len__(self): calls.append('len'); return dict.__len__(self)
        object.__setattr__(source._registration, '__dict__', D(vars(source._registration)))
        owner = m.RegulatoryAdmissionHandoff(source)
        self.blocked(owner.handoff('candidate'), 'UNSUPPORTED_STORAGE')
        self.assertEqual(calls, [])

    def test_S2_genuine_readback_storage(self): self.storage_fault('copy')
    def test_S3_retained_output_storage(self): self.storage_fault('output')
    def test_S4_len_returns_number(self): self.storage_fault(kind='number')
    def test_S5_len_raises(self): self.storage_fault(kind='raise')
    def test_S6_iter_side_effect(self): self.storage_fault('copy', kind='iter')
    def test_S7_nested_receipt_storage(self): self.storage_fault('receipt')
    def test_S8_exact_storage_P1_P2(self):
        for preserve in (False, True): self.ready(self.case(preserve=preserve))
    def test_S9_metaclass_hooks(self):
        x = self.case(); calls = []
        class Meta(type):
            def __eq__(cls, other): calls.append('type_eq'); raise RuntimeError()
            def __hash__(cls): calls.append('type_hash'); raise RuntimeError()
            def __instancecheck__(cls, obj): calls.append('instance'); raise RuntimeError()
        class Bad(metaclass=Meta):
            def __repr__(self): calls.append('repr'); raise RuntimeError()
        object.__setattr__(x['case'][3]._registration, 'session', Bad())
        self.blocked(x['owner'].handoff(x['id']))
        self.assertEqual(calls, [])
    def test_S10_before_delegated_payload(self):
        x = self.case(); obj = x['case'][3]._registration
        class D(dict): pass
        object.__setattr__(obj, '__dict__', D(vars(obj)))
        with patch.object(c, '_payload', wraps=c._payload) as delegate:
            self.blocked(x['owner'].handoff(x['id']))
            self.assertFalse(delegate.called)

    def read_fault(self, step):
        x = self.case(); original = c.source.scalar; fired = []; inner = []
        def fault(value, *args, **kwargs):
            if x['case'][3]._reads == step and not fired:
                fired.append(True)
                inner.append(x['owner'].handoff(None))
            return original(value, *args, **kwargs)
        with patch.object(c.source, 'scalar', side_effect=fault):
            result = x['owner'].handoff(x['id'])
        self.assertEqual(fired, [True])
        self.blocked(inner[0], 'REENTRY_NOT_SUPPORTED')
        self.blocked(result, 'REENTRY_NOT_SUPPORTED')
        self.assertEqual(x['owner']._records, ())
        self.assertEqual(x['owner']._outputs, ())
        self.assertFalse(x['owner']._inflight)

    def test_F1_original_N_storage_reentry(self):
        for target in ('registration', 'copy'): self.storage_fault(target, kind='reentry')
    def test_F2_registration_reentry_zero_hooks(self): self.storage_fault(kind='reentry')
    def test_F3_readback_reentry_zero_hooks(self): self.storage_fault('copy', kind='reentry')
    def test_F4_failure_at_first_read_boundary(self): self.read_fault(1)
    def test_F5_failure_at_second_read_boundary(self): self.read_fault(2)
    def test_F6_failure_during_final_G_work(self): self.lifecycle_fault(2, action='fail')
    def test_F7_final_source_invalidation(self): self.lifecycle_fault(2, action='invalidate')
    def test_F8_repeated_after_terminal(self):
        x, first = self.lifecycle_fault()
        self.blocked(x['owner'].handoff(x['id']), first.reason)
        self.blocked(x['owner'].readback('x'), first.reason)
        self.blocked(x['owner'].terminal(), first.reason)
    def test_F9_no_registration_after_failure(self): self.lifecycle_fault(2, phase='issuance')
    def test_F10_first_reason_preserved(self):
        x, first = self.lifecycle_fault(action='fail')
        self.assertEqual(first.reason, 'FIRST_DIAGNOSTIC_FAILURE')
        self.blocked(x['owner']._fail('SECOND_FAILURE'), first.reason)
    def test_F11_no_partial_ready_input(self):
        x, result = self.lifecycle_fault(2, phase='issuance')
        self.assertIsNone(result.review_input)
        self.assertEqual((x['owner']._bytes, x['owner']._nodes), (0, 0))
    def test_F12_healthy_sequential_P1_P2(self):
        for preserve in (False, True):
            x = self.case(preserve=preserve); record = self.ready(x)
            self.assertEqual(x['owner'].readback(record.identity).status, 'DIAGNOSTIC_REVIEW_READY')
            self.assertEqual(x['owner'].handoff(x['id']).status, 'DUPLICATE_HANDOFF')
            self.assertFalse(x['owner']._inflight)

    def test_X1_storage_and_nested_reentry(self): self.storage_fault('receipt', kind='reentry')
    def test_X2_foreign_owner_malformed_storage(self):
        a, b = self.case(), self.case(); obj = b['case'][3]._registration; calls = []
        class D(dict):
            def __len__(self): calls.append(True); raise RuntimeError()
        object.__setattr__(obj, '__dict__', D(vars(obj)))
        self.blocked(a['owner'].handoff(b['id']))
        self.assertEqual(calls, [])
    def test_X3_source_mutation_inflight_failure(self): self.lifecycle_fault(2, action='mutate')
    def test_X4_canonical_record_terminal_owner(self):
        x = self.case(); raw = self.encoded(x); self.blocked(x['owner'].handoff(None))
        self.blocked(x['owner'].handoff(x['id'], encoded=raw))
    def test_X5_replay_after_refusal(self):
        x, first = self.storage_fault('copy')
        before = x['case'][3]._reads
        self.blocked(x['owner'].handoff(x['id']), first.reason)
        self.assertEqual(x['case'][3]._reads, before)
    def test_X6_equal_measurements_distinct_owners(self):
        a, b = self.case(), self.case(); ra, rb = self.ready(a), self.ready(b)
        self.assertEqual(ra.evidence['action_pre'], rb.evidence['action_pre'])
        self.assertEqual(ra.evidence['post'], rb.evidence['post'])
        self.assertNotEqual(ra.candidate['occurrence'], rb.candidate['occurrence'])
        self.assertNotEqual(ra.binding[0], rb.binding[0])
    def test_X7_output_mutation_after_success(self):
        x = self.case(); record = self.ready(x)
        object.__setattr__(record, 'candidate_values', ())
        self.blocked(x['owner'].readback(record.identity), 'OUTPUT_MUTATED')
    def test_X8_storage_and_resource_overflow(self):
        x = self.case(); x['owner']._nodes = m.MAX_NODES
        self.storage_fault('copy', x=x)


if __name__=='__main__':unittest.main()
