"""RND-030: native experiments and explicitly labelled contract fixtures.

All writable native stores live in isolated /tmp. Tests call the real comparator
boundary; native controls independently establish valid terminals.
"""
from dataclasses import FrozenInstanceError, fields, replace
import gc
import hashlib
from itertools import permutations
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import weakref

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenarios import native_epistemic_opportunity_comparison as e
n = e.native
CTX = (n.LEFT_CONTEXT, n.CENTER_CONTEXT, ('visual', (1, 3), ((0., 0., 1.),)))
ACT = n.RIGHT_ACTION
EFFECT = ('visual', (1, 3), (-1., 1., 0.))
CLEAR = tuple((k, {'lifecycle':'open','policy':'unknown','guard':'unknown','pending':'clear',
                   'execution':'clear','persistence':'unknown','budget':'available'}[k]) for k in n.CONSTRAINT_KEYS)


def fixture(*, counts=(0, 1, 2), required=2, complete=True, contract=None, constraints=CLEAR,
            tick=0, rows=None):
    """Synthetic support facts, never represented as a native world capture."""
    contract = (1., 1., 1., required) if contract is None else contract
    rows = tuple((f'fixture:{i}:{j}', CTX[i], ACT, EFFECT) for i, count in enumerate(counts)
                 for j in range(count)) if rows is None else rows
    payload = ('/tmp/rnd030-contract-fixture/store', ('fixture', 'session', 'window', ('frame',), tick),
               'fixture-store-bytes', 'fixture-config', contract, rows, complete, constraints, ())
    source = ('CONTRACT_FIXTURE', payload, ())
    ds = tuple(e.declaration(source, f'q{i}', 'SUPPORT_CONFIRMATION', CTX[i], ACT, (EFFECT,))
               for i in range(len(counts)))
    return e.ComparisonInput((source,), ds, fixture=True)


def run(request, trust=None):
    return e.compare(request, request.sources if trust is None else trust)


def inventory():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT / 'Memory').rglob('*') if p.is_file()}


def assert_pre_blocked(test, report, reason):
    test.assertIs(type(report), e.ComparisonReport)
    test.assertEqual((report.status, report.failures), ('COMPARISON_BLOCKED', (reason,)))
    test.assertEqual((report.targets, report.pairs, report.edges, report.canonical_input), ((), (), (), ()))
    test.assertLessEqual(len(e.bounded(e.pack(report), e.MAX_OUTPUT)[0]), e.MAX_OUTPUT)
    with test.assertRaises(FrozenInstanceError): report.status = 'COMPLETE'


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.request = fixture()

    def assertBlocked(self, request, trust=None):
        report = run(request, trust)
        self.assertEqual(report.status, 'COMPARISON_BLOCKED')
        self.assertEqual(report.targets, ())
        self.assertEqual(report.pairs, ())
        return report

    def test_zero_targets(self):
        self.assertEqual(run(e.ComparisonInput()).status, 'NO_TARGETS')

    def test_single_target_has_no_pairs(self):
        r = run(replace(self.request, declarations=self.request.declarations[:1]))
        self.assertEqual((r.status, r.pairs), ('SINGLE_TARGET', ()))

    def test_confirmed_gaps_not_action_cost(self):
        r = run(self.request)
        self.assertEqual(sorted(e.values(t)['gap'] for t in r.targets), [0, 1, 2])
        self.assertTrue(all(e.values(t)['physical_cost'] is None for t in r.targets))
        self.assertEqual(r.origin, 'CONTRACT_FIXTURE')

    def test_ordered_gap_one_two_boundary(self):
        r = run(replace(self.request, declarations=self.request.declarations[:2]))
        self.assertIn(r.pairs[0][2], ('A_DOMINATES_B', 'B_DOMINATES_A'))
        a, b = r.targets
        expected = 'A_DOMINATES_B' if e.values(a)['gap'] < e.values(b)['gap'] else 'B_DOMINATES_A'
        self.assertEqual(r.pairs[0][2], expected)

    def test_equivalent_different_questions(self):
        r = run(fixture(counts=(1, 1)))
        self.assertNotEqual(r.targets[0][0], r.targets[1][0])
        self.assertEqual(r.pairs[0][2], 'EQUIVALENT_WITHIN_SCOPE')

    def test_reflexive_profile(self):
        t = run(self.request).targets[0]
        self.assertEqual(e.relation(t, t)[0], 'EQUIVALENT_WITHIN_SCOPE')

    def test_swapped_orientation(self):
        a, b = run(self.request).targets[:2]
        rel = e.relation(a, b)[0]
        inverse = {'A_DOMINATES_B':'B_DOMINATES_A','B_DOMINATES_A':'A_DOMINATES_B'}
        self.assertEqual(e.relation(b, a)[0], inverse[rel])

    def test_transitivity_fixed_scope(self):
        r = run(self.request)
        a, b, c = sorted(r.targets, key=lambda t: e.values(t)['gap'])
        self.assertEqual([e.relation(x, y)[0] for x, y in ((a,b),(b,c),(a,c))], ['A_DOMINATES_B'] * 3)
        self.assertEqual(len(r.pairs), 3)

    def test_equivalence_class_consistency(self):
        r = run(fixture(counts=(1, 1, 2)))
        same = [t for t in r.targets if e.values(t)['gap'] == 1]
        better = next(t for t in r.targets if e.values(t)['gap'] == 0)
        self.assertEqual(e.relation(*same)[0], 'EQUIVALENT_WITHIN_SCOPE')
        self.assertTrue(all(e.relation(better, t)[0] == 'A_DOMINATES_B' for t in same))

    def test_all_descriptor_permutations_stable_digest(self):
        baseline = run(self.request)
        for ds in permutations(self.request.declarations):
            r = run(replace(self.request, declarations=ds))
            self.assertEqual((r.identity,r.targets,r.pairs,r.edges),
                             (baseline.identity,baseline.targets,baseline.pairs,baseline.edges))

    def test_labels_not_question_identity(self):
        baseline = run(self.request)
        ds = tuple((d[0], 'renamed'+str(i), *d[2:]) for i,d in enumerate(self.request.declarations))
        self.assertEqual(run(replace(self.request,declarations=ds)).identity, baseline.identity)

    def test_duplicate_declarations_deduplicated(self):
        d = self.request.declarations[0]
        r = run(replace(self.request,declarations=(d,(d[0],'other-label',*d[2:]))))
        self.assertEqual((r.status,len(r.targets)), ('SINGLE_TARGET',1))

    def test_conflicting_labels_reject(self):
        ds = self.request.declarations
        self.assertBlocked(replace(self.request,declarations=(ds[0],(ds[1][0],ds[0][1],*ds[1][2:]))))

    def test_digest_collision_checks_canonical_payload(self):
        with patch.object(e, 'digest', return_value='collision'):
            source = self.request.sources[0]
            ds = tuple(e.declaration(source,str(i),'SUPPORT_CONFIRMATION',CTX[i],ACT,(EFFECT,)) for i in range(2))
            r = run(replace(self.request,declarations=ds))
        self.assertEqual(r.status,'COMPARISON_BLOCKED')

    def test_question_kind_distinct_same_pair(self):
        d = self.request.declarations[1]
        other = (d[0],'missing','MISSING_ASSOCIATION',*d[3:7],e.COMPLETIONS['MISSING_ASSOCIATION'])
        r = run(replace(self.request,declarations=(d,other)))
        self.assertEqual(len(r.targets),2)
        self.assertEqual(r.pairs[0][2],'INCOMPARABLE')

    def test_unknown_contract_not_default_two(self):
        r = run(fixture(contract=(), counts=(0,1)))
        self.assertEqual(r.pairs[0][2],'INSUFFICIENT_EVIDENCE')
        self.assertTrue(all(e.values(t)['required'] is None for t in r.targets))

    def test_incomplete_support_not_zero(self):
        r = run(fixture(complete=False,counts=(1,2)))
        self.assertEqual(r.pairs[0][2],'INSUFFICIENT_EVIDENCE')
        self.assertTrue(all(e.values(t)['gap'] is None for t in r.targets))

    def test_different_contracts_not_equivalent(self):
        a,b = fixture(counts=(1,),required=2),fixture(counts=(1,),required=3)
        other=b.declarations[0]
        r=run(e.ComparisonInput(a.sources+b.sources,a.declarations+((other[0],'other',*other[2:]),),fixture=True))
        self.assertEqual(r.pairs[0][2],'INCOMPARABLE')

    def test_unsupported_grouping_reaches_boundary(self):
        s=self.request.sources[0]
        x=list(s[1]); x[4]=(.9,1.,1.,2)
        bad=('CONTRACT_FIXTURE',tuple(x),())
        self.assertBlocked(e.ComparisonInput((bad,),fixture=True))

    def test_contract_substitution(self):
        d=self.request.declarations[0]
        self.assertBlocked(replace(self.request,declarations=((*d[:6],(1.,1.,1.,5),d[7]),)))

    def test_unknown_future_outcomes_preserved(self):
        r=run(self.request)
        self.assertIn('matching_next_observation',r.unknown)
        self.assertIn('physical_cost',r.unknown)
        self.assertTrue(all('support_deficit_only' in p[3] for p in r.pairs))

    def test_feasibility_separate_from_relation(self):
        for key,value in [('lifecycle','stop'),('lifecycle','pause'),('guard','denied'),
                          ('policy','denied'),('pending','unresolved'),('execution','uncertain'),
                          ('persistence','uncertain'),('budget','exhausted')]:
            with self.subTest(key=key,value=value):
                constraints=tuple((k,value if k==key else v) for k,v in CLEAR)
                r=run(fixture(counts=(0,1),constraints=constraints))
                self.assertNotEqual(r.status,'COMPARISON_BLOCKED')
                self.assertIn(r.pairs[0][2],('A_DOMINATES_B','B_DOMINATES_A'))
                self.assertEqual(dict(e.values(r.targets[0])['feasibility'])[key],value)

    def test_repeated_occurrence_deduplicated(self):
        row=('fixture:one',CTX[0],ACT,EFFECT)
        r=run(fixture(counts=(1,),rows=(row,row)))
        self.assertEqual(e.values(r.targets[0])['support'],1)

    def test_changed_repeated_occurrence_blocks(self):
        row=('fixture:one',CTX[0],ACT,EFFECT)
        request=fixture(counts=(1,),rows=(row,))
        source=request.sources[0]; payload=list(source[1])
        payload[5]=(row,(row[0],CTX[1],ACT,EFFECT))
        self.assertBlocked(replace(request,sources=(('CONTRACT_FIXTURE',tuple(payload),()),)))

    def test_similar_effects_independent_occurrences(self):
        r=run(fixture(counts=(2,)))
        self.assertEqual(e.values(r.targets[0])['support'],2)

    def test_potential_and_observed_overlap(self):
        request=fixture(counts=(1,))
        d=request.declarations[0]
        other=(d[0],'missing','MISSING_ASSOCIATION',*d[3:7],e.COMPLETIONS['MISSING_ASSOCIATION'])
        r=run(replace(request,declarations=(d,other)))
        self.assertEqual({edge[1] for edge in r.edges},{'POTENTIAL_OVERLAP','OBSERVED_OVERLAP'})
        self.assertTrue(all(e.values(t)['support']==1 for t in r.targets))
        self.assertEqual(dict(r.usage)['evidence_references'],1)

    def test_structural_dependency_contract(self):
        request=fixture(counts=(1,)); d=request.declarations[0]
        other=(d[0],'missing','MISSING_ASSOCIATION',*d[3:7],e.COMPLETIONS['MISSING_ASSOCIATION'])
        r=run(replace(request,declarations=(d,other),edges=(('q0','KNOWN_STRUCTURAL_DEPENDENCY','missing'),)))
        self.assertIn('KNOWN_STRUCTURAL_DEPENDENCY',[edge[1] for edge in r.edges])
        self.assertFalse(any('schedule' in str(edge) for edge in r.edges))

    def test_conditional_dependency_not_prediction(self):
        request=fixture(counts=(1,)); d=request.declarations[0]
        other=(d[0],'missing','MISSING_ASSOCIATION',*d[3:7],e.COMPLETIONS['MISSING_ASSOCIATION'])
        r=run(replace(request,declarations=(d,other),edges=(('q0','CONDITIONAL_DEPENDENCY','missing'),)))
        self.assertTrue(any('if_new_independent_matching_observation' in edge[3] for edge in r.edges))

    def test_dependency_cycle_rejected(self):
        request=fixture(counts=(1,)); d=request.declarations[0]
        other=(d[0],'missing','MISSING_ASSOCIATION',*d[3:7],e.COMPLETIONS['MISSING_ASSOCIATION'])
        self.assertBlocked(replace(request,declarations=(d,other),edges=(
            ('q0','CONDITIONAL_DEPENDENCY','missing'),('missing','CONDITIONAL_DEPENDENCY','q0'))))

    def test_unobserved_overlap_rejected(self):
        self.assertBlocked(replace(self.request,edges=(('q0','OBSERVED_OVERLAP','q1'),)))

    def test_unsupported_structural_dependency_rejected(self):
        self.assertBlocked(replace(self.request,edges=(('q0','KNOWN_STRUCTURAL_DEPENDENCY','q1'),)))

    def test_stale_cutoffs_block_current(self):
        a,b=fixture(counts=(1,),tick=0),fixture(counts=(1,),tick=1)
        self.assertBlocked(e.ComparisonInput(a.sources+b.sources,a.declarations+b.declarations,fixture=True))
        ta,tb=run(a).targets[0],run(b).targets[0]
        self.assertEqual(ta[0],tb[0]); self.assertNotEqual(ta[1],tb[1])

    def test_untrusted_capture_reject(self):
        self.assertBlocked(self.request,())

    def test_source_permutation_invariance(self):
        a,b=fixture(counts=(1,),required=2),fixture(counts=(1,),required=3)
        d=b.declarations[0]
        request=e.ComparisonInput(a.sources+b.sources,a.declarations+((d[0],'other',*d[2:]),),fixture=True)
        first=run(request)
        second=run(replace(request,sources=tuple(reversed(request.sources))))
        self.assertEqual(first.status,'COMPLETE')
        self.assertEqual((first.identity,first.pairs),(second.identity,second.pairs))

    def test_evidence_reference_budget(self):
        with patch.object(e,'MAX_REFS',1):
            self.assertBlocked(fixture(counts=(2,)))

    def test_cumulative_source_validations_bounded(self):
        request=fixture(counts=(1,1,1))
        with patch.object(e,'decode',wraps=e.decode) as decode:
            result=run(request)
        self.assertEqual(result.status,'COMPLETE')
        self.assertEqual(decode.call_count,1)
        self.assertEqual(dict(result.usage)['source_validations'],1)

    def test_fixture_cannot_be_native(self):
        self.assertBlocked(replace(self.request,fixture=False))

    def test_raw_target_limit_before_dedup(self):
        self.assertBlocked(replace(self.request,declarations=(self.request.declarations[0],)*5))

    def test_source_limit(self):
        self.assertBlocked(replace(self.request,sources=self.request.sources*5))

    def test_edge_limit_before_expansion(self):
        self.assertBlocked(replace(self.request,edges=(('q0','UNKNOWN','q1'),)*13))

    def test_pair_bound_six(self):
        # Fourth distinct information question reuses a pair with a different question kind.
        d=self.request.declarations[0]; extra=(d[0],'extra','MISSING_ASSOCIATION',*d[3:7],e.COMPLETIONS['MISSING_ASSOCIATION'])
        r=run(replace(self.request,declarations=self.request.declarations+(extra,)))
        self.assertEqual(len(r.pairs),6)

    def test_oversized_text(self):
        d=self.request.declarations[0]
        self.assertBlocked(replace(self.request,declarations=((d[0],'x'*131073,*d[2:]),)))

    def test_total_payload_bound(self):
        self.assertBlocked(replace(self.request,edges=(('x'*131072,)*3,)*4))

    def test_depth_bound(self):
        value=()
        for _ in range(40): value=(value,)
        self.assertBlocked(replace(self.request,edges=value))

    def test_node_bound(self):
        self.assertBlocked(replace(self.request,edges=((0,)*120000,)))

    def test_exact_builtin_types(self):
        class Text(str): pass
        for bad in [Text('x'), [], {}, object(), ValueError('secret')]:
            with self.subTest(kind=type(bad).__name__):
                d=self.request.declarations[0]
                self.assertBlocked(replace(self.request,declarations=((d[0],bad,*d[2:]),)))

    def test_nonfinite_and_wide_integer(self):
        for bad in [float('nan'),float('inf'),1<<80]:
            self.assertBlocked(replace(self.request,edges=((bad,),)))

    def test_contract_bool_not_integer(self):
        s=self.request.sources[0]; xp=list(s[1]); xp[4]=(1.,1.,1.,True)
        self.assertBlocked(e.ComparisonInput((('CONTRACT_FIXTURE',tuple(xp),()),),fixture=True))

    def test_immutable_report(self):
        r=run(self.request)
        with self.assertRaises(FrozenInstanceError): r.status='COMPLETE'
        e.bounded(e.pack(r),e.MAX_OUTPUT)
        self.assertTrue(all(type(t) is tuple for t in r.targets))

    def test_result_overflow_blocks(self):
        with patch.object(e,'MAX_OUTPUT',100):
            # The bounded terminal failure template needs its own fixed reserve.
            r=run(self.request)
        self.assertEqual(r.status,'COMPARISON_BLOCKED')

    def test_unexpected_diagnostic_exception_not_retained(self):
        payload=type('Box',(),{})(); ref=weakref.ref(payload)
        error=RuntimeError('private text must not enter report'); error.payload=payload
        with patch.object(e,'_compare',side_effect=error): r=run(self.request)
        self.assertEqual(r.failures,('diagnostic_exception',))
        self.assertNotIn('private',str(r))
        del error,payload
        gc.collect()
        self.assertIsNone(ref())

    def test_report_constructor_failure_uses_reserved_terminal(self):
        with patch.object(e,'ComparisonReport',side_effect=RuntimeError('report-construction')):
            result=run(self.request)
        self.assertEqual(result.status,'COMPARISON_BLOCKED')
        self.assertEqual(result.failures,('diagnostic_exception',))

    def test_canonicalizer_failure_uses_reserved_terminal(self):
        with patch.object(e,'bounded',side_effect=RuntimeError('serialization')):
            result=run(self.request)
        self.assertEqual(result.status,'COMPARISON_BLOCKED')
        self.assertEqual(result.targets,())

    def test_disjoint_effect_predicates_no_potential_overlap(self):
        other=('visual',(1,3),(1.,-1.,0.))
        rows=(('first',CTX[0],ACT,EFFECT),('second',CTX[0],ACT,other))
        request=fixture(counts=(1,),rows=rows)
        source=request.sources[0]
        d=e.declaration(source,'other','SUPPORT_CONFIRMATION',CTX[0],ACT,(other,))
        result=run(replace(request,declarations=request.declarations+(d,)))
        self.assertEqual(result.status,'COMPLETE')
        self.assertEqual(result.edges,())

    def test_direct_pair_rejects_different_cutoff(self):
        a=run(fixture(counts=(1,),tick=0)).targets[0]
        b=run(fixture(counts=(1,),tick=1)).targets[0]
        self.assertEqual(e.relation(a,b)[0],'COMPARISON_BLOCKED')

    def test_cumulative_graph_edge_overflow(self):
        request=fixture(counts=(1,)); source=request.sources[0]
        ds=(e.declaration(source,'s','SUPPORT_CONFIRMATION',CTX[0],ACT,(EFFECT,)),
            e.declaration(source,'m','MISSING_ASSOCIATION',CTX[0],ACT,(EFFECT,)),
            e.declaration(source,'broad','MISSING_ASSOCIATION',CTX[0],ACT),
            e.declaration(source,'d','DISAGREEMENT_VERIFICATION',CTX[0],ACT,
                          (EFFECT,('visual',(1,3),(1.,-1.,0.)))))
        edges=tuple((a[1],'UNKNOWN',b[1]) for a in ds for b in ds if a is not b)
        self.assertEqual(len(edges),12)
        self.assertBlocked(replace(request,declarations=ds,edges=edges))


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.memory=inventory(); cls.temp=tempfile.TemporaryDirectory(prefix='rnd030-native-tests-')
        cls.root=Path(cls.temp.name)
        cls.pair=n.native.acquire_pair(cls.root/'training')
        cls.control=n.trajectory(cls.root/'S0',cls.pair,observed=False)
        cls.observer=e.ComparisonOwner()
        with e.instrument(cls.observer):
            cls.measured=n.trajectory(cls.root/'S1',cls.pair,observed=True)
        cls.x,cls.y=cls.measured['inputs'][-1],cls.measured['results'][-1]
        cls.source=e.native_source(cls.x,cls.y)
        cls.request=e.ComparisonInput((cls.source,),e.declarations(cls.source))
        cls.recovery=[]
        for name,cmds in [('R2',(n.native.RIGHT,)),('R3',(n.native.RIGHT,n.native.LEFT,n.native.RIGHT))]:
            owner=e.ComparisonOwner()
            with e.instrument(owner): result=n.recovery_case(cls.root/name,cls.measured['store_bytes'],commands=cmds)
            cls.recovery.append((result,owner.reports[0]))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
        if inventory()!=cls.memory: raise AssertionError('Production Memory changed')

    def assertBlocked(self,request,trust=None):
        r=run(request,trust)
        self.assertEqual(r.status,'COMPARISON_BLOCKED')
        return r

    def test_native_terminal_validity_independent_of_parity(self):
        self.assertTrue(self.control['valid']); self.assertTrue(self.measured['valid'])
        self.assertEqual(self.control['terminal'],'no_selection')
        self.assertEqual([r[12] for r in self.measured['semantic']],['hit','miss','miss','hit',None])

    def test_native_full_semantic_id_resource_parity(self):
        self.assertEqual(self.control['semantic'],self.measured['semantic'])
        # Actual receipt UUIDs differ across independent native arms; authoritative
        # record cores/metrics and receipt semantics must match, not event identities.
        self.assertEqual(n._records(self.control['store_bytes'].decode()),
                         n._records(self.measured['store_bytes'].decode()))
        for a,b in zip(self.control['semantic'],self.measured['semantic']):
            self.assertEqual(a[-1],b[-1]); self.assertEqual(a[17],b[17])

    def test_native_single_target(self):
        r=run(self.request)
        self.assertEqual((r.status,r.pairs),('SINGLE_TARGET',()))

    def test_native_grounded_multiple_targets_no_future(self):
        old=n.input_digest(self.x)
        ds=e.declarations(self.source,multiple=True)
        r=run(replace(self.request,declarations=ds))
        self.assertEqual(len(r.targets),2)
        self.assertEqual({t[2][2] for t in r.targets},{n.LEFT_ACTION,n.RIGHT_ACTION})
        self.assertEqual(r.pairs[0][2],'INSUFFICIENT_EVIDENCE')
        self.assertEqual(old,n.input_digest(self.x))
        self.assertTrue(all(not t[2][4] for t in r.targets))

    def test_native_pre_contract_absent(self):
        self.assertEqual(self.x.grouping_policy,())
        r=run(replace(self.request,declarations=e.declarations(self.source,multiple=True)))
        self.assertTrue(all(e.values(t)['required'] is None for t in r.targets))

    def test_native_no_repeated_activation_selection_or_acquisition(self):
        from clc.action.decision_selector import DecisionSelector
        from clc.expsm.expsm_activation_module import ExpSMActivationModule
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        with (patch.object(DecisionSelector,'select_native',side_effect=AssertionError('selector')),
             patch.object(ExpSMActivationModule,'activate_native',side_effect=AssertionError('activation')),
             patch.object(BoundedNativeAcquisition,'admit',side_effect=AssertionError('admit')),
             patch.object(BoundedNativeAcquisition,'seal',side_effect=AssertionError('seal')),
             patch.object(BoundedNativeAcquisition,'prepare',side_effect=AssertionError('prepare'))):
            self.assertEqual(run(self.request).status,'SINGLE_TARGET')

    def test_native_source_integrity_flag_manipulation(self):
        bad=replace(self.y,reason='forged',integrity_verified=True)
        s=('NATIVE_CAPTURE',e.pack(self.x),e.pack(bad))
        d=(e.source_id(s),*self.request.declarations[0][1:])
        self.assertBlocked(e.ComparisonInput((s,),(d,)))

    def test_native_original_capture_binding(self):
        bad=replace(self.x,identity='foreign-but-self-consistent')
        s=e.native_source(bad,n.assess(bad))
        self.assertBlocked(e.ComparisonInput((s,),e.declarations(s)),(self.source,))

    def test_native_incomplete_snapshot(self):
        x=replace(self.x,complete=False)
        s=('NATIVE_CAPTURE',e.pack(x),e.pack(replace(self.y,integrity_verified=True)))
        self.assertBlocked(e.ComparisonInput((s,)))

    def test_native_stale_store_config(self):
        for key in ['store_fingerprint','configuration_fingerprint']:
            x=replace(self.x,**{key:'stale'})
            s=('NATIVE_CAPTURE',e.pack(x),e.pack(self.y))
            self.assertBlocked(e.ComparisonInput((s,)))

    def test_native_future_provenance(self):
        xp=list(e.pack(self.x))
        xp[[f.name for f in fields(self.x)].index('assessment_tick')]=-1
        s=('NATIVE_CAPTURE',tuple(xp),e.pack(self.y))
        self.assertBlocked(e.ComparisonInput((s,)))

    def test_native_arbitrary_hypothesis_rejected(self):
        d=self.request.declarations[0]
        self.assertBlocked(replace(self.request,declarations=((*d[:5],(EFFECT,),*d[6:]),)))

    def test_native_actual_guard_pending_and_uncertain_constraints(self):
        from clc.runtime.native_bounded_delivery import NativeDeliverySession
        for case in ('denied','pending','uncertain'):
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix='rnd030-constraints-') as directory:
                root=Path(directory); path=root/'store.json'; path.write_bytes(self.pair.store_bytes)
                session=n.native.make_episode(root,path,column=1,mode='passive' if case=='denied' else 'active')
                if case=='pending': session=NativeDeliverySession(session.components,max_ticks=1)
                diagnostic=n.DiagnosticOwner(session,experiment=case,probes=n.DEFAULT_PROBES)
                original=session.components.world.apply_actuator_signal
                def uncertain(signal):
                    original(signal)
                    raise RuntimeError('actual apply then uncertainty')
                if case=='uncertain':
                    with patch.object(session.components.world,'apply_actuator_signal',uncertain),diagnostic.observe():
                        session.run()
                else:
                    with diagnostic.observe(): session.run()
                x=n.terminal_snapshot(diagnostic.inputs[0],session)
                y=n.assess(x); self.assertTrue(y.integrity_verified)
                s=e.native_source(x,y)
                report=run(e.ComparisonInput((s,),e.declarations(s)))
                self.assertEqual(report.status,'SINGLE_TARGET')
                constraints=dict(e.values(report.targets[0])['feasibility'])
                key,value={'denied':('guard','denied'),'pending':('pending','unresolved'),
                           'uncertain':('execution','uncertain')}[case]
                self.assertEqual(constraints[key],value)
                self.assertEqual(report.pairs,())

    def test_native_missing_versus_genuine_disagreement(self):
        with tempfile.TemporaryDirectory(prefix='rnd030-miss-') as directory:
            root=Path(directory); path=root/'store.json'; path.write_bytes(self.pair.store_bytes)
            session=n.native.make_episode(root,path,column=0)
            owner=n.native.NativeShadowEpisode(session,root=root,acquired_records=self.pair.records,
                        column=0,experiment=str(n.native.uuid4()),arm='MIXED',ordinal=1)
            diagnostic=n.DiagnosticOwner(session,experiment='miss',probes=n.DEFAULT_PROBES)
            with diagnostic.observe(): owner.observe()
            self.assertEqual(owner.evaluation.status.value,'miss')
            x=n.terminal_snapshot(diagnostic.inputs[0],session,owner)
            s=e.native_source(x,n.assess(x))
            ds=(e.declaration(s,'coverage','MISSING_ASSOCIATION',n.LEFT_CONTEXT,n.RIGHT_ACTION),
                e.declaration(s,'disagreement','DISAGREEMENT_VERIFICATION',n.LEFT_CONTEXT,n.RIGHT_ACTION))
            report=run(e.ComparisonInput((s,),ds))
            self.assertEqual(report.pairs[0][2],'INCOMPARABLE')
            self.assertTrue(all(e.values(t)['disagreement'] for t in report.targets))

    def test_native_resource_ceiling_from_verified_lineage(self):
        result,_=self.recovery[0]
        s=e.native_source(result['post_input'],result['post'])
        report=run(e.ComparisonInput((s,),e.declarations(s)))
        ceiling=e.values(report.targets[0])['resource_ceiling']
        self.assertEqual(ceiling[1:],(1,1,2))

    def test_native_support_threshold_not_missing_association_resolution(self):
        result,pre=self.recovery[1]
        a=e.native_source(result['pre_input'],result['pre'])
        b=e.native_source(result['post_input'],result['post'])
        outcome=e.post_evaluation(a,pre,b)
        row=outcome[2][0]
        self.assertEqual(row[3],('SUPPORT_THRESHOLD','OBSERVED'))
        self.assertEqual(row[4],('QUESTION_COMPLETION','UNRESOLVED'))

    def test_report_provenance_has_actual_context_and_parent_scope(self):
        result,_=self.recovery[0]
        s=e.native_source(result['post_input'],result['post'])
        report=run(e.ComparisonInput((s,),e.declarations(s)))
        provenance=dict(report.sources[0][3])
        self.assertEqual(provenance['actual_context'],result['post_input'].observation_context)
        self.assertEqual(provenance['selection_scope'],result['pre_input'].scope)
        self.assertTrue(provenance['lineage'])

    def test_native_r2_support_one_gap_one(self):
        r,_=self.recovery[0]
        self.assertEqual([g[3:6] for g in r['post'].support],[(1,2,1)])
        self.assertIsNone(r['create'])
        s=e.native_source(r['post_input'],r['post'])
        report=run(e.ComparisonInput((s,),e.declarations(s)))
        self.assertEqual(e.values(report.targets[0])['gap'],1)
        self.assertEqual(report.status,'SINGLE_TARGET')

    def test_native_r3_two_groups_one_snapshot(self):
        r,_=self.recovery[1]; s=e.native_source(r['post_input'],r['post'])
        ds=tuple(e.declaration(s,str(i),'SUPPORT_CONFIRMATION',g[0],g[1],(g[2],)) for i,g in enumerate(r['post'].support))
        report=run(e.ComparisonInput((s,),ds))
        self.assertEqual(sorted(e.values(t)['gap'] for t in report.targets),[0,1])
        self.assertIn(report.pairs[0][2],('A_DOMINATES_B','B_DOMINATES_A'))
        self.assertEqual(report.origin,'NATIVE_CAPTURE')

    def test_native_cross_arm_current_dominance_blocked(self):
        sources=tuple(e.native_source(r['post_input'],r['post']) for r,_ in self.recovery)
        ds=tuple(d for s in sources for d in e.declarations(s))
        self.assertBlocked(e.ComparisonInput(sources,ds))

    def test_native_pre_post_evaluation_frozen_pre(self):
        for r,pre in self.recovery:
            old=e.pack(pre)
            s=e.native_source(r['pre_input'],r['pre']); t=e.native_source(r['post_input'],r['post'])
            outcome=e.post_evaluation(s,pre,t)
            self.assertEqual(e.pack(pre),old)
            self.assertEqual(outcome[2][0][1],r['supports'][0])
            self.assertEqual(outcome[0],pre.identity)

    def test_native_historical_lineage_no_current_order(self):
        r,_=self.recovery[0]
        sources=(e.native_source(r['pre_input'],r['pre']),e.native_source(r['post_input'],r['post']))
        ds=tuple(d for s in sources for d in e.declarations(s))
        report=run(e.ComparisonInput(sources,ds,mode='HISTORICAL'))
        self.assertEqual(report.pairs[0][2],'INCOMPARABLE')
        self.assertNotEqual(report.targets[0][1],report.targets[1][1])

    def test_native_cross_arm_historical_rejected(self):
        a,b=self.recovery[0][0],self.recovery[1][0]
        sources=(e.native_source(a['pre_input'],a['pre']),e.native_source(b['post_input'],b['post']))
        self.assertBlocked(e.ComparisonInput(sources,mode='HISTORICAL'))

    def test_native_post_cannot_be_relabelled_pre(self):
        r,report=self.recovery[0]
        s=e.native_source(r['post_input'],r['post'])
        with self.assertRaises(e.Invalid): e.post_evaluation(s,report,s)

    def test_native_tampered_pre_report_rejected(self):
        r,report=self.recovery[0]
        a=e.native_source(r['pre_input'],r['pre']); b=e.native_source(r['post_input'],r['post'])
        assert_pre_blocked(self, e.post_evaluation(a,replace(report,identity='fake'),b), 'pre_report_binding')

    def test_native_genuine_shared_occurrence(self):
        r,_=self.recovery[0]; s=e.native_source(r['post_input'],r['post'])
        group=r['post'].support[0]
        a=e.declaration(s,'support','SUPPORT_CONFIRMATION',group[0],group[1],(group[2],))
        b=e.declaration(s,'missing','MISSING_ASSOCIATION',group[0],group[1],(group[2],))
        report=run(e.ComparisonInput((s,),(a,b)))
        observed=[edge for edge in report.edges if edge[1]=='OBSERVED_OVERLAP']
        self.assertEqual(len(observed),1); self.assertEqual(len(observed[0][3]),1)
        self.assertEqual(dict(report.usage)['evidence_references'],1)

    def test_diagnostic_exception_production_parity(self):
        with tempfile.TemporaryDirectory(prefix='rnd030-fault-') as directory:
            owner=e.ComparisonOwner()
            with patch.object(e,'_compare',side_effect=RuntimeError('diagnostic-only')),e.instrument(owner):
                measured=n.trajectory(Path(directory)/'run',self.pair,observed=True)
            self.assertTrue(measured['valid'])
            self.assertEqual(measured['semantic'],self.control['semantic'])
            self.assertEqual(owner.terminal().status,'COMPARISON_BLOCKED')
            self.assertEqual(owner.terminal().failures,('diagnostic_exception',))
            self.assertEqual(owner.reports,())

    def test_first_failure_identity_and_bounded_events(self):
        owner=e.ComparisonOwner()
        with patch.object(e,'compare',return_value=e.blocked('first')):
            first=owner.observe(self.x,self.y)
        self.assertIs(owner.observe(self.x,self.y),first)
        self.assertIs(owner.terminal(),first)
        fresh=e.ComparisonOwner()
        with patch.object(e,'MAX_EVENTS',1):
            fresh.observe(self.x,self.y); last=fresh.observe(self.x,self.y)
        self.assertEqual(last.status,'COMPARISON_BLOCKED')
        self.assertEqual(len(fresh.reports),1)

    def test_primary_native_exception_identity(self):
        with tempfile.TemporaryDirectory(prefix='rnd030-native-error-') as directory:
            root=Path(directory); path=root/'store.json'; path.write_bytes(self.pair.store_bytes)
            session=n.native.make_episode(root,path,column=1)
            owner=e.ComparisonOwner(); error=RuntimeError('native-primary')
            with e.instrument(owner): diagnostic=n.DiagnosticOwner(session,experiment='native-failure')
            with patch.object(session.components.selector,'select_native',side_effect=error):
                with self.assertRaises(RuntimeError) as caught,diagnostic.observe(): session.run()
            self.assertIs(caught.exception,error)

    def test_scalar_owner_and_world_gc_release(self):
        with tempfile.TemporaryDirectory(prefix='rnd030-gc-') as directory:
            root=Path(directory); path=root/'store.json'; path.write_bytes(self.pair.store_bytes)
            s=n.native.make_episode(root,path,column=1)
            sr,wr=weakref.ref(s),weakref.ref(s.components.world)
            owner=e.ComparisonOwner()
            with e.instrument(owner): diagnostic=n.DiagnosticOwner(s,experiment='gc')
            with diagnostic.observe(): s.run()
            self.assertEqual(owner.terminal().status,'NO_TARGETS')
            del diagnostic,s
            gc.collect()
            self.assertIsNone(sr()); self.assertIsNone(wr())
            e.bounded(e.pack(owner.terminal()),e.MAX_OUTPUT)

    def test_zero_extra_execution_authority(self):
        from scenarios import bounded_epistemic_recovery as recovery
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        with (patch.object(recovery.ExperimentalAuthority,'issue',side_effect=AssertionError('permit')),
             patch.object(recovery.RecoverySession,'run',side_effect=AssertionError('recovery')),
             patch.object(NFPExpSMCreateWriter,'create',side_effect=AssertionError('create'))):
            self.assertEqual(run(self.request).status,'SINGLE_TARGET')

    def test_two_invalid_equal_trajectories_not_parity(self):
        with tempfile.TemporaryDirectory(prefix='rnd030-invalid-') as directory:
            with patch.object(n.native.NativeShadowEpisode,'observe',return_value=None):
                with self.assertRaisesRegex(ValueError,'invalid_trajectory_terminal'):
                    n.trajectory(Path(directory)/'invalid',self.pair,observed=False,episodes=1)

    def test_pre_comparison_exists_before_external_permit_issue(self):
        from scenarios import bounded_epistemic_recovery as recovery
        original=recovery.ExperimentalAuthority.issue
        observer=e.ComparisonOwner(); captured=[]
        def issue(authority,*args,**kwargs):
            self.assertTrue(observer.reports)
            captured.append(observer.reports[0])
            return original(authority,*args,**kwargs)
        with tempfile.TemporaryDirectory(prefix='rnd030-pre-before-issue-') as directory:
            with e.instrument(observer),patch.object(recovery.ExperimentalAuthority,'issue',issue):
                result=n.recovery_case(Path(directory)/'run',self.measured['store_bytes'],commands=(n.native.RIGHT,))
        self.assertIs(captured[0],observer.reports[0])
        self.assertEqual(captured[0].status,'SINGLE_TARGET')
        self.assertEqual(result['supports'],(1,))

    def test_diagnostic_measurements_bounded_separate_from_semantics(self):
        self.assertEqual(len(self.observer.elapsed_ns),len(self.observer.reports))
        self.assertTrue(all(type(v) is int and v>=0 for v in self.observer.elapsed_ns))
        self.assertLessEqual(len(self.observer.elapsed_ns),e.MAX_EVENTS)


class IdentityGraphCorrectionTests(unittest.TestCase):
    """D regressions: genuine native packets; fixed contract fixtures are labelled."""
    @classmethod
    def setUpClass(cls):
        NativeTests.setUpClass.__func__(cls)
        class GraphCapture(e.ComparisonOwner):
            def __init__(self):
                super().__init__()
                self.source = None
                self.requests = ()
                self.captured = ()
            def observe(self, x, y, **kwargs):
                result = super().observe(x, y, **kwargs)
                if self.source is None:
                    self.source = e.native_source(x, y)
                    ds = e.declarations(self.source, multiple=True)
                    original = ds[0]
                    integer = (original[0], 'integer-alias', original[2],
                        (original[3][0], original[3][1], tuple(tuple(int(v) for v in f) for f in original[3][2])),
                        (original[4][0], original[4][1], tuple(int(v) for v in original[4][2])), *original[5:])
                    zero = (original[0], 'zero-alias', *original[2:4],
                        (original[4][0], original[4][1], tuple(-0.0 if v == 0 else v for v in original[4][2])),
                        *original[5:])
                    plain = ((ds[0][1], 'UNKNOWN', ds[1][1]),)
                    requests = (e.ComparisonInput((self.source,), ds),
                        e.ComparisonInput((self.source,), ds, plain),
                        e.ComparisonInput((self.source,), ds + (integer,),
                                          ((integer[1], 'UNKNOWN', ds[1][1]),)),
                        e.ComparisonInput((self.source,), ds + (zero,),
                                          ((zero[1], 'UNKNOWN', ds[1][1]),)),
                        e.ComparisonInput((self.source,), ds,
                                          plain + ((ds[1][1], 'UNKNOWN', ds[0][1]),)))
                    self.requests = requests
                    self.captured = tuple(e.compare(q, (self.source,)) for q in requests)
                return result
        cls.graph_owner = GraphCapture()
        from scenarios import bounded_epistemic_recovery as recovery
        original_issue = recovery.ExperimentalAuthority.issue
        cls.before_issue = []
        def issue(authority, *args, **kwargs):
            cls.before_issue.append(tuple(cls.graph_owner.captured))
            return original_issue(authority, *args, **kwargs)
        with e.instrument(cls.graph_owner), patch.object(recovery.ExperimentalAuthority, 'issue', issue):
            cls.graph_arm = n.recovery_case(cls.root / 'graph-R2', cls.measured['store_bytes'],
                                           commands=(n.native.RIGHT,))
        cls.graph_post = e.native_source(cls.graph_arm['post_input'], cls.graph_arm['post'])

    @classmethod
    def tearDownClass(cls):
        NativeTests.tearDownClass.__func__(cls)

    def native_compare(self, ds):
        return e.compare(e.ComparisonInput((self.source,), ds), (self.source,))

    def evaluate(self, report=None, post=None):
        return e.post_evaluation(self.graph_owner.source,
            self.graph_owner.captured[1] if report is None else report,
            self.graph_post if post is None else post)

    def test_i1_genuine_pre_integer_context_alias(self):
        d = e.declarations(self.source)[0]
        ctx = (d[3][0], d[3][1], tuple(tuple(int(v) for v in frame) for frame in d[3][2]))
        alias = (d[0], 'integer-context', d[2], ctx, *d[4:])
        report = self.native_compare((d, alias))
        self.assertEqual((report.status, len(report.targets), report.pairs), ('SINGLE_TARGET', 1, ()))
        self.assertEqual(report.identity, self.native_compare((d,)).identity)

    def test_i2_genuine_pre_signed_zero_action_alias(self):
        d = e.declarations(self.source)[0]
        act = (d[4][0], d[4][1], tuple(-0.0 if v == 0 else v for v in d[4][2]))
        alias = (d[0], 'signed-zero', *d[2:4], act, *d[5:])
        report = self.native_compare((d, alias))
        self.assertEqual((len(report.targets), report.pairs), (1, ()))
        self.assertEqual(report.identity, self.native_compare((d,)).identity)

    def test_i3_genuine_r2_effect_alias_no_extra_question(self):
        arm, _ = self.recovery[0]
        source = e.native_source(arm['post_input'], arm['post'])
        d = e.declarations(source)[0]
        h = d[5][0]
        integer = (h[0], h[1], tuple(int(v) for v in h[2]))
        alias = (d[0], 'integer-effect', *d[2:5], (integer,), *d[6:])
        report = e.compare(e.ComparisonInput((source,), (d, alias)), (source,))
        self.assertEqual((len(report.targets), report.pairs), (1, ()))
        self.assertEqual(e.values(report.targets[0])['support'], 1)
        self.assertEqual(dict(report.usage)['evidence_references'], 1)

    def test_i4_native_distinct_candidates_preserved(self):
        ds = e.declarations(self.source, multiple=True)
        report = self.native_compare(ds)
        self.assertEqual(len(report.targets), 2)
        self.assertEqual({t[2][2] for t in report.targets}, {n.LEFT_ACTION, n.RIGHT_ACTION})
        self.assertEqual(report.pairs[0][2], 'INSUFFICIENT_EVIDENCE')

    def test_i4_distinct_effect_precision_not_rounded(self):
        request = fixture(counts=(1,))
        source = request.sources[0]
        close = (EFFECT[0], EFFECT[1], (-1., 1., 1e-30))
        d = e.declaration(source, 'distinct', 'SUPPORT_CONFIRMATION', CTX[0], ACT, (close,))
        report = run(replace(request, declarations=request.declarations + (d,)))
        self.assertEqual(len(report.targets), 2)
        self.assertEqual(sorted(e.values(t)['support'] for t in report.targets), [0, 1])

    def test_i5_kinds_remain_distinct_with_effect_alias(self):
        arm, _ = self.recovery[0]
        source = e.native_source(arm['post_input'], arm['post']); d = e.declarations(source)[0]
        h = d[5][0]; alias_h = (h[0], h[1], tuple(int(v) for v in h[2]))
        missing = e.declaration(source, 'missing', 'MISSING_ASSOCIATION', d[3], d[4], (alias_h,))
        report = e.compare(e.ComparisonInput((source,), (d, missing)), (source,))
        self.assertEqual(len(report.targets), 2)
        self.assertEqual(report.pairs[0][2], 'INCOMPARABLE')

    def test_i6_snapshot_cutoff_remains_distinct(self):
        a = run(fixture(counts=(1,), tick=0)).targets[0]
        b = run(fixture(counts=(1,), tick=1)).targets[0]
        self.assertEqual(a[0], b[0]); self.assertNotEqual(a[1], b[1])

    def test_i7_conflicting_alias_source_binding_rejected(self):
        d = e.declarations(self.source)[0]
        alias = ('foreign-source', 'alias', *d[2:])
        report = self.native_compare((d, alias))
        self.assertEqual((report.status, report.targets), ('COMPARISON_BLOCKED', ()))

    def test_i8_all_alias_permutations_same_semantic_digest(self):
        d = e.declarations(self.source)[0]
        act = (d[4][0], d[4][1], tuple(int(v) for v in d[4][2]))
        alias = (d[0], 'alias', *d[2:4], act, *d[5:])
        baseline = self.native_compare((d,))
        for ds in ((alias,), (d, alias), (alias, d)):
            report = self.native_compare(ds)
            self.assertEqual((report.identity, report.targets, report.pairs, report.edges),
                             (baseline.identity, baseline.targets, baseline.pairs, baseline.edges))

    def test_i9_collision_still_checks_distinct_canonical_payload(self):
        with patch.object(e, 'digest', return_value='collision'):
            source = self.source
            ds = tuple(e.declaration(source, str(i), 'MISSING_ASSOCIATION', self.x.current_context, act)
                       for i, act in enumerate((n.RIGHT_ACTION, n.LEFT_ACTION)))
            report = e.compare(e.ComparisonInput((source,), ds), (source,))
        self.assertEqual(report.status, 'COMPARISON_BLOCKED')

    def test_i10_raw_source_packet_not_canonicalized_in_place(self):
        original = e.pack(self.x), e.pack(self.y), self.source
        ds = e.declarations(self.source, multiple=True)
        self.native_compare(ds)
        self.assertEqual((e.pack(self.x), e.pack(self.y), self.source), original)
        self.assertTrue(all(type(v) is float for t in self.native_compare(ds).targets for v in t[2][2][2]))

    def test_i9_question_collision_across_snapshots_fails_closed(self):
        a, b = fixture(counts=(1,), required=2), fixture(counts=(1,), required=3)
        second = b.declarations[0]
        request = e.ComparisonInput(a.sources + b.sources,
            a.declarations + ((second[0], 'other', *second[2:]),), fixture=True)
        original = e.digest
        def collision(value):
            if len(value) == 8 and value[3] == 'SUPPORT_CONFIRMATION':
                return 'question-collision'
            return original(value)
        with patch.object(e, 'digest', collision): report = run(request)
        self.assertEqual(report.status, 'COMPARISON_BLOCKED')

    def test_i9_snapshot_collision_across_questions_fails_closed(self):
        request = fixture(counts=(1, 1))
        original = e.digest
        def collision(value):
            if len(value) == 8 and value[3] == 'fixture-store-bytes':
                return 'snapshot-collision'
            return original(value)
        with patch.object(e, 'digest', collision): report = run(request)
        self.assertEqual(report.status, 'COMPARISON_BLOCKED')

    def test_i_numeric_bool_nonfinite_subclass_rejected(self):
        class Numeric(float): pass
        d = e.declarations(self.source)[0]
        for bad in (True, float('nan'), float('inf'), Numeric(0.0)):
            with self.subTest(kind=type(bad).__name__):
                act = ('action', (2,), (bad, 1.))
                report = self.native_compare(((d[0], 'bad', *d[2:4], act, *d[5:]),))
                self.assertEqual(report.status, 'COMPARISON_BLOCKED')

    def test_i_incompatible_shapes_modalities_not_aliased(self):
        d = e.declarations(self.source)[0]
        for ctx in (('visual', (1, 2), ((1., 0., 0.),)),
                    ('audio', d[3][1], d[3][2]), ('visual', (True, 3), d[3][2])):
            report = self.native_compare(((d[0], 'bad', d[2], ctx, *d[4:]),))
            self.assertEqual(report.status, 'COMPARISON_BLOCKED')

    def test_g1_genuine_pre_unknown_graph_post_accepted(self):
        report = self.graph_owner.captured[1]
        self.assertEqual(report.status, 'COMPLETE')
        self.assertTrue(self.before_issue and self.before_issue[0][1] is report)
        self.assertEqual([row[1] for row in report.edges], ['UNKNOWN'])
        outcome = self.evaluate(report)
        self.assertEqual(outcome[0], report.identity)
        self.assertEqual(sum(row[1] for row in outcome[2]), 1)

    def test_g2_empty_graph_same_targets_post_accepted(self):
        report = self.graph_owner.captured[0]
        self.assertEqual((len(report.targets), report.edges), (2, ()))
        self.assertEqual(sum(row[1] for row in self.evaluate(report)[2]), 1)

    def test_g3_mutated_edge_type_rejected(self):
        report = self.graph_owner.captured[1]; edge = report.edges[0]
        changed = (edge[0], 'POTENTIAL_OVERLAP', edge[2], edge[3])
        assert_pre_blocked(self, self.evaluate(replace(report, edges=(changed,))), 'pre_report_binding')

    def test_g4_mutated_endpoint_rejected(self):
        report = self.graph_owner.captured[1]; edge = report.edges[0]
        changed = (edge[2], edge[1], edge[2], edge[3])
        assert_pre_blocked(self, self.evaluate(replace(report, edges=(changed,))), 'pre_report_binding')

    def test_g5_removed_or_added_edges_rejected(self):
        report = self.graph_owner.captured[1]; edge = report.edges[0]
        for graph in ((), report.edges + ((edge[2], edge[1], edge[0], edge[3]),)):
            assert_pre_blocked(self, self.evaluate(replace(report, edges=graph)), 'pre_report_binding')

    def test_g6_raw_edge_order_permutation_has_same_binding(self):
        request = self.graph_owner.requests[4]
        a = self.graph_owner.captured[4]
        b = e.compare(replace(request, edges=tuple(reversed(request.edges))), request.sources)
        self.assertEqual((a.identity, a.edges, a.canonical_input), (b.identity, b.edges, b.canonical_input))
        self.assertEqual(self.evaluate(a), self.evaluate(b))

    def test_g7_graph_does_not_authorize_cross_arm_lineage(self):
        arm, _ = self.recovery[1]
        foreign = e.native_source(arm['post_input'], arm['post'])
        with self.assertRaises(n.DiagnosticInvalid): self.evaluate(post=foreign)

    def test_g8_graph_does_not_allow_future_pre_observation(self):
        x, y = e.decode(self.graph_owner.source)
        xp = list(e.pack(x)); xp[[f.name for f in fields(x)].index('assessment_tick')] = -1
        bad = ('NATIVE_CAPTURE', tuple(xp), e.pack(y))
        with self.assertRaises((e.Invalid, n.DiagnosticInvalid)):
            e.post_evaluation(bad, self.graph_owner.captured[1], self.graph_post)

    def test_g9_alias_collapsed_prerequisite_cycle_rejected(self):
        request = fixture(counts=(1,)); d = request.declarations[0]
        h = d[5][0]; integer = (h[0], h[1], tuple(int(v) for v in h[2]))
        alias = (d[0], 'alias', *d[2:5], (integer,), *d[6:])
        report = run(replace(request, declarations=(d, alias),
                             edges=((d[1], 'CONDITIONAL_DEPENDENCY', alias[1]),)))
        self.assertEqual(report.status, 'COMPARISON_BLOCKED')

    def test_g10_graph_does_not_increment_support(self):
        self.assertEqual([g[3:6] for g in self.graph_arm['post'].support], [(1, 2, 1)])
        for report in self.graph_owner.captured[:4]:
            self.assertEqual(sum(row[1] for row in self.evaluate(report)[2]), 1)
        self.assertEqual(self.graph_arm['physical'], 1)

    def test_g_canonical_contract_tampering_rejected(self):
        report = self.graph_owner.captured[1]
        contract = report.canonical_input
        changed = contract[:-1] + ((),)
        assert_pre_blocked(self, self.evaluate(replace(report, canonical_input=changed)), 'pre_report_binding')

    def test_g_graph_reason_provenance_tampering_rejected(self):
        report = self.graph_owner.captured[1]
        edge = report.canonical_input[-1][0]
        changed = (edge[0], edge[1], edge[2], ('invented-evidence',))
        contract = report.canonical_input[:-1] + ((changed,),)
        assert_pre_blocked(self, self.evaluate(replace(report, canonical_input=contract)), 'pre_report_binding')

    def test_g_retyped_cutoff_metadata_not_a_numeric_alias(self):
        report = self.graph_owner.captured[1]
        source = list(report.sources[0]); state = list(source[2])
        self.assertEqual(state[4], 0)
        state[4] = False  # Pattern aliases do not authorize retyping provenance metadata.
        source[2] = tuple(state)
        assert_pre_blocked(self, self.evaluate(replace(report, sources=(tuple(source),))), 'pre_report_binding')

    def test_g_missing_verified_contract_fails_closed(self):
        report = replace(self.graph_owner.captured[1], canonical_input=())
        result = self.evaluate(report)
        self.assertEqual((result.status, result.failures), ('COMPARISON_BLOCKED', ('pre_contract_missing',)))

    def test_c_integer_alias_graph_matches_original_graph(self):
        a, b = self.graph_owner.captured[1:3]
        self.assertEqual((a.identity, a.targets, a.edges, a.canonical_input),
                         (b.identity, b.targets, b.edges, b.canonical_input))
        self.assertEqual(self.evaluate(a), self.evaluate(b))

    def test_c_signed_zero_alias_graph_matches_original_graph(self):
        a, b = self.graph_owner.captured[1], self.graph_owner.captured[3]
        self.assertEqual((a.identity, a.targets, a.edges), (b.identity, b.targets, b.edges))
        self.assertEqual(self.evaluate(a), self.evaluate(b))

    def test_c_alias_edge_has_only_canonical_endpoints(self):
        report = self.graph_owner.captured[2]
        endpoints = {t[:2] for t in report.targets}
        self.assertEqual(len(endpoints), 2)
        self.assertTrue(all(edge[0] in endpoints and edge[2] in endpoints for edge in report.edges))

    def test_c_pre_identity_and_digest_survive_post_evaluation(self):
        report = self.graph_owner.captured[2]; original = e.pack(report)
        result = self.evaluate(report)
        self.assertEqual(e.pack(report), original)
        self.assertEqual([row[0] for row in result[2]], [t[:2] for t in report.targets])
        self.assertEqual(result[0], report.identity)

    def test_c_graph_display_and_contract_tampering_same_identity_rejected(self):
        report = self.graph_owner.captured[2]
        changed = replace(report, edges=(), canonical_input=report.canonical_input[:-1] + ((),))
        assert_pre_blocked(self, self.evaluate(changed), 'pre_report_binding')

    def test_c_overlap_scope_remains_matching_support_only(self):
        arm, _ = self.recovery[0]; source = e.native_source(arm['post_input'], arm['post'])
        d = e.declarations(source)[0]
        broad = e.declaration(source, 'broad', 'MISSING_ASSOCIATION', d[3], d[4])
        report = e.compare(e.ComparisonInput((source,), (d, broad)), (source,))
        self.assertEqual([edge[1] for edge in report.edges], ['POTENTIAL_OVERLAP'])
        self.assertEqual(dict(report.usage)['evidence_references'], 1)


class VersionHandlingTests(unittest.TestCase):
    """F: actual POST boundary, real two-target PRE graph and guarded R2 T+1."""
    @classmethod
    def setUpClass(cls):
        IdentityGraphCorrectionTests.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        IdentityGraphCorrectionTests.tearDownClass.__func__(cls)

    evaluate = IdentityGraphCorrectionTests.evaluate

    def version_report(self, version):
        report = self.graph_owner.captured[1]
        return replace(report, canonical_input=(version, *report.canonical_input[1:]))

    def assert_failure(self, result, reason):
        self.assertIs(type(result), e.ComparisonReport)
        self.assertEqual((result.status, result.failures), ('COMPARISON_BLOCKED', (reason,)))
        self.assertEqual((result.targets, result.pairs, result.edges, result.canonical_input), ((), (), (), ()))
        self.assertLessEqual(len(e.bounded(e.pack(result), e.MAX_OUTPUT)[0]), e.MAX_OUTPUT)
        with self.assertRaises(FrozenInstanceError): result.status = 'COMPLETE'

    def test_v1_current_v2_real_graph_post(self):
        report = self.graph_owner.captured[1]
        self.assertEqual((e.VERSION, report.canonical_input[0]), (2, 2))
        self.assertTrue(report.edges)
        self.assertIs(self.before_issue[0][1], report)
        self.assertEqual(sum(row[1] for row in self.evaluate(report)[2]), 1)

    def test_v2_missing_contract_bounded(self):
        report = replace(self.graph_owner.captured[1], canonical_input=())
        self.assert_failure(self.evaluate(report), 'pre_contract_missing')

    def test_v3_older_version_bounded(self):
        self.assert_failure(self.evaluate(self.version_report(1)), 'pre_contract_version_unsupported')

    def test_v4_future_version_bounded(self):
        self.assert_failure(self.evaluate(self.version_report(3)), 'pre_contract_version_unsupported')

    def test_v5_malformed_builtin_version_not_coerced(self):
        for value in (True, False, '2', 2.0, None, ()):
            with self.subTest(value=value):
                self.assert_failure(self.evaluate(self.version_report(value)), 'pre_contract_version_invalid')

    def test_v6_current_v2_tampering_still_rejected(self):
        report = self.graph_owner.captured[1]; edge = report.edges[0]
        mutations = (
            replace(report, edges=((edge[2], edge[1], edge[2], edge[3]),)),
            replace(report, edges=((edge[0], 'POTENTIAL_OVERLAP', edge[2], edge[3]),)),
            replace(report, identity='forged-current-v2'),
        )
        for bad in mutations:
            assert_pre_blocked(self, self.evaluate(bad), 'pre_report_binding')
        foreign_arm, _ = self.recovery[1]
        foreign = e.native_source(foreign_arm['post_input'], foreign_arm['post'])
        with self.assertRaises(n.DiagnosticInvalid): self.evaluate(post=foreign)

    def test_v7_first_failure_terminal_remains_authoritative(self):
        owner = e.ComparisonOwner()
        first = e.blocked('diagnostic_exception')
        with patch.object(e, 'compare', return_value=first): owner.observe(self.x, self.y)
        self.assert_failure(self.evaluate(self.version_report(1)), 'pre_contract_version_unsupported')
        self.assertIs(owner.terminal(), first)
        self.assertIs(owner.observe(self.x, self.y), first)
        self.assertIs(owner.terminal(), first)

    def test_v8_native_coordinator_exception_not_version_failure(self):
        terminals = []
        for observed in (False, True):
            with tempfile.TemporaryDirectory(prefix='rnd030f-native-error-') as directory:
                root = Path(directory); path = root / 'store.json'; path.write_bytes(self.pair.store_bytes)
                session = n.native.make_episode(root, path, column=1)
                error = RuntimeError('native coordinator original')
                def original_native_failure(*args, **kwargs): raise error
                if observed:
                    owner = e.ComparisonOwner()
                    with e.instrument(owner): diagnostic = n.DiagnosticOwner(session, experiment='F-native')
                try:
                    with patch.object(session.components.coordinator, 'execute', original_native_failure):
                        if observed:
                            with diagnostic.observe(): session.run()
                        else:
                            session.run()
                    self.fail('native exception was swallowed')
                except RuntimeError as caught:
                    self.assertIs(caught, error)
                    frames = []; tb = caught.__traceback__
                    while tb:
                        frames.append(tb.tb_frame.f_code.co_name); tb = tb.tb_next
                    self.assertIn('original_native_failure', frames)
                report = session.stop_report()
                terminals.append((report.heart_state, report.heart_tick, report.world_tick))
        self.assertEqual(terminals[0], terminals[1])

    def test_v9_unsupported_attempts_do_not_mutate_pre(self):
        pre = self.graph_owner.captured[1]; original = e.pack(pre)
        for version in (1, 3): self.assert_failure(self.evaluate(self.version_report(version)), 'pre_contract_version_unsupported')
        self.assertEqual(e.pack(pre), original)
        self.assertEqual(self.evaluate(pre)[0], pre.identity)

    def test_v10_nonempty_graph_with_independent_clocks(self):
        from tools.verify_native_epistemic_need_assessment import GuardClockTests
        GuardClockTests.setUpClass()
        driver = GuardClockTests('runTest'); driver.setUp()
        class ClockCapture(e.ComparisonOwner):
            def __init__(self): super().__init__(); self.packet = self.pre = None
            def observe(self, x, y, **kwargs):
                result = super().observe(x, y, **kwargs)
                if self.packet is None:
                    self.packet = e.native_source(x, y)
                    ds = e.declarations(self.packet, multiple=True)
                    self.pre = e.compare(e.ComparisonInput((self.packet,), ds,
                        ((ds[0][1], 'UNKNOWN', ds[1][1]),)), (self.packet,))
                return result
        observer = ClockCapture()
        try:
            with e.instrument(observer): arm = driver.offset_recovery('rnd030f-clock-10', 10)
            px = arm['diagnostic'].inputs[0]
            post_input = n.post_observation(px, arm['session'], arm['acquisition'], lineage=arm['link'])
            post = e.native_source(post_input, n.assess(post_input))
            self.assertEqual((px.scope[-1], post_input.observations[0][3]), (10, 0))
            self.assertTrue(observer.pre.edges)
            outcome = e.post_evaluation(observer.packet, observer.pre, post)
            self.assertEqual(sum(row[1] for row in outcome[2]), 1)
        finally:
            driver.doCleanups(); GuardClockTests.tearDownClass()

    def test_v_failure_payload_idempotent_and_no_live_version_retention(self):
        class BadVersion(int):
            def __str__(self): raise AssertionError('no version formatting')
            def __int__(self): raise AssertionError('no version coercion')
        # Public immutable constructor rejects non-builtins. A detached corruption
        # fixture then exercises the POST discriminator itself without callbacks.
        with self.assertRaises(e.Invalid): self.version_report(BadVersion(2))
        bad = replace(self.graph_owner.captured[1])
        object.__setattr__(bad, 'canonical_input', (BadVersion(2), *bad.canonical_input[1:]))
        self.assert_failure(self.evaluate(bad), 'pre_contract_version_invalid')
        class Payload:
            def __str__(self): raise AssertionError('no payload formatting')
        payload = Payload(); ref = weakref.ref(payload)
        object.__setattr__(bad, 'canonical_input', (payload, *bad.canonical_input[1:]))
        result = self.evaluate(bad)
        self.assert_failure(result, 'pre_contract_version_invalid')
        del payload, bad
        gc.collect(); self.assertIsNone(ref())
        self.assertIs(self.evaluate(self.version_report(1)), self.evaluate(self.version_report(3)))

    def test_v_unsupported_does_not_replay_or_issue_authority(self):
        from scenarios import bounded_epistemic_recovery as recovery
        with (patch.object(e, 'compare', side_effect=AssertionError('no replay of unsupported contract')),
              patch.object(recovery.ExperimentalAuthority, 'issue', side_effect=AssertionError('no permit'))):
            self.assert_failure(self.evaluate(self.version_report(1)), 'pre_contract_version_unsupported')
            self.assert_failure(self.evaluate(self.version_report(3)), 'pre_contract_version_unsupported')


class PreValidationBoundaryTests(unittest.TestCase):
    """H: public PRE rejection after genuine graph capture, permit and physical R2."""
    @classmethod
    def setUpClass(cls):
        IdentityGraphCorrectionTests.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        IdentityGraphCorrectionTests.tearDownClass.__func__(cls)

    evaluate = IdentityGraphCorrectionTests.evaluate

    def pre(self):
        return self.graph_owner.captured[1]

    def assert_blocked(self, report, reason):
        assert_pre_blocked(self, report, reason)

    def mutations(self):
        pre = self.pre(); c = pre.canonical_input; edge = pre.edges[0]
        changed_target = (c[5][0][0], 'DISAGREEMENT_VERIFICATION', *c[5][0][2:])
        return (
            (replace(pre, canonical_input=c[:-1]), 'pre_contract_binding'),
            (replace(pre, canonical_input=(*c[:5], (changed_target, *c[5][1:]), c[6])), 'pre_contract_binding'),
            (replace(pre, edges=((edge[2], edge[1], edge[2], edge[3]),)), 'pre_report_binding'),
            (replace(pre, edges=((edge[0], 'POTENTIAL_OVERLAP', edge[2], edge[3]),)), 'pre_report_binding'),
            (replace(pre, edges=pre.edges + ((edge[2], edge[1], edge[0], edge[3]),)), 'pre_report_binding'),
            (replace(pre, edges=()), 'pre_report_binding'),
        )

    def test_h01_current_v2_genuine_graph_post(self):
        pre = self.pre(); saved = e.pack(pre)
        self.assertIs(self.before_issue[0][1], pre)
        self.assertEqual((len(pre.targets), pre.edges[0][1]), (2, 'UNKNOWN'))
        self.assertEqual(sum(row[1] for row in self.evaluate(pre)[2]), 1)
        self.assertEqual(e.pack(pre), saved)

    def test_h02_missing_entire_optional_contract(self):
        self.assert_blocked(self.evaluate(replace(self.pre(), canonical_input=())), 'pre_contract_missing')

    def test_h03_missing_required_field_is_not_missing_entire_contract(self):
        report, reason = self.mutations()[0]
        self.assertEqual(len(report.canonical_input), 6)  # graph slot removed, not optional ()
        self.assert_blocked(self.evaluate(report), reason)
        for value in (None, False, 2, (2,)):
            self.assert_blocked(self.evaluate(replace(self.pre(), canonical_input=value)), 'pre_contract_binding')

    def test_h04_tampered_canonical_target(self):
        self.assert_blocked(self.evaluate(self.mutations()[1][0]), 'pre_contract_binding')

    def test_h05_tampered_endpoint_in_report_and_canonical_graph(self):
        self.assert_blocked(self.evaluate(self.mutations()[2][0]), 'pre_report_binding')
        pre = self.pre(); c = pre.canonical_input; edge = c[-1][0]
        bad_edge = (('unknown-question', 'unknown-snapshot'), *edge[1:])
        self.assert_blocked(self.evaluate(replace(pre, canonical_input=(*c[:-1], (bad_edge,)))), 'pre_contract_endpoint')
        # Correct alias graph does not make a forged endpoint admissible.
        alias_pre = self.graph_owner.captured[2]
        self.assertEqual(alias_pre.identity, pre.identity)
        self.assert_blocked(self.evaluate(replace(alias_pre, edges=self.mutations()[2][0].edges)), 'pre_report_binding')

    def test_h06_tampered_edge_kind(self):
        self.assert_blocked(self.evaluate(self.mutations()[3][0]), 'pre_report_binding')

    def test_h07_added_edge(self):
        self.assert_blocked(self.evaluate(self.mutations()[4][0]), 'pre_report_binding')

    def test_h08_removed_edge(self):
        self.assert_blocked(self.evaluate(self.mutations()[5][0]), 'pre_report_binding')

    def test_h09_unsupported_has_no_migration_or_graph_replay(self):
        pre = self.pre(); c = pre.canonical_input
        with patch.object(e, 'compare', side_effect=AssertionError('no unsupported replay')):
            for version in (1, 3):
                bad = replace(pre, canonical_input=(version, *c[1:]))
                self.assert_blocked(self.evaluate(bad), 'pre_contract_version_unsupported')
        self.assert_blocked(self.evaluate(replace(pre, canonical_input=(1, *c[1:-1]))), 'pre_contract_binding')

    def test_h10_invalid_version_is_not_current_v2(self):
        pre = self.pre(); c = pre.canonical_input
        for version in (True, '2', 2., None, (2,)):
            self.assert_blocked(self.evaluate(replace(pre, canonical_input=(version, *c[1:]))), 'pre_contract_version_invalid')

    def test_h11_native_source_lineage_and_same_exception_class_stay_outside_boundary(self):
        arm, _ = self.recovery[1]
        foreign = e.native_source(arm['post_input'], arm['post'])
        with self.assertRaises(n.DiagnosticInvalid): self.evaluate(post=foreign)
        x, y = e.decode(self.graph_owner.source)
        altered = list(e.pack(x))
        altered[[f.name for f in fields(x)].index('assessment_tick')] = -1
        with self.assertRaises((e.Invalid, n.DiagnosticInvalid)):
            e.post_evaluation(('NATIVE_CAPTURE', tuple(altered), e.pack(y)), self.pre(), self.graph_post)
        for function in ('decode',):
            error = e.Invalid('native same-class sentinel')
            with patch.object(e, function, side_effect=error):
                with self.assertRaises(e.Invalid) as caught: self.evaluate()
            self.assertIs(caught.exception, error)
        error = e.Invalid('lineage same-class sentinel')
        with patch.object(n, 'compare', side_effect=error):
            with self.assertRaises(e.Invalid) as caught: self.evaluate()
        self.assertIs(caught.exception, error)

    def test_h12_first_failure_survives_secondary_invalid_pre(self):
        for first in (self.evaluate(self.mutations()[0][0]), e.blocked('diagnostic_exception')):
            owner = e.ComparisonOwner()
            with patch.object(e, 'compare', return_value=first): self.assertIs(owner.observe(self.x, self.y), first)
            self.assert_blocked(self.evaluate(self.mutations()[2][0]), 'pre_report_binding')
            with patch.object(e, 'native_source', side_effect=AssertionError('no recapture')):
                self.assertIs(owner.observe(self.x, self.y), first)
                self.assertIs(owner.terminal(), first)

    def test_h13_native_selector_coordinator_world_identity_traceback(self):
        for point, method in (('selector', 'select_native'), ('coordinator', 'execute'), ('world', 'snapshot')):
            terminals = []
            for observed in (False, True):
                with tempfile.TemporaryDirectory(prefix='rnd030h-native-error-') as directory:
                    root = Path(directory); path = root / 'store.json'; path.write_bytes(self.pair.store_bytes)
                    session = n.native.make_episode(root, path, column=1)
                    error = RuntimeError('native original H')
                    def original_native_failure(*args, **kwargs): raise error
                    if observed:
                        owner = e.ComparisonOwner()
                        with e.instrument(owner): diagnostic = n.DiagnosticOwner(session, experiment='H-native')
                    try:
                        with patch.object(getattr(session.components, point), method, original_native_failure):
                            if observed:
                                with diagnostic.observe(): session.run()
                            else: session.run()
                        self.fail('native failure swallowed')
                    except RuntimeError as caught:
                        self.assertIs(caught, error)
                        frames = []; tb = caught.__traceback__
                        while tb:
                            frames.append(tb.tb_frame.f_code.co_name); tb = tb.tb_next
                        self.assertIn('original_native_failure', frames)
                    report = session.stop_report()
                    terminals.append((report.heart_state, report.heart_tick, report.world_tick))
            self.assertEqual(terminals[0], terminals[1])

    def test_h14_diagnostic_only_failure_preserves_ordinary_trajectory(self):
        with tempfile.TemporaryDirectory(prefix='rnd030h-diagnostic-') as directory:
            owner = e.ComparisonOwner()
            with patch.object(e, '_compare', side_effect=RuntimeError('comparator only')), e.instrument(owner):
                measured = n.trajectory(Path(directory) / 'run', self.pair, observed=True)
            self.assertTrue(measured['valid'])
            self.assertEqual(measured['semantic'], self.control['semantic'])
            self.assertEqual(owner.terminal().failures, ('diagnostic_exception',))
            self.assertEqual(owner.reports, ())

    def test_h15_bounded_shapes_gc_no_authority_and_real_outcome_preserved(self):
        from scenarios import bounded_epistemic_recovery as recovery
        pre = self.pre(); saved = e.pack(pre); c = pre.canonical_input
        bad_shapes = (
            replace(pre, canonical_input=(*c[:5], ((), *c[5][1:]), c[6])),
            replace(pre, canonical_input=(*c[:-1], (((),),))),
            replace(pre, canonical_input=(*c[:-1], (2,))),
        )
        with patch.object(recovery.ExperimentalAuthority, 'issue', side_effect=AssertionError('no authority')):
            for report, reason in self.mutations(): self.assert_blocked(self.evaluate(report), reason)
            for report in bad_shapes: self.assert_blocked(self.evaluate(report), 'pre_contract_binding')
        # Only fixed scalar failure survives after local validator exception is released.
        class ProbeError(e.Invalid): pass
        error = ProbeError('pre_contract_binding'); ref = weakref.ref(error)
        with patch.object(e, '_validate_pre_contract', side_effect=error): result = self.evaluate()
        self.assert_blocked(result, 'pre_contract_binding')
        del error; gc.collect(); self.assertIsNone(ref())
        self.assertEqual(e.pack(pre), saved)
        self.assertEqual(self.graph_arm['physical'], 1)
        self.assertEqual([g[3:6] for g in self.graph_arm['post'].support], [(1, 2, 1)])
        self.assertEqual(sum(row[1] for row in self.evaluate()[2]), 1)

    def test_h16_independent_clocks_valid_and_invalid_graph(self):
        from tools.verify_native_epistemic_need_assessment import GuardClockTests
        GuardClockTests.setUpClass()
        driver = GuardClockTests('runTest'); driver.setUp()
        class ClockCapture(e.ComparisonOwner):
            def observe(self, x, y, **kwargs):
                result = super().observe(x, y, **kwargs)
                if not hasattr(self, 'packet'):
                    self.packet = e.native_source(x, y)
                    ds = e.declarations(self.packet, multiple=True)
                    self.pre = e.compare(e.ComparisonInput((self.packet,), ds,
                        ((ds[0][1], 'UNKNOWN', ds[1][1]),)), (self.packet,))
                return result
        owner = ClockCapture()
        try:
            with e.instrument(owner): arm = driver.offset_recovery('rnd030h-clock-10', 10)
            px = arm['diagnostic'].inputs[0]
            qx = n.post_observation(px, arm['session'], arm['acquisition'], lineage=arm['link'])
            post = e.native_source(qx, n.assess(qx)); saved = e.pack(owner.pre)
            self.assertEqual((px.scope[-1], qx.observations[0][3]), (10, 0))
            self.assertTrue(owner.pre.edges)
            bad = replace(owner.pre, canonical_input=owner.pre.canonical_input[:-1])
            self.assert_blocked(e.post_evaluation(owner.packet, bad, post), 'pre_contract_binding')
            accepted = e.post_evaluation(owner.packet, owner.pre, post)
            self.assertEqual(sum(row[1] for row in accepted[2]), 1)
            self.assertEqual(e.pack(owner.pre), saved)
        finally:
            driver.doCleanups(); GuardClockTests.tearDownClass()


if __name__=='__main__':
    unittest.main(verbosity=2)
