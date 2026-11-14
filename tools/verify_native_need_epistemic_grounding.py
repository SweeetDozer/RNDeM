"""RND-032 first pass: actual captures and explicitly labelled synthetic proofs.

No inherited test classes. All mutable native fixtures are dedicated /tmp stores.
"""
from contextlib import ExitStack
from dataclasses import FrozenInstanceError, replace
import gc
import hashlib
from pathlib import Path
import sys
import tempfile
import traceback
import unittest
from unittest.mock import patch
import weakref

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenarios import native_need_epistemic_grounding as e

c, n = e.c, e.n
EFFECT = ('visual', (1, 3), (-1., 1., 0.))
CLEAR = tuple((k, v) for k, v in zip(n.CONSTRAINT_KEYS,
    ('open', 'allowed', 'passed', 'clear', 'clear', 'confirmed', 'available')))


def fixture(*, support=1, required=2, kind='SUPPORT_CONFIRMATION', constraints=CLEAR,
            tick=0, scope='fixture-session', duplicate=False):
    rows = tuple((f'occ:{i}', n.LEFT_CONTEXT, n.RIGHT_ACTION, EFFECT) for i in range(support))
    if duplicate and rows: rows += rows[:1]
    source = ('CONTRACT_FIXTURE', ('/tmp/rnd032-explicit-contract',
        ('fixture-arm', scope, 'fixture-window', ('fixture-frame',), tick),
        'fixture-store', 'fixture-config', (1., 1., 1., required), rows, True, constraints, ()), ())
    hypotheses = (EFFECT,) if kind == 'SUPPORT_CONFIRMATION' else (
        (EFFECT, ('visual', (1, 3), (0., -1., 1.))) if kind == 'DISAGREEMENT_VERIFICATION' else ())
    declaration = c.declaration(source, 'question', kind, n.LEFT_CONTEXT, n.RIGHT_ACTION, hypotheses)
    return c.ComparisonInput((source,), (declaration,), fixture=True)


def fixture_owner(**kwargs):
    owner = e.GroundingOwner(fixture=True)
    need, questions = owner.fixture_capture(fixture(**kwargs))
    return owner, need, questions


class ContractTests(unittest.TestCase):
    def blocked(self, value):
        self.assertIs(value, e.BLOCKED)
        self.assertEqual((value.goal_status, value.candidates), (e.NO_GOAL, ()))

    def test_no_need_no_target(self):
        result = e.GroundingOwner().evaluate()
        self.assertEqual(result.goal_status, e.NO_GOAL)
        self.assertIn('NEED_UNVERIFIED', result.reasons)

    def test_need_without_gap_has_no_goal(self):
        o, need, _ = fixture_owner()
        r = o.evaluate((need,))
        self.assertEqual(r.candidates, ())
        self.assertIn('NO_INFORMATION_TARGET', r.reasons)

    def test_gap_without_need_preserves_question(self):
        o, _, qs = fixture_owner()
        r = o.evaluate((), qs)
        self.assertEqual(len(r.questions), 1)
        self.assertEqual(r.goal_status, e.NO_GOAL)

    def test_need_plus_gap_without_evidence_is_unknown(self):
        o, need, qs = fixture_owner()
        r = o.evaluate((need,), qs)
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).status, 'UNKNOWN')
        self.assertEqual(r.candidates, ())

    def test_fixture_only_supported_positive_contract(self):
        o, need, qs = fixture_owner()
        proof = o.fixture_evidence(need, qs[0])
        r = o.evaluate((need,), qs, (proof,))
        self.assertEqual(r.status, 'FIXTURE_ONLY')
        goal = e.CandidateGoal(*r.candidates[0])
        self.assertEqual((goal.origin, goal.kind, goal.authority),
                         (e.FIXTURE, 'CANDIDATE_CONTRACT_FIXTURE_GOAL', 'none'))
        self.assertEqual(r.goal_status, e.NO_GOAL)
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).status, 'VERIFIED')
        self.assertEqual(e.BlockerReceipt(*r.blockers[0]).status, 'VERIFIED_FIXTURE_BLOCKER')

    def test_fixture_not_available_on_native_owner(self):
        self.blocked(e.GroundingOwner().fixture_capture(fixture()))

    def test_unissued_self_consistent_receipt_copies_rejected(self):
        for family in ('need', 'question', 'proof'):
            o, need, qs = fixture_owner(); proof = o.fixture_evidence(need, qs[0])
            if family == 'need': need = replace(need)
            if family == 'question': qs = (replace(qs[0]),)
            if family == 'proof': proof = replace(proof)
            self.blocked(o.evaluate((need,), qs, (proof,)))

    def test_cross_owner_substitution(self):
        a, need, qs = fixture_owner(); b, other, _ = fixture_owner()
        self.blocked(a.evaluate((other,), qs))

    def test_invalid_criterion_version_same_object(self):
        o, need, qs = fixture_owner(); object.__setattr__(need, 'version', 2)
        self.blocked(o.evaluate((need,), qs))

    def test_invalid_source_provenance_same_object(self):
        o, need, qs = fixture_owner(); object.__setattr__(need, 'provenance', (('label', 'high'),))
        self.blocked(o.evaluate((need,), qs))

    def test_late_future_feedback_cannot_mutate_pre(self):
        o, need, qs = fixture_owner(); pre = o.evaluate((need,), qs); saved = e.bounded(e.pack(pre))
        object.__setattr__(need, 'provenance', need.provenance + (('future_feedback', 99),))
        self.blocked(o.evaluate((need,), qs))
        self.assertEqual(e.bounded(e.pack(pre)), saved)

    def test_future_tick_substitution_is_rejected(self):
        o, need, qs = fixture_owner(); object.__setattr__(qs[0], 'scope', (*qs[0].scope[:-1], 99))
        self.blocked(o.evaluate((need,), qs))

    def test_coincident_labels_cannot_establish_relation(self):
        o, need, qs = fixture_owner()
        self.assertEqual(o.evaluate((need,), qs).candidates, ())
        self.assertEqual(o.unsupported_relation(need, qs[0], 'same-label').status, 'UNSUPPORTED')

    def test_different_sessions_equal_ticks_do_not_link(self):
        o, need, _ = fixture_owner(scope='one')
        _, qs = o.fixture_capture(fixture(scope='two'))
        r = o.evaluate((need,), qs)
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).reason, 'UNLINKED_SCOPE')

    def test_plausible_but_unproven_blocker_unknown(self):
        o, need, qs = fixture_owner()
        r = o.evaluate((need,), qs)
        self.assertEqual(e.BlockerReceipt(*r.blockers[0]).status, 'BLOCKER_UNVERIFIED')

    def test_completed_target_contradicts_active_support_blocker(self):
        o, need, qs = fixture_owner(support=2)
        r = o.evaluate((need,), qs)
        # D: same completed-target stimulus. Completion was not counterevidence
        # for a relation that never had a proof.
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).status, 'UNKNOWN')
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).question_status, 'COMPLETED')
        self.assertEqual(r.candidates, ())

    def test_duplicate_occurrence_not_double_support(self):
        o, need, qs = fixture_owner(duplicate=True)
        self.assertEqual(c.values(qs[0].target)['support'], 1)
        self.assertEqual(c.values(qs[0].target)['occurrences'], ('occ:0',))

    def test_duplicate_receipt_rejected_before_dedup(self):
        o, need, qs = fixture_owner()
        self.blocked(o.evaluate((need, need), qs))

    def test_same_question_two_needs_one_identity_and_support(self):
        o, need, qs = fixture_owner()
        other, _ = o.fixture_capture(fixture(), observed=.9)
        r = o.evaluate((need, other), qs)
        self.assertEqual(len(r.questions), 1)
        self.assertEqual(len(r.relations), 2)
        self.assertEqual(c.values(e.QuestionReceipt(*r.questions[0]).target)['support'], 1)
        self.assertEqual(r.candidates, ())

    def test_multiple_needs_no_arbitrary_winner_even_with_proofs(self):
        o, need, qs = fixture_owner()
        other, _ = o.fixture_capture(fixture(), observed=.85)
        # Both need captures precede the fresh question used for the proofs.
        _, current = o.fixture_capture(fixture())
        p1 = o.fixture_evidence(need, current[0]); p2 = o.fixture_evidence(other, current[0])
        r = o.evaluate((need, other), current, (p1, p2))
        self.assertEqual(r.candidates, ())
        # D: cross-capture proofs are now rejected before conflict comparison.
        self.assertIs(r, e.BLOCKED)

    def test_fabricated_positive_relation_not_a_proof(self):
        o, need, qs = fixture_owner()
        relation = o.unsupported_relation(need, qs[0], 'fake-native-contract')
        object.__setattr__(relation, 'status', 'VERIFIED')
        self.blocked(o.evaluate((need,), qs, (relation,)))

    def test_unsupported_relation_contract(self):
        o, need, qs = fixture_owner()
        self.blocked(o.fixture_evidence(need, qs[0], contract='NATIVE_CAUSAL_PROOF'))

    def test_nonrestorative_fixture_effect_rejected(self):
        o, need, qs = fixture_owner()
        self.blocked(o.fixture_evidence(need, qs[0], correction=-.01))

    def test_guard_denial_cannot_be_overridden_by_proof(self):
        constraints = tuple((k, 'denied' if k == 'guard' else v) for k, v in CLEAR)
        o, need, qs = fixture_owner(constraints=constraints)
        proof = o.fixture_evidence(need, qs[0])
        r = o.evaluate((need,), qs, (proof,))
        self.assertEqual(r.candidates, ())
        self.assertIn('MANDATORY_CONSTRAINT', r.reasons)

    def test_unknown_admissibility_not_a_positive_fixture_goal(self):
        constraints = tuple((k, 'unknown' if k == 'guard' else v) for k, v in CLEAR)
        o, need, qs = fixture_owner(constraints=constraints)
        proof = o.fixture_evidence(need, qs[0]); r = o.evaluate((need,), qs, (proof,))
        self.assertEqual(r.candidates, ())
        self.assertIn('CONSTRAINT_UNVERIFIED', r.reasons)

    def test_declared_conflicting_needs_have_no_metarule(self):
        o, first, _ = fixture_owner()
        second, qs = o.fixture_capture(fixture(), observed=.85)
        p1 = o.fixture_evidence(first, qs[0]); p2 = o.fixture_evidence(second, qs[0])
        r = o.evaluate((first, second), qs, (p1, p2), conflicts=((first.identity,second.identity),))
        self.assertEqual(r.candidates, ())
        # D: original independent-capture proof stimulus is invalid provenance.
        self.assertIs(r,e.BLOCKED)

    def test_foreign_conflict_binding_blocked(self):
        o, need, qs = fixture_owner()
        self.blocked(o.evaluate((need,),qs,conflicts=((need.identity,'foreign'),)))

    def test_duplicate_proof_does_not_duplicate_evidence(self):
        o,need,qs=fixture_owner();p=o.fixture_evidence(need,qs[0])
        self.blocked(o.evaluate((need,),qs,(p,p)))

    def test_historical_question_versions_cannot_be_pooled(self):
        o,need,qs=fixture_owner();_,post=o.fixture_capture(fixture(support=2))
        self.assertEqual(qs[0].identity,post[0].identity)
        self.blocked(o.evaluate((need,),qs+post))

    def test_need_removed_same_question_c1(self):
        a, need, qs = fixture_owner(); positive = a.fixture_evidence(need, qs[0])
        self.assertTrue(a.evaluate((need,), qs, (positive,)).candidates)
        b = e.GroundingOwner(fixture=True); absent, same = b.fixture_capture(fixture(), observed=.1)
        self.assertEqual(qs[0].identity, same[0].identity)
        self.assertEqual(b.evaluate((absent,), same).candidates, ())

    def test_all_three_existing_question_kinds(self):
        for kind in c.KINDS:
            o, need, qs = fixture_owner(kind=kind)
            self.assertEqual(qs[0].completion, c.COMPLETIONS[kind])
            self.assertEqual(o.evaluate((need,), qs).candidates, ())

    def test_unsupported_kind_cannot_gain_fixture_proof(self):
        o, need, qs = fixture_owner(kind='MISSING_ASSOCIATION')
        self.blocked(o.fixture_evidence(need, qs[0]))

    def test_raw_receipt_overflow(self):
        o, need, qs = fixture_owner()
        self.blocked(o.evaluate((need,) * 5, qs))

    def test_raw_question_overflow_before_downstream(self):
        request = fixture(); o = e.GroundingOwner(fixture=True)
        with patch.object(c, 'compare', side_effect=AssertionError('must not normalize')) as compare:
            self.blocked(o.fixture_capture(replace(request, declarations=request.declarations * 5)))
        compare.assert_not_called()

    def test_byte_node_depth_and_nonfinite_bounds(self):
        for value in ('x' * (n.MAX_BYTES + 1), tuple(range(e.MAX_NODES)), float('nan'), float('inf'), 2**65):
            with self.assertRaises(e.Invalid): e.bounded(value)
        deep = 0
        for _ in range(e.MAX_DEPTH + 1): deep = (deep,)
        with self.assertRaises(e.Invalid): e.bounded(deep)

    def test_malformed_scalar_has_zero_side_effects_and_zero_normalization(self):
        calls = []
        class Evil:
            def __str__(self): calls.append('str'); return 'fake'
            def __repr__(self): calls.append('repr'); return 'fake'
            def __hash__(self): calls.append('hash'); return 1
            def __eq__(self, other): calls.append('eq'); return True
            def __format__(self, spec): calls.append('format'); return 'fake'
        o, need, qs = fixture_owner()
        object.__setattr__(need, 'observed', Evil())
        with patch.object(c, 'canonical_patterns', side_effect=AssertionError) as normalizer:
            self.blocked(o.evaluate((need,), qs))
        self.assertEqual(calls, []); normalizer.assert_not_called()

    def test_unknown_type_rejected_without_custom_iteration(self):
        class Evil:
            def __iter__(self): raise AssertionError('iteration')
        self.blocked(e.GroundingOwner().evaluate(Evil()))

    def test_first_failure_identity_and_no_later_inspection(self):
        o = e.GroundingOwner(); first = o.evaluate((object(),))
        class Evil:
            def __iter__(self): raise AssertionError('must not inspect')
        self.assertIs(o.evaluate(Evil()), first)
        self.assertIs(o.terminal(), first)

    def test_report_constructor_hash_and_output_faults_bounded(self):
        for target in ('GroundingReport', 'digest'):
            o, need, qs = fixture_owner()
            with patch.object(e, target, side_effect=MemoryError('diagnostic')):
                self.blocked(o.evaluate((need,), qs))
        o, need, qs = fixture_owner()
        with patch.object(e, 'MAX_OUTPUT', 64): self.blocked(o.evaluate((need,), qs))

    def test_ledger_exhaustion_never_evicts_or_retries(self):
        o = e.GroundingOwner()
        for _ in range(e.MAX_EVENTS): self.assertIsNot(o.evaluate(), e.BLOCKED)
        saved = o.events
        self.blocked(o.evaluate()); self.assertEqual(saved, o.events)
        self.assertEqual(len(o.events), e.MAX_EVENTS)

    def test_source_assessment_ceiling(self):
        o = e.GroundingOwner(fixture=True)
        for _ in range(4): self.assertIsNot(o.fixture_capture(fixture()), e.BLOCKED)
        self.blocked(o.fixture_capture(fixture()))

    def test_pre_report_immutable_after_later_fixture_capture(self):
        o, need, qs = fixture_owner(); pre = o.evaluate((need,), qs); raw = e.bounded(e.pack(pre))
        o.fixture_capture(fixture(support=2)); self.assertEqual(e.bounded(e.pack(pre)), raw)
        with self.assertRaises(FrozenInstanceError): pre.goal_status = 'native'


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd032-verifier-')
        cls.root = Path(cls.temp.name)
        cls.pair = n.native.acquire_pair(cls.root / 'training')
        cls.baseline = n.trajectory(cls.root / 'baseline', cls.pair, observed=True)
        with e.instrument_questions() as owners:
            cls.observed = n.trajectory(cls.root / 'observed', cls.pair, observed=True)
        cls.owners = owners

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def setUp(self):
        self.temp_case = tempfile.TemporaryDirectory(prefix='rnd032-case-')
        self.addCleanup(self.temp_case.cleanup); self.case = Path(self.temp_case.name)

    def session(self):
        path = self.case / 'store.json'; path.write_bytes(self.pair.store_bytes)
        return n.native.make_episode(self.case, path, column=1)

    def module(self, tension=.8, fatigue=0., curiosity=.3):
        registry = e.PatternRegistry(self.case / 'pattern_manifest.json')
        ids = e.IdGenerator(); memory = e.ContextMemory(ids, registry)
        memory.tone_state = e.ToneState(tension=tension, fatigue=fatigue, curiosity=curiosity)
        return e.HomeostasisModule(ids, registry), memory, e.ActiveContextField()

    def test_s0_s1_full_native_semantic_parity(self):
        self.assertTrue(self.baseline['valid'] and self.observed['valid'])
        self.assertEqual(self.baseline['semantic'], self.observed['semantic'])
        self.assertEqual(self.observed['terminal'], 'no_selection')
        self.assertEqual([r[12] for r in self.observed['semantic']], ['hit','miss','miss','hit',None])

    def test_standalone_driver_composition_native_parity_and_genuine_post(self):
        result=e.experiment(self.case/'standalone')
        self.assertTrue(result['parity'] and result['valid_terminal'])
        self.assertEqual(result['tension_after'],.76)
        self.assertIn('UNLINKED_SCOPE',result['relation_reasons'])
        self.assertEqual(dict(result['S7'])['separately_authorized_physical_actions'],1)
        self.assertTrue(dict(result['S7'])['pre_unchanged'])

    def test_s1_resource_ticks_production_id_order(self):
        for a, b in zip(self.baseline['semantic'], self.observed['semantic']):
            self.assertEqual(a[6:8], b[6:8]); self.assertEqual(a[-2:], b[-2:])
            self.assertEqual(a[13:15], b[13:15])

    def test_independent_complete_native_stop_state_parity(self):
        original=n.native.NativeShadowEpisode.observe
        def arm(path,observed):
            stops=[]
            def record(owner):
                result=original(owner)
                s=owner._session();r=s.stop_report()
                self.assertIsNone(r.pending);self.assertFalse(r.unresolved_occurrences)
                self.assertFalse(r.in_flight);self.assertFalse(r.synchronization_blocked)
                stops.append((r.heart_tick,r.world_tick,r.heart_state.value,r.heart_diagnostic,
                              r.pending,r.unresolved_occurrences,r.in_flight,
                              r.synchronization_blocked,r.diagnostic))
                return result
            with ExitStack() as stack:
                stack.enter_context(patch.object(n.native.NativeShadowEpisode,'observe',record))
                if observed:stack.enter_context(e.instrument_questions())
                result=n.trajectory(path,self.pair,observed=True)
            self.assertTrue(result['valid']);return stops
        self.assertEqual(arm(self.case/'stop-control',False),arm(self.case/'stop-observed',True))

    def test_s2_genuine_questions_no_verified_need(self):
        self.assertTrue(self.owners[-1].questions)
        self.assertTrue(all(o.terminal().goal_status == e.NO_GOAL for o in self.owners))
        self.assertTrue(all(not o.terminal().candidates for o in self.owners))
        self.assertTrue(all(q.origin == e.GENUINE for o in self.owners for q in o.questions))

    def test_homeostasis_composition_fatigue_pressure(self):
        o, r, before, after = e.module_experiment(self.case / 'composition')
        need = next(v for v in o.needs if v.criterion == 'homeostasis:fatigue:branch')
        self.assertEqual((need.origin, need.status, need.observed), (e.COMPOSITION, 'VERIFIED_NEED', .64))
        self.assertEqual(len(dict(need.provenance)['tone_updates']), 32)
        self.assertTrue(need.source_event); self.assertTrue(need.alternatives)
        self.assertEqual(need.alternatives[0][3], 'ADMISSIBILITY_UNKNOWN')
        self.assertEqual(r.candidates, ())

    def test_tension_known_actual_correction(self):
        o, r, before, after = e.module_experiment(self.case / 'tension', tension=.8)
        self.assertEqual((dict(before)['tension'], dict(after)['tension']), (.8,.76))
        need = next(v for v in o.needs if v.criterion == 'homeostasis:tension:branch')
        self.assertEqual(need.status, 'VERIFIED_NEED'); self.assertEqual(need.origin, e.CONTROLLED)
        # D: PRE remains proposed-only; actual application has a separate receipt.
        self.assertEqual(need.alternatives[0][3], 'CORRECTION_PROPOSED')
        self.assertEqual(o.corrections[0].status,'CORRECTION_EFFECT_OBSERVED')
        self.assertEqual(r.candidates, ())

    def test_simultaneous_fatigue_and_tension_uses_combined_native_delta(self):
        module,memory,active=self.module(tension=.8,fatigue=.8);o=e.GroundingOwner()
        with o.observe_homeostasis(module,memory,active,controlled=True):
            result=module.run(1,memory,memory.tone_state,active)
        self.assertIsNone(o.failure)
        self.assertEqual(sum(v.status=='VERIFIED_NEED' for v in o.needs),2)
        self.assertEqual(result[0].payload['tone_delta']['tension'],-.02)
        self.assertEqual(o.evaluate(o.needs).candidates,())

    def test_correction_component_not_misreported_as_net_restoration(self):
        module,memory,active=self.module(tension=.8,fatigue=.8)
        memory.tone_state=replace(memory.tone_state,integrity=.8);o=e.GroundingOwner()
        with o.observe_homeostasis(module,memory,active,controlled=True):
            result=module.run(1,memory,memory.tone_state,active)
        self.assertIsNone(o.failure)
        tension=next(v for v in o.needs if v.criterion=='homeostasis:tension:branch')
        self.assertEqual(result[0].payload['tone_delta']['tension'],.01)
        self.assertEqual(tension.alternatives[0][3],'NET_RESTORATION_UNVERIFIED')

    def test_c6_need_resolved_without_information_pre_unchanged(self):
        module, memory, active = self.module(tension=.52)
        o = e.GroundingOwner()
        with o.observe_homeostasis(module, memory, active, controlled=True):
            for op in module.run(1,memory,memory.tone_state,active): memory.add_event(op)
            pre = o.evaluate(o.needs); saved = e.bounded(e.pack(pre))
            for op in module.run(2,memory,memory.tone_state,active): memory.add_event(op)
        post = o.evaluate(o.needs[-2:])
        self.assertIn('NEED_UNVERIFIED', post.reasons)
        self.assertEqual(e.bounded(e.pack(pre)), saved)
        self.assertEqual(post.candidates, ())

    def test_high_curiosity_does_not_imply_epistemic_need(self):
        module, memory, active = self.module(tension=.1,curiosity=.95)
        o = e.GroundingOwner()
        with o.observe_homeostasis(module,memory,active,controlled=True):
            module.run(1,memory,memory.tone_state,active)
        self.assertTrue(all(v.status == 'NEED_UNVERIFIED' for v in o.needs))
        self.assertEqual(o.evaluate(o.needs).candidates, ())

    def test_evaluation_template_decay_and_no_need_binding(self):
        result = e.evaluation_experiment(self.case / 'evaluation')
        self.assertAlmostEqual(result['field_need'], .506)
        self.assertAlmostEqual(result['field_priority'], .598)
        receipt = e.ValueReceipt(*result['receipts'][0])
        self.assertEqual(receipt.need_binding, 'NEED_UNVERIFIED')
        self.assertEqual(receipt.origin, e.CONTROLLED)
        self.assertIn('state-derived', dict(receipt.provenance)['classification'])
        self.assertEqual(e.GroundingReport(*result['report']).candidates, ())

    def test_actual_need_genuine_question_unlinked_not_fake_lineage(self):
        o, _, _, _ = e.module_experiment(self.case / 'need')
        with e.instrument_questions(need_owner=o):
            n.trajectory(self.case/'capture',self.pair,observed=True)
        r = o.evaluate(tuple(v for v in o.needs if v.status == 'VERIFIED_NEED'), o.questions)
        self.assertEqual(r.candidates, ())
        self.assertTrue(all(e.NeedTargetRelation(*v).reason == 'UNLINKED_SCOPE' for v in r.relations))

    def test_caller_detached_assessment_copies_are_not_capture_authority(self):
        o=e.GroundingOwner();x,y=self.observed['inputs'][-1],self.observed['results'][-1]
        with patch.object(c,'native_source',side_effect=AssertionError) as normalize:
            with self.assertRaises(e.Invalid):o._capture_questions(replace(x),replace(y))
        normalize.assert_not_called();self.assertEqual(o.questions,())

    def test_joint_actual_capture_with_need_is_still_unlinked(self):
        owner,_,_,_=e.module_experiment(self.case/'composition')
        with e.instrument_questions(need_owner=owner) as owners:
            result=n.trajectory(self.case/'joint',self.pair,observed=True)
        self.assertIs(owners[-1],owner)
        self.assertEqual(result['semantic'],self.baseline['semantic'])
        self.assertIn('UNLINKED_SCOPE',owner.terminal().reasons)
        self.assertEqual(owner.terminal().candidates,())

    def test_c1_controlled_need_removed_same_native_inputs(self):
        outputs=[];verified=[]
        for i,tension in enumerate((.8,.1)):
            owner,_,_,_=e.module_experiment(self.case/f'tone{i}',tension=tension)
            verified.append(sum(v.status=='VERIFIED_NEED' for v in owner.needs))
            with e.instrument_questions(need_owner=owner):
                result=n.trajectory(self.case/f'world{i}',self.pair,observed=True)
            outputs.append(result['semantic'])
            self.assertEqual(owner.terminal().goal_status,e.NO_GOAL)
            self.assertEqual(owner.terminal().candidates,())
        self.assertEqual(verified,[1,0]);self.assertEqual(outputs[0],outputs[1])

    def test_no_provenance_for_manually_changed_composition_state(self):
        module, memory, active = self.module()
        o = e.GroundingOwner()
        with o.observe_homeostasis(module,memory,active):
            result = module.run(1,memory,memory.tone_state,active)
        self.assertTrue(result); self.assertIsNone(o.failure)
        need=next(v for v in o.needs if v.criterion=='homeostasis:tension:branch')
        self.assertEqual((need.criterion_status,need.status,need.origin,need.complete),
                         ('CRITERION_MET','NEED_UNVERIFIED',e.UNKNOWN_PRODUCER,False))

    def test_homeostasis_diagnostic_fault_does_not_change_native_result_or_ids(self):
        module, memory, active = self.module(); o=e.GroundingOwner()
        with patch.object(o,'_capture_homeostasis',side_effect=MemoryError), \
             o.observe_homeostasis(module,memory,active,controlled=True):
            result = module.run(1,memory,memory.tone_state,active)
        self.assertIs(o.failure,e.BLOCKED)
        self.assertEqual(result[0].payload['tone_state'].tension,.76)
        self.assertEqual(dict(module.id_gen._counters), {'tone':1,'homeostasis':1,'op':1})
        self.assertNotIn('run',vars(module))

    def test_future_source_event_rejected_without_stopping_homeostasis(self):
        module,memory,active=self.module();o=e.GroundingOwner()
        op=e.ContextOperation('future',e.OperationMarker.NEUROMODULATION_UPDATE,9,
                              'fixture',None,{'tone_state':memory.tone_state})
        memory.add_event(op)
        with o.observe_homeostasis(module,memory,active,controlled=True):
            result=module.run(1,memory,memory.tone_state,active)
        self.assertIs(o.failure,e.BLOCKED);self.assertTrue(result)

    def test_operation_header_rejected_before_custom_equality(self):
        calls=[]
        class Evil:
            def __eq__(self,other):calls.append('eq');return True
            def __str__(self):calls.append('str');return 'homeostasis_module'
        module,memory,active=self.module();o=e.GroundingOwner();original=module.run
        def corrupt(*args):
            result=original(*args);object.__setattr__(result[0],'source_module',Evil());return result
        with patch.object(module,'run',corrupt),o.observe_homeostasis(module,memory,active,controlled=True):
            module.run(1,memory,memory.tone_state,active)
        self.assertIs(o.failure,e.BLOCKED);self.assertEqual(calls,[])

    def test_native_homeostasis_exception_identity(self):
        module,memory,active=self.module(); o=e.GroundingOwner(); error=RuntimeError('native')
        def native_failure(*args): raise error
        with patch.object(module,'run',native_failure):
            with o.observe_homeostasis(module,memory,active,controlled=True):
                with self.assertRaises(RuntimeError) as caught: module.run(1,memory,memory.tone_state,active)
                self.assertIs(caught.exception,error)

    def test_native_capture_fault_preserves_whole_trajectory(self):
        with patch.object(e.GroundingOwner,'_capture_questions',side_effect=MemoryError), e.instrument_questions() as owners:
            result=n.trajectory(self.case/'fault',self.pair,observed=True)
        self.assertEqual(result['semantic'],self.baseline['semantic'])
        self.assertTrue(result['valid']); self.assertTrue(all(o.terminal() is e.BLOCKED for o in owners))

    def test_owner_constructor_fault_preserves_trajectory_with_explicit_failure(self):
        with patch.object(e,'GroundingOwner',side_effect=MemoryError),e.instrument_questions() as owners:
            result=n.trajectory(self.case/'setup-fault',self.pair,observed=True)
        self.assertEqual(result['semantic'],self.baseline['semantic'])
        self.assertTrue(owners);self.assertTrue(all(o.terminal() is e.BLOCKED for o in owners))

    def test_upstream_assessment_fault_cannot_be_reconstructed(self):
        with patch.object(n,'assess',side_effect=MemoryError),e.instrument_questions() as owners:
            result=n.trajectory(self.case/'upstream-fault',self.pair,observed=True)
        self.assertEqual(result['semantic'],self.baseline['semantic'])
        self.assertTrue(all(o.terminal() is e.BLOCKED for o in owners))

    def test_no_rnd031_registration_calls(self):
        from scenarios import native_goal_conditioned_epistemic_preference as previous
        with patch.object(previous.GoalOwner,'register',side_effect=AssertionError) as register, e.instrument_questions():
            result=n.trajectory(self.case/'no-register',self.pair,observed=True)
        register.assert_not_called();self.assertTrue(result['valid'])

    def test_native_selector_exception_identity_traceback_and_restore(self):
        session=self.session(); error=RuntimeError('native selector')
        original=n.DiagnosticOwner
        def native_failure(*args): raise error
        with e.instrument_questions(), patch.object(session.components.selector,'select_native',native_failure):
            diagnostic=n.DiagnosticOwner(session,experiment='native-exception',probes=n.DEFAULT_PROBES)
            try:
                with diagnostic.observe(): session.run()
            except RuntimeError as actual:
                self.assertIs(actual,error)
                self.assertIn('native_failure',[f.name for f in traceback.extract_tb(actual.__traceback__)])
            else: self.fail('native exception swallowed')
        self.assertIs(n.DiagnosticOwner,original)

    def test_native_coordinator_exception_not_swallowed(self):
        session=self.session(); error=RuntimeError('native coordinator')
        def native_failure(*args,**kwargs): raise error
        with e.instrument_questions(), patch.object(session.components.coordinator,'execute',native_failure):
            diagnostic=n.DiagnosticOwner(session,experiment='coordinator',probes=n.DEFAULT_PROBES)
            with self.assertRaises(RuntimeError) as caught:
                with diagnostic.observe(): session.run()
        self.assertIs(caught.exception,error)

    def test_native_world_exception_not_swallowed(self):
        session=self.session(); error=KeyboardInterrupt('native world')
        def native_failure(*args,**kwargs): raise error
        with e.instrument_questions(), patch.object(session.components.world,'apply_actuator_signal',native_failure):
            diagnostic=n.DiagnosticOwner(session,experiment='world',probes=n.DEFAULT_PROBES)
            with self.assertRaises(KeyboardInterrupt) as caught:
                with diagnostic.observe(): session.run()
        self.assertIs(caught.exception,error)

    def test_actual_feedback_writer_exception_not_swallowed(self):
        error=RuntimeError('actual feedback writer')
        with e.instrument_questions(),patch.object(n.native.NFPFeedbackApplyWriter,'apply',side_effect=error):
            with self.assertRaises(RuntimeError) as caught:
                n.trajectory(self.case/'writer-fault',self.pair,observed=True)
        self.assertIs(caught.exception,error)

    def test_gc_releases_session_world_and_diagnostic_exception(self):
        session=self.session(); sr,wr=weakref.ref(session),weakref.ref(session.components.world); refs=[]
        class DiagnosticError(RuntimeError): pass
        def bad(*args,**kwargs):
            error=DiagnosticError('private'); refs.append(weakref.ref(error)); raise error
        with patch.object(e.GroundingOwner,'_capture_questions',bad),e.instrument_questions() as owners:
            diagnostic=n.DiagnosticOwner(session,experiment='gc',probes=n.DEFAULT_PROBES)
            with diagnostic.observe(): session.run()
        del diagnostic,session
        gc.collect()
        self.assertIsNone(sr()); self.assertIsNone(wr())
        self.assertTrue(refs and all(r() is None for r in refs)); self.assertIs(owners[0].terminal(),e.BLOCKED)

    def test_s7_real_post_has_separate_clock_no_need_lineage(self):
        pre=self.owners[-1].terminal(); saved=e.bounded(e.pack(pre))
        post=n.recovery_case(self.case/'recovery',self.observed['store_bytes'],commands=(n.native.RIGHT,))
        self.assertEqual(post['physical'],1); self.assertTrue(post['pre_unchanged'])
        self.assertEqual(post['supports'],(1,))
        self.assertEqual(e.bounded(e.pack(pre)),saved)
        # These genuine POST packets do not share a homeostatic lineage and are
        # not imported through a detached caller handoff as authoritative captures.
        self.assertTrue(post['post'].integrity_verified)
        self.assertEqual(e.GroundingOwner().evaluate().goal_status,e.NO_GOAL)

    def test_copied_native_question_cannot_be_authoritative(self):
        o=self.owners[-1]; q=o.questions[0]
        fresh=e.GroundingOwner()
        self.assertIs(fresh.evaluate((),(replace(q),)),e.BLOCKED)


class CorrectionTests(unittest.TestCase):
    """D permanent regressions: C's original public-boundary stimuli retained."""
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='rnd032d-case-')
        self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def positive(self, *, support=1):
        o,need,qs=fixture_owner(support=support);proof=o.fixture_evidence(need,qs[0])
        return o,need,qs,proof,o.evaluate((need,),qs,(proof,))

    def module(self, *, fatigue=0., tension=.8, source=None):
        reg=e.PatternRegistry(self.root/(str(len(tuple(self.root.iterdir()))))/'manifest.json')
        ids=e.IdGenerator();memory=e.ContextMemory(ids,reg);active=e.ActiveContextField()
        memory.tone_state=e.ToneState(fatigue=fatigue,tension=tension)
        if source is not None:
            memory.add_event(e.ContextOperation('caller-source',e.OperationMarker.NEUROMODULATION_UPDATE,
                1,source,None,{'tone_state':memory.tone_state}))
        return e.HomeostasisModule(ids,reg),memory,active

    def full_request(self, *, arm='A', namespace='/tmp/source-A'):
        request=fixture();source=list(request.sources[0]);payload=list(source[1]);scope=list(payload[1])
        scope[0]=arm;payload[0]=namespace;payload[1]=tuple(scope);source[1]=tuple(payload);source=tuple(source)
        d=c.declaration(source,'same-label','SUPPORT_CONFIRMATION',n.LEFT_CONTEXT,n.RIGHT_ACTION,(EFFECT,))
        return c.ComparisonInput((source,),(d,),fixture=True)

    def producer(self, *, ticks=range(1,33)):
        mod,m,active=self.module(tension=.1)
        neuro=e.NeuromodulationModule(mod.id_gen,m.pattern_registry);o=e.GroundingOwner()
        with o.observe_tone_producer(neuro,m):
            for tick in ticks:
                for op in neuro.run(tick,m):m.add_event(op)
        return o,mod,m,active

    def capture(self,o,mod,m,active,*,controlled=False,tick=33,apply=False):
        with o.observe_homeostasis(mod,m,active,controlled=controlled):
            ops=mod.run(tick,m,m.tone_state,active)
            if apply:
                for op in ops:m.add_event(op)
        return ops

    def test_t01_valid_terminal_fixture_preserves_original(self):
        o,nd,qs,p,r=self.positive();self.assertIs(o.terminal(),r)
        self.assertEqual(e.CandidateGoal(*r.candidates[0]).origin,e.FIXTURE)

    def test_t02_same_object_goal_status_mutation_rejected(self):
        o,nd,qs,p,r=self.positive();object.__setattr__(r,'goal_status','CANDIDATE_NATIVE_NEED_DERIVED_GOAL')
        self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED');self.assertEqual(o.terminal().candidates,())

    def test_t03_changed_nested_source_kind_rejected(self):
        o,nd,qs,p,r=self.positive();goal=list(r.candidates[0]);goal[2]=e.GENUINE
        object.__setattr__(r,'candidates',(tuple(goal),));self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')

    def test_t04_consistent_multi_field_native_substitution_rejected(self):
        o,nd,qs,p,r=self.positive();goal=list(r.candidates[0]);goal[1]='CANDIDATE_NATIVE_NEED_DERIVED_GOAL';goal[2]=e.GENUINE
        object.__setattr__(r,'status','NATIVE_GOAL_VERIFIED');object.__setattr__(r,'goal_status',goal[1]);object.__setattr__(r,'candidates',(tuple(goal),))
        self.assertIsNot(o.terminal(),r);self.assertEqual(o.terminal().goal_status,e.NO_GOAL)

    def test_t05_nested_builtins_immutable_and_replacement_detected(self):
        o,nd,qs,p,r=self.positive()
        with self.assertRaises(TypeError):r.candidates[0][2]=e.GENUINE
        object.__setattr__(r,'relations',());self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')

    def test_t06_terminal_failure_repeated_without_retry(self):
        o,nd,qs,p,r=self.positive();object.__setattr__(r,'status','fake');first=o.terminal();events=o.events
        self.assertIs(o.terminal(),first);self.assertIs(o.evaluate(),first);self.assertEqual(events,o.events)

    def test_t07_issued_identity_wrong_content_rejected(self):
        o,nd,qs,p,r=self.positive();object.__setattr__(r,'authority','permit')
        self.assertEqual(o.terminal().authority,'none');self.assertIsNotNone(o.failure)

    def test_t08_invalid_terminal_fields_zero_custom_methods(self):
        counts=[]
        class Evil:
            def __str__(self):counts.append('str');return 'x'
            def __repr__(self):counts.append('repr');return 'x'
            def __format__(self,s):counts.append('format');return 'x'
            def __hash__(self):counts.append('hash');return 1
            def __eq__(self,v):counts.append('eq');return True
        o,nd,qs,p,r=self.positive();object.__setattr__(r,'candidates',(Evil(),))
        with patch.object(c,'canonical_patterns',side_effect=AssertionError) as normalizer:
            self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')
        self.assertEqual(counts,[]);normalizer.assert_not_called()

    def test_t09_corrupted_failure_reserve_not_returned(self):
        saved=e.pack(e.BLOCKED);o=e.GroundingOwner();failure=o.fail()
        try:
            object.__setattr__(failure,'goal_status','NATIVE');safe=o.terminal()
            self.assertEqual(safe.goal_status,e.NO_GOAL);self.assertEqual(safe.candidates,())
            self.assertIs(o.terminal(),safe)
        finally:
            for field,value in zip(e.fields(type(e.BLOCKED)),saved):object.__setattr__(e.BLOCKED,field.name,value)

    def test_s01_one_capture_full_scope_positive(self):
        o=e.GroundingOwner(fixture=True);nd,qs=o.fixture_capture(self.full_request());p=o.fixture_evidence(nd,qs[0])
        r=o.evaluate((nd,),qs,(p,));self.assertEqual(r.status,'FIXTURE_ONLY')
        self.assertEqual(nd.source_binding,qs[0].source_binding)

    def test_s02_cross_arm_equal_session_rejected(self):
        o=e.GroundingOwner(fixture=True);nd,_=o.fixture_capture(self.full_request(arm='A'))
        _,qs=o.fixture_capture(self.full_request(arm='B'));self.assertIs(o.fixture_evidence(nd,qs[0]),e.BLOCKED)

    def test_s03_different_namespace_equal_session_rejected(self):
        o=e.GroundingOwner(fixture=True);nd,_=o.fixture_capture(self.full_request(namespace='/tmp/A'))
        _,qs=o.fixture_capture(self.full_request(namespace='/tmp/B'));self.assertIs(o.fixture_evidence(nd,qs[0]),e.BLOCKED)

    def test_s04_equal_labels_distinct_capture_rejected(self):
        o=e.GroundingOwner(fixture=True);nd,_=o.fixture_capture(self.full_request())
        _,qs=o.fixture_capture(self.full_request());self.assertNotEqual(nd.source_binding,qs[0].source_binding)
        self.assertIs(o.fixture_evidence(nd,qs[0]),e.BLOCKED)

    def test_s05_byte_equal_receipt_copy_not_membership(self):
        o,nd,qs=fixture_owner();self.assertIs(o.fixture_evidence(replace(nd),qs[0]),e.BLOCKED)

    def test_s06_same_context_action_other_arm_no_relation(self):
        o=e.GroundingOwner(fixture=True);nd,_=o.fixture_capture(self.full_request(arm='A'))
        _,qs=o.fixture_capture(self.full_request(arm='B'));r=o.evaluate((nd,),qs)
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).reason,'UNLINKED_SCOPE');self.assertFalse(r.candidates)

    def test_s07_capture_or_snapshot_mutation_rejected(self):
        for field,value in [('snapshot','foreign'),('source_binding',('copy',))]:
            o,nd,qs=fixture_owner();object.__setattr__(qs[0],field,value)
            self.assertIs(o.fixture_evidence(nd,qs[0]),e.BLOCKED)

    def test_s08_fixture_cannot_become_native_source(self):
        o,nd,qs=fixture_owner();object.__setattr__(qs[0],'origin',e.GENUINE)
        self.assertIs(o.fixture_evidence(nd,qs[0]),e.BLOCKED)

    def test_b01_verified_relation_unverified_blocker_no_candidate(self):
        original=e.BlockerReceipt
        def unverified(*args,**kwargs):return replace(original(*args,**kwargs),status='BLOCKER_UNVERIFIED')
        o,nd,qs=fixture_owner();p=o.fixture_evidence(nd,qs[0])
        with patch.object(e,'BlockerReceipt',unverified):r=o.evaluate((nd,),qs,(p,))
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).status,'VERIFIED');self.assertFalse(r.candidates)

    def test_b02_q1_allowed_q2_denied_shared_blocker_no_candidate(self):
        o,nd,q1=fixture_owner();req=fixture(constraints=tuple((k,'denied' if k=='guard' else v) for k,v in CLEAR))
        src=req.sources[0];d=c.declaration(src,'q2','SUPPORT_CONFIRMATION',n.CENTER_CONTEXT,n.RIGHT_ACTION,(EFFECT,))
        _,q2=o.fixture_capture(replace(req,declarations=(d,)));p=o.fixture_evidence(nd,q1[0])
        r=o.evaluate((nd,),q1+q2,(p,));self.assertFalse(r.candidates)
        self.assertEqual(e.BlockerReceipt(*r.blockers[0]).status,'BLOCKER_UNVERIFIED')
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).status,'VERIFIED')

    def test_b03_wrong_question_blocker_rejected(self):
        original=e.BlockerReceipt
        def wrong(*a,**kw):return replace(original(*a,**kw),questions=('other-question',))
        o,nd,qs=fixture_owner();p=o.fixture_evidence(nd,qs[0])
        with patch.object(e,'BlockerReceipt',wrong):r=o.evaluate((nd,),qs,(p,))
        self.assertFalse(r.candidates)

    def test_b04_wrong_need_blocker_rejected(self):
        original=e.BlockerReceipt
        def wrong(*a,**kw):return replace(original(*a,**kw),need='other-need')
        o,nd,qs=fixture_owner();p=o.fixture_evidence(nd,qs[0])
        with patch.object(e,'BlockerReceipt',wrong):r=o.evaluate((nd,),qs,(p,))
        self.assertFalse(r.candidates)

    def test_b05_guard_denial_no_authorization(self):
        o,nd,qs=fixture_owner(constraints=tuple((k,'denied' if k=='guard' else v) for k,v in CLEAR))
        p=o.fixture_evidence(nd,qs[0]);r=o.evaluate((nd,),qs,(p,))
        self.assertFalse(r.candidates);self.assertEqual(r.authority,'none')

    def test_b06_unknown_blocker_abstains(self):
        o,nd,qs=fixture_owner();r=o.evaluate((nd,),qs)
        self.assertEqual(e.BlockerReceipt(*r.blockers[0]).status,'BLOCKER_UNVERIFIED');self.assertFalse(r.candidates)

    def test_b07_contradicted_blocker_never_eligible(self):
        original=e.BlockerReceipt
        def wrong(*a,**kw):return replace(original(*a,**kw),status='CONTRADICTED')
        o,nd,qs=fixture_owner();p=o.fixture_evidence(nd,qs[0])
        with patch.object(e,'BlockerReceipt',wrong):r=o.evaluate((nd,),qs,(p,))
        self.assertFalse(r.candidates)

    def test_b08_positive_fixture_exact_verified_blocker(self):
        o,nd,qs,p,r=self.positive();g=e.CandidateGoal(*r.candidates[0]);b=e.BlockerReceipt(*r.blockers[0])
        self.assertEqual((g.blocker,g.need,g.question),(b.identity,b.need,qs[0].identity))
        self.assertEqual((b.status,g.origin,g.authority),('VERIFIED_FIXTURE_BLOCKER',e.FIXTURE,'none'))

    def test_b09_incomplete_alternatives_not_promoted(self):
        o,nd,qs=fixture_owner();object.__setattr__(nd,'alternatives_complete',False)
        self.assertIs(o.fixture_evidence(nd,qs[0]),e.BLOCKED)

    def test_h01_discarded_operation_proposed_only(self):
        mod,m,a=self.module();o=e.GroundingOwner();self.capture(o,mod,m,a,controlled=True,tick=1)
        nd=next(v for v in o.needs if v.criterion=='homeostasis:tension:branch')
        self.assertEqual(m.tone_state.tension,.8);self.assertEqual(nd.alternatives[0][3],'CORRECTION_PROPOSED')
        self.assertEqual(o.corrections,())

    def test_h02_applied_correction_has_independent_post_binding(self):
        mod,m,a=self.module();o=e.GroundingOwner();self.capture(o,mod,m,a,controlled=True,tick=1,apply=True)
        cr=o.corrections[0];self.assertEqual(cr.status,'CORRECTION_EFFECT_OBSERVED')
        self.assertEqual((dict(cr.pre_state)['tension'],dict(cr.post_state)['tension']),(.8,.76))
        self.assertEqual(cr.source_event,m.events[-1].op_id)

    def test_h03_partial_relief_not_threshold_completion(self):
        mod,m,a=self.module();o=e.GroundingOwner();self.capture(o,mod,m,a,controlled=True,tick=1,apply=True)
        row=next(v for v in o.corrections[0].changes if v[0]=='homeostasis:tension:branch')
        self.assertEqual(row[1:3],(.8,.76));self.assertFalse(row[3])
        self.assertEqual(dict(o.corrections[0].application)['need_fully_resolved'],'NOT_ESTABLISHED')

    def test_h04_nonapplication_does_not_claim_authorization_or_effect(self):
        mod,m,a=self.module();o=e.GroundingOwner();self.capture(o,mod,m,a,controlled=True,tick=1)
        self.assertFalse(o.corrections);self.assertEqual(o.evaluate(o.needs).authority,'none')

    def test_h05_changed_operation_before_application_rejected(self):
        mod,m,a=self.module();o=e.GroundingOwner()
        with o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0];object.__setattr__(op,'op_id','changed')
            m.add_event(op)
        self.assertIs(o.failure,e.BLOCKED);self.assertFalse(o.corrections)

    def test_h06_foreign_post_object_rejected(self):
        mod,m,a=self.module();o=e.GroundingOwner();original=m.get_current_tone;count=[0]
        def get():
            count[0]+=1
            return e.ToneState(tension=.76) if m.events else original()
        with patch.object(m,'get_current_tone',get):self.capture(o,mod,m,a,controlled=True,tick=1,apply=True)
        self.assertIs(o.failure,e.BLOCKED);self.assertFalse(o.corrections)

    def test_h07_post_without_captured_pre_not_observed(self):
        mod,m,a=self.module();op=mod.run(1,m,m.tone_state,a)[0];o=e.GroundingOwner()
        with o.observe_homeostasis(mod,m,a,controlled=True):m.add_event(op)
        self.assertEqual(m.tone_state.tension,.76);self.assertFalse(o.corrections)

    def test_h08_proposal_plus_unrelated_question_no_goal(self):
        mod,m,a=self.module();o=e.GroundingOwner(fixture=True);self.capture(o,mod,m,a,controlled=True,tick=1)
        nd=o.needs[1];_,qs=o.fixture_capture(fixture());r=o.evaluate((nd,),qs)
        self.assertFalse(r.candidates);self.assertEqual(e.NeedTargetRelation(*r.relations[0]).reason,'UNLINKED_SCOPE')

    def test_h09_observed_relief_not_epistemic_sufficiency(self):
        mod,m,a=self.module();o=e.GroundingOwner();self.capture(o,mod,m,a,controlled=True,tick=1,apply=True)
        self.assertEqual(dict(o.corrections[0].application)['additional_knowledge_unnecessary'],'UNKNOWN')

    def test_h10_pre_receipt_immutable_after_application(self):
        mod,m,a=self.module();o=e.GroundingOwner()
        with o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0];nd=o.needs[1];saved=e.bounded(e.pack(nd));pre=o.evaluate(o.needs)
            raw=e.bounded(e.pack(pre));m.add_event(op)
        self.assertEqual(e.bounded(e.pack(nd)),saved);self.assertEqual(e.bounded(e.pack(pre)),raw)
        post=o.evaluate(o.needs);self.assertTrue(post.corrections);self.assertFalse(pre.corrections)

    def test_h11_applied_but_post_read_unavailable(self):
        mod,m,a=self.module();o=e.GroundingOwner();original=m.add_event;get=m.get_current_tone
        def bad():raise RuntimeError('post unavailable')
        def commit(op):
            original(op);m.get_current_tone=bad
        try:
            with patch.object(m,'add_event',commit):self.capture(o,mod,m,a,controlled=True,tick=1,apply=True)
            self.assertIsNone(o.failure);self.assertEqual(o.corrections[0].status,'CORRECTION_APPLIED_UNCONFIRMED')
            self.assertEqual(o.corrections[0].post_state,())
        finally:m.get_current_tone=get

    def test_r01_completed_no_verified_need_remains_unknown(self):
        o=e.GroundingOwner(fixture=True);nd,qs=o.fixture_capture(fixture(support=2),observed=.1)
        r=o.evaluate((nd,),qs);rel=e.NeedTargetRelation(*r.relations[0])
        self.assertEqual((rel.status,rel.reason,rel.question_status),('UNKNOWN','NEED_UNVERIFIED','COMPLETED'))

    def test_r02_completed_unlinked_preserves_unlinked(self):
        o,nd,_=fixture_owner();_,qs=o.fixture_capture(fixture(support=2))
        rel=e.NeedTargetRelation(*o.evaluate((nd,),qs).relations[0]);self.assertEqual(rel.reason,'UNLINKED_SCOPE')
        self.assertEqual(rel.status,'UNKNOWN')

    def test_r03_completed_without_relation_proof_unknown(self):
        o,nd,qs=fixture_owner(support=2);rel=e.NeedTargetRelation(*o.evaluate((nd,),qs).relations[0])
        self.assertEqual((rel.status,rel.question_status),('UNKNOWN','COMPLETED'))

    def test_r04_completed_with_independent_fixture_relation_no_new_goal(self):
        o,nd,qs,p,r=self.positive(support=2);rel=e.NeedTargetRelation(*r.relations[0])
        self.assertEqual((rel.status,rel.question_status),('VERIFIED','COMPLETED'));self.assertFalse(r.candidates)

    def test_r05_unresolved_without_proof_unknown(self):
        o,nd,qs=fixture_owner();rel=e.NeedTargetRelation(*o.evaluate((nd,),qs).relations[0])
        self.assertEqual((rel.status,rel.question_status),('UNKNOWN','UNRESOLVED'))

    def test_r06_no_negative_contract_no_fabricated_contradiction(self):
        o,nd,qs=fixture_owner();rel=o.unsupported_relation(nd,qs[0],'negative-label')
        self.assertEqual(rel.status,'UNSUPPORTED');self.assertEqual(rel.contradictions,())
        self.assertIs(o.evaluate((nd,),qs,(rel,)),e.BLOCKED)

    def test_r07_completed_question_never_new_information_candidate(self):
        self.assertFalse(self.positive(support=2)[-1].candidates)

    def test_r08_completion_is_not_homeostatic_uselessness(self):
        o,nd,qs=fixture_owner(support=2);r=o.evaluate((nd,),qs)
        self.assertIn('QUESTION_COMPLETED',r.reasons);self.assertNotIn('CONTRADICTED',r.reasons)

    def test_r09_post_completion_preserves_historical_pre(self):
        o,nd,qs=fixture_owner();pre=o.evaluate((nd,),qs);saved=e.bounded(e.pack(pre))
        postnd,postq=o.fixture_capture(fixture(support=2));post=o.evaluate((postnd,),postq)
        self.assertEqual(e.bounded(e.pack(pre)),saved);self.assertEqual(e.NeedTargetRelation(*pre.relations[0]).question_status,'UNRESOLVED')
        self.assertEqual(e.NeedTargetRelation(*post.relations[0]).question_status,'COMPLETED')

    def test_r10_foreign_arm_completion_cannot_rebind_pre(self):
        o=e.GroundingOwner(fixture=True);nd,qs=o.fixture_capture(self.full_request(arm='A'));pre=o.evaluate((nd,),qs)
        _,foreign=o.fixture_capture(self.full_request(arm='B'));r=o.evaluate((nd,),foreign)
        self.assertEqual(e.NeedTargetRelation(*r.relations[0]).reason,'UNLINKED_SCOPE');self.assertIsNot(pre,r)

    def test_o01_prefailed_homeostasis_entrypoint_no_work(self):
        mod,m,a=self.module();o=e.GroundingOwner();failure=o.fail();before=(o.events,o._sources)
        with patch.object(o,'_before_homeostasis',side_effect=AssertionError):self.capture(o,mod,m,a,controlled=True,tick=1)
        self.assertEqual((o.events,o._sources),before);self.assertIs(o.terminal(),failure)

    def test_o03_first_failure_identity_and_no_input_inspection(self):
        o=e.GroundingOwner();first=o.fail()
        class Bad:
            def __iter__(self):raise AssertionError
        self.assertIs(o.evaluate(Bad()),first);self.assertIs(o.fixture_capture(Bad()),first)
        self.assertIs(o.fixture_evidence(Bad(),Bad()),first)

    def test_o04_failed_terminal_no_events(self):
        o=e.GroundingOwner();first=o.fail();before=o.events
        for _ in range(10):self.assertIs(o.terminal(),first)
        self.assertEqual(o.events,before)

    def test_p01_bare_caller_state_criterion_separate_from_provenance(self):
        mod,m,a=self.module(fatigue=.64,tension=.1,source='caller');o=e.GroundingOwner()
        self.capture(o,mod,m,a,tick=2);nd=o.needs[0]
        self.assertEqual((nd.criterion_status,nd.producer_status,nd.origin,nd.complete),
                         ('CRITERION_MET','UNKNOWN',e.UNKNOWN_PRODUCER,False));self.assertEqual(nd.status,'NEED_UNVERIFIED')

    def test_p02_actual_producer_and_commit_complete(self):
        o,mod,m,a=self.producer();self.capture(o,mod,m,a)
        self.assertEqual((o.needs[0].origin,o.needs[0].complete,o.needs[0].producer_status),
                         (e.COMPOSITION,True,'VERIFIED_PRODUCER_HISTORY'))

    def test_p03_changed_actual_producer_module_id_rejected(self):
        mod,m,a=self.module(tension=.1);o=e.GroundingOwner();neuro=e.NeuromodulationModule(mod.id_gen,m.pattern_registry)
        with o.observe_tone_producer(neuro,m):
            op=neuro.run(1,m)[0];object.__setattr__(op,'source_module','caller');m.add_event(op)
        self.assertIs(o.failure,e.BLOCKED)

    def test_p04_changed_stored_source_identity_rejected(self):
        o,mod,m,a=self.producer();object.__setattr__(m.events[-1],'op_id','foreign')
        self.capture(o,mod,m,a);self.assertIs(o.failure,e.BLOCKED)

    def test_p05_same_final_state_different_histories_not_merged(self):
        one,mod,m,a=self.producer();self.capture(one,mod,m,a)
        two,mod,m,a=self.producer(ticks=range(2,34));self.capture(two,mod,m,a,tick=34)
        self.assertEqual(one.needs[0].observed,two.needs[0].observed)
        self.assertNotEqual(one.needs[0].source_binding,two.needs[0].source_binding)
        self.assertNotEqual(one.needs[0].provenance,two.needs[0].provenance)

    def test_p06_missing_producer_history_incomplete(self):
        o,mod,m,a=self.producer();m.events.pop(0);self.capture(o,mod,m,a)
        self.assertFalse(o.needs[0].complete);self.assertEqual(o.needs[0].criterion_status,'CRITERION_MET')

    def test_p07_producer_label_without_capture_not_authority(self):
        mod,m,a=self.module(fatigue=.64,tension=.1,source='neuromodulation_module');o=e.GroundingOwner()
        self.capture(o,mod,m,a,tick=2);self.assertFalse(o.needs[0].complete)
        self.assertEqual(o.needs[0].origin,e.UNKNOWN_PRODUCER)

    def test_p08_controlled_origin_remains_controlled(self):
        mod,m,a=self.module();o=e.GroundingOwner();self.capture(o,mod,m,a,controlled=True,tick=1)
        self.assertEqual(o.needs[1].origin,e.CONTROLLED);self.assertFalse(o.needs[1].complete)

    def test_p09_valid_criterion_unknown_provenance_no_goal(self):
        mod,m,a=self.module(fatigue=.64,tension=.1,source='caller');o=e.GroundingOwner(fixture=True)
        self.capture(o,mod,m,a,tick=2);nd=o.needs[0];_,qs=o.fixture_capture(fixture())
        r=o.evaluate((nd,),qs);self.assertFalse(r.candidates);self.assertEqual(r.goal_status,e.NO_GOAL)

    def test_p10_unobserved_actual_native_producer_incomplete(self):
        mod,m,a=self.module(tension=.1);neuro=e.NeuromodulationModule(mod.id_gen,m.pattern_registry)
        for tick in range(1,33):
            for op in neuro.run(tick,m):m.add_event(op)
        o=e.GroundingOwner();self.capture(o,mod,m,a)
        self.assertFalse(o.needs[0].complete);self.assertEqual(o.needs[0].criterion_status,'CRITERION_MET')

    def test_x03_proposed_completed_unknown_relation_no_goal(self):
        mod,m,a=self.module();o=e.GroundingOwner(fixture=True);self.capture(o,mod,m,a,controlled=True,tick=1)
        nd=o.needs[1];_,qs=o.fixture_capture(fixture(support=2));r=o.evaluate((nd,),qs)
        rel=e.NeedTargetRelation(*r.relations[0]);self.assertEqual((rel.status,rel.reason),('UNKNOWN','UNLINKED_SCOPE'))
        self.assertFalse(r.candidates);self.assertFalse(r.corrections)

    def test_x04_prefailed_owner_does_not_project_malformed_source(self):
        o=e.GroundingOwner();o.fail()
        with patch.object(e,'project',side_effect=AssertionError),o.observe_homeostasis(object(),object(),object()):pass
        self.assertEqual(o.events,())

    def test_x07_fixture_positive_tampered_after_evaluation_blocked(self):
        o,nd,qs,p,r=self.positive();object.__setattr__(r,'goal_status','NATIVE')
        self.assertEqual(o.terminal().goal_status,e.NO_GOAL)

    def test_x08_partial_applied_relief_unresolved_need_unrelated_target(self):
        mod,m,a=self.module();o=e.GroundingOwner(fixture=True);self.capture(o,mod,m,a,controlled=True,tick=1,apply=True)
        nd=o.needs[1];_,qs=o.fixture_capture(fixture());r=o.evaluate((nd,),qs)
        self.assertTrue(r.corrections);self.assertFalse(r.candidates)
        self.assertFalse(next(v for v in o.corrections[0].changes if v[0]==nd.criterion)[3])

    def test_x11_failure_monotonic_after_healthy_capture(self):
        o,nd,qs=fixture_owner()
        with patch.object(e,'NeedTargetRelation',side_effect=MemoryError):first=o.evaluate((nd,),qs)
        events=o.events
        for _ in range(3):self.assertIs(o.evaluate((nd,),qs),first)
        self.assertEqual(events,o.events)

    def test_x12_multi_question_unscoped_proof_not_sufficient(self):
        o,nd,q1=fixture_owner();req=fixture();src=req.sources[0]
        _,q2=o.fixture_capture(replace(req,declarations=(c.declaration(src,'q2','SUPPORT_CONFIRMATION',n.CENTER_CONTEXT,n.RIGHT_ACTION,(EFFECT,)),)))
        p=o.fixture_evidence(nd,q1[0]);r=o.evaluate((nd,),q1+q2,(p,))
        self.assertFalse(r.candidates);self.assertEqual(e.BlockerReceipt(*r.blockers[0]).status,'BLOCKER_UNVERIFIED')

    def test_x01_cross_arm_rejection_then_terminal_tamper_stays_failed(self):
        o,nd,qs,p,pre=self.positive();_,other=o.fixture_capture(self.full_request(arm='B'))
        self.assertIs(o.fixture_evidence(nd,other[0]),e.BLOCKED)
        object.__setattr__(pre,'goal_status','NATIVE')
        self.assertEqual(o.terminal().goal_status,e.NO_GOAL);self.assertFalse(o.terminal().candidates)

    def test_x10_incomplete_history_matching_session_labels_not_linked(self):
        o,mod,m,a=self.producer();m.events.pop(0);self.capture(o,mod,m,a)
        nd=o.needs[0]
        # Even a matching scalar session label cannot replace native provenance.
        o.fixture=True
        _,qs=o.fixture_capture(fixture(scope=nd.scope));r=o.evaluate((nd,),qs)
        self.assertFalse(nd.complete);self.assertFalse(r.candidates)

    def test_producer_and_application_weakrefs_release_memory_graph(self):
        o,mod,m,a=self.producer();self.capture(o,mod,m,a,apply=True)
        mr,er=weakref.ref(m),weakref.ref(m.events[-1]);del mod,m,a;gc.collect()
        self.assertIsNone(mr());self.assertIsNone(er());self.assertTrue(o.corrections)

    def test_correction_receipt_corruption_rejected_before_report(self):
        mod,m,a=self.module();o=e.GroundingOwner();self.capture(o,mod,m,a,controlled=True,tick=1,apply=True)
        object.__setattr__(o.corrections[0],'post_state',(('tension',0.),))
        self.assertEqual(o.evaluate(o.needs).status,'GROUNDING_BLOCKED')

    def test_native_producer_exception_identity_and_wrapper_restore(self):
        mod,m,a=self.module(tension=.1);o=e.GroundingOwner();neuro=e.NeuromodulationModule(mod.id_gen,m.pattern_registry)
        error=RuntimeError('native producer')
        def native_failure(*a):raise error
        with patch.object(neuro,'run',native_failure):
            with o.observe_tone_producer(neuro,m):
                with self.assertRaises(RuntimeError) as caught:neuro.run(1,m)
            self.assertIs(neuro.run,native_failure)
        self.assertIs(caught.exception,error);self.assertNotIn('add_event',vars(m))

    def test_native_application_exception_not_suppressed(self):
        mod,m,a=self.module();o=e.GroundingOwner();error=RuntimeError('native commit')
        def native_failure(op):raise error
        with patch.object(m,'add_event',native_failure),o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0]
            with self.assertRaises(RuntimeError) as caught:m.add_event(op)
        self.assertIs(caught.exception,error);self.assertFalse(o.corrections)

    def test_persistent_serializer_fault_preserves_first_failure_identity(self):
        o,nd,qs=fixture_owner()
        with patch.object(e,'bounded',side_effect=MemoryError):
            first=o.evaluate((nd,),qs)
            self.assertEqual(first.status,'GROUNDING_BLOCKED')
            self.assertIs(o.terminal(),first);self.assertIs(o.evaluate(),first)

    def test_producer_observation_native_state_operation_id_order_parity(self):
        def arm(observed):
            mod,m,active=self.module(tension=.1);neuro=e.NeuromodulationModule(mod.id_gen,m.pattern_registry)
            owner=e.GroundingOwner();trace=[];original=mod.id_gen.next
            def next_id(prefix):
                value=original(prefix);trace.append((prefix,value));return value
            with patch.object(mod.id_gen,'next',next_id),ExitStack() as stack:
                if observed:stack.enter_context(owner.observe_tone_producer(neuro,m))
                for tick in range(1,33):
                    for op in neuro.run(tick,m):m.add_event(op)
            with ExitStack() as stack:
                if observed:stack.enter_context(owner.observe_homeostasis(mod,m,active))
                for op in mod.run(33,m,m.tone_state,active):m.add_event(op)
            if observed:self.assertTrue(owner.needs[0].complete)
            return (e.tone_payload(m.tone_state),tuple(trace),tuple(sorted(mod.id_gen._counters.items())),
                    tuple(e.GroundingOwner._operation(v,stored=True) for v in m.events))
        self.assertEqual(arm(False),arm(True))


class CorrectionNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='rnd032d-native-');cls.root=Path(cls.temp.name)
        cls.pair=n.native.acquire_pair(cls.root/'training');cls.base=n.trajectory(cls.root/'base',cls.pair,observed=True)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):
        self.temp_case=tempfile.TemporaryDirectory(prefix='rnd032d-native-case-');self.addCleanup(self.temp_case.cleanup)
        self.case=Path(self.temp_case.name)

    def test_o02_prefailed_need_owner_genuine_mixed_zero_work(self):
        o=e.GroundingOwner();first=o.fail();actual=e.GroundingOwner._capture_questions;seen=[]
        def capture(owner,*args,**kwargs):
            if owner is o:seen.append('forbidden')
            return actual(owner,*args,**kwargs)
        with patch.object(e.GroundingOwner,'_capture_questions',capture),e.instrument_questions(need_owner=o):
            arm=n.trajectory(self.case/'run',self.pair,observed=True)
        self.assertEqual(arm['semantic'],self.base['semantic']);self.assertEqual((len(o.events),len(o._sources)),(0,0))
        self.assertEqual(seen,[]);self.assertIs(o.terminal(),first)

    def test_o05_owner_fails_after_context_preflight(self):
        o=e.GroundingOwner()
        with e.instrument_questions(need_owner=o):
            first=o.fail();arm=n.trajectory(self.case/'run',self.pair,observed=True)
        self.assertEqual(arm['semantic'],self.base['semantic']);self.assertEqual(o.events,());self.assertIs(o.terminal(),first)

    def test_o06_capture_failure_after_healthy_owner_switch(self):
        o=e.GroundingOwner();actual=e.GroundingOwner._capture_questions
        def capture(owner,*a,**kw):
            if owner is o:raise MemoryError('diagnostic')
            return actual(owner,*a,**kw)
        with patch.object(e.GroundingOwner,'_capture_questions',capture),e.instrument_questions(need_owner=o):
            arm=n.trajectory(self.case/'run',self.pair,observed=True)
        self.assertEqual(arm['semantic'],self.base['semantic']);self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')

    def test_o07_native_selector_identity_traceback_prefailed_owner(self):
        path=self.case/'store.json';path.write_bytes(self.pair.store_bytes);s=n.native.make_episode(self.case,path,column=1)
        o=e.GroundingOwner();o.fail();failure=RuntimeError('native')
        def native_failure(*a):raise failure
        with e.instrument_questions(need_owner=o),patch.object(s.components.selector,'select_native',native_failure):
            d=n.DiagnosticOwner(s,experiment='native',probes=n.DEFAULT_PROBES)
            try:
                with d.observe():s.run()
            except RuntimeError as actual:
                self.assertIs(actual,failure);self.assertIn('native_failure',[f.name for f in traceback.extract_tb(actual.__traceback__)])
            else:self.fail('swallowed')

    def test_o08_failed_owner_gc_releases_native_graph(self):
        path=self.case/'store.json';path.write_bytes(self.pair.store_bytes);s=n.native.make_episode(self.case,path,column=1)
        sr,wr=weakref.ref(s),weakref.ref(s.components.world);o=e.GroundingOwner();o.fail()
        with e.instrument_questions(need_owner=o):
            d=n.DiagnosticOwner(s,experiment='gc',probes=n.DEFAULT_PROBES)
            with d.observe():s.run()
        del d,s;gc.collect();self.assertIsNone(sr());self.assertIsNone(wr())

    def test_x05_bare_source_and_genuine_question_no_origin_promotion(self):
        registry=e.PatternRegistry(self.case/'manifest.json');ids=e.IdGenerator();m=e.ContextMemory(ids,registry)
        m.add_event(e.ContextOperation('caller',e.OperationMarker.NEUROMODULATION_UPDATE,1,'caller',None,{'tone_state':e.ToneState(fatigue=.64)}))
        mod=e.HomeostasisModule(ids,registry);active=e.ActiveContextField();o=e.GroundingOwner()
        with o.observe_homeostasis(mod,m,active):mod.run(2,m,m.tone_state,active)
        with e.instrument_questions(need_owner=o):arm=n.trajectory(self.case/'run',self.pair,observed=True)
        self.assertEqual(arm['semantic'],self.base['semantic']);self.assertFalse(o.terminal().candidates)
        self.assertEqual(o.needs[0].producer_status,'UNKNOWN');self.assertFalse(o.needs[0].complete)

    def test_x06_verified_composition_genuine_question_no_shared_lineage(self):
        o,_,_,_=e.module_experiment(self.case/'composition')
        with e.instrument_questions(need_owner=o):arm=n.trajectory(self.case/'run',self.pair,observed=True)
        self.assertEqual(arm['semantic'],self.base['semantic']);self.assertTrue(o.needs[0].complete)
        r=o.terminal();self.assertIn('UNLINKED_SCOPE',r.reasons);self.assertFalse(r.candidates)

    def test_s7_authorized_post_preserves_need_provenance_and_terminal(self):
        o,_,_,_=e.module_experiment(self.case/'composition')
        with e.instrument_questions(need_owner=o):arm=n.trajectory(self.case/'run',self.pair,observed=True)
        pre=o.terminal();raw=e.bounded(e.pack(pre));post=n.recovery_case(self.case/'post',arm['store_bytes'],commands=(n.native.RIGHT,))
        self.assertTrue(post['pre_unchanged']);self.assertEqual(post['physical'],1)
        self.assertEqual(e.bounded(e.pack(o.terminal())),raw);self.assertTrue(o.needs[0].complete)


class FreshnessScopeTests(unittest.TestCase):
    """F: original E stimuli plus fresh-target membership and passive overflow."""
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='rnd032f-case-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.ordinal=0

    def deps(self):
        self.ordinal+=1;reg=e.PatternRegistry(self.root/str(self.ordinal)/'manifest.json')
        ids=e.IdGenerator();m=e.ContextMemory(ids,reg);m.tone_state=e.ToneState(tension=.8)
        return e.HomeostasisModule(ids,reg),m,e.ActiveContextField()

    def warm(self,kind='homeostasis'):
        owner=e.GroundingOwner();held=[]
        for _ in range(4):
            mod,m,a=self.deps();held.append((mod,m,a))
            if kind=='homeostasis':
                with owner.observe_homeostasis(mod,m,a,controlled=True):mod.run(1,m,m.tone_state,a)
            else:
                p=e.NeuromodulationModule(mod.id_gen,m.pattern_registry)
                with owner.observe_tone_producer(p,m):
                    for op in p.run(1,m):m.add_event(op)
        self.assertIsNone(owner.failure);self.assertEqual(len(owner._memory_scopes),4)
        return owner,held

    def stale(self,*,foreign=False,repeats=1,owner=None):
        # E original setup: a stale native stored clone predates the delegated call.
        mod,m,a=self.deps();before=m.tone_state;other=e.ContextMemory(e.IdGenerator(),m.pattern_registry)
        owner=e.GroundingOwner() if owner is None else owner;flag=[False];calls=[];reads=[0]
        actual_get=m.get_current_tone
        def get():
            reads[0]+=1
            if (reads[0]>=3 if foreign else flag[0]):raise RuntimeError('post unavailable')
            return actual_get()
        def noop(op):calls.append(op.op_id);flag[0]=True
        m.get_current_tone=get;m.add_event=other.add_event if foreign else noop
        with owner.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0]
            e.ContextMemory.add_event(m,op);m.tone_state=before;old=m.events[-1]
            for _ in range(repeats):m.add_event(op)
        return owner,m,other,old,calls

    def apply(self,owner=None):
        mod,m,a=self.deps();owner=e.GroundingOwner() if owner is None else owner
        with owner.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0];m.add_event(op)
        return owner,mod,m,a,op

    def test_a01_original_stale_matching_event_not_applied(self):
        o,m,other,old,calls=self.stale()
        self.assertEqual((len(m.events),m.tone_state.tension,len(calls)),(1,.8,1))
        self.assertIs(m.events[-1],old);self.assertFalse(o.corrections);self.assertIsNotNone(o.failure)

    def test_a02_repeated_noop_never_reuses_old_confirmation(self):
        o,m,other,old,calls=self.stale(repeats=2)
        self.assertEqual(len(calls),2);self.assertEqual(len(m.events),1);self.assertFalse(o.corrections)
        first=o.terminal();self.assertIs(o.terminal(),first)

    def test_a03_original_foreign_bound_method_not_target_application(self):
        o,m,other,old,calls=self.stale(foreign=True)
        self.assertEqual((m.tone_state.tension,other.tone_state.tension),(.8,.76))
        self.assertEqual((len(m.events),len(other.events)),(1,1));self.assertIs(m.events[-1],old)
        self.assertFalse(o.corrections);self.assertIsNotNone(o.failure)

    def test_a04_fresh_target_commit_has_frontier_and_attempt(self):
        o,mod,m,a,op=self.apply();cr=o.corrections[0]
        self.assertEqual(cr.status,'CORRECTION_EFFECT_OBSERVED')
        self.assertEqual(dict(cr.application)['event_frontier'],(0,1))
        self.assertEqual(len(dict(cr.application)['application_attempt']),36)
        self.assertEqual(cr.source_event,m.events[-1].op_id)

    def test_a05_fresh_target_event_wrong_payload_rejected(self):
        mod,m,a=self.deps();o=e.GroundingOwner();real=m.add_event
        def wrong(op):real(replace(op,op_id='wrong-operation'))
        m.add_event=wrong
        with o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0];m.add_event(op)
        self.assertEqual(len(m.events),1);self.assertFalse(o.corrections);self.assertIsNotNone(o.failure)

    def test_a06_byte_equal_foreign_operation_state_identity_rejected(self):
        mod,m,a=self.deps();foreign,fm,fa=self.deps();foreign_op=foreign.run(1,fm,fm.tone_state,fa)[0]
        real=m.add_event;reads=[0]
        def foreign_commit(op):real(foreign_op)
        def get():
            reads[0]+=1
            if reads[0]>=3:raise RuntimeError('POST unavailable')
            return m.tone_state
        m.add_event=foreign_commit;m.get_current_tone=get;o=e.GroundingOwner()
        with o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0]
            self.assertEqual(e.GroundingOwner._operation(op),e.GroundingOwner._operation(foreign_op))
            self.assertIsNot(op.payload['tone_state'],foreign_op.payload['tone_state']);m.add_event(op)
        self.assertEqual(len(m.events),1);self.assertFalse(o.corrections);self.assertIsNotNone(o.failure)

    def test_a07_post_change_without_fresh_event_not_attributed(self):
        mod,m,a=self.deps();o=e.GroundingOwner()
        def state_only(op):m.tone_state=op.payload['tone_state']
        m.add_event=state_only
        with o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0];m.add_event(op)
        self.assertEqual(m.tone_state.tension,.76);self.assertEqual(m.events,[]);self.assertFalse(o.corrections)

    def test_a08_fresh_event_but_unchanged_actual_state_no_relief(self):
        mod,m,a=self.deps();o=e.GroundingOwner();real=m.add_event;before=m.tone_state
        def reset(op):real(op);m.tone_state=before
        m.add_event=reset
        with o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0];m.add_event(op)
        self.assertEqual((len(m.events),m.tone_state.tension),(1,.8));self.assertFalse(o.corrections)

    def test_a09_partial_observed_relief_not_complete_restoration(self):
        o,mod,m,a,op=self.apply();cr=o.corrections[0]
        row=next(v for v in cr.changes if v[0]=='homeostasis:tension:branch')
        self.assertEqual(row[1:],(.8,.76,False))
        self.assertEqual(dict(cr.application)['need_fully_resolved'],'NOT_ESTABLISHED')
        self.assertEqual(dict(cr.application)['additional_knowledge_unnecessary'],'UNKNOWN')

    def test_a10_actual_post_point8_not_proposed_point76(self):
        mod,m,a=self.deps();o=e.GroundingOwner();real=m.add_event
        def unchanged(op):real(op);m.tone_state=e.ToneState(tension=.8)
        m.add_event=unchanged
        with o.observe_homeostasis(mod,m,a,controlled=True):
            op=mod.run(1,m,m.tone_state,a)[0];m.add_event(op)
        self.assertEqual(m.tone_state.tension,.8);self.assertFalse(o.corrections)

    def test_a11_detached_event_or_result_copy_cannot_rewrite_capture(self):
        o,mod,m,a,op=self.apply();original=e.bounded(e.pack(o.corrections[0]))
        detached=replace(m.events[-1],op_id='foreign')
        object.__setattr__(op,'op_id','changed-after-commit')
        report=o.evaluate(o.needs)
        self.assertEqual(e.bounded(report.corrections[0]),original)
        self.assertNotEqual(detached.op_id,m.events[-1].op_id)
        object.__setattr__(o.corrections[0],'source_event','copy')
        self.assertEqual(o.evaluate(o.needs).status,'GROUNDING_BLOCKED')

    def test_a12_distinct_applications_have_distinct_fresh_attempts(self):
        mod,m,a=self.deps();o=e.GroundingOwner()
        with o.observe_homeostasis(mod,m,a,controlled=True):
            for tick in (1,2):
                for op in mod.run(tick,m,m.tone_state,a):m.add_event(op)
        self.assertEqual(len(o.corrections),2)
        x,y=(dict(v.application) for v in o.corrections)
        self.assertEqual((x['event_frontier'],y['event_frontier']),((0,1),(1,2)))
        self.assertNotEqual(x['application_attempt'],y['application_attempt'])

    def test_b01_four_valid_scopes_remain_healthy(self):
        for kind in ('homeostasis','producer'):
            o,held=self.warm(kind);self.assertIsNone(o.failure)
            self.assertEqual(len(o._memory_scopes),4)

    def test_b02_fifth_homeostasis_body_exactly_once(self):
        o,held=self.warm();mod,m,a=self.deps();calls=[];real=mod.run
        def native(*args):calls.append(1);return real(*args)
        mod.run=native
        with o.observe_homeostasis(mod,m,a,controlled=True):
            for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        self.assertEqual(calls,[1]);self.assertEqual(m.tone_state.tension,.76)
        self.assertEqual(o.terminal().reasons,('diagnostic_resource_exhausted',))
        self.assertEqual(len(o._memory_scopes),4)

    def test_b03_fifth_producer_body_exactly_once(self):
        o,held=self.warm('producer');mod,m,a=self.deps();p=e.NeuromodulationModule(mod.id_gen,m.pattern_registry)
        calls=[];real=p.run
        def native(*args):calls.append(1);return real(*args)
        p.run=native
        with o.observe_tone_producer(p,m):
            for op in p.run(1,m):m.add_event(op)
        self.assertEqual(calls,[1]);self.assertEqual(m.tone_state.fatigue,.02)
        self.assertEqual(o.terminal().reasons,('diagnostic_resource_exhausted',))

    def test_b04_overflow_registers_no_scope_event_or_source(self):
        o,held=self.warm();saved=(o.events,o._sources,o._memory_scopes,o._producer_commits)
        mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a,controlled=True):mod.run(1,m,m.tone_state,a)
        self.assertEqual((o.events,o._sources,o._memory_scopes,o._producer_commits),saved)

    def test_b05_failed_owner_passes_body_with_zero_projection(self):
        o,held=self.warm();mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a,controlled=True):mod.run(1,m,m.tone_state,a)
        first=o.terminal();saved=(o.events,o._sources,o._memory_scopes)
        mod,m,a=self.deps();calls=[]
        with patch.object(e,'project',side_effect=AssertionError) as project,patch.object(o,'_application_frontier',side_effect=AssertionError) as frontier:
            with o.observe_homeostasis(mod,m,a,controlled=True):
                calls.append(1)
                for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        self.assertEqual(calls,[1]);project.assert_not_called();frontier.assert_not_called()
        self.assertEqual((o.events,o._sources,o._memory_scopes),saved);self.assertIs(o.terminal(),first)

    def test_b06_resource_first_failure_survives_later_errors(self):
        o,held=self.warm();mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a):pass
        first=o.terminal();self.assertIs(o.fail(),first)
        self.assertIs(o.evaluate((object(),)),first);self.assertEqual(first.reasons,('diagnostic_resource_exhausted',))

    def test_b07_native_exception_identity_and_no_diagnostic_context(self):
        for kind in ('homeostasis','producer'):
            o,held=self.warm(kind);mod,m,a=self.deps();error=RuntimeError('native after overflow')
            try:
                observer=o.observe_homeostasis(mod,m,a) if kind=='homeostasis' else o.observe_tone_producer(e.NeuromodulationModule(mod.id_gen,m.pattern_registry),m)
                with observer:
                    def native_failure():raise error
                    native_failure()
            except RuntimeError as actual:
                self.assertIs(actual,error);self.assertIsNone(actual.__context__)
                self.assertIn('native_failure',[v.name for v in traceback.extract_tb(actual.__traceback__)])
            else:self.fail('native exception swallowed')

    def test_b08_native_memory_change_persists_after_overflow(self):
        o,held=self.warm();mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a,controlled=True):
            for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        self.assertEqual((len(m.events),m.tone_state.tension),(1,.76))
        self.assertFalse(o.corrections)

    def test_b09_other_setup_fault_yields_body_once(self):
        mod,m,a=self.deps();o=e.GroundingOwner();calls=[]
        with patch.object(o,'_memory_scope',side_effect=MemoryError):
            with o.observe_homeostasis(mod,m,a):
                calls.append(1);mod.run(1,m,m.tone_state,a)
        self.assertEqual(calls,[1]);self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')

    def test_b10_no_extra_production_ids_during_overflow(self):
        o,held=self.warm();mod,m,a=self.deps();self.assertEqual(dict(mod.id_gen._counters),{})
        with o.observe_homeostasis(mod,m,a):
            self.assertEqual(dict(mod.id_gen._counters),{})
            mod.run(1,m,m.tone_state,a)
        self.assertEqual(dict(mod.id_gen._counters),{'tone':1,'homeostasis':1,'op':1})

    def test_b11_overflow_terminal_is_not_not_evaluated(self):
        o,held=self.warm();mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a):pass
        self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')
        self.assertEqual(o.terminal().goal_status,e.NO_GOAL)

    def test_b12_confirmed_receipts_remain_historical_after_overflow(self):
        o,held=self.warm();old=tuple(e.bounded(e.pack(v)) for v in o.needs);mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a):mod.run(1,m,m.tone_state,a)
        first=o.terminal();mod,m,a=held[0]
        with o.observe_homeostasis(mod,m,a):
            for op in mod.run(2,m,m.tone_state,a):m.add_event(op)
        self.assertEqual(tuple(e.bounded(e.pack(v)) for v in o.needs),old);self.assertIs(o.terminal(),first)

    def test_c01_scope_overflow_and_stale_event_no_confirmation(self):
        o,held=self.warm();saved=(o.events,o._sources);o,m,other,old,calls=self.stale(owner=o)
        self.assertEqual((len(m.events),m.tone_state.tension),(1,.8));self.assertFalse(o.corrections)
        self.assertEqual((o.events,o._sources),saved);self.assertEqual(len(calls),1)

    def test_c02_scope_overflow_foreign_callback_keeps_native_effect(self):
        o,held=self.warm();saved=(o.events,o._sources);o,m,other,old,calls=self.stale(owner=o,foreign=True)
        self.assertEqual((m.tone_state.tension,other.tone_state.tension),(.8,.76))
        self.assertEqual((o.events,o._sources),saved);self.assertFalse(o.corrections)

    def test_c03_already_failed_owner_genuine_correction_runs_once(self):
        o=e.GroundingOwner();first=o.fail();o,mod,m,a,op=self.apply(o)
        self.assertEqual((m.tone_state.tension,len(m.events)),(.76,1));self.assertFalse(o.corrections)
        self.assertIs(o.terminal(),first);self.assertEqual(o.events,())

    def test_c04_fresh_commit_then_diagnostic_fault_keeps_native_state(self):
        mod,m,a=self.deps();o=e.GroundingOwner();original=e.CorrectionReceipt
        with patch.object(e,'CorrectionReceipt',side_effect=MemoryError),o.observe_homeostasis(mod,m,a,controlled=True):
            for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        self.assertEqual((m.tone_state.tension,len(m.events)),(.76,1));self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')

    def test_c05_equal_payload_two_memories_have_distinct_application_scope(self):
        o=e.GroundingOwner();data=[]
        for _ in range(2):
            o,mod,m,a,op=self.apply(o);data.append(e.GroundingOwner._operation(op))
        self.assertEqual(data[0],data[1]);self.assertEqual(len(o.corrections),2)
        x,y=(dict(v.application) for v in o.corrections)
        self.assertNotEqual(x['memory_scope'],y['memory_scope'])
        self.assertNotEqual(x['application_attempt'],y['application_attempt'])

    def test_c06_module_composition_fatigue_remains_verified(self):
        o,r,_,_=e.module_experiment(self.root/'composition');nd=o.needs[0]
        self.assertEqual((nd.observed,nd.origin,nd.complete),(.64,e.COMPOSITION,True))
        self.assertFalse(r.candidates);self.assertEqual(o.corrections[0].status,'CORRECTION_EFFECT_OBSERVED')

    def test_c07_bare_caller_producer_remains_incomplete(self):
        mod,m,a=self.deps();m.add_event(e.ContextOperation('caller',e.OperationMarker.NEUROMODULATION_UPDATE,1,'caller',None,{'tone_state':e.ToneState(fatigue=.64)}));o=e.GroundingOwner()
        with o.observe_homeostasis(mod,m,a):mod.run(2,m,m.tone_state,a)
        nd=o.needs[0];self.assertEqual(nd.criterion_status,'CRITERION_MET');self.assertFalse(nd.complete)
        self.assertEqual(nd.origin,e.UNKNOWN_PRODUCER)

    def test_c08_proposed_completed_question_unknown_relation_no_goal(self):
        mod,m,a=self.deps();o=e.GroundingOwner(fixture=True)
        with o.observe_homeostasis(mod,m,a,controlled=True):mod.run(1,m,m.tone_state,a)
        need=o.needs[1];_,qs=o.fixture_capture(fixture(support=2));r=o.evaluate((need,),qs)
        rel=e.NeedTargetRelation(*r.relations[0]);self.assertEqual((rel.status,rel.question_status),('UNKNOWN','COMPLETED'))
        self.assertFalse(r.candidates);self.assertFalse(r.corrections)

    def test_c09_fixture_positive_terminal_tampering_still_blocked(self):
        o,nd,qs=fixture_owner();p=o.fixture_evidence(nd,qs[0]);r=o.evaluate((nd,),qs,(p,))
        self.assertEqual(r.status,'FIXTURE_ONLY');object.__setattr__(r,'goal_status','NATIVE')
        self.assertEqual(o.terminal().goal_status,e.NO_GOAL)

    def test_c11_native_error_in_exhausted_scope_not_reclassified(self):
        o,held=self.warm('producer');mod,m,a=self.deps();p=e.NeuromodulationModule(mod.id_gen,m.pattern_registry)
        err=KeyboardInterrupt('native interrupt')
        with self.assertRaises(KeyboardInterrupt) as caught:
            with o.observe_tone_producer(p,m):raise err
        self.assertIs(caught.exception,err);self.assertEqual(o.terminal().reasons,('diagnostic_resource_exhausted',))

    def test_c12_repeated_terminal_access_after_overflow_is_constant(self):
        o,held=self.warm();mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a):pass
        first=o.terminal();saved=(o.events,o._sources,o._memory_scopes)
        with patch.object(e,'bounded',side_effect=AssertionError),patch.object(e,'project',side_effect=AssertionError):
            for _ in range(8):self.assertIs(o.terminal(),first)
        self.assertEqual((o.events,o._sources,o._memory_scopes),saved)

    def test_resource_failure_reserve_tampering_cannot_resurrect_goal(self):
        o,held=self.warm();mod,m,a=self.deps()
        with o.observe_homeostasis(mod,m,a):pass
        first=o.terminal();saved=e.pack(first)
        try:
            object.__setattr__(first,'goal_status','CANDIDATE_NATIVE_NEED_DERIVED_GOAL')
            object.__setattr__(first,'candidates',(('fake-genuine',),))
            safe=o.terminal()
            self.assertEqual((safe.goal_status,safe.candidates),(e.NO_GOAL,()))
            self.assertEqual(safe.reasons,('diagnostic_resource_exhausted',))
            self.assertIs(o.terminal(),safe)
        finally:
            for field,value in zip(e.fields(type(first)),saved):object.__setattr__(first,field.name,value)

    def test_frontier_prefix_identity_replacement_rejected(self):
        mod,m,a=self.deps();m.add_event(e.ContextOperation('prior',e.OperationMarker.NEUROMODULATION_UPDATE,0,'fixture',None,{'tone_state':m.tone_state}));o=e.GroundingOwner();real=m.add_event
        def replace_prefix(op):
            m.events[0]=replace(m.events[0]);real(op)
        m.add_event=replace_prefix
        with o.observe_homeostasis(mod,m,a,controlled=True):
            for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        self.assertEqual(len(m.events),2);self.assertFalse(o.corrections);self.assertIsNotNone(o.failure)

    def test_frontier_collection_swap_rejected(self):
        mod,m,a=self.deps();o=e.GroundingOwner();real=m.add_event
        def swap(op):m.events=list(m.events);real(op)
        m.add_event=swap
        with o.observe_homeostasis(mod,m,a,controlled=True):
            for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        self.assertEqual(len(m.events),1);self.assertFalse(o.corrections)

    def test_diagnostic_setup_exception_released_before_native_body(self):
        mod,m,a=self.deps();o=e.GroundingOwner();refs=[]
        class SetupError(RuntimeError):pass
        def setup(memory):
            error=SetupError('setup');refs.append(weakref.ref(error));raise error
        with patch.object(o,'_memory_scope',side_effect=setup):
            with o.observe_homeostasis(mod,m,a):
                gc.collect();self.assertTrue(refs and all(ref() is None for ref in refs))
                mod.run(1,m,m.tone_state,a)
        self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')

    def test_partial_observer_install_failure_restores_and_yields_once(self):
        import builtins
        mod,m,a=self.deps();o=e.GroundingOwner();calls=[];failed=[False]
        def install(obj,name,value):
            if obj is m and name=='add_event' and not failed[0]:
                failed[0]=True;raise MemoryError('installation')
            return builtins.setattr(obj,name,value)
        with patch.object(e,'setattr',install,create=True):
            with o.observe_homeostasis(mod,m,a):
                calls.append(1)
                for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        self.assertEqual(calls,[1]);self.assertEqual(m.tone_state.tension,.76)
        self.assertNotIn('run',vars(mod));self.assertNotIn('add_event',vars(m))
        self.assertEqual(o.terminal().status,'GROUNDING_BLOCKED')


class FreshnessNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='rnd032f-native-');cls.root=Path(cls.temp.name)
        cls.pair=n.native.acquire_pair(cls.root/'training');cls.base=n.trajectory(cls.root/'control',cls.pair,observed=True)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):
        self.case_temp=tempfile.TemporaryDirectory(prefix='rnd032f-native-case-');self.addCleanup(self.case_temp.cleanup)
        self.case=Path(self.case_temp.name)

    def test_c10_cross_arm_fixture_genuine_question_stays_unlinked(self):
        o,nd,_=fixture_owner();other,qs=o.fixture_capture(fixture(scope='other-arm'))
        self.assertEqual(e.NeedTargetRelation(*o.evaluate((nd,),qs).relations[0]).reason,'UNLINKED_SCOPE')
        with e.instrument_questions(need_owner=o):arm=n.trajectory(self.case/'run',self.pair,observed=True)
        self.assertEqual(arm['semantic'],self.base['semantic']);self.assertFalse(o.terminal().candidates)
        self.assertEqual(o.terminal().goal_status,e.NO_GOAL)

    def test_s1_resource_exhaustion_preserves_full_native_trajectory(self):
        o=e.GroundingOwner();held=[]
        for i in range(5):
            reg=e.PatternRegistry(self.case/f'memory{i}'/'manifest.json');ids=e.IdGenerator();m=e.ContextMemory(ids,reg)
            mod=e.HomeostasisModule(ids,reg);held.append((mod,m))
            with o.observe_homeostasis(mod,m,e.ActiveContextField()):pass
        first=o.terminal();saved=(o.events,o._sources,o._memory_scopes)
        with e.instrument_questions(need_owner=o):arm=n.trajectory(self.case/'run',self.pair,observed=True)
        self.assertEqual(arm['semantic'],self.base['semantic']);self.assertTrue(arm['valid'])
        self.assertEqual((o.events,o._sources,o._memory_scopes),saved);self.assertIs(o.terminal(),first)

    def test_exhausted_owner_and_frontier_do_not_retain_native_graph(self):
        reg=e.PatternRegistry(self.case/'manifest.json');ids=e.IdGenerator();m=e.ContextMemory(ids,reg)
        m.tone_state=e.ToneState(tension=.8);mod=e.HomeostasisModule(ids,reg);o=e.GroundingOwner();a=e.ActiveContextField()
        with o.observe_homeostasis(mod,m,a,controlled=True):
            for op in mod.run(1,m,m.tone_state,a):m.add_event(op)
        mr,er=weakref.ref(m),weakref.ref(m.events[-1]);del m,mod,a,op;gc.collect()
        self.assertIsNone(mr());self.assertIsNone(er());self.assertTrue(o.corrections)


if __name__ == '__main__':
    unittest.main(verbosity=2)
