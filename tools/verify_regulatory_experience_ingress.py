"""RND-034/C ingress/candidate tests. Mutable fixtures live exclusively in /tmp."""
from contextlib import ExitStack
from dataclasses import FrozenInstanceError, replace
import copy
import gc
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import traceback
import unittest
from unittest.mock import patch
import weakref

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenarios import regulatory_experience_ingress as c
s = c.source


class Poison:
    calls = 0
    def hook(self, *args):
        type(self).calls += 1
        raise AssertionError('unexpected user hook')
    __str__ = __repr__ = __format__ = __hash__ = __eq__ = __bool__ = hook


class IngressTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='rnd034c-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.serial = 0

    def run_case(self, **kwargs):
        self.serial += 1
        return c.trajectory(self.root / str(self.serial), **kwargs)

    def candidate(self, case):
        x, o, a, i, r, result = case
        self.assertIs(type(result), c.AdmissionResult)
        self.assertEqual(result.status, 'CANDIDATE_FORMED')
        candidate = i.readback(result.candidate_id)
        self.assertIs(type(candidate), c.RegulatoryActionExperienceCandidate)
        return candidate

    def no_positive(self, case):
        x, o, a, i, r, result = case
        self.assertNotEqual(result.status, 'CANDIDATE_FORMED')
        self.assertEqual(i._records, ())
        self.assertFalse(any(v == 'CONFIRMED' for _, v in c.DOWNSTREAM))
        return result

    def tamper(self, field, value):
        case = self.run_case()
        x, o, a, i, r, result = case
        object.__setattr__(r, field, value)
        out = i.admit(r)
        self.assertEqual(out.status, 'TERMINAL_BLOCKED')
        self.assertEqual(i.readback(result.candidate_id).status, 'TERMINAL_BLOCKED')
        return case

    def manual(self, *, need=True, origin=s.g.COMPOSITION, fault=None, horizon=34, fixture=None):
        self.serial += 1
        x, o, a, i = c.begin(self.root/str(self.serial), origin=origin)
        m=x['memory']
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
                       origin=origin,horizon_tick=horizon):
            for tick in range(1,33 if need else 2):
                for op in x['neuro'].run(tick,m):m.add_event(op)
            for op in x['homeostasis'].run(33,m,m.tone_state,x['active']):m.add_event(op)
            s.ActionProposer(x['registry']).propose(34,m,x['active'],x['candidates'],x['state'])
            decision=x['selector'].select(34,x['candidates'],x['state'],x['guard'])
            if decision:m.add_event(decision)
            if fault=='decision':m.decisions[-1]=copy.deepcopy(m.decisions[-1])
            effects=x['executor'].run(34,m,x['state'],x['guard'])
            for op in effects:m.add_event(op)
            if fault=='effect':m.effects[-1]['tone_delta']={'fatigue':-.2}
            if fault=='claimed_application':
                op=s.g.ContextOperation(x['ids'].next('op'),s.g.OperationMarker.NEUROMODULATION_UPDATE,
                     34,'UNVERIFIED_FIXTURE',None,{'tone_state':m.tone_state,'based_on_effect_ids':[effects[0].payload['effect_id']]})
                m.add_event(op)
            else:
                for op in x['neuro'].run_effects(34,m):m.add_event(op)
            receipt=o.finish(m)
        result=i.admit(receipt)
        return x,o,a,i,receipt,result

    def test_P1_actual_composition_relief(self):
        case=self.run_case();v=self.candidate(case);r=case[4]
        self.assertEqual((v.pre,v.post,v.classification),(.64,.56,'RELIEF'))
        self.assertEqual(v.origin,s.g.COMPOSITION)
        self.assertEqual(v.action,case[0]['registry'].id('action_reduce_load'))
        self.assertEqual((v.criterion,v.evidence['criterion_version'],v.evidence['threshold']),(s.CRITERION,1,.6))
        self.assertEqual(dict(v.source_payload),{f:getattr(r,f) for f in s._RF})
        self.assertEqual(v.evidence_digest,hashlib.sha256(s.scalar(s.pack(r),s.MAX_OUTPUT)).hexdigest())
        self.assertTrue(v.threshold_crossed);self.assertAlmostEqual(v.deviation_relief,.04)
        self.assertFalse(dict(r.measurements)['full_target_reached'])

    def test_P2_controlled_neutral_is_admitted(self):
        case=self.run_case(preserve=True);v=self.candidate(case)
        self.assertEqual((v.pre,v.post,v.classification),(.64,.64,'NO_RELIEF'))
        self.assertEqual(v.origin,s.g.CONTROLLED)
        self.assertEqual(v.action,case[0]['registry'].id('action_preserve_integrity'))
        self.assertGreater(dict(v.evidence['post'])['stability'],dict(v.evidence['action_pre'])['stability'])
        self.assertEqual(v.causal_attribution,'CAUSAL_ATTRIBUTION_UNKNOWN')
        self.assertEqual(v.independently_validated_occurrences,'UNKNOWN')
        self.assertNotIn('utility',v.__dict__)

    def test_N01_unregistered_valid_shape(self):
        case=self.run_case();out=case[3].admit(replace(case[4]))
        self.assertEqual(out.status,'SOURCE_REJECTED');self.assertEqual(len(case[3]._records),1)

    def test_N02_foreign_owner_session(self):
        first=self.run_case();other=self.run_case()
        out=first[3].admit(other[4]);self.assertEqual(out.status,'SOURCE_REJECTED')
        self.assertEqual(len(first[3]._records),1)

    def test_N03_foreign_memory(self):
        case=self.run_case();foreign=s.setup(self.root/'foreign')['memory']
        case[2]._entry=(*case[2]._entry[:3],weakref.ref(foreign),id(foreign.events))
        self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')

    def test_N04_origin_promotion(self):
        self.tamper('origin',s.g.GENUINE)

    def test_N05_same_local_ids_foreign_occurrence(self):
        first=self.run_case();other=self.run_case()
        self.assertEqual(dict(first[4].decision[2])['decision_id'],dict(other[4].decision[2])['decision_id'])
        self.assertNotEqual(first[4].execution[0],other[4].execution[0])
        self.assertEqual(first[3].admit(other[4]).status,'SOURCE_REJECTED')

    def test_N06_late_selected_candidate_metadata(self):
        self.tamper('candidate',(('candidate_id','late-forged'),))

    def test_N07_foreign_consumed_decision(self):
        self.no_positive(self.manual(fault='decision'))

    def test_N08_substituted_processed_effect(self):
        self.no_positive(self.manual(fault='effect'))

    def test_N09_missing_need_pre(self):
        self.no_positive(self.run_case(need=False))

    def test_N10_missing_post(self):
        out=self.no_positive(self.run_case(post_available=False))
        self.assertEqual(out.status,'INCOMPLETE_OBSERVATION')

    def test_N11_wrong_horizon(self):
        out=self.no_positive(self.run_case(horizon_tick=35))
        self.assertEqual(out.status,'INCOMPLETE_OBSERVATION')

    def test_N12_proposed_only(self):
        out=self.no_positive(self.run_case(execute=False))
        self.assertEqual(out.status,'INCOMPLETE_OBSERVATION')

    def test_N13_guard_denied(self):
        self.no_positive(self.run_case(deny=True))

    def test_N14_effect_created_not_consumed(self):
        self.no_positive(self.run_case(apply=False))

    def test_N15_claimed_application_unverified(self):
        self.no_positive(self.manual(fault='claimed_application'))

    def test_N16_prediction_only_state_change(self):
        self.no_positive(self.run_case(execute=False,prediction=True,horizon_tick=35))

    def test_N17_unaccounted_producer(self):
        self.no_positive(self.run_case(unknown=True))

    def test_N18_duplicate_observation(self):
        case=self.run_case();out=case[3].admit(case[4])
        self.assertEqual(out.status,'DUPLICATE_OCCURRENCE')
        self.assertEqual(out.candidate_id,case[5].candidate_id)
        self.assertEqual(len(case[3]._records),1)
        self.assertEqual(case[3].terminal().independent_occurrences,'UNKNOWN')

    def test_N19_duplicate_outcomes_one_occurrence(self):
        case=self.run_case(duplicate_outcomes=True,horizon_tick=36);v=self.candidate(case)
        self.assertEqual(len(case[0]['memory'].outcomes),2)
        self.assertEqual(v.observed_occurrences,1)
        self.assertEqual(case[3].admit(case[4]).status,'DUPLICATE_OCCURRENCE')

    def test_N20_equal_payload_distinct_real_occurrences(self):
        a=self.run_case();b=self.run_case();ca=self.candidate(a);cb=self.candidate(b)
        self.assertEqual((ca.pre,ca.post,ca.action),(cb.pre,cb.post,cb.action))
        self.assertNotEqual(ca.occurrence,cb.occurrence)
        self.assertEqual((ca.independently_validated_occurrences,cb.independently_validated_occurrences),('UNKNOWN','UNKNOWN'))

    def test_N21_replay_after_terminal(self):
        case=self.run_case();report=case[3].terminal();out=case[3].admit(case[4])
        self.assertEqual(out.status,'REJECTED');self.assertIs(case[3].terminal(),report)
        self.assertEqual(len(case[3]._records),1)

    def test_N22_cross_arm(self):
        a=self.run_case();b=self.run_case()
        object.__setattr__(b[2]._entry[0],'arm','other-arm')
        self.assertEqual(a[3].admit(b[4]).status,'SOURCE_REJECTED')
        self.assertEqual(b[3].terminal().status,'TERMINAL_BLOCKED')

    def test_N23_neutral_not_positive(self):
        case=self.run_case(preserve=True);v=self.candidate(case)
        self.assertEqual((v.raw_delta,v.deviation_relief,v.threshold_crossed),(0.,0.,False))
        self.assertEqual(v.classification,'NO_RELIEF')
        object.__setattr__(v,'classification','RELIEF')
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_N24_stability_not_fatigue(self):
        case=self.run_case(preserve=True);v=self.candidate(case)
        self.assertEqual(v.criterion,s.CRITERION);self.assertEqual(v.post,v.pre)
        self.assertIn('verified_stability_need',v.unsupported_dimensions)
        self.tamper('criterion','homeostasis:stability:branch')

    def test_N25_causal_promotion_rejected(self):
        case=self.run_case();v=self.candidate(case)
        object.__setattr__(v,'causal_attribution','CAUSAL_LAW')
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_N26_no_utility_or_confidence_input(self):
        case=self.run_case();r=case[4]
        self.assertEqual(case[3].admit({'receipt':r,'utility':1,'confidence':1}).status,'REJECTED')
        with self.assertRaises(TypeError):case[3].admit(r,utility=1)
        v=self.candidate(case)
        self.assertFalse(any(k in v.__dict__ for k in ('utility','confidence','score','reward','goal')))

    def test_N27_malformed_scalar_no_hooks(self):
        case=self.run_case();Poison.calls=0
        self.assertEqual(case[3].admit(Poison()).status,'REJECTED')
        self.assertEqual(case[3].readback(Poison()).status,'REJECTED')
        object.__setattr__(case[4],'context',(Poison(),))
        self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')
        self.assertEqual(Poison.calls,0)

    def test_N28_resource_overflow(self):
        case=self.run_case()
        for _ in range(c.MAX_CALLS-1):self.assertEqual(case[3].admit(case[4]).status,'DUPLICATE_OCCURRENCE')
        self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')

    def test_N29_terminal_tamper(self):
        case=self.run_case();r=case[3].terminal();object.__setattr__(r,'status','PERSISTED')
        failure=case[3].terminal();self.assertEqual(failure.status,'TERMINAL_BLOCKED')
        self.assertIs(case[3].terminal(),failure)

    def test_N30_failed_reentry_no_work(self):
        case=self.run_case();case[3]._started-=61
        failure=case[3].terminal();counts=(case[3]._calls,case[3]._reads,len(case[3]._outputs))
        with patch.object(c.source,'scalar',side_effect=AssertionError('serializer called after failure')):
            self.assertIs(case[3].admit(Poison()),failure)
            self.assertIs(case[3].readback(Poison()),failure)
            self.assertIs(case[3].terminal(),failure)
        self.assertEqual((case[3]._calls,case[3]._reads,len(case[3]._outputs)),counts)

    def test_registration_must_precede_observation(self):
        case=self.run_case();auth=c.RegulatoryIngressAuthority()
        self.assertIsNone(auth.register(case[1],case[0]['memory'],experiment='late',arm='arm',origin=s.g.COMPOSITION))
        self.assertTrue(auth.failed)

    def test_registration_copy_not_permit(self):
        x,o,a,i=c.begin(self.root/'early')
        other=c.RegulatoryEvidenceIngress(a,replace(a._entry[0]))
        self.assertEqual(other.terminal().status,'TERMINAL_BLOCKED')

    def test_single_authority_claim_not_cloneable(self):
        case=self.run_case();other=c.RegulatoryEvidenceIngress(case[2],case[2]._entry[0])
        self.assertEqual(other.terminal().status,'TERMINAL_BLOCKED')
        clone=copy.copy(case[3]);self.assertEqual(clone.terminal().status,'TERMINAL_BLOCKED')
        self.assertIs(type(case[3].readback(case[5].candidate_id)),c.RegulatoryActionExperienceCandidate)

    def test_source_version_drift_blocks(self):
        case=self.run_case()
        with patch.object(c,'_pins',return_value=False):self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_changed_source_method_blocks(self):
        case=self.run_case();case[1]._healthy=lambda:True
        self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')

    def test_readback_detached_immutable_and_owner_scoped(self):
        case=self.run_case();a=self.candidate(case);b=case[3].readback(a.identity)
        self.assertIsNot(a,b);self.assertEqual(c._raw(a),c._raw(b))
        with self.assertRaises(FrozenInstanceError):a.classification='OTHER'
        view=a.evidence;view['criterion']='foreign'
        self.assertEqual(a.criterion,s.CRITERION)
        other=self.run_case();self.assertEqual(other[3].readback(a.identity).status,'REJECTED')

    def test_readback_limit(self):
        case=self.run_case()
        for _ in range(c.MAX_READS):self.assertIs(type(case[3].readback(case[5].candidate_id)),c.RegulatoryActionExperienceCandidate)
        self.assertEqual(case[3].readback(case[5].candidate_id).status,'TERMINAL_BLOCKED')

    def test_candidate_unchanged_when_source_receipt_mutates(self):
        case=self.run_case();v=self.candidate(case);raw=c._raw(v)
        object.__setattr__(case[4],'post',())
        self.assertEqual(c._raw(v),raw)
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_admission_header_tamper_blocks(self):
        case=self.run_case();object.__setattr__(case[3]._admissions[0][0],'eligibility','production')
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_failure_reserve_poison_no_hooks(self):
        case=self.run_case();case[3]._started-=61;failure=case[3].terminal();Poison.calls=0
        object.__setattr__(failure,'candidate_ids',(Poison(),))
        out=case[3].terminal();self.assertEqual(out.status,'TERMINAL_BLOCKED')
        self.assertEqual(Poison.calls,0);self.assertEqual(out.candidate_ids,())

    def test_node_budget_terminal(self):
        case=self.run_case();case[3]._nodes=c.MAX_NODES
        self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')

    def test_byte_budget_terminal(self):
        case=self.run_case();case[3]._bytes=c.MAX_RETAINED
        self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')

    def test_depth_and_scalar_limits(self):
        value=()
        for _ in range(26):value=(value,)
        with self.assertRaises(s.g.Invalid):s.scalar(value)
        for v in ((float('nan'),),(2**65,),('x'*1025,)):
            with self.assertRaises(s.g.Invalid):s.scalar(v)

    def test_gc_no_native_graph_retention(self):
        case=self.run_case();v=self.candidate(case)
        x,o,a,i,r,result=case;memory=weakref.ref(x['memory']);observer=weakref.ref(o)
        del case,x,o;gc.collect()
        self.assertIsNone(memory());self.assertIsNone(observer())
        self.assertEqual((v.pre,v.post),(.64,.56))
        self.assertEqual(i.readback(result.candidate_id).status,'TERMINAL_BLOCKED')

    def test_native_semantic_tick_resource_and_id_parity(self):
        base=s.trajectory(self.root/'plain',observed=False)[2]
        x,o,a,i,r,result=self.run_case()
        self.assertEqual(tuple(s.operation(op,True) for op in x['memory'].events),base['events'])
        self.assertEqual(tuple(sorted(x['ids']._counters.items())),base['ids'])
        self.assertEqual(tuple(x['id_order']),base['id_order'])
        self.assertEqual(tuple(sorted(x['executor'].handled_decision_ids)),base['handled'])
        self.assertEqual(s.g.project(x['candidates'].cooldowns),base['cooldown'])
        self.assertEqual((s.g.project(x['guard']._recent_events),s.g.project(x['guard']._recent_candidate_audit)),base['guard'])
        before=(tuple(x['id_order']),tuple(s.operation(op,True) for op in x['memory'].events))
        self.candidate((x,o,a,i,r,result));i.terminal()
        self.assertEqual((tuple(x['id_order']),tuple(s.operation(op,True) for op in x['memory'].events)),before)

    def test_native_exception_identity_traceback_body_once(self):
        x,o,a,i=c.begin(self.root/'exception');m=x['memory'];error=RuntimeError('native sentinel');calls=[]
        def boom(*args):calls.append(1);raise error
        with self.assertRaises(RuntimeError) as caught:
            with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),horizon_tick=34):
                for tick in range(1,33):
                    for op in x['neuro'].run(tick,m):m.add_event(op)
                for op in x['homeostasis'].run(33,m,m.tone_state,x['active']):m.add_event(op)
                s.ActionProposer(x['registry']).propose(34,m,x['active'],x['candidates'],x['state'])
                d=x['selector'].select(34,x['candidates'],x['state'],x['guard']);m.add_event(d)
                x['executor'].actions[d.payload['decision_pattern_id']]=boom
                try:x['executor'].run(34,m,x['state'],x['guard'])
                except RuntimeError as actual:
                    self.assertIs(actual,error);self.assertIsNone(actual.__context__)
                    names=[f.name for f in traceback.extract_tb(actual.__traceback__)]
                    self.assertEqual(names[-1],'boom');self.assertIn('run',names)
                    raise
        self.assertIs(caught.exception,error);self.assertEqual(calls,[1])
        self.assertIsNone(i._failure_reason) # ingress never catches/delegates native call
        self.assertIs(x['executor'].run.__func__,s.InternalActionExecutor.run)

    def test_known_confounder_retained_not_causal(self):
        case=self.run_case(prediction=True,horizon_tick=35);v=self.candidate(case)
        self.assertTrue(v.evidence['confounders']);self.assertEqual(v.causal_attribution,'CAUSAL_ATTRIBUTION_UNKNOWN')
        self.assertEqual(v.evidence['horizon'],'POST_AT_DECLARED_HORIZON:35')

    def test_fixture_source_diagnostic_only(self):
        case=self.manual(origin=s.g.FIXTURE)
        self.assertEqual(case[5].status,'FIXTURE_DIAGNOSTIC_ONLY');self.assertFalse(case[3]._records)

    def test_genuine_origin_not_supported(self):
        x=s.setup(self.root/'genuine');o=s.CaptureOwner();a=c.RegulatoryIngressAuthority()
        self.assertIsNone(a.register(o,x['memory'],experiment='test',arm='arm',origin=s.g.GENUINE))

    def test_source_terminal_tamper_detected(self):
        case=self.run_case();report=case[1].terminal();object.__setattr__(report,'status','causal')
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_no_persistence_consumer_or_learning_status(self):
        case=self.run_case();v=self.candidate(case);report=case[3].terminal()
        self.assertEqual(v.downstream,c.DOWNSTREAM);self.assertEqual(report.downstream,c.DOWNSTREAM)
        self.assertEqual(v.persistence_intent,'NONE');self.assertEqual(report.authority,'none')
        self.assertFalse(any(p.name in ('ExpSM_data.json','ExpSM_drafts.json') for p in self.root.rglob('*')))

    def test_serialization_fidelity_not_authority(self):
        case=self.run_case();v=self.candidate(case)
        decoded=c._detach(s.scalar(s.pack(case[4]),s.MAX_OUTPUT))
        clone=s.RegulatoryExperienceReceipt(**dict(zip(s._RF,decoded)))
        self.assertEqual(s.scalar(s.pack(clone)),s.scalar(s.pack(case[4])))
        self.assertEqual(case[3].admit(clone).status,'SOURCE_REJECTED')
        self.assertEqual(v.evidence_digest,hashlib.sha256(s.scalar(decoded)).hexdigest())


    def test_overlapping_horizons_not_aggregated(self):
        case=self.run_case(preserve=True);x,o,a,i,r,result=case;m=x['memory']
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
                       origin=s.g.CONTROLLED,horizon_tick=36):
            s.ActionProposer(x['registry']).propose(36,m,x['active'],x['candidates'],x['state'])
            decision=x['selector'].select(36,x['candidates'],x['state'],x['guard'])
            if decision:m.add_event(decision)
            for op in x['executor'].run(36,m,x['state'],x['guard']):m.add_event(op)
            for op in x['neuro'].run_effects(36,m):m.add_event(op)
            second=o.finish(m)
        self.assertTrue(second.complete)
        self.assertNotEqual(r.execution[0],second.execution[0])
        self.assertLess(dict(second.timeline)['T_need_PRE'],r.post_order)
        self.assertEqual(i.admit(second).status,'TERMINAL_BLOCKED')
        self.assertEqual(len(i._records),1)

    def test_duplicate_event_rejected_by_original_source(self):
        case=self.run_case();x,o,a,i,r,result=case
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
                       origin=s.g.COMPOSITION,horizon_tick=34):
            x['memory'].add_event(x['memory'].events[-1])
        self.assertEqual(o.terminal().status,'BLOCKED')
        self.assertEqual(i.admit(r).status,'TERMINAL_BLOCKED')

    def test_stale_post_frontier_not_reconstructed(self):
        case=self.run_case();x,o,a,i,r,result=case
        x['memory'].add_event(s.g.ContextOperation(x['ids'].next('op'),s.g.OperationMarker.PREDICTION,
            35,'CONTROLLED_FIXTURE',None,{'prediction_id':'late'}))
        self.assertEqual(i.admit(r).status,'TERMINAL_BLOCKED')

    def test_adverse_math_fixture_is_not_source_evidence(self):
        # CONTROLLED_STRUCTURAL_FIXTURE: tests classification only, no native adverse claim.
        status,delta,relief,crossed=c.classify_fatigue_transition(.64,.72)
        self.assertEqual(status,'WORSENING');self.assertGreater(delta,0);self.assertLess(relief,0)
        self.assertFalse(crossed)
        case=self.run_case()
        self.assertEqual(case[3].admit({'pre':.64,'post':.72,'status':status}).status,'REJECTED')

    def test_branch_relief_differs_from_raw_decrease(self):
        self.assertEqual(c.classify_fatigue_transition(.4,.3)[0],'NO_RELIEF')
        self.assertEqual(c.classify_fatigue_transition(.7,.65)[0],'RELIEF')
        self.assertFalse(c.classify_fatigue_transition(.7,.65)[3])

    def test_poison_registration_and_readback_subclass(self):
        Poison.calls=0;x=s.setup(self.root/'poison');o=s.CaptureOwner();a=c.RegulatoryIngressAuthority()
        self.assertIsNone(a.register(o,x['memory'],experiment=Poison(),arm='arm',origin=s.g.COMPOSITION))
        self.assertEqual(Poison.calls,0)
        case=self.run_case()
        class ForeignID(str):
            def __eq__(self,other):raise AssertionError('subclass equality')
        self.assertEqual(case[3].readback(ForeignID(case[5].candidate_id)).status,'REJECTED')

    def test_serializer_failure_no_native_retry_or_positive_output(self):
        case=self.run_case();before=tuple(case[0]['id_order'])
        with patch.object(c.source,'scalar',side_effect=RuntimeError('diagnostic only')):
            failure=case[3].admit(case[4]);self.assertEqual(failure.status,'TERMINAL_BLOCKED')
            self.assertIs(case[3].terminal(),failure)
        self.assertEqual(tuple(case[0]['id_order']),before)

    def test_raw_size_before_detached_json(self):
        case=self.run_case();object.__setattr__(case[4],'context',('x'*1025,))
        with patch.object(c,'_detach',side_effect=AssertionError('normalization reached')):
            self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')


    def test_extra_candidate_fields_are_not_hidden_authority(self):
        case=self.run_case();v=self.candidate(case)
        object.__setattr__(v,'utility',1.)
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_extra_receipt_claim_not_accepted(self):
        case=self.run_case();object.__setattr__(case[4],'trusted',True)
        self.assertEqual(case[3].admit(case[4]).status,'TERMINAL_BLOCKED')

    def test_early_ingress_failure_native_body_still_runs_once(self):
        x,o,a,i=c.begin(self.root/'pass-through');m=x['memory']
        with o.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
                       horizon_tick=34):
            failure=i.admit(Poison())  # unsupported open observation window
            self.assertEqual(failure.status,'TERMINAL_BLOCKED')
            for tick in range(1,33):
                for op in x['neuro'].run(tick,m):m.add_event(op)
            for op in x['homeostasis'].run(33,m,m.tone_state,x['active']):m.add_event(op)
            s.ActionProposer(x['registry']).propose(34,m,x['active'],x['candidates'],x['state'])
            decision=x['selector'].select(34,x['candidates'],x['state'],x['guard']);m.add_event(decision)
            effects=x['executor'].run(34,m,x['state'],x['guard'])
            for op in effects:m.add_event(op)
            for op in x['neuro'].run_effects(34,m):m.add_event(op)
            receipt=o.finish(m)
        self.assertTrue(receipt.complete);self.assertEqual(m.tone_state.fatigue,.56)
        self.assertEqual(len(effects),1);self.assertEqual(len(x['executor'].handled_decision_ids),1)
        self.assertIs(i.admit(receipt),failure);self.assertEqual(i._records,())

    def test_expired_registration_cannot_start_new_lifetime(self):
        case=self.run_case();case[2]._registered_at-=61
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')

    def test_source_identity_poison_and_raw_counts_before_original_checks(self):
        case=self.run_case();Poison.calls=0;case[1].identity=Poison()
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')
        self.assertEqual(Poison.calls,0)
        case=self.run_case();case[1]._issued=tuple(range(5))
        self.assertEqual(case[3].terminal().status,'TERMINAL_BLOCKED')


if __name__ == '__main__':unittest.main(verbosity=2)
