"""RND-033/D independent boundary regressions. All mutable fixtures in /tmp."""
from contextlib import ExitStack
from dataclasses import replace
import gc
from pathlib import Path
import sys
import tempfile
import traceback
import unittest
from unittest.mock import patch
import weakref

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenarios import prospective_regulatory_experience as d


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='rnd033d-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def run_case(self, label='case', **kwargs):
        return d.trajectory(self.root/label, **kwargs)

    def begin(self, *, need=True, origin=d.g.COMPOSITION):
        x = d.setup(self.root/'manual'); o = d.CaptureOwner()
        stack = ExitStack(); self.addCleanup(stack.close)
        stack.enter_context(o.observe(*(x[k] for k in
            ('memory','neuro','homeostasis','active','selector','executor','guard')), origin=origin))
        m=x['memory']
        for t in range(1, 33 if need else 2):
            for op in x['neuro'].run(t,m):m.add_event(op)
        for op in x['homeostasis'].run(33,m,m.tone_state,x['active']):m.add_event(op)
        return o,x

    def select(self,x,*,tick=34):
        d.ActionProposer(x['registry']).propose(tick,x['memory'],x['active'],x['candidates'],x['state'])
        op=x['selector'].select(tick,x['candidates'],x['state'],x['guard'])
        if op:x['memory'].add_event(op)
        return op

    def execute(self,x,*,commit=True,tick=34):
        effects=x['executor'].run(tick,x['memory'],x['state'],x['guard'])
        if commit:
            for op in effects:x['memory'].add_event(op)
            for op in x['neuro'].run_effects(tick,x['memory']):x['memory'].add_event(op)
        return effects

    def test_e1_native_producer_need_real_effect_post(self):
        o,r,n=self.run_case();v=r.receipts[0];m=dict(v.measurements)
        self.assertEqual(n['action'],'action_reduce_load')
        self.assertEqual((m['pre_value'],m['post_value'],m['raw_delta']),(.64,.56,-.08))
        self.assertTrue(m['branch_resolved']);self.assertFalse(m['full_target_reached'])
        self.assertTrue(v.complete);self.assertIn('ACTION_LINKED_OUTCOME',v.statuses)
        self.assertNotIn('CONTROLLED_EFFECT_SUPPORTED',v.statuses)
        self.assertEqual((v.criterion,v.criterion_version,v.threshold),(d.CRITERION,1,.6))

    def test_e2_ordinary_preserve_same_need_no_change(self):
        o,r,n=self.run_case(preserve=True);v=r.receipts[0]
        self.assertEqual(n['action'],'action_preserve_integrity')
        self.assertEqual(dict(v.post)['fatigue'],.64);self.assertAlmostEqual(dict(v.post)['stability'],.83)
        self.assertEqual(v.origin,d.g.CONTROLLED);self.assertIn('OBSERVED_NO_CHANGE',v.statuses)
        self.assertTrue(v.complete)

    def test_01_no_verified_pre(self):
        o,x=self.begin(need=False);self.select(x);self.execute(x);v=o.finish(x['memory'])
        self.assertIn('NO_VERIFIED_NEED_PRE',v.missing);self.assertFalse(v.complete)
        self.assertNotIn('PRE_VERIFIED',v.statuses)

    def test_02_valid_need_no_action(self):
        o,r,n=self.run_case(execute=False);v=r.receipts[0]
        self.assertNotIn('ACTION_OBSERVED',v.statuses);self.assertFalse(v.complete)
        self.assertEqual(v.effects,())

    def test_03_actual_guard_denial(self):
        o,r,n=self.run_case(deny=True);v=r.receipts[0]
        self.assertEqual(n['action'],'action_exit_consolidation_mode')
        self.assertTrue(v.guard);self.assertIs(v.guard[0][2],False)
        self.assertNotIn('ACTION_OBSERVED',v.statuses);self.assertEqual(v.applications,())

    def test_04_returned_effect_not_application(self):
        o,r,n=self.run_case(apply=False);v=r.receipts[0]
        self.assertTrue(v.effects);self.assertEqual(v.applications,())
        self.assertFalse(v.complete);self.assertEqual(dict(v.post)['fatigue'],.64)

    def test_05_stale_matching_event_not_fresh(self):
        o,x=self.begin();self.select(x);self.execute(x)
        op=x['memory'].events[-1]
        before=o._diag(o._before_add,x['memory'],op)
        self.assertIsNone(before) # original operation ID already observed
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_06_foreign_memory_rejected_target_effect_preserved(self):
        o,r,n=self.run_case(foreign_post=True)
        self.assertEqual(r.status,'BLOCKED');self.assertEqual(dict(n['post'])['fatigue'],.56)

    def test_07_changed_effect_decision_binding(self):
        o,x=self.begin();self.select(x);effects=self.execute(x,commit=False)
        op=effects[0];payload=dict(op.payload);payload['source_decision_id']='foreign'
        x['memory'].add_event(replace(op,payload=payload))
        for op in x['neuro'].run_effects(34,x['memory']):x['memory'].add_event(op)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_08_wrong_source_session_tamper(self):
        o,r,n=self.run_case();object.__setattr__(r.receipts[0],'session','foreign-session')
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_09_pre_post_swapped_tamper(self):
        o,r,n=self.run_case();v=r.receipts[0]
        object.__setattr__(v,'action_pre',v.post)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_10_post_missing_partial(self):
        o,r,n=self.run_case(post_available=False);v=r.receipts[0]
        self.assertEqual(v.post,());self.assertEqual(v.measurements,());self.assertFalse(v.complete)
        self.assertNotIn('OBSERVED_STATE_CHANGE',v.statuses)

    def test_11_future_foreign_arm_receipt_not_issued(self):
        a,ra,_=self.run_case('a');b,rb,_=self.run_case('b')
        object.__setattr__(ra,'receipts',rb.receipts)
        self.assertEqual(a.terminal().status,'BLOCKED');self.assertNotEqual(a.session,b.session)

    def test_12_same_scalar_foreign_state_identity(self):
        o,x=self.begin();self.select(x);effects=self.execute(x,commit=False)
        for op in effects:x['memory'].add_event(op)
        ops=x['neuro'].run_effects(34,x['memory']);op=ops[0]
        x['memory'].tone_state=d.g.ToneState(**op.payload['tone_state'].as_debug_dict())
        x['memory'].add_event(op)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_13_prediction_only_change_not_action_linked(self):
        o,r,n=self.run_case(execute=False,unrelated=True);v=r.receipts[0]
        self.assertIn('OBSERVED_STATE_CHANGE',v.statuses);self.assertTrue(v.confounders)
        self.assertNotIn('ACTION_LINKED_OUTCOME',v.statuses)
        self.assertIn('CAUSAL_ATTRIBUTION_UNKNOWN',v.statuses)

    def test_14_multiple_producers_accounted_no_exclusive_cause(self):
        o,r,n=self.run_case(multiple=True);v=r.receipts[0]
        self.assertTrue(v.confounders);self.assertIn('ACTION_LINKED_OUTCOME',v.statuses)
        self.assertIn('CAUSAL_ATTRIBUTION_UNKNOWN',v.statuses)
        self.assertNotIn('CONTROLLED_EFFECT_SUPPORTED',v.statuses)

    def test_14b_unaccounted_state_change_rejected(self):
        o,x=self.begin();self.select(x);self.execute(x)
        x['memory'].tone_state=x['memory'].tone_state.shifted(fatigue=-.1)
        self.assertEqual(o.finish(x['memory']).status,'BLOCKED')

    def test_15_expected_delta_without_commit_no_measured_relief(self):
        o,r,n=self.run_case(apply=False);v=r.receipts[0]
        self.assertEqual(dict(v.measurements)['raw_delta'],0.)
        self.assertTrue(v.effects);self.assertNotIn('ACTION_LINKED_OUTCOME',v.statuses)

    def test_16_positive_outcome_no_need_relief(self):
        o,r,n=self.run_case(preserve=True,duplicate_outcomes=True);v=r.receipts[0]
        self.assertEqual(dict(v.measurements)['raw_delta'],0.)
        self.assertTrue(any(p[1][1]==d.g.OperationMarker.OUTCOME_EVALUATION.value for p in v.intervening_events))

    def test_17_unrelated_criterion_not_invented(self):
        o,r,n=self.run_case(preserve=True);v=r.receipts[0]
        self.assertEqual(v.criterion,d.CRITERION)
        self.assertNotIn('stability',dict(v.measurements))

    def test_18_stability_change_not_fatigue_relief(self):
        o,r,n=self.run_case(preserve=True);v=r.receipts[0]
        self.assertAlmostEqual(dict(v.post)['stability']-dict(v.action_pre)['stability'],.03)
        self.assertEqual(dict(v.measurements)['deviation_relief'],0.)

    def test_19_branch_relief_not_full_homeostatic_target(self):
        o,r,n=self.run_case();v=r.receipts[0]
        self.assertTrue(dict(v.measurements)['branch_resolved'])
        self.assertFalse(dict(v.measurements)['full_target_reached'])

    def test_20_same_action_two_outcomes_not_independent(self):
        o,r,n=self.run_case(duplicate_outcomes=True)
        self.assertEqual(r.distinct_action_occurrences,1);self.assertEqual(len(r.receipts),1)
        self.assertEqual(sum(p[1][1]==d.g.OperationMarker.OUTCOME_EVALUATION.value for p in r.source_events),2)

    def test_20b_repeated_executor_empty_not_new_occurrence(self):
        o,x=self.begin();self.select(x);self.execute(x)
        self.assertEqual(self.execute(x),[]);o.finish(x['memory'])
        self.assertEqual(o.terminal().distinct_action_occurrences,1)

    def test_21_distinct_executions_same_semantic_payload_not_same_identity(self):
        a,ra,_=self.run_case('a');b,rb,_=self.run_case('b')
        va,vb=ra.receipts[0],rb.receipts[0]
        self.assertEqual(va.measurements,vb.measurements)
        self.assertNotEqual(va.execution[0],vb.execution[0]);self.assertNotEqual(va.memory_scope,vb.memory_scope)

    def test_22_exact_scalars_no_custom_hooks(self):
        calls=[]
        class Bomb:
            def hook(self,*a):calls.append(1);raise AssertionError('user hook')
            __str__=__repr__=__format__=__hash__=__eq__=hook
        for v in (Bomb(),(Bomb(),),float('nan'),float('inf'),2**65):
            with self.assertRaises(d.g.Invalid):d.scalar(v)
        self.assertEqual(calls,[])

    def test_22b_malformed_flag_before_normalization(self):
        o,x=self.begin();self.select(x);self.execute(x)
        class Bad:
            def __bool__(self):raise AssertionError('custom bool')
        self.assertEqual(o.finish(x['memory'],post_available=Bad()).status,'BLOCKED')

    def test_23_overflow_native_body_once_first_failure(self):
        o,x=self.begin();self.select(x)
        with patch.object(d,'MAX_ACTIONS',0):effects=self.execute(x)
        self.assertEqual(len(effects),1);self.assertEqual(x['memory'].tone_state.fatigue,.56)
        first=o.terminal();saved=(o._events,o._bytes,o._clock,o.grounding.events)
        self.assertIs(first,o.terminal());self.assertEqual(first.status,'BLOCKED')
        for op in x['neuro'].run(35,x['memory']):x['memory'].add_event(op)
        self.assertEqual(saved,(o._events,o._bytes,o._clock,o.grounding.events))

    def test_23b_raw_source_count_ceiling_before_projection(self):
        o,x=self.begin();self.select(x)
        with patch.object(d,'MAX_EVENTS',len(x['memory'].events)):
            self.execute(x)
        self.assertEqual(o.terminal().status,'BLOCKED');self.assertEqual(x['memory'].tone_state.fatigue,.56)

    def test_23c_nodes_depth_bytes_limits(self):
        with self.assertRaises(d.g.Invalid):d.scalar(tuple(range(d.MAX_NODES)))
        value=0
        for _ in range(26):value=(value,)
        with self.assertRaises(d.g.Invalid):d.scalar(value)
        with self.assertRaises(d.g.Invalid):d.scalar(('x'*1024,)*20,100)
        o=d.CaptureOwner()
        with patch.object(d,'MAX_NODES',4):
            o._diag(o._retain,(1,));o._diag(o._retain,(2,))
            self.assertIsNone(o.failure)
            o._diag(o._retain,(3,))
            self.assertEqual(o.terminal().status,'BLOCKED')

    def test_24_failed_reentry_skips_setup(self):
        o=d.CaptureOwner();first=o.fail();x=d.setup(self.root/'reentry');calls=[]
        o._prepare=lambda *a:(_ for _ in ()).throw(AssertionError('must skip'))
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):calls.append(1)
        self.assertEqual(calls,[1]);self.assertIs(o.terminal(),first)

    def test_25_tampered_returned_report_and_receipt(self):
        o,r,n=self.run_case();object.__setattr__(r,'distinct_action_occurrences',9)
        self.assertEqual(o.terminal().status,'BLOCKED')
        p,s,n=self.run_case('other');object.__setattr__(s.receipts[0],'complete',True)
        object.__setattr__(s.receipts[0],'measurements',(('fake',1.),))
        self.assertEqual(p.terminal().status,'BLOCKED')

    def test_26_setup_fault_native_body_parity(self):
        base=self.run_case('base',observed=False);fault=self.run_case('fault',setup_fault=True)
        self.assertEqual(base[2],fault[2]);self.assertEqual(fault[1].status,'BLOCKED')

    def test_27_native_exception_identity_traceback(self):
        for error in (RuntimeError('native'),KeyboardInterrupt('native')):
            x=d.setup(self.root/type(error).__name__);o=d.CaptureOwner()
            try:
                with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):
                    raise error
            except BaseException as got:
                self.assertIs(got,error);self.assertIsNone(got.__context__)
                self.assertIn('test_27_native_exception_identity_traceback',[t.name for t in traceback.extract_tb(got.__traceback__)])
            self.assertNotIn('run',vars(x['neuro']));self.assertNotIn('add_event',vars(x['memory']))

    def test_27b_native_exception_after_overflow_identity(self):
        o,x=self.begin();o.fail();error=RuntimeError('ordinary')
        try:
            with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):raise error
        except RuntimeError as got:self.assertIs(got,error);self.assertIsNone(got.__context__)

    def test_28_repeated_terminal_and_failure_tamper(self):
        o,r,n=self.run_case();self.assertIs(o.terminal(),r)
        first=o.fail();self.assertIs(first,o.terminal())
        object.__setattr__(first,'status','positive')
        safe=o.terminal();self.assertEqual(safe.status,'BLOCKED');self.assertIs(safe,o.terminal())

    def test_28b_failed_terminal_independent_of_broken_serializer(self):
        o=d.CaptureOwner();first=o.fail()
        with patch.object(d,'scalar',side_effect=AssertionError('broken')):
            self.assertIs(o.terminal(),first)

    def test_29_no_authoritative_version(self):
        o,x=self.begin();need=next(v for v in o.grounding.needs if v.criterion==d.CRITERION)
        object.__setattr__(need,'version',2)
        self.select(x);self.execute(x)
        self.assertEqual(o.terminal().status,'BLOCKED');self.assertEqual(x['memory'].tone_state.fatigue,.56)

    def test_30_origin_promotion_rejected(self):
        o,r,n=self.run_case(preserve=True)
        object.__setattr__(r.receipts[0],'origin',d.g.GENUINE)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_30b_genuine_origin_not_supported_by_adapter(self):
        o,x=self.begin(origin=d.g.GENUINE)
        self.assertEqual(o.terminal().status,'BLOCKED');self.assertEqual(x['memory'].tone_state.fatigue,.64)

    def test_gc_detached_receipt_does_not_retain_memory_events(self):
        x=d.setup(self.root/'gc');o=d.CaptureOwner()
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):
            for tick in range(1,33):
                for op in x['neuro'].run(tick,x['memory']):x['memory'].add_event(op)
            for op in x['homeostasis'].run(33,x['memory'],x['memory'].tone_state,x['active']):x['memory'].add_event(op)
            self.select(x);self.execute(x);receipt=o.finish(x['memory'])
        mr=weakref.ref(x['memory']);er=weakref.ref(x['memory'].events[-1])
        del x,op;gc.collect()
        self.assertIsNone(mr());self.assertIsNone(er());self.assertTrue(receipt.complete)

    def test_e10_actual_full_native_semantic_parity(self):
        base=self.run_case('base',observed=False);observed=self.run_case('observed')
        self.assertEqual(base[2],observed[2])
        self.assertTrue(observed[2]['id_trace_complete']);self.assertTrue(observed[2]['id_order'])
        self.assertEqual(observed[1].status,'LIMITED_OBSERVATIONAL_CAPTURE')

    def test_e1_pre_is_immutable_after_post_and_later_terminal(self):
        o,r,n=self.run_case();v=r.receipts[0];saved=d.scalar(d.pack(v))
        self.assertEqual(dict(v.need_pre)['fatigue'],.64);o.terminal()
        self.assertEqual(d.scalar(d.pack(v)),saved)

    def test_foreign_bound_add_does_not_confirm_target(self):
        x=d.setup(self.root/'target');other=d.setup(self.root/'foreign');o=d.CaptureOwner()
        x['memory'].add_event=other['memory'].add_event
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):
            for op in x['neuro'].run(1,x['memory']):x['memory'].add_event(op)
        self.assertEqual(o.terminal().status,'BLOCKED')
        self.assertEqual(x['memory'].tone_state.fatigue,0.);self.assertEqual(other['memory'].tone_state.fatigue,.02)

    def test_equal_foreign_tone_at_decision_not_source_proof(self):
        o,x=self.begin()
        x['memory'].tone_state=d.g.ToneState(**x['memory'].tone_state.as_debug_dict())
        self.select(x);self.execute(x)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_foreign_equal_post_accessor_rejected(self):
        o,x=self.begin();self.select(x);self.execute(x)
        other=d.g.ToneState(**x['memory'].tone_state.as_debug_dict())
        x['memory'].get_current_tone=lambda:other
        self.assertEqual(o.finish(x['memory']).status,'BLOCKED')

    def test_unavailable_optional_post_reader_is_partial(self):
        o,x=self.begin();self.select(x);self.execute(x)
        def unavailable():raise RuntimeError('read unavailable')
        x['memory'].get_current_tone=unavailable
        v=o.finish(x['memory']);self.assertFalse(v.complete);self.assertEqual(v.post,())
        self.assertNotIn('BLOCKED',v.statuses)

    def test_backdated_decision_does_not_get_positive_timeline(self):
        o,x=self.begin();self.select(x,tick=1)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_actual_native_executor_exception_identity(self):
        o,x=self.begin();op=self.select(x);error=RuntimeError('native builder fault')
        def broken(*args):raise error
        x['executor'].actions[op.payload['decision_pattern_id']]=broken
        try:self.execute(x)
        except RuntimeError as got:
            self.assertIs(got,error);self.assertIsNone(got.__context__)
            self.assertIn('execute',[f.name for f in traceback.extract_tb(got.__traceback__)])
        else:self.fail('native exception swallowed')

    def test_foreign_producer_input_not_target_lineage(self):
        o,x=self.begin();self.select(x);self.execute(x)
        foreign=d.setup(self.root/'other-producer')['memory']
        x['neuro'].run_effects(35,foreign)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_capture_count_overflow_does_not_skip_native_selection(self):
        o,x=self.begin()
        with patch.object(d,'MAX_CAPTURES',0):op=self.select(x)
        self.assertIsNotNone(op);self.execute(x)
        self.assertEqual(x['memory'].tone_state.fatigue,.56);self.assertEqual(o.terminal().status,'BLOCKED')

    def test_terminal_missing_field_tamper_safe(self):
        o=d.CaptureOwner();first=o.fail();object.__delattr__(first,'owner')
        self.assertEqual(o.terminal().status,'BLOCKED')



class CorrectionTests(unittest.TestCase):
    """F: permanent public-boundary stimuli; original D negatives stay intact."""
    setUp = CaptureTests.setUp
    begin = CaptureTests.begin
    select = CaptureTests.select
    execute = CaptureTests.execute

    def app(self, x):
        for op in x['neuro'].run_effects(34, x['memory']): x['memory'].add_event(op)

    def complete_action(self, x):
        self.select(x)
        effects=x['executor'].run(34,x['memory'],x['state'],x['guard'])
        for op in effects:x['memory'].add_event(op)
        return effects

    def test_post_read_includes_late_native_producer_before_cutoff(self):
        o,x=self.begin();self.complete_action(x);self.app(x)
        m=x['memory']; original=m.get_current_tone; entered=[]
        def getter():
            if not entered:
                entered.append(True)
                for op in x['neuro'].run(35,m):m.add_event(op)
            return original()
        m.get_current_tone=getter
        v=o.finish(m)
        self.assertTrue(v.complete);self.assertAlmostEqual(dict(v.post)['fatigue'],.58)
        self.assertTrue(all(p[0]<v.post_order for p in v.intervening_events))
        self.assertEqual(v.post_event[2],v.post_order);self.assertEqual(len(entered),1)

    def test_native_adjusted_candidate_remains_supported(self):
        o,x=self.begin(origin=d.g.CONTROLLED);x['state'].mode='recovery'
        x['candidates'].propose(x['registry'].id('action_reduce_load'),1.,34,confidence=1.,urgency=1.,cost=0.)
        self.complete_action(x);self.app(x)
        self.assertTrue(o.finish(x['memory']).complete)

    def test_keyword_homeostasis_full_native_signature(self):
        o,x=self.begin(need=False);m=x['memory']
        result=x['homeostasis'].run(tick=34,memory=m,tone_state=m.tone_state,active_field=x['active'])
        self.assertIsInstance(result,list);self.assertIsNone(o.failure)

    def test_keyword_defaults_selector_and_executor(self):
        x=d.setup(self.root/'defaults');o=d.CaptureOwner()
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):
            self.assertIsNone(x['selector'].select(tick=1,candidate_field=x['candidates']))
            self.assertEqual(x['executor'].run(tick=1,memory=x['memory']),[])

    def test_consumer_handled_old_effect_not_reused(self):
        o,x=self.begin();self.complete_action(x);self.app(x)
        self.assertEqual(x['neuro'].run_effects(tick=34,memory=x['memory']),[])
        self.assertTrue(o.finish(x['memory']).complete)

    def test_no_production_ids_added_by_keyword_observation(self):
        results=[]
        for observed in (False,True):
            _,_,native=d.trajectory(self.root/str(observed),observed=observed)
            results.append(native)
        self.assertEqual(results[0],results[1])


    def test_two_competing_candidates_same_action_distinct_sources(self):
        o,x=self.begin(origin=d.g.CONTROLLED);m=x['memory'];field=x['candidates']
        pattern=x['registry'].id('action_reduce_load')
        # Native field source keys allow two candidates for the same action.
        for ident,amount in (('first',.8),('second',.95)):
            field.propose(pattern,amount,34,confidence=.9,urgency=.9,cost=.01,
                          source_metadata={'source':'expsm_activation','source_experience_id':ident,
                                           'source_activation_id':ident})
        decision=self.select(x);self.assertIsNotNone(decision)
        self.assertGreaterEqual(len(field._candidates),2)
        self.execute(x);v=o.finish(m)
        self.assertTrue(v.complete)
        self.assertEqual(dict(dict(v.candidate)['source_metadata'])['source_experience_id'],
                         decision.payload['source_experience_id'])

    def test_producer_replaced_after_capture_not_verified(self):
        o,x=self.begin();self.complete_action(x);m=x['memory'];native=x['neuro'].run_effects
        x['neuro'].run_effects=lambda *a,**kw:native(*a,**kw)
        # A wrapper around the installed observer still invokes its captured
        # native delegate. Replacing it with authored output cannot inherit it.
        original_ops=native(34,m)
        x['neuro'].run_effects=lambda *a,**kw:[replace(original_ops[0],op_id=x['ids'].next('op'))]
        self.app(x);v=o.finish(m)
        self.assertFalse(v.complete);self.assertIn('UNVERIFIED_INTERVENING_PRODUCER',v.missing)

    def test_keyword_native_body_exactly_once(self):
        o,x=self.begin();self.select(x);calls=[]
        code=d.InternalActionExecutor.run.__code__;previous=sys.getprofile()
        def profile(frame,event,arg):
            if event=='call' and frame.f_code is code:calls.append(1)
        sys.setprofile(profile)
        try:
            ops=x['executor'].run(tick=34,memory=x['memory'],system_state=x['state'],mode_action_guard=x['guard'])
        finally:sys.setprofile(previous)
        self.assertEqual(calls,[1]);self.assertEqual(len(ops),1)

    def test_keyword_native_body_once_after_failure_and_no_capture(self):
        o,x=self.begin();self.select(x);first=o.fail()
        saved=(o._clock,o._nodes,o._bytes,o._events);calls=[]
        code=d.InternalActionExecutor.run.__code__;previous=sys.getprofile()
        def profile(frame,event,arg):
            if event=='call' and frame.f_code is code:calls.append(1)
        sys.setprofile(profile)
        try:ops=x['executor'].run(tick=34,memory=x['memory'],system_state=x['state'],mode_action_guard=x['guard'])
        finally:sys.setprofile(previous)
        self.assertEqual(calls,[1]);self.assertEqual(len(ops),1)
        self.assertEqual(saved,(o._clock,o._nodes,o._bytes,o._events));self.assertIs(o.terminal(),first)


    def test_source_candidate_replaced_after_selection_history_unchanged(self):
        o,x=self.begin();self.select(x);a=o._attempts[0];before=a['candidate']
        field=x['candidates'];key=next(iter(field._candidates));candidate=field._candidates[key]
        field._candidates[key]=replace(candidate,source_metadata={'source':'LATER_REPLACEMENT'})
        self.execute(x);v=o.finish(x['memory'])
        self.assertTrue(v.complete);self.assertEqual(v.candidate,before)

    def test_ordinary_no_selection_preserves_native_none(self):
        o,x=self.begin();op=x['selector'].select(34,x['candidates'],x['state'],x['guard'])
        self.assertIsNone(op);v=o.finish(x['memory'])
        self.assertFalse(v.complete);self.assertIn('NO_ORDINARY_DECISION',v.missing)

    def test_setup_failure_keyword_call_once_and_restore(self):
        x=d.setup(self.root/'setup-keyword');o=d.CaptureOwner()
        native=x['neuro'].run
        o._prepare=lambda *a:(_ for _ in ()).throw(d.g.Invalid('setup'))
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):
            ops=x['neuro'].run(tick=1,memory=x['memory'])
            self.assertEqual(len(ops),1);x['memory'].add_event(event=ops[0])
        self.assertEqual(x['neuro'].run,native);self.assertEqual(x['memory'].tone_state.fatigue,.02)
        self.assertEqual(o.terminal().status,'BLOCKED')


    def test_effect_source_budget_cannot_reset_by_clearing_side_list(self):
        x=d.setup(self.root/'source-budget');o=d.CaptureOwner();m=x['memory']
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):
            for tick in range(1,10):
                m.effects.clear()
                op=d.g.ContextOperation(x['ids'].next('op'),d.g.OperationMarker.INTERNAL_ACTION_EFFECT,
                    tick,'CONTROLLED_FIXTURE',None,dict(effect_id=x['ids'].next('effect'),tone_delta={}))
                m.add_event(event=op)
            self.assertEqual(len(m.events),9);self.assertEqual(len(o._effect_inputs),8)
            self.assertEqual(o.terminal().status,'BLOCKED')


def _keyword_case(kind, form):
    def test(self):
        o,x=self.begin();m=x['memory'];self.select(x)
        if kind=='producer':
            method=x['neuro'].run; args=(35,m);kw={'tick':35,'memory':m}
        elif kind=='executor':
            method=x['executor'].run;args=(34,m,x['state'],x['guard'])
            kw=dict(tick=34,memory=m,system_state=x['state'],mode_action_guard=x['guard'])
        elif kind=='guard':
            method=x['guard'].is_allowed;args=(x['registry'].id('action_reduce_load'),x['state'],34)
            kw=dict(action_pattern_id=args[0],system_state=args[1],tick=34)
        else:
            op=x['neuro'].run(35,m)[0];method=m.add_event;args=(op,);kw={'event':op}
        if form=='duplicate':
            with self.assertRaises(TypeError) as caught:method(*args,**{next(iter(kw)):args[0]})
            self.assertIsNone(caught.exception.__context__)
        elif form=='unsupported':
            with self.assertRaises(TypeError) as caught:method(*args,unsupported=True)
            self.assertIsNone(caught.exception.__context__)
        elif form=='positional':result=method(*args)
        elif form=='keyword':result=method(**kw)
        else:
            first=next(iter(kw));result=method(args[0],**{k:v for k,v in kw.items() if k!=first})
        self.assertIsNone(o.failure)
    return test

for _kind in ('producer','executor','guard','application'):
    for _form in ('positional','keyword','mixed','duplicate','unsupported'):
        setattr(CorrectionTests,'test_keyword_'+_kind+'_'+_form,_keyword_case(_kind,_form))


def _producer_source_case(kind):
    def test(self):
        if kind in ('injection','malformed','failed_injection'):
            o,x=self.begin();self.complete_action(x);calls=[]
            class Poison:
                def __str__(self):calls.append('str');raise AssertionError
                __repr__=__str__
                def __eq__(self,other):calls.append('eq');raise AssertionError
                def __hash__(self):calls.append('hash');raise AssertionError
            if kind=='failed_injection':o.fail()
            with self.assertRaises(TypeError):
                x['neuro'].run_effects(tick=34,memory=x['memory'],_delegate=Poison())
            self.assertEqual(calls,[]);self.assertEqual(x['memory'].tone_state.fatigue,.64)
            if kind!='failed_injection':self.assertFalse(o.finish(x['memory']).complete)
            return
        x=d.setup(self.root/'source');o=d.CaptureOwner();native=x['neuro'].run
        if kind=='wrong_owner':x['neuro'].run=d.setup(self.root/'foreign')['neuro'].run
        elif kind=='other_bound':x['neuro'].run=x['neuro'].run_outcomes
        elif kind=='wrapper':x['neuro'].run=lambda *a,**kw:native(*a,**kw)
        elif kind=='copied_function':x['neuro'].run=native.__func__
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard'))):
            self.assertEqual(o.terminal().status,'BLOCKED')
            if kind!='copied_function':self.assertIsInstance(x['neuro'].run(1,x['memory']),list)
    return test
for _kind in ('injection','malformed','failed_injection','wrong_owner','other_bound','wrapper','copied_function'):
    setattr(CorrectionTests,'test_source_'+_kind,_producer_source_case(_kind))


def _consumption_case(kind):
    def test(self):
        o,x=self.begin();effects=self.complete_action(x);m=x['memory']
        if kind=='missing':m.effects.clear()
        elif kind=='copy':m.effects[-1]=dict(m.effects[-1])
        elif kind=='duplicate':m.effects.append(m.effects[-1])
        elif kind=='duplicate_copy':m.effects.append(dict(m.effects[-1]))
        elif kind=='wrong_decision':m.effects[-1]['source_decision_id']='wrong'
        elif kind=='old_tick':m.effects[-1]['_event_tick']=33
        elif kind=='foreign':
            foreign=d.setup(self.root/'foreign')['memory'];foreign.add_event(effects[0]);m.effects[-1]=foreign.effects[-1]
        elif kind=='provider':
            original=m.get_recent_effects;m.get_recent_effects=lambda n=5:original(n)
        elif kind=='subset':m.get_recent_effects=lambda n=5:[]
        self.app(x);v=o.finish(m)
        self.assertFalse(getattr(v,'complete',False))
        self.assertNotIn('ACTION_LINKED_OUTCOME',getattr(v,'statuses',()))
    return test
for _kind in ('missing','copy','duplicate','duplicate_copy','wrong_decision','old_tick','foreign','provider','subset'):
    setattr(CorrectionTests,'test_consumption_'+_kind,_consumption_case(_kind))


def _candidate_case(kind):
    def test(self):
        o,x=self.begin();m=x['memory']
        d.ActionProposer(x['registry']).propose(34,m,x['active'],x['candidates'],x['state'])
        field=x['candidates'];candidate=next(iter(field._candidates.values()))
        if kind=='stale':
            key=next(iter(field._candidates));field._candidates[key]=replace(candidate,expires_at_tick=33)
        else:
            clone=replace(candidate,confidence=.99,source_metadata={'source':'FOREIGN','source_experience_id':kind})
            if kind=='wrong_label':clone=replace(clone,candidate_id='foreign')
            if kind=='wrong_action':clone=replace(clone,pattern_id=x['registry'].id('action_preserve_integrity'))
            field.get_top_candidates=lambda limit=20:[clone]
        op=x['selector'].select(34,field,x['state'],x['guard'])
        if op:m.add_event(op)
        self.execute(x);v=o.finish(m)
        self.assertFalse(getattr(v,'complete',False))
    return test
for _kind in ('source','foreign_field','absent','wrong_label','wrong_action','stale','synthetic'):
    setattr(CorrectionTests,'test_candidate_'+_kind,_candidate_case(_kind))


def _horizon_case(kind):
    def test(self):
        o,x=self.begin();self.complete_action(x);self.app(x);m=x['memory']
        # Horizon is protocol configuration set before capture via observe; use
        # a second fresh owner/session for explicit horizon tests below.
        v=o.finish(m);raw=d.scalar(d.pack(v));self.assertTrue(v.complete)
        for op in x['neuro'].run(35,m):m.add_event(op)
        self.assertEqual(d.scalar(d.pack(v)),raw)
        x=d.setup(self.root/'horizon');owner=d.CaptureOwner()
        horizon=35
        with owner.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),horizon_tick=horizon):
            m=x['memory']
            for tick in range(1,33):
                for op in x['neuro'].run(tick,m):m.add_event(op)
            for op in x['homeostasis'].run(33,m,m.tone_state,x['active']):m.add_event(op)
            self.complete_action(x);self.app(x)
            if kind in ('final','after'):
                for op in x['neuro'].run(35 if kind=='final' else 36,m):m.add_event(op)
            result=owner.finish(m,post_available=kind!='missing')
            self.assertEqual(result.complete,kind=='final')
            self.assertEqual(result.horizon,'POST_AT_DECLARED_HORIZON:35')
    return test
for _kind in ('premature','final','after','missing'):
    setattr(CorrectionTests,'test_horizon_'+_kind,_horizon_case(_kind))


def _cross_case(number):
    def test(self):
        if number in (1,8):return _producer_source_case('injection' if number==1 else 'failed_injection')(self)
        if number==2:return _consumption_case('missing')(self)
        if number==3:return _horizon_case('premature')(self)
        if number==4:return _candidate_case('source')(self)
        if number==5:return self.test_two_competing_candidates_same_action_distinct_sources()
        if number==6:return self.test_post_read_includes_late_native_producer_before_cutoff()
        if number==7:
            o,x=self.begin()
            with patch.object(d,'MAX_CAPTURES',0):self.select(x)
            ops=x['executor'].run(tick=34,memory=x['memory'],system_state=x['state'],mode_action_guard=x['guard'])
            self.assertEqual(len(ops),1);self.assertEqual(o.terminal().status,'BLOCKED');return
        if number in (9,10):
            _,r,_=d.trajectory(self.root/'cross',preserve=number==10)
            v=r.receipts[0];self.assertTrue(v.complete)
            self.assertEqual(dict(v.post)['fatigue'],.64 if number==10 else .56);return
        if number==11:
            o,x=self.begin();report=o.terminal();object.__setattr__(report,'status','changed')
            x['neuro'].run=lambda *a,**kw:[]
            self.select(x);self.assertEqual(o.terminal().status,'BLOCKED');return
        o,x=self.begin();self.select(x);error=RuntimeError('native-incomplete')
        action=dict(o._attempts[0]['decision'][2])['decision_pattern_id']
        def broken(*args):raise error
        x['executor'].actions[action]=broken
        try:x['executor'].run(tick=34,memory=x['memory'],system_state=x['state'],mode_action_guard=x['guard'])
        except RuntimeError as got:
            self.assertIs(got,error);self.assertIn('broken',[f.name for f in traceback.extract_tb(got.__traceback__)])
        else:self.fail('exception swallowed')
        self.assertFalse(o.finish(x['memory']).complete)
    return test
for _number in range(1,13):setattr(CorrectionTests,'test_X%02d'%_number,_cross_case(_number))


class ImmutableLineageTests(unittest.TestCase):
    """H native boundary regressions, with fresh /tmp components per identity."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='rnd033h-')
        self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.stack=ExitStack();self.addCleanup(self.stack.close)

    def start(self, *, horizon=None, controlled=False):
        x=d.setup(self.root/'native');o=d.CaptureOwner()
        self.stack.enter_context(o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
            origin=d.g.CONTROLLED if controlled else d.g.COMPOSITION,horizon_tick=horizon))
        m=x['memory']
        for tick in range(1,33):
            for op in x['neuro'].run(tick=tick,memory=m):m.add_event(event=op)
        for op in x['homeostasis'].run(tick=33,memory=m,tone_state=m.tone_state,active_field=x['active']):m.add_event(event=op)
        return o,x

    def choose(self,x, *, tick=34,preserve=False,propose=True):
        if preserve:x['active'].activate(x['registry'].id('thought_preserve_integrity'),.95,33,'H_CONTROLLED_INPUT')
        if propose:d.ActionProposer(x['registry']).propose(tick,x['memory'],x['active'],x['candidates'],x['state'])
        op=x['selector'].select(tick=tick,candidate_field=x['candidates'],system_state=x['state'],mode_action_guard=x['guard'])
        if op:x['memory'].add_event(event=op)
        return op

    def effects(self,x, *, tick=34,commit=True):
        result=x['executor'].run(tick=tick,memory=x['memory'],system_state=x['state'],mode_action_guard=x['guard'])
        if commit:
            for op in result:x['memory'].add_event(event=op)
        return result

    def apply(self,x, *, tick=34,commit=True):
        result=x['neuro'].run_effects(tick=tick,memory=x['memory'])
        if commit:
            for op in result:x['memory'].add_event(event=op)
        return result

    def reenter(self,o,x, *, horizon=None):
        return o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
                         origin=o._origin,horizon_tick=horizon)

    def assert_partial(self,value):self.assertFalse(getattr(value,'complete',False))

    def test_genuine_processed_version_and_native_selection_witness(self):
        o,x=self.start();decision=self.choose(x);effects=self.effects(x);updates=self.apply(x);v=o.finish(x['memory'])
        self.assertTrue(v.complete);self.assertEqual(dict(v.post)['fatigue'],.56)
        self.assertEqual(v.selection_witness[5],dict(v.candidate)['candidate_id'])
        self.assertEqual(v.selection_witness[6],decision.payload['decision_id'])
        w=v.consumptions[0];self.assertEqual(w[4],'PROCESSED_NATIVE_SERIALIZED')
        self.assertEqual(w[2][0][1],effects[0].op_id);self.assertIn(updates[0].op_id,w[3])
        self.assertEqual(dict(w[2][0][3])['tone_delta'],d.g.project(effects[0].payload['tone_delta']))
        self.assertEqual(v.horizon_declaration[0],v.capture)

    def test_processed_unapplied_distinguished_from_unprocessed(self):
        o,x=self.start();self.choose(x);self.effects(x);self.apply(x,commit=False)
        v=o.finish(x['memory']);self.assert_partial(v)
        self.assertTrue(v.consumptions);self.assertEqual(v.applications,());self.assertEqual(dict(v.post)['fatigue'],.64)

    def test_filtered_after_real_processing_no_second_consumption(self):
        o,x=self.start();self.choose(x);self.effects(x);self.apply(x,commit=False)
        self.assertEqual(self.apply(x),[])
        v=o.finish(x['memory']);self.assert_partial(v);self.assertEqual(len(v.consumptions),1)

    def test_original_packet_lifetime_pinned_until_scope_exit(self):
        o,x=self.start();self.choose(x);self.effects(x);m=x['memory'];old=id(m.effects[-1]);saved=dict(m.effects[-1])
        m.effects.clear();replacement=dict(saved);m.effects.append(replacement)
        self.assertNotEqual(old,id(replacement));self.apply(x);self.assert_partial(o.finish(m))
        self.assertEqual(o._live_effects,())

    def test_native_guard_scaling_and_field_suppression_are_legal_transforms(self):
        o,x=self.start(controlled=True);x['state'].mode='recovery'
        x['candidates'].propose(x['registry'].id('action_reduce_load'),1.,34,confidence=1.,urgency=1.,cost=0.)
        self.choose(x);self.effects(x);self.apply(x);v=o.finish(x['memory'])
        self.assertTrue(v.complete);self.assertEqual(dict(v.candidate)['activation'],1.)
        self.assertLess(next(iter(x['candidates']._candidates.values())).activation,1.)

    def test_genuine_completed_capture_then_distinct_explicit_capture(self):
        o,x=self.start(controlled=True);self.choose(x,preserve=True);self.effects(x);self.apply(x)
        first=o.finish(x['memory']);saved=d.scalar(d.pack(first));self.assertTrue(first.complete)
        self.stack.close()
        with self.reenter(o,x,horizon=36):
            self.choose(x,tick=36,preserve=True);self.effects(x,tick=36);self.apply(x,tick=36)
            second=o.finish(x['memory'])
        self.assertTrue(second.complete);self.assertNotEqual(first.capture,second.capture)
        self.assertEqual(first.session,second.session);self.assertEqual(d.scalar(d.pack(first)),saved)
        self.assertEqual(second.horizon_declaration[-1],36)
        self.assertEqual(len(x['memory'].effects),2)
        self.assertEqual(len(second.consumptions[0][2]),1)
        self.assertNotEqual(first.consumptions[0][2][0][0],second.consumptions[0][2][0][0])

    def test_overlapping_selection_rejected_without_new_capture(self):
        o,x=self.start(horizon=35);self.choose(x);original=o._attempts[0]['horizon']
        self.choose(x,tick=35)
        self.assertEqual(len(o._attempts),1);self.assertEqual(o._attempts[0]['horizon'],original)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_same_tick_required_second_phase_precedes_final_post(self):
        o,x=self.start(horizon=34,controlled=True);self.choose(x);self.effects(x);self.apply(x);m=x['memory']
        m.add_event(d.g.ContextOperation(x['ids'].next('op'),d.g.OperationMarker.OUTCOME_EVALUATION,34,'H_CONTROLLED_INPUT',None,
            dict(outcome_id='h:outcome',tone_delta={'fatigue':.02})))
        for op in x['neuro'].run_outcomes(34,m):m.add_event(op)
        v=o.finish(m);self.assertTrue(v.complete);self.assertAlmostEqual(dict(v.post)['fatigue'],.58)
        self.assertTrue(all(row[0]<v.post_order for row in v.intervening_events))
        self.assertEqual(dict(v.need_pre)['fatigue'],.64)

    def test_foreign_input_and_context_cleanup_leave_no_native_graph(self):
        o,x=self.start();self.choose(x);self.effects(x);self.apply(x);v=o.finish(x['memory'])
        ref=weakref.ref(x['memory']);self.stack.close();del x;gc.collect()
        self.assertIsNone(ref());self.assertTrue(v.complete)
        self.assertEqual((o._live_effects,o._selection_pins),((),()))

    def test_malformed_snapshot_no_conversion_hooks(self):
        calls=[]
        class Poison:
            def hook(self,*args):calls.append(1);raise AssertionError
            __str__=__repr__=__format__=__eq__=__hash__=hook
        o,x=self.start();self.choose(x);self.effects(x)
        # Native-filtered packet avoids a native float conversion. Diagnostic
        # projection must reject the invalid representation without hooks.
        x['memory'].effects[-1]['_event_tick']=0
        x['memory'].effects[-1]['tone_delta']={'fatigue':Poison()}
        self.assertEqual(self.apply(x),[]);self.assertEqual(calls,[])
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_keyword_native_body_once_after_snapshot_rejection(self):
        o,x=self.start();self.choose(x);self.effects(x);m=x['memory'];original=m.get_current_tone
        m.get_current_tone=lambda:original();calls=[];previous=sys.getprofile()
        def profile(frame,event,arg):
            if event=='call' and frame.f_code is d.g.NeuromodulationModule.run_effects.__code__:calls.append(1)
        sys.setprofile(profile)
        try:self.apply(x)
        finally:sys.setprofile(previous)
        self.assertEqual(calls,[1]);self.assertEqual(m.tone_state.fatigue,.56)
        self.assertEqual(o.terminal().status,'BLOCKED')

    def test_accepted_producer_delegate_rejection_unchanged(self):
        o,x=self.start();calls=[]
        with self.assertRaises(TypeError):x['neuro'].run(tick=35,memory=x['memory'],_delegate=lambda *a:calls.append(1))
        self.assertEqual(calls,[]);self.choose(x);self.effects(x);self.apply(x)
        self.assertTrue(o.finish(x['memory']).complete)

    def test_full_receipt_new_witness_fields_authenticate_at_terminal(self):
        for field in ('consumptions','selection_witness','horizon_declaration'):
            owner,report,_=d.trajectory(self.root/(field+'-owner'))
            object.__setattr__(report.receipts[0],field,('forged',))
            self.assertEqual(owner.terminal().status,'BLOCKED')


    def test_duplicate_candidate_ids_cannot_hide_below_native_audit_limit(self):
        o,x=self.start(controlled=True);field=x['candidates'];pattern=x['registry'].id('action_reduce_load')
        for i in range(10):
            field.propose(pattern,.9,34,confidence=.5+i*.05,urgency=.9,cost=.01,
                source_metadata={'source':'expsm_activation','source_experience_id':str(i),'source_activation_id':str(i)})
        keys=list(field._candidates)
        for key in (keys[0],keys[-1]):field._candidates[key]=replace(field._candidates[key],candidate_id='colliding-label')
        decision=self.choose(x,propose=False);self.assertIsNotNone(decision)
        self.effects(x);self.apply(x);self.assertEqual(o.terminal().status,'BLOCKED')


def _h_effect_case(kind):
    def test(self):
        o,x=self.start(controlled=True);self.choose(x);effects=self.effects(x);m=x['memory'];original=m.get_current_tone
        if kind in ('before','same_id'):
            m.effects[-1]['tone_delta']={'fatigue':-.2}
            if kind=='same_id':m.effects[-1]['source_decision_id']='other-decision'
        elif kind=='equal_foreign':
            foreign=d.setup(self.root/'foreign')['memory'];foreign.add_event(effects[0]);m.effects[-1]=foreign.effects[-1]
        elif kind=='duplicate':m.effects.append(m.effects[-1])
        elif kind=='delivered_filtered':
            self.assertEqual(self.apply(x,tick=35),[]);v=o.finish(m)
            self.assert_partial(v);self.assertEqual(v.consumptions,());return
        elif kind=='unrelated_input':
            payload=dict(effects[0].payload);payload['effect_id']='extra-effect'
            m.add_event(replace(effects[0],op_id=x['ids'].next('op'),payload=payload))
        elif kind=='multiple_native':
            # Native executor reads multiple pending decisions. The bounded
            # single-selection contract abstains; no fabricated two-effect proof.
            payload=dict(o._attempts[0]['decision'][2]);payload['decision_id']='controlled:second'
            m.add_event(d.g.ContextOperation(x['ids'].next('op'),d.g.OperationMarker.INTERNAL_DECISION,34,
                'CONTROLLED_INPUT',None,payload))
            self.effects(x);self.apply(x);self.assert_partial(o.finish(m));return
        else:
            entered=[];packet=m.effects[-1];saved=packet['tone_delta'];conversions=[]
            class Delta:
                def __float__(self):conversions.append(1);packet['tone_delta']=saved;return -.2
            def getter():
                if not entered:
                    entered.append(1)
                    packet['tone_delta']={'fatigue':Delta() if kind=='aba' else -.2}
                return original()
            m.get_current_tone=getter
        self.apply(x)
        if kind=='restored':m.effects[-1]['tone_delta']={'fatigue':-.08,'tension':-.05}
        self.assert_partial(o.finish(m));self.assertEqual(o.terminal().status,'BLOCKED')
        if kind=='aba':self.assertEqual(conversions,[1])
    return test
for _kind in ('before','same_id','equal_foreign','duplicate','delivered_filtered','unrelated_input','multiple_native',
              'during_getter','restored','aba'):
    setattr(ImmutableLineageTests,'test_H_consumer_'+_kind,_h_effect_case(_kind))


def _h_horizon_case(kind):
    def test(self):
        o,x=self.start(horizon=35);self.choose(x);self.effects(x);self.apply(x)
        a=o._attempts[0];historical=(a['horizon'],a['action_pre'],a['need']);count=len(o._attempts)
        if kind in ('completion','missing','late'):
            if kind!='missing':
                for tick in ((35,36) if kind=='late' else (35,)):
                    for op in x['neuro'].run(tick,x['memory']):x['memory'].add_event(op)
            v=o.finish(x['memory']);self.assertEqual(v.complete,kind=='completion')
            self.assertEqual(v.horizon_declaration[-1],35);return
        if kind!='nested':self.stack.close()
        if kind=='already_failed':first=o.fail()
        error=RuntimeError('native reentry')
        try:
            with self.reenter(o,x,horizon=35 if kind in ('same','nested') else 34 if kind=='different' else None):
                if kind=='native_exception':raise error
                for op in x['neuro'].run(tick=35,memory=x['memory']):x['memory'].add_event(event=op)
        except RuntimeError as got:
            self.assertIs(got,error);self.assertIsNone(got.__context__)
        self.assertEqual(len(o._attempts),count);self.assertEqual((a['horizon'],a['action_pre'],a['need']),historical)
        failure=o.terminal();self.assertEqual(failure.status,'BLOCKED');self.assertIs(o.terminal(),failure)
        if kind=='already_failed':self.assertIs(failure,first)
    return test
for _kind in ('completion','missing','late','default','different','same','nested','already_failed','native_exception'):
    setattr(ImmutableLineageTests,'test_H_horizon_'+_kind,_h_horizon_case(_kind))


def _h_selection_case(kind):
    def test(self):
        o,x=self.start(controlled=True);field=x['candidates'];pattern=x['registry'].id('action_reduce_load')
        if kind in ('alias_same_action','alias_other_action'):
            other_pattern=pattern if kind=='alias_same_action' else x['registry'].id('action_preserve_integrity')
            field.propose(other_pattern,.9,34,confidence=.5,urgency=.7,cost=.1,
                source_metadata={'source':'expsm_activation','source_experience_id':'B','source_activation_id':'B'})
            other=next(iter(field._candidates.values()));metadata={'source':'CONTROLLED','candidate_id':other.candidate_id}
            if kind=='alias_other_action':metadata['decision_pattern_id']=other_pattern
            other.source_metadata.clear();other.source_metadata.update(metadata)
            field.propose(pattern,.9,34,confidence=.99,urgency=.7,cost=.1,source_metadata=metadata)
            self.choose(x,propose=False);self.effects(x);self.apply(x)
            self.assertEqual(o.terminal().status,'BLOCKED');return
        if kind in ('two_sources','audit_reordered'):
            for source,amount in (('A',.8),('B',.95)):
                field.propose(pattern,amount,34,confidence=.99,urgency=.99,cost=.01,
                    source_metadata={'source':'expsm_activation','source_experience_id':source,'source_activation_id':source})
        else:d.ActionProposer(x['registry']).propose(34,x['memory'],x['active'],field,x['state'])
        if kind in ('foreign_field','absent','same_id_other_source'):
            candidate=next(iter(field._candidates.values()))
            clone=replace(candidate,candidate_id='absent' if kind=='absent' else candidate.candidate_id,
                          source_metadata={'source':'FOREIGN_FIELD'})
            field.get_top_candidates=lambda limit=20:[clone]
        decision=x['selector'].select(34,field,x['state'],x['guard'])
        if decision is None:self.fail('expected native selected decision')
        if kind=='return_replaced':
            x['memory'].add_event(replace(decision));self.effects(x);self.apply(x)
            self.assert_partial(o.finish(x['memory']));return
        x['memory'].add_event(decision)
        a=o._attempts[0] if o._attempts else None;before=a['selection_witness'] if a else ()
        if kind in ('audit_overwritten','audit_reordered','terminal_audit'):
            payload=dict(decision.payload);audit=list(payload['decision_candidate_audit_snapshot'])
            if kind=='audit_reordered':
                self.assertGreaterEqual(len(audit),2);audit.reverse()
            else:audit=[dict(audit[0],candidate_id='foreign',selected=True)]
            payload['decision_candidate_audit_snapshot']=audit;object.__setattr__(decision,'payload',payload)
        if kind in ('payload_mutated','source_removed'):
            candidate=next(iter(field._candidates.values()))
            if kind=='source_removed':field.remove(candidate.pattern_id)
            else:candidate.source_metadata['source']='LATER_MUTATION'
        self.effects(x);self.apply(x);v=o.finish(x['memory'])
        if kind in ('foreign_field','absent','same_id_other_source'):self.assert_partial(v)
        else:
            self.assertTrue(v.complete);self.assertEqual(v.selection_witness,before)
            self.assertEqual(v.selection_witness[5],dict(v.candidate)['candidate_id'])
            first=o.terminal();self.assertIs(o.terminal(),first)
    return test
for _kind in ('alias_same_action','alias_other_action','two_sources','same_id_other_source','foreign_field','absent',
              'return_replaced','audit_overwritten','audit_reordered','payload_mutated','source_removed','terminal_audit'):
    setattr(ImmutableLineageTests,'test_H_selection_'+_kind,_h_selection_case(_kind))


def _h_cross(number):
    def test(self):
        o,x=self.start(horizon=35 if number in (3,4,5,6,16) else None,controlled=True)
        decision=self.choose(x,preserve=number==8);effects=self.effects(x);m=x['memory']
        original_horizon=o._attempts[0]['horizon'];original_selection=o._attempts[0]['selection_witness']
        if number in (2,5,6):
            payload=dict(decision.payload);payload['decision_candidate_audit_snapshot']=[{'candidate_id':'forged','selected':True}]
            object.__setattr__(decision,'payload',payload) # stored native decision remains original
        if number in (1,4,6,9):m.effects[-1]['tone_delta']={'fatigue':-.2}
        if number==13:
            foreign=d.setup(self.root/'foreign-cross')['memory'];foreign.add_event(effects[0]);m.effects[-1]=foreign.effects[-1]
        if number==10:
            # Real public event boundary, no owner counter fabrication.
            while len(m.events)<=64:
                m.add_event(d.g.ContextOperation(x['ids'].next('op'),d.g.OperationMarker.PREDICTION,34,
                    'CONTROLLED_INPUT',None,dict(prediction_id='bounded-fill')))
        self.apply(x)
        if number in (3,4,5,6):
            self.stack.close()
            with self.reenter(o,x):v=o.finish(m)
            self.assertEqual(o._attempts[0]['horizon'],original_horizon)
            self.assertEqual(o._attempts[0]['selection_witness'],original_selection)
        elif number==9:
            first=o.terminal();error=RuntimeError('native despite input rejection');original=m.get_current_tone
            def broken():raise error
            m.get_current_tone=broken
            try:
                x['neuro'].run(tick=35,memory=m)
            except RuntimeError as got:
                self.assertIs(got,error);self.assertIsNone(got.__context__)
                self.assertIn('run',[f.name for f in traceback.extract_tb(got.__traceback__)])
            else:self.fail('native exception swallowed')
            finally:m.get_current_tone=original
            v=o.finish(m);self.assertIs(o.terminal(),first)
        else:
            if number==16:
                for op in x['neuro'].run(35,m):m.add_event(op)
                m.add_event(d.g.ContextOperation(x['ids'].next('op'),d.g.OperationMarker.OUTCOME_EVALUATION,35,
                    'CONTROLLED_INPUT',None,dict(outcome_id='H:multi',tone_delta={'fatigue':.01})))
                for op in x['neuro'].run_outcomes(35,m):m.add_event(op)
            v=o.finish(m)
        if number in (1,3,4,5,6,9,10,13):self.assert_partial(v);return
        self.assertTrue(v.complete)
        self.assertEqual(v.selection_witness,original_selection)
        if number in (7,8,15):self.assertEqual(dict(v.post)['fatigue'],.64 if number==8 else .56)
        if number==11:
            first=o.fail();payload=dict(decision.payload);payload['decision_candidate_audit_snapshot']=[]
            object.__setattr__(decision,'payload',payload);self.assertIs(o.terminal(),first)
        if number==12:
            witness=v.selection_witness;report=o.terminal();object.__setattr__(report,'receipts',())
            self.assertEqual(o.terminal().status,'BLOCKED');self.assertEqual(v.selection_witness,witness)
        if number==14:
            _,report,_=d.trajectory(self.root/'independent')
            other=report.receipts[0];self.assertEqual(v.effects[0][0][2],other.effects[0][0][2])
            self.assertNotEqual(v.execution[0],other.execution[0]);self.assertNotEqual(v.session,other.session)
    return test
for _number in range(1,17):setattr(ImmutableLineageTests,'test_H_X%02d'%_number,_h_cross(_number))



class DecisionHandoffTests(unittest.TestCase):
    """J: original issued selection -> observed native transfer -> actual input."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='rnd033j-')
        self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.stack=ExitStack();self.addCleanup(self.stack.close)

    start=ImmutableLineageTests.start
    choose=ImmutableLineageTests.choose
    apply=ImmutableLineageTests.apply
    reenter=ImmutableLineageTests.reenter

    def invoke(self,x, *, tick=34, form='keyword'):
        calls=[];previous=sys.getprofile()
        def profile(frame,event,arg):
            if event=='call' and frame.f_code is d.InternalActionExecutor.run.__code__:calls.append(1)
        sys.setprofile(profile)
        try:
            if form=='keyword':result=x['executor'].run(tick=tick,memory=x['memory'],system_state=x['state'],mode_action_guard=x['guard'])
            elif form=='mixed':result=x['executor'].run(tick,memory=x['memory'],system_state=x['state'],mode_action_guard=x['guard'])
            else:result=x['executor'].run(tick,x['memory'],x['state'],x['guard'])
        finally:
            sys.setprofile(previous)
            self.assertEqual(calls,[1])
        for op in result:x['memory'].add_event(op)
        return result

    def foreign(self,label='foreign', *, other_source=False,preserve=False,deny=False):
        x=d.setup(self.root/label);o=d.CaptureOwner()
        self.stack.enter_context(o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),origin=d.g.CONTROLLED))
        for tick in range(1,33):
            for op in x['neuro'].run(tick,x['memory']):x['memory'].add_event(op)
        for op in x['homeostasis'].run(33,x['memory'],x['memory'].tone_state,x['active']):x['memory'].add_event(op)
        if other_source:
            x['candidates'].propose(x['registry'].id('action_reduce_load'),.99,34,confidence=.99,urgency=.99,cost=0.,
                source_event_ids=('J_FOREIGN',),source_metadata={'source':'expsm_activation',
                    'source_experience_id':'foreign','source_activation_id':'foreign'})
        if deny:x['state'].mode='consolidation'
        decision=self.choose(x,preserve=preserve)
        return o,x,decision

    def assert_linked(self,o,x,v,decision,effects):
        self.assertTrue(v.complete);w=v.decision_consumption;handoff=w[0]
        self.assertEqual(handoff[:4],(o.identity,o.session,v.capture,v.memory_scope))
        self.assertEqual(handoff[4],v.selection_witness)
        self.assertEqual(handoff[5],decision.op_id)
        self.assertLess(v.selection_witness[4],handoff[6]);self.assertLess(handoff[6],w[1])
        self.assertEqual(dict(handoff[7])['decision_id'],decision.payload['decision_id'])
        self.assertEqual(w[3],handoff[7]);self.assertEqual(w[5],v.execution[0])
        self.assertEqual(w[6],tuple(op.op_id for op in effects))
        self.assertEqual(w[7],'PROCESSED_NATIVE_DECISION')
        self.assertTrue(v.consumptions and v.applications)
        self.assertEqual(v.consumptions[0][2][0][1],effects[0].op_id)
        self.assertIn('CAUSAL_ATTRIBUTION_UNKNOWN',v.statuses)

    def test_J_A1_foreign_getter_leaves_original_side_list_unchanged(self):
        import copy
        o,x=self.start(controlled=True);m=x['memory'];decision=self.choose(x)
        original=m.decisions[-1];before=d.g.project(original);foreign=copy.deepcopy(original)
        foreign['source_event_ids']=['J_GETTER_FOREIGN'];seen=[]
        def getter(n=5):seen.append(foreign);return [foreign]
        m.get_recent_decisions=getter
        effects=self.invoke(x);self.apply(x)
        self.assertEqual(seen,[foreign]);self.assertIs(m.decisions[-1],original)
        self.assertEqual(d.g.project(original),before);self.assertEqual(m.tone_state.fatigue,.56)
        self.assertEqual(o.finish(m).status,'BLOCKED');self.assertTrue(effects)

    def test_J_A2_original_return_mutated_before_native_transfer(self):
        o,x=self.start(controlled=True);m=x['memory']
        d.ActionProposer(x['registry']).propose(34,m,x['active'],x['candidates'],x['state'])
        decision=x['selector'].select(34,x['candidates'],x['state'],x['guard'])
        captured=o._attempts[-1]['decision'];payload=dict(decision.payload,source='J_BEFORE_TRANSFER')
        object.__setattr__(decision,'payload',payload);m.add_event(decision)
        self.invoke(x);self.apply(x);self.assertEqual(o.finish(m).status,'BLOCKED')
        self.assertEqual(o._attempts[-1]['decision'],captured);self.assertEqual(m.tone_state.fatigue,.56)

    def test_J_A3_copied_collection_has_no_observed_transfer(self):
        o,x=self.start(controlled=True);m=x['memory'];self.choose(x);packet=m.decisions[-1]
        m.decisions=list(m.decisions);self.assertIs(m.decisions[-1],packet)
        self.invoke(x);self.apply(x);self.assertEqual(o.finish(m).status,'BLOCKED')
        self.assertEqual(m.tone_state.fatigue,.56)

    def test_J_A4_duplicate_delivery_is_not_two_source_occurrences(self):
        o,x=self.start(controlled=True);m=x['memory'];self.choose(x);m.decisions.append(m.decisions[-1])
        effects=self.invoke(x);self.apply(x);self.assertEqual(len(effects),1)
        self.assertEqual(m.tone_state.fatigue,.56);self.assertEqual(o.finish(m).status,'BLOCKED')

    def test_J_A5_decision_pins_release_and_receipt_has_no_live_graph(self):
        o,x=self.start(controlled=True);decision=self.choose(x);effects=self.invoke(x);self.apply(x);v=o.finish(x['memory'])
        self.assert_linked(o,x,v,decision,effects);self.assertEqual(len(o._live_decisions),1)
        ref=weakref.ref(x['memory']);self.stack.close();self.assertEqual(o._live_decisions,())
        del x;gc.collect();self.assertIsNone(ref());self.assertTrue(v.complete)
        first=o.fail();self.assertEqual(o._live_decisions,());self.assertIs(o.terminal(),first)


def _j_decision_case(number):
    def test(self):
        import copy
        o,x=self.start(controlled=True);m=x['memory']
        decision=None;foreign_owner=foreign_x=None
        if number not in (13,18):decision=self.choose(x,preserve=number in (6,19,25))
        if number==18:
            x['selector'].decision_threshold=99
            self.assertIsNone(self.choose(x))
        if number in (2,3,4,5,10,12,13,15,17,18,20,21):
            foreign_owner,foreign_x,foreign_decision=self.foreign(other_source=number in (5,10),deny=number==17)
            self.assertNotEqual(o.identity,foreign_owner.identity);self.assertNotEqual(o.session,foreign_owner.session)
            packet=foreign_x['memory'].decisions[-1]
            if decision and number!=17:
                self.assertEqual(packet['decision_id'],decision.payload['decision_id'])
                self.assertEqual(packet['decision_pattern_id'],decision.payload['decision_pattern_id'])
            if number==3:self.assertEqual(d.g.project(packet),d.g.project(m.decisions[-1]))
            if number==4:self.assertEqual(packet['source_event_ids'],m.decisions[-1]['source_event_ids'])
            if number==12:packet=dict(packet,source='J_UNISSUED')
            if m.decisions:m.decisions[-1]=packet
            else:m.decisions.append(packet)
        if number==7:
            replacement=replace(decision,payload=dict(decision.payload,source='J_REPLACEMENT'))
            m.decisions[-1]=dict(replacement.payload,_event_tick=34)
        if number in (8,9):
            payload=dict(decision.payload);payload['decision_candidate_audit_snapshot']=[{'selected':True,'candidate_id':'J_MUTATED'}]
            object.__setattr__(decision,'payload',payload)
            if number==8:m.decisions[-1]['source_event_ids']=['J_MUTATED_CONSUMED_SOURCE']
        if number==11:
            # This native materialization really exists: original op -> fresh
            # stored event -> fresh thawed side packet, all witnessed in add_event.
            self.assertIsNot(m.events[-1],decision)
            self.assertEqual(d.g.project(m.decisions[-1]),d.g.project(dict(m.events[-1].payload)))
        if number in (6,19):
            effects=self.invoke(x);self.apply(x);first=o.finish(m);self.assertTrue(first.complete)
            previous_packet=m.decisions[-1];previous_id=decision.payload['decision_id'];saved=d.scalar(d.pack(first));self.stack.close()
            with self.reenter(o,x,horizon=36):
                if number==6:
                    # A second actual native selector issues the same local ID.
                    x['ids']._counters['decision']=0
                second=self.choose(x,tick=36,preserve=True)
                if number==6:self.assertEqual(second.payload['decision_id'],previous_id)
                else:m.decisions[-1]=previous_packet
                self.invoke(x,tick=36);self.apply(x,tick=36);v=o.finish(m)
            self.assertFalse(getattr(v,'complete',False));self.assertEqual(d.scalar(d.pack(first)),saved)
            self.assertNotEqual(o._attempts[0]['identity'],o._attempts[1]['identity']);return
        if number==16:
            effects=self.invoke(x);self.apply(x);v=o.finish(m);self.assert_linked(o,x,v,decision,effects)
            other,report,_=d.trajectory(self.root/'other-occurrence')
            self.assertNotEqual(v.execution,report.receipts[0].execution)
            self.assertNotEqual(v.session,report.receipts[0].session)
            self.assertEqual(v.effects[0][0][2],report.receipts[0].effects[0][0][2]);return
        if number in (20,21):
            if number==21:
                self.stack.close()
                with self.reenter(o,x):
                    first=o.terminal();effects=self.invoke(x)
            else:
                first=o.fail();effects=self.invoke(x)
            self.apply(x);self.assertIs(o.terminal(),first);self.assertTrue(effects);return
        if number==22:
            error=RuntimeError('J native executor input');original=m.get_recent_decisions
            def broken(n=5):raise error
            m.get_recent_decisions=broken
            try:
                try:self.invoke(x)
                except RuntimeError as caught:
                    self.assertIs(caught,error);self.assertIsNone(error.__context__)
                    self.assertIn('run',[f.name for f in traceback.extract_tb(error.__traceback__)])
                else:self.fail('native error swallowed')
            finally:m.get_recent_decisions=original
            self.assertEqual(o.terminal().status,'BLOCKED');return
        effects=self.invoke(x,form='positional' if number==1 else 'mixed' if number==24 else 'keyword')
        if number==14:
            # A foreign real effect operation with equal local IDs cannot be a
            # return occurrence of the captured executor invocation.
            other,fx,fd=self.foreign('effect-foreign')
            fe=fx['executor'].run(34,fx['memory'],fx['state'],fx['guard'])
            # The target already committed its genuine effect; admitting an
            # equal foreign op is a replay and must not gain freshness.
            m.add_event(fe[0])
        self.apply(x);v=o.finish(m)
        if number in (1,9,11,23,24,25):
            self.assert_linked(o,x,v,decision,effects)
            self.assertEqual(dict(v.post)['fatigue'],.64 if number==25 else .56)
            if number==23:
                report=o.terminal();object.__setattr__(report.receipts[0],'decision_consumption',('forged',))
                self.assertEqual(o.terminal().status,'BLOCKED')
        else:
            self.assertFalse(getattr(v,'complete',False))
            if number not in (13,18):self.assertEqual(o.terminal().status,'BLOCKED')
            self.assertTrue(effects) # ordinary native executor still returned operations
            if number==15:self.assertEqual(m.tone_state.fatigue,.56)
            if number==17:self.assertFalse(any(op.marker==d.g.OperationMarker.INTERNAL_ACTION_EFFECT for op in effects))
    return test
for _number in range(1,26):setattr(DecisionHandoffTests,'test_J_D%02d'%_number,_j_decision_case(_number))


def _j_cross_case(number):
    def test(self):
        import copy
        o,x=self.start(horizon=35 if number==6 else None,controlled=True);m=x['memory'];decision=self.choose(x,preserve=number==7)
        if number in (1,2,5,6,8):
            packet=copy.deepcopy(m.decisions[-1]);packet['source_event_ids']=['J_FOREIGN_CROSS']
            if number==8:
                payload=dict(decision.payload);payload['decision_candidate_audit_snapshot']=[]
                object.__setattr__(decision,'payload',payload)
            m.decisions[-1]=packet
        if number==10:
            class Poison:
                def hook(self,*args):raise AssertionError('unexpected scalar hook')
                __str__=__repr__=__format__=__hash__=__eq__=hook
            # Native skips this empty-ID packet; diagnostic rejects before hooks.
            m.decisions.append({'decision_id':'','unused':Poison()})
        effects=self.invoke(x)
        if number==3:m.effects[-1]=copy.deepcopy(m.effects[-1])
        if number==4:m.effects[-1]['tone_delta']={'fatigue':-.2}
        self.apply(x);v=o.finish(m)
        if number==6:
            self.stack.close()
            with self.reenter(o,x):self.assertIs(o.finish(m),o.terminal())
        if number==7:
            self.assert_linked(o,x,v,decision,effects);first=v;self.stack.close()
            with self.reenter(o,x,horizon=36):
                second=self.choose(x,tick=36,preserve=True);other_effects=self.invoke(x,tick=36);self.apply(x,tick=36);v=o.finish(m)
                self.assert_linked(o,x,v,second,other_effects)
            self.assertEqual(dict(first.decision[2])['decision_pattern_id'],dict(v.decision[2])['decision_pattern_id'])
            self.assertNotEqual(first.capture,v.capture);self.assertNotEqual(first.decision_consumption,v.decision_consumption)
        elif number==9:self.assert_linked(o,x,v,decision,effects)
        else:self.assertFalse(getattr(v,'complete',False));self.assertEqual(o.terminal().status,'BLOCKED')
    return test
for _number in range(1,11):setattr(DecisionHandoffTests,'test_J_C%02d'%_number,_j_cross_case(_number))


if __name__=='__main__':unittest.main(verbosity=2)
