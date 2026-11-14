"""Independent public-boundary assertions; synthetic fixtures explicitly labelled.

All native stores/actions are exclusively isolated /tmp experiments. Inherited
RND-030 tests are not imported as test classes or counted again here.
"""
from dataclasses import FrozenInstanceError, replace
from contextlib import ExitStack
import gc
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import weakref

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenarios import native_goal_conditioned_epistemic_preference as e

c, n = e.c, e.n
CTX = (n.LEFT_CONTEXT, n.CENTER_CONTEXT)
ACT = n.RIGHT_ACTION
EFFECT = ('visual', (1, 3), (-1., 1., 0.))
CLEAR = tuple((k, {'lifecycle': 'open', 'policy': 'unknown', 'guard': 'unknown',
                   'pending': 'clear', 'execution': 'clear', 'persistence': 'unknown',
                   'budget': 'available'}[k]) for k in n.CONSTRAINT_KEYS)


def fixture(counts=(1, 2), *, required=3, complete=True, constraints=CLEAR, rows=None):
    """Explicit artificial hypotheses/counts, not native learning observations."""
    rows = tuple((f'fixture:{i}:{j}', CTX[i], ACT, EFFECT)
                 for i, count in enumerate(counts) for j in range(count)) if rows is None else rows
    source = ('CONTRACT_FIXTURE', ('/tmp/rnd031-labelled-fixture',
              ('fixture-arm', 'fixture-session', 'window', ('frame',), 0),
              'fixture-bytes', 'fixture-cfg', (1., 1., 1., required), rows, complete, constraints, ()), ())
    ds = tuple(c.declaration(source, f'q{i}', 'SUPPORT_CONFIRMATION', CTX[i], ACT, (EFFECT,))
               for i in range(len(counts)))
    return c.ComparisonInput((source,), ds, fixture=True)


def owner():
    return e.GoalOwner('fixture-issuer', 'fixture-arm', 'fixture-session',
                       '/tmp/rnd031-labelled-fixture', fixture=True)


def spec(*, required=3, rule=e.PROXIMITY, questions=None):
    return e.GoalSpec(e.G2, tuple((ctx, ACT, (EFFECT,)) for ctx in CTX)
                      if questions is None else questions, rule, (1., 1., 1., required))


def run(request=None, goal_spec=None):
    o = owner()
    g = o.register(spec() if goal_spec is None else goal_spec)
    capture = o.capture_fixture(fixture() if request is None else request)
    return o, g, capture, o.evaluate(g, capture)


class ContractTests(unittest.TestCase):
    def blocked(self, value):
        self.assertIs(value, e.BLOCKED)
        self.assertEqual(value.status, 'PREFERENCE_BLOCKED')
        self.assertEqual((value.pairs, value.relevance, value.criteria, value.comparison), ((), (), (), ()))
        self.assertLessEqual(len(c.bounded(c.pack(value), c.MAX_OUTPUT)[0]), c.MAX_OUTPUT)

    def test_rule_a_independent_expected_orientation(self):
        _, _, _, result = run()
        self.assertEqual(result.status, 'COMPLETE')
        a, b, status, reason = result.pairs[0]
        facts = {row[0]: row for row in result.criteria}
        self.assertEqual(status, 'A_PREFERRED_UNDER_GOAL' if facts[a][3] < facts[b][3]
                         else 'B_PREFERRED_UNDER_GOAL')
        self.assertEqual(sorted(row[3] for row in facts.values()), [1, 2])
        self.assertTrue(all(row[1] == 'VERIFIED_RELEVANCE' for row in result.relevance))

    def test_equivalence_is_not_identity(self):
        _, _, _, report = run(fixture((1, 1)))
        a, b, status, _ = report.pairs[0]
        self.assertNotEqual(a[0], b[0])
        self.assertEqual(status, 'GOAL_CONDITIONAL_EQUIVALENCE')

    def test_no_goal_with_comparable_targets(self):
        o = owner(); capture = o.capture_fixture(fixture())
        result = o.evaluate(None, capture)
        self.assertEqual((result.status, result.pairs), ('GOAL_UNDEFINED', ()))

    def test_empty_domain(self):
        _, _, _, report = run(replace(fixture(), declarations=()))
        self.assertEqual((report.status, report.pairs), ('NO_TARGETS', ()))

    def test_single_question(self):
        request = fixture()
        _, _, _, report = run(replace(request, declarations=request.declarations[:1]))
        self.assertEqual((report.status, report.pairs), ('PAIR_REQUIRED', ()))

    def test_registration_ledger_precedes_capture_and_report(self):
        o, g, capture, report = run()
        self.assertLess(g.order, capture.order)
        self.assertEqual([row[2] for row in o.events], ['REGISTER', 'CAPTURE', 'PREFERENCE'])
        self.assertEqual(o.events[0][3], (g.spec, g.canonical))
        self.assertEqual(report.goal, c.pack(g))

    def test_goal_and_report_are_deeply_immutable(self):
        _, goal, capture, report = run()
        for obj, field in ((goal, 'order'), (capture, 'source'), (report, 'pairs')):
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, ())
        c.bounded(c.pack(report), c.MAX_OUTPUT)

    def test_late_registration_after_capture(self):
        o = owner(); capture = o.capture_fixture(fixture())
        with self.assertRaises(c.Invalid): o.register(spec())
        self.assertEqual(o.evaluate(None, capture).status, 'GOAL_UNDEFINED')

    def test_goal_from_winner_after_comparison_rejected(self):
        o = owner(); capture = o.capture_fixture(fixture())
        comparison = c.ComparisonReport(*capture.comparison)
        self.assertIn(comparison.pairs[0][2], ('A_DOMINATES_B', 'B_DOMINATES_A'))
        with self.assertRaises(c.Invalid): o.register(spec())
        forged = e.GoalDeclaration('winner-derived', o.scope, 'fake', 0, (), c.pack(spec()), ())
        self.blocked(o.evaluate(forged, capture))

    def test_backdated_registration_metadata(self):
        o, g, capture, _ = run()
        self.blocked(o.evaluate(replace(g, order=0, event='earlier'), capture))

    def test_equal_caller_goal_tuple_not_registration(self):
        o, g, capture, _ = run()
        self.blocked(o.evaluate(e.GoalDeclaration(*c.pack(g)), capture))

    def test_same_object_mutation_still_checks_retained_payload(self):
        o, g, capture, _ = run()
        object.__setattr__(g, 'order', 0)
        self.blocked(o.evaluate(g, capture))
        o, g, capture, _ = run()
        object.__setattr__(capture, 'comparison', ())
        self.blocked(o.evaluate(g, capture))

    def test_cross_arm_goal_substitution(self):
        a, g, _, _ = run()
        b = owner(); capture = b.capture_fixture(fixture())
        self.blocked(b.evaluate(g, capture))
        self.assertIsNot(a, b)

    def test_same_labels_different_goal_identity(self):
        o = owner(); a = o.register(spec()); b = o.register(spec())
        self.assertNotEqual(a.identity, b.identity)
        self.assertNotEqual(a.event, b.event)
        capture = o.capture_fixture(fixture())
        self.assertNotEqual(o.evaluate(a, capture).identity, o.evaluate(b, capture).identity)

    def test_invalid_goal_source_issuer_versions(self):
        for changed in (replace(spec(), source='ENDOGENOUS'), replace(spec(), version=2),
                        replace(spec(), version=True), replace(spec(), rule_version=2),
                        replace(spec(), rule_version=True)):
            with self.subTest(spec=changed), self.assertRaises(c.Invalid): owner().register(changed)
        with self.assertRaises(c.Invalid): e.GoalOwner('', 'a', 'b', '/tmp/a')
        o, g, capture, _ = run()
        self.blocked(o.evaluate(replace(g, owner_scope=('foreign', *g.owner_scope[1:])), capture))

    def test_unsupported_g3_and_vague_goals(self):
        for predicate in ('SCOPED_DISAGREEMENT_VERIFICATION', 'MORE_KNOWLEDGE', ''):
            with self.subTest(predicate=predicate), self.assertRaises(c.Invalid):
                owner().register(replace(spec(), predicate=predicate))

    def test_empty_and_duplicate_goal_questions(self):
        for qs in ((), (spec().questions[0],) * 2, spec().questions * 3):
            with self.subTest(questions=qs), self.assertRaises(c.Invalid):
                owner().register(replace(spec(), questions=qs))

    def test_goal_change_cannot_rewrite_pre(self):
        o, g, capture, report = run(); saved = c.pack(report)
        changed = replace(g, spec=c.pack(replace(spec(), rule=e.UNRESOLVED)))
        self.blocked(o.evaluate(changed, capture))
        self.assertEqual(c.pack(report), saved)

    def test_goal_dependence_changes_eligibility_not_inverse_score(self):
        o = owner(); a = o.register(spec(required=2)); b = o.register(spec(required=2, rule=e.UNRESOLVED))
        capture = o.capture_fixture(fixture((2, 1), required=2))
        first, second = o.evaluate(a, capture), o.evaluate(b, capture)
        self.assertEqual(first.status, 'COMPLETE')
        self.assertEqual(second.status, 'NO_JUSTIFIED_PREFERENCE')
        self.assertEqual(second.pairs[0][3], 'completed_target_excluded_from_rule_domain')
        self.assertEqual(first.comparison, second.comparison)
        self.assertEqual(first.criteria, second.criteria)
        self.assertEqual(sorted(row[-1] for row in second.criteria), ['COMPLETED', 'UNRESOLVED'])

    def test_rule_b_two_unresolved_still_uses_proximity(self):
        _, _, _, report = run(goal_spec=spec(rule=e.UNRESOLVED))
        self.assertEqual(report.status, 'COMPLETE')

    def test_incomplete_support_is_unknown_not_zero(self):
        _, _, _, report = run(fixture(complete=False))
        self.assertEqual(report.status, 'INSUFFICIENT_EVIDENCE')
        self.assertTrue(all(row[1] is None and row[3] is None and row[-1] == 'UNKNOWN'
                            for row in report.criteria))

    def test_unknown_relevance_without_authoritative_contract(self):
        request = fixture(); xp = request.sources[0][1]
        source = ('CONTRACT_FIXTURE', (*xp[:4], (), *xp[5:]), ())
        ds = tuple(c.declaration(source, f'q{i}', 'SUPPORT_CONFIRMATION', CTX[i], ACT, (EFFECT,))
                   for i in range(2))
        _, _, _, report = run(c.ComparisonInput((source,), ds, fixture=True))
        self.assertEqual(report.status, 'INSUFFICIENT_EVIDENCE')
        self.assertTrue(all(row[1] == 'UNKNOWN_RELEVANCE' for row in report.relevance))

    def test_incomparable_objectives_no_positive_preference(self):
        request = fixture(); source = request.sources[0]
        missing = c.declaration(source, 'other-kind', 'MISSING_ASSOCIATION', CTX[1], ACT)
        _, _, _, report = run(replace(request, declarations=(request.declarations[0], missing)))
        comparison = c.ComparisonReport(*report.comparison)
        self.assertEqual(comparison.pairs[0][2], 'INCOMPARABLE')
        self.assertNotEqual(report.status, 'COMPLETE')

    def test_wrong_effect_hypothesis_no_verified_relation(self):
        other = ('visual', (1, 3), (1., -1., 0.))
        qs = tuple((ctx, ACT, (other,)) for ctx in CTX)
        _, _, _, report = run(goal_spec=spec(questions=qs))
        self.assertEqual(report.status, 'NO_JUSTIFIED_PREFERENCE')

    def test_one_target_relevant_other_not_verified(self):
        _, _, _, report = run(goal_spec=spec(questions=spec().questions[:1]))
        self.assertEqual(report.status, 'NO_JUSTIFIED_PREFERENCE')
        self.assertEqual({row[1] for row in report.relevance}, {'VERIFIED_RELEVANCE', 'NO_VERIFIED_RELATION'})

    def test_wrong_grouping_contract(self):
        _, _, _, report = run(goal_spec=spec(required=4))
        self.assertEqual(report.status, 'NO_JUSTIFIED_PREFERENCE')
        self.assertTrue(all(row[1] == 'NO_VERIFIED_RELATION' for row in report.relevance))

    def test_same_context_wrong_action_is_not_relevant(self):
        qs = tuple((ctx, n.LEFT_ACTION, (EFFECT,)) for ctx in CTX)
        _, _, _, report = run(goal_spec=spec(questions=qs))
        self.assertEqual(report.status, 'NO_JUSTIFIED_PREFERENCE')

    def test_different_question_kind_and_completion(self):
        g1 = e.GoalSpec(e.G1, tuple((ctx, ACT, ()) for ctx in CTX))
        _, _, _, report = run(goal_spec=g1)
        self.assertEqual(report.status, 'NO_JUSTIFIED_PREFERENCE')
        request = fixture(); d = request.declarations[0]
        bad = replace(request, declarations=((d[:-1] + ('EXACT_PERSISTED_ASSOCIATION',)), request.declarations[1]))
        self.blocked(owner().capture_fixture(bad))

    def test_unknown_future_effect_not_promised(self):
        _, _, _, report = run()
        self.assertIn('future_effect', report.unknown)
        self.assertIn('matching_next_observation', report.unknown)
        self.assertTrue(all(row[-1] == ('physical_cost', 'UNKNOWN') for row in report.feasibility))

    def test_replayed_occurrence_not_double_counted(self):
        request = fixture(); source = request.sources[0]
        xp = source[1]; rows = xp[5]
        repeated = ('CONTRACT_FIXTURE', (*xp[:5], rows + rows[:1], *xp[6:]), ())
        ds = tuple(c.declaration(repeated, f'q{i}', 'SUPPORT_CONFIRMATION', CTX[i], ACT, (EFFECT,)) for i in range(2))
        _, _, _, report = run(c.ComparisonInput((repeated,), ds, fixture=True))
        self.assertEqual(sorted(row[1] for row in report.criteria), [1, 2])

    def test_conflicting_replay_rejected(self):
        request = fixture(); xp = request.sources[0][1]
        row = xp[5][0]; bad = (row[0], CTX[1], ACT, EFFECT)
        source = ('CONTRACT_FIXTURE', (*xp[:5], xp[5] + (bad,), *xp[6:]), ())
        self.blocked(owner().capture_fixture(replace(request, sources=(source,))))

    def test_foreign_source_and_stale_capture(self):
        a, g, capture, _ = run()
        b = owner(); other = b.capture_fixture(fixture())
        self.blocked(a.evaluate(g, other))
        a, g, capture, _ = run()
        self.blocked(a.evaluate(g, replace(capture, order=capture.order + 1)))

    def test_source_packet_and_both_caller_bindings_forged(self):
        o, g, capture, _ = run(); request = fixture((2, 2))
        report = c.compare(request, request.sources)
        forged = replace(capture, source=request.sources[0], request=c.pack(request), comparison=c.pack(report))
        self.blocked(o.evaluate(g, forged, report))

    def test_graph_and_identity_tampering_at_public_boundary(self):
        for field, value in (('identity', 'forged'), ('edges', (('x', 'UNKNOWN', 'y', ()),)),
                             ('canonical_input', ()), ('targets', ())):
            with self.subTest(field=field):
                o, g, capture, _ = run()
                report = replace(c.ComparisonReport(*capture.comparison), **{field: value})
                self.blocked(o.evaluate(g, capture, report))

    def test_diagnostic_fault_and_first_failure_latch(self):
        o = owner(); g = o.register(spec()); capture = o.capture_fixture(fixture())
        with patch.object(e, 'calculate', side_effect=RuntimeError('diagnostic')):
            first = o.evaluate(g, capture)
        self.blocked(first)
        with patch.object(c, 'compare', side_effect=AssertionError('no replay after failure')):
            self.assertIs(o.evaluate(g, capture), first)
            self.assertIs(o.terminal(), first)

    def test_failure_reserve_independent_of_constructor_and_digest(self):
        o = owner(); g = o.register(spec()); capture = o.capture_fixture(fixture())
        with patch.object(e, 'PreferenceReport', side_effect=RuntimeError('constructor')):
            self.blocked(o.evaluate(g, capture))
        o = owner(); g = o.register(spec()); capture = o.capture_fixture(fixture())
        with patch.object(c, 'digest', side_effect=RuntimeError('digest')):
            self.blocked(o.evaluate(g, capture))

    def test_scalar_and_depth_overflow(self):
        for value in (float('nan'), {}, lambda: None, 'x' * (c.MAX_INPUT + 1), 2 ** 100):
            request = replace(fixture(), mode=value)
            self.blocked(owner().capture_fixture(request))
        deep = ()
        for _ in range(34): deep = (deep,)
        self.blocked(owner().capture_fixture(replace(fixture(), mode=deep)))

    def test_node_budget_and_malformed_scalar_subclasses(self):
        class Integer(int): pass
        for mode in ((None,) * 120001, Integer(1), RuntimeError('not scalar')):
            self.blocked(owner().capture_fixture(replace(fixture(), mode=mode)))

    def test_ambiguous_labels_and_dependency_cycle(self):
        request = fixture(); a, b = request.declarations
        self.blocked(owner().capture_fixture(replace(request, declarations=(a, (b[0], a[1], *b[2:])))))
        cyclic = (('q0', 'KNOWN_STRUCTURAL_DEPENDENCY', 'q1'),
                  ('q1', 'KNOWN_STRUCTURAL_DEPENDENCY', 'q0'))
        self.blocked(owner().capture_fixture(replace(request, edges=cyclic)))

    def test_raw_target_source_and_edge_bounds_before_dedup(self):
        request = fixture()
        for bad in (replace(request, declarations=request.declarations[:1] * 5),
                    replace(request, sources=request.sources * 5),
                    replace(request, edges=(('q0', 'UNKNOWN', 'q1'),) * 13)):
            self.blocked(owner().capture_fixture(bad))

    def test_registration_event_and_output_budgets(self):
        o = owner()
        for _ in range(8): o.register(spec())
        with self.assertRaises(c.Invalid): o.register(spec())
        o = owner(); g = o.register(spec()); capture = o.capture_fixture(fixture())
        with patch.object(e, 'MAX_EVENTS', len(o.events)):
            self.blocked(o.evaluate(g, capture))
        o = owner(); g = o.register(spec()); capture = o.capture_fixture(fixture())
        with patch.object(c, 'MAX_OUTPUT', 64):
            result = o.evaluate(g, capture)
        self.blocked(result)

    def test_report_contains_only_bounded_detached_values(self):
        _, _, _, report = run()
        c.bounded(c.pack(report), c.MAX_OUTPUT)
        self.assertLessEqual(dict(report.usage)['pairs'], 6)
        self.assertLessEqual(dict(report.usage)['relations'], 4)

    def test_maximum_supported_domain_and_immutable_graph(self):
        # Three descriptors include one alias: raw bounds precede native dedup.
        request = fixture(); a = request.declarations[0]
        request = replace(request, declarations=request.declarations + ((a[0], 'alias', *a[2:]),),
                          edges=(('alias', 'UNKNOWN', 'q1'),))
        _, _, _, result = run(request)
        comparison = c.ComparisonReport(*result.comparison)
        self.assertEqual(len(comparison.targets), 2)
        self.assertTrue(comparison.edges)
        self.assertEqual(comparison.version, 2)
        self.assertEqual(comparison.profile, 'CONFIRMED_SUPPORT_COMPLETION_GAP:v1')

    def test_four_questions_six_pairs(self):
        contexts = (*CTX, ('visual', (1, 3), ((0., 0., 1.),)), ('visual', (1, 3), ((.5, .5, 0.),)))
        request = fixture(); xp = request.sources[0][1]
        rows = tuple((f'four:{i}', ctx, ACT, EFFECT) for i, ctx in enumerate(contexts))
        source = ('CONTRACT_FIXTURE', (*xp[:5], rows, *xp[6:]), ())
        ds = tuple(c.declaration(source, f'four-{i}', 'SUPPORT_CONFIRMATION', ctx, ACT, (EFFECT,))
                   for i, ctx in enumerate(contexts))
        goal = spec(questions=tuple((ctx, ACT, (EFFECT,)) for ctx in contexts))
        _, _, _, result = run(c.ComparisonInput((source,), ds, fixture=True), goal)
        self.assertEqual((len(result.criteria), len(result.relevance), len(result.pairs)), (4, 4, 6))
        self.assertTrue(all(pair[2] == 'GOAL_CONDITIONAL_EQUIVALENCE' for pair in result.pairs))

    def test_evaluator_does_not_call_native_selection(self):
        from clc.action.decision_selector import DecisionSelector
        o = owner(); g = o.register(spec()); capture = o.capture_fixture(fixture())
        with patch.object(DecisionSelector, 'select_native', side_effect=AssertionError('reselection')):
            self.assertEqual(o.evaluate(g, capture).status, 'COMPLETE')

    def test_failure_does_not_retain_exception_graph(self):
        class Failure(RuntimeError): pass
        def fail(o, g, capture):
            error = Failure('diagnostic-only'); ref = weakref.ref(error)
            with patch.object(e, 'calculate', side_effect=error): o.evaluate(g, capture)
            return ref
        o = owner(); g = o.register(spec()); capture = o.capture_fixture(fixture())
        ref = fail(o, g, capture)
        gc.collect()
        self.assertIsNone(ref())
        self.assertIs(o.terminal(), e.BLOCKED)

    def test_constraints_are_descriptive_and_no_authority_calls(self):
        from scenarios import bounded_epistemic_recovery as recovery
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        from clc.expsm.nfp_native_feedback_apply import NFPFeedbackApplyWriter
        cases = (('lifecycle', 'stop'), ('lifecycle', 'pause'), ('guard', 'denied'), ('policy', 'denied'),
                 ('pending', 'unresolved'), ('execution', 'uncertain'), ('budget', 'exhausted'))
        with ExitStack() as stack:
            for cls, method in ((recovery.ExperimentalAuthority, 'issue'),
                                (recovery.RecoverySession, 'run'), (NFPExpSMCreateWriter, 'create'),
                                (NFPFeedbackApplyWriter, 'apply')):
                stack.enter_context(patch.object(cls, method, side_effect=AssertionError('forbidden authority')))
            for key, value in cases:
                constraints = tuple((k, value if k == key else v) for k, v in CLEAR)
                _, _, _, result = run(fixture(constraints=constraints))
                self.assertEqual(result.status, 'COMPLETE')
                self.assertTrue(all((key, value) in row[1] for row in result.feasibility))


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd031-native-verifier-')
        cls.root = Path(cls.temp.name)
        cls.result = e.experiment(cls.root / 'experiment')
        cls.arms = dict(cls.result['arms'])
        cls.pair = n.native.acquire_pair(cls.root / 'pair')
        cls.control = n.trajectory(cls.root / 'control', cls.pair, observed=False)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_s0_s1_genuine_semantic_resource_and_id_parity(self):
        self.assertTrue(self.result['parity'])
        self.assertTrue(self.result['production_id_resource_parity'])
        self.assertEqual(self.result['terminal_validity'], (True, True))
        self.assertEqual(self.control['terminal'], 'no_selection')
        self.assertEqual(len(self.control['semantic']), 5)

    def test_s2_native_no_goal_and_no_hidden_support_contract(self):
        self.assertEqual(self.result['no_goal'], 'GOAL_UNDEFINED')
        arm = self.arms['R2']; px, _ = c.decode(arm['pre'].source)
        self.assertEqual(px.grouping_policy, ())
        self.assertEqual(len(px.retrieval[2]), 2)
        self.assertEqual(px.activated, ())
        self.assertEqual(px.selected, ())
        self.assertEqual(len(c.ComparisonReport(*arm['pre'].comparison).targets), 2)
        self.assertEqual(len({t[0] for t in c.ComparisonReport(*arm['pre'].comparison).targets}), 2)

    def test_s3_native_registration_and_conditional_relevance(self):
        arm = self.arms['R2']; ledger = arm['ledger']
        self.assertEqual(arm['preference'][0].status, 'INSUFFICIENT_EVIDENCE')
        self.assertIn('CONDITIONAL_RELEVANCE', {row[1] for row in arm['preference'][0].relevance})
        self.assertNotIn('VERIFIED_RELEVANCE', {row[1] for row in arm['preference'][0].relevance})
        for g, _ in ledger._goals:
            self.assertLess(g.order, arm['pre'].order)
            self.assertEqual(g.owner_scope[2:], (c.decode(arm['pre'].source)[0].scope[0],
                            c.decode(arm['pre'].source)[0].scope[1], c.decode(arm['pre'].source)[0].store_identity))

    def test_s3_r2_actual_support_without_create(self):
        arm = self.arms['R2']
        self.assertEqual(arm['support'], ((1, 2, 1),))
        self.assertEqual((arm['physical'], arm['create'], arm['record']), (1, None, None))
        self.assertEqual(dict(arm['post'][2])['status'], 'UNSATISFIED')

    def test_s4_genuine_r3_goal_dependent_domain(self):
        arm = self.arms['R3']
        self.assertEqual(sorted(arm['support']), [(1, 2, 1), (2, 2, 0)])
        a, b = arm['current']
        self.assertEqual(a.status, 'COMPLETE')
        self.assertEqual(b.status, 'NO_JUSTIFIED_PREFERENCE')
        self.assertEqual(a.comparison, b.comparison)
        self.assertEqual(b.pairs[0][3], 'completed_target_excluded_from_rule_domain')
        self.assertEqual(c.ComparisonReport(*a.comparison).origin, 'NATIVE_CAPTURE')

    def test_s7_support_threshold_and_persistence_are_different(self):
        arm = self.arms['R3']
        self.assertEqual(dict(arm['post'][2])['status'], 'SATISFIED')
        self.assertEqual(dict(arm['post'][3])['status'], 'UNSATISFIED')
        self.assertEqual(dict(arm['post'][3])['persistence'], 'NO_CONFIRMED_CREATE_READBACK')
        self.assertEqual(dict(arm['persistence'])['status'], 'SATISFIED')
        self.assertEqual(dict(arm['persistence'])['persistence'], 'CONFIRMED_CREATE_READBACK')

    def test_s7_real_preference_precedes_authority_and_post(self):
        for arm in self.arms.values():
            events = arm['ledger'].events
            pre_order = arm['pre'].order
            first_post = arm['post_capture'].order
            pre_reports = {r.identity for r in arm['preference']}
            stored = [(order, payload[0]) for order, _, kind, payload in events if kind == 'PREFERENCE'
                      and payload[0] in pre_reports]
            self.assertTrue(all(pre_order < order < first_post for order, _ in stored))
            self.assertTrue(arm['immutable'])
            self.assertEqual(arm['post_capture'].parent, arm['pre'].identity)

    def test_actual_authority_call_observes_sealed_preference(self):
        from scenarios import bounded_epistemic_recovery as recovery
        original = recovery.ExperimentalAuthority.issue
        original_evaluate = e.GoalOwner.evaluate
        captured = []
        def evaluate(o, *args, **kwargs):
            result = original_evaluate(o, *args, **kwargs)
            if type(result) is e.PreferenceReport and result is not e.BLOCKED:
                captured.append((o, result, c.pack(result)))
            return result
        def issue(authority, *args, **kwargs):
            self.assertEqual(len(captured), 4)
            self.assertTrue(all(o.events[-1][2] == 'PREFERENCE' for o, _, _ in captured))
            self.assertTrue(all(c.pack(report) == saved for _, report, saved in captured))
            return original(authority, *args, **kwargs)
        with tempfile.TemporaryDirectory(prefix='rnd031-order-') as directory:
            with patch.object(e.GoalOwner, 'evaluate', evaluate), patch.object(recovery.ExperimentalAuthority, 'issue', issue):
                arm = e.recovery_experiment(Path(directory) / 'run', self.control['store_bytes'], (n.native.RIGHT,))
            self.assertTrue(arm['immutable'])

    def test_exact_goal_needs_actual_readback_even_after_create(self):
        original = e.GoalOwner.observe_readback
        def missing(o, preference, post, acquisition):
            saved = acquisition.readback
            acquisition.readback = None
            try: return original(o, preference, post, acquisition)
            finally: acquisition.readback = saved
        with tempfile.TemporaryDirectory(prefix='rnd031-no-readback-') as directory:
            with patch.object(e.GoalOwner, 'observe_readback', missing):
                arm = e.recovery_experiment(Path(directory) / 'run', self.control['store_bytes'],
                                            (n.native.RIGHT, n.native.LEFT, n.native.RIGHT))
            self.assertEqual(arm['create'], 'created')
            # CREATE occurred after the historical absent-association POST. Missing
            # current readback is uncertainty, not a new authoritative absence.
            self.assertEqual(dict(arm['persistence'])['status'], 'UNKNOWN')
            self.assertNotEqual(dict(arm['persistence'])['persistence'], 'CONFIRMED_CREATE_READBACK')

    def test_s7_independent_occurrence_increment(self):
        for name, expected in (('R2', 1), ('R3', 2)):
            post = dict(self.arms[name]['post'][2])
            self.assertEqual(len(post['confirmed_occurrences']), expected)
            self.assertEqual(len(set(post['confirmed_occurrences'])), expected)
            self.assertEqual(post['optimality'], 'UNKNOWN')

    def test_r4_fresh_ordinary_selection_after_confirmed_readback(self):
        arm = self.arms['R3']
        self.assertEqual((arm['physical'], arm['create'], arm['readback'], arm['record']),
                         (3, 'created', 'confirmed_persisted', '3'))
        self.assertEqual(arm['after'][-2:], ('3', .775))

    def test_post_cannot_change_goal_or_preference(self):
        arm = self.arms['R3']; ledger = arm['ledger']; before = c.pack(arm['preference'][2])
        changed = replace(arm['preference'][2], goal=arm['preference'][3].goal)
        self.assertIs(ledger.post(changed, arm['post_capture']), e.BLOCKED)
        self.assertEqual(c.pack(arm['preference'][2]), before)

    def test_cross_arm_post_rejected(self):
        self.assertIs(self.arms['R2']['ledger'].post(self.arms['R2']['preference'][2],
                                                  self.arms['R3']['post_capture']), e.BLOCKED)

    def test_post_graph_and_canonical_binding_tamper(self):
        with tempfile.TemporaryDirectory(prefix='rnd031-post-tamper-') as directory:
            arm = e.recovery_experiment(Path(directory) / 'run', self.control['store_bytes'], (n.native.RIGHT,))
            pre = arm['pre']; ledger = arm['ledger']
            bad = replace(pre, comparison=c.pack(replace(c.ComparisonReport(*pre.comparison), canonical_input=())))
            self.assertIs(ledger.evaluate(ledger._goals[0][0], bad), e.BLOCKED)
            self.assertIs(ledger.post(replace(arm['preference'][0], comparison=()), arm['post_capture']), e.BLOCKED)

    def test_diagnostic_fault_preserves_ordinary_trajectory(self):
        with tempfile.TemporaryDirectory(prefix='rnd031-fault-') as directory:
            with patch.object(e, 'calculate', side_effect=RuntimeError('diagnostic')), e.instrument(e.support_specs()) as owners:
                measured = n.trajectory(Path(directory) / 'run', self.pair, observed=True)
            self.assertEqual(measured['semantic'], self.control['semantic'])
            self.assertTrue(measured['valid'])
            self.assertTrue(all(o.terminal() is e.BLOCKED for o in owners))

    def test_post_capture_diagnostic_failure_does_not_cancel_create_or_r4(self):
        with tempfile.TemporaryDirectory(prefix='rnd031-post-fault-') as directory:
            with patch.object(n, 'post_observation', side_effect=RuntimeError('post diagnostic')):
                arm = e.recovery_experiment(Path(directory) / 'run', self.control['store_bytes'],
                                            (n.native.RIGHT, n.native.LEFT, n.native.RIGHT))
            self.assertIs(arm['post_capture'], e.BLOCKED)
            self.assertTrue(all(p is e.BLOCKED for p in arm['post']))
            self.assertEqual((arm['physical'], arm['create'], arm['record']), (3, 'created', '3'))
            self.assertEqual(arm['after'][-2:], ('3', .775))
            self.assertTrue(arm['immutable'])

    def test_native_selector_coordinator_world_exception_identity_traceback(self):
        for point, method in (('selector', 'select_native'), ('coordinator', 'execute'), ('world', 'snapshot')):
            terminals = []
            for observed in (False, True):
                with tempfile.TemporaryDirectory(prefix='rnd031-native-fault-') as directory:
                    root = Path(directory); path = root / 'store.json'; path.write_bytes(self.pair.store_bytes)
                    session = n.native.make_episode(root, path, column=1)
                    error = RuntimeError('original native failure')
                    def native_failure(*args, **kwargs): raise error
                    with e.instrument(e.support_specs()): diagnostic = n.DiagnosticOwner(session, experiment='exception')
                    try:
                        with patch.object(getattr(session.components, point), method, native_failure):
                            if observed:
                                with diagnostic.observe(): session.run()
                            else: session.run()
                        self.fail('native exception swallowed')
                    except RuntimeError as caught:
                        self.assertIs(caught, error)
                        names = []; tb = caught.__traceback__
                        while tb:
                            names.append(tb.tb_frame.f_code.co_name); tb = tb.tb_next
                        self.assertIn('native_failure', names)
                    report = session.stop_report()
                    terminals.append((report.heart_state, report.heart_tick, report.world_tick))
            self.assertEqual(terminals[0], terminals[1])

    def test_factory_restored_after_failure(self):
        original = n.DiagnosticOwner
        with self.assertRaises(RuntimeError), e.instrument(): raise RuntimeError('driver')
        self.assertIs(n.DiagnosticOwner, original)

    def test_native_failure_keeps_first_diagnostic_failure(self):
        with tempfile.TemporaryDirectory(prefix='rnd031-first-failure-') as directory:
            root = Path(directory); path = root / 'store.json'; path.write_bytes(self.pair.store_bytes)
            session = n.native.make_episode(root, path, column=1)
            with e.instrument(e.support_specs()) as owners:
                diagnostic = n.DiagnosticOwner(session, experiment='first-failure')
            ledger = owners[0]; ledger.failure = e.BLOCKED
            error = RuntimeError('native after diagnostic failure')
            with self.assertRaises(RuntimeError) as caught:
                with patch.object(session.components.selector, 'select_native', side_effect=error):
                    with diagnostic.observe(): session.run()
            self.assertIs(caught.exception, error)
            self.assertIs(ledger.terminal(), e.BLOCKED)

    def test_gc_releases_native_session_world_and_exception(self):
        with tempfile.TemporaryDirectory(prefix='rnd031-gc-') as directory:
            root = Path(directory); path = root / 'store.json'; path.write_bytes(self.pair.store_bytes)
            session = n.native.make_episode(root, path, column=1)
            sr, wr = weakref.ref(session), weakref.ref(session.components.world)
            with e.instrument(e.support_specs()) as owners:
                diagnostic = n.DiagnosticOwner(session, experiment='gc')
                with diagnostic.observe(): session.run()
            ledger = owners[0]
            del session, diagnostic
            gc.collect()
            self.assertIsNone(sr()); self.assertIsNone(wr())
            c.bounded(c.pack(ledger.terminal()), c.MAX_OUTPUT)


class TargetedCorrectionTests(unittest.TestCase):
    """D: actual scenario boundaries, original stimuli plus native execution parity."""
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd031d-native-')
        cls.root = Path(cls.temp.name)
        cls.pair = n.native.acquire_pair(cls.root / 'training')
        cls.mixed = n.trajectory(cls.root / 'mixed', cls.pair, observed=False)
        driver = cls('runTest'); driver.root = cls.root
        cls.control_arm, cls.control_facts = driver.recover()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='rnd031d-case-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    @staticmethod
    def status(value):
        return value.status if type(value) is e.PreferenceReport else dict(value)['status']

    @staticmethod
    def register_fault(owner, kind, payload):
        if kind == 'REGISTER':
            raise RuntimeError('registration-only fault')
        return TargetedCorrectionTests.event(owner, kind, payload)

    event = staticmethod(e.GoalOwner._event)

    def recover(self, *, mutation=None, commands=None, calculate_fault=False, registration_fault=False,
                request_fault=False, outcome_fault=False, goal_copy=False, native_error=None,
                calculate_g1_fault=False, other_g1=False):
        from scenarios import bounded_epistemic_recovery as r
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        sequence = (n.native.RIGHT, n.native.LEFT, n.native.RIGHT) if commands is None else commands
        root = self.root / f'run-{getattr(self, "runs", 0)}'; self.runs = getattr(self, 'runs', 0) + 1
        original_make, original_recovery = n.native.make_episode, r.recovery_session
        original_readback, original_create = e.GoalOwner.observe_readback, NFPExpSMCreateWriter.create
        original_calculate, original_instrument = e.calculate, e.instrument
        sessions, recovery_sessions, allocations, creates, selections = [], [], [], [], []
        generators = set()
        with ExitStack() as stack:
            def trace_ids(session):
                gen = session.components.selector.id_gen
                if id(gen) not in generators:
                    generators.add(id(gen)); allocations.append(stack.enter_context(n.allocation_trace(gen)))
            def make(*args, **kwargs):
                session = original_make(*args, **kwargs)
                sessions.append(session); trace_ids(session)
                ordinal = len(sessions) - 1
                original_select = session.components.selector.select_native
                def select(candidates):
                    result = original_select(candidates)
                    selections.append((ordinal, result.source_experience_id if result else None,
                                       result.activation if result else None))
                    return result
                stack.enter_context(patch.object(session.components.selector, 'select_native', select))
                if native_error is not None and len(sessions) == 3:
                    point, method, error = (native_error if type(native_error) is tuple else
                                           ('selector', 'select_native', native_error))
                    def original_native_failure(*args, **kwargs): raise error
                    stack.enter_context(patch.object(getattr(session.components, point), method, original_native_failure))
                return session
            def recovery(*args, **kwargs):
                session = original_recovery(*args, **kwargs)
                recovery_sessions.append(session); trace_ids(session)
                return session
            def create(writer, *args, **kwargs):
                result = original_create(writer, *args, **kwargs)
                creates.append((result.status.value, result.record_id))
                return result
            def readback(o, pref, post, acquisition):
                saved = (acquisition.request, acquisition.create_result, acquisition.readback)
                undo = None
                try:
                    if mutation is not None: undo = mutation(o, pref, post, acquisition)
                    return original_readback(o, replace(pref) if goal_copy else pref, post, acquisition)
                finally:
                    if undo is not None: undo()
                    acquisition.request, acquisition.create_result, acquisition.readback = saved
            stack.enter_context(patch.object(n.native, 'make_episode', make))
            stack.enter_context(patch.object(r, 'recovery_session', recovery))
            stack.enter_context(patch.object(NFPExpSMCreateWriter, 'create', create))
            stack.enter_context(patch.object(e.GoalOwner, 'observe_readback', readback))
            if calculate_fault: stack.enter_context(patch.object(e, 'calculate', side_effect=RuntimeError('calculate-only fault')))
            if calculate_g1_fault:
                def calculate(goal, *args):
                    if goal is not None and goal.spec[0] == e.G1: raise RuntimeError('G1 calculation fault')
                    return original_calculate(goal, *args)
                stack.enter_context(patch.object(e, 'calculate', calculate))
            if other_g1:
                def instrument(specs=(), **kwargs):
                    changed = specs[:-1] + (e.GoalSpec(e.G1, ((n.LEFT_CONTEXT, n.LEFT_ACTION, ()),)),)
                    return original_instrument(changed, **kwargs)
                stack.enter_context(patch.object(e, 'instrument', instrument))
            if registration_fault: stack.enter_context(patch.object(e.GoalOwner, '_event', self.register_fault))
            if request_fault: stack.enter_context(patch.object(e.GoalOwner, 'observe_request', return_value=e.BLOCKED))
            if outcome_fault: stack.enter_context(patch.object(e.GoalOwner, 'observe_created', return_value=e.BLOCKED))
            arm = e.recovery_experiment(root, self.mixed['store_bytes'], sequence)
            def facts(session):
                rows = tuple((row.tick, n.context(row.observation) if row.observation else (),
                    (row.execution.status.value, row.execution.guard_passed,
                     n.action(row.execution.action_frame) if row.execution.action_frame is not None else (),
                     row.execution.source_experience_id)
                    if row.execution else (),
                    (n.context(row.recent.before_sensory_window), n.context(row.recent.after_sensory_window))
                    if row.recent else (), row.advancement, row.diagnostic) for row in session.records)
                stop = session.stop_report()
                return (rows, session.heart.tick, session.components.world.current_tick,
                        len(session.records), len(session.components.short_memory), len(session.delivery.journal),
                        tuple(sorted(session.components.selector.id_gen._counters.items())),
                        (stop.heart_state.value, stop.heart_tick, stop.world_tick, bool(stop.pending),
                         bool(stop.unresolved_occurrences), stop.in_flight, stop.synchronization_blocked))
            actual = (sessions[0], recovery_sessions[0], *sessions[2:])
            semantic = (tuple(facts(s) for s in actual), tuple(tuple(v) for v in allocations),
                        tuple(creates), n._records((root / 'store.json').read_text()), tuple(selections))
        return arm, semantic

    def assert_r4_parity(self, arm, facts):
        self.assertEqual(facts, self.control_facts)
        self.assertEqual((arm['physical'], arm['create'], arm['readback'], arm['record']),
                         (3, 'created', 'confirmed_persisted', '3'))
        self.assertEqual(arm['after'][-2:], ('3', .775))

    def test_a1_registration_fault_full_ordinary_semantic_id_persistence_parity(self):
        with patch.object(e.GoalOwner, '_event', self.register_fault), e.instrument(e.support_specs()) as owners:
            actual = n.trajectory(self.root / 'ordinary', self.pair, observed=True)
        self.assertTrue(actual['valid'])
        self.assertEqual(actual['semantic'], self.mixed['semantic'])
        self.assertEqual(n._records(actual['store_bytes'].decode()), n._records(self.mixed['store_bytes'].decode()))
        self.assertTrue(all(o.terminal() is e.BLOCKED for o in owners))
        self.assertTrue(all(not o._reports for o in owners))

    def test_a0_diagnostic_preflight_failure_is_unavailable_not_empty_goal(self):
        with patch.object(e, 'validate_spec', side_effect=RuntimeError('diagnostic preflight')):
            with e.instrument(e.support_specs()) as owners:
                actual = n.trajectory(self.root / 'ordinary', self.pair, observed=True)
        self.assertEqual(actual['semantic'], self.mixed['semantic'])
        self.assertTrue(all(o is e.UNAVAILABLE and o.terminal() is e.BLOCKED for o in owners))

    def test_a2_partial_registration_is_terminal_without_positive_report(self):
        event = self.event
        def partial(o, kind, payload):
            if kind == 'REGISTER' and o._goals: raise RuntimeError('second registration failed')
            return event(o, kind, payload)
        with patch.object(e.GoalOwner, '_event', partial), e.instrument(e.support_specs()) as owners:
            actual = n.trajectory(self.root / 'ordinary', self.pair, observed=True)
        self.assertEqual(actual['semantic'], self.mixed['semantic'])
        self.assertTrue(all(len(o._goals) == 1 and not o._reports and o.terminal() is e.BLOCKED for o in owners))
        with self.assertRaises(c.Invalid): owners[-1].register(spec())

    def test_a3_owner_constructor_failure_uses_unavailable_reserve(self):
        with patch.object(e.GoalOwner, '__init__', side_effect=RuntimeError('owner construction failed')):
            with e.instrument(e.support_specs()) as owners:
                actual = n.trajectory(self.root / 'ordinary', self.pair, observed=True)
        self.assertEqual(actual['semantic'], self.mixed['semantic'])
        self.assertTrue(all(o is e.UNAVAILABLE and o.terminal() is e.BLOCKED for o in owners))
        self.assertEqual(e.UNAVAILABLE._goals, ())

    def test_a4_registration_cleanup_preserves_existing_first_failure(self):
        first = replace(e.BLOCKED, identity='first-diagnostic-failure')
        def fail(o, kind, payload):
            o.failure = first
            raise RuntimeError('secondary registration error')
        with patch.object(e.GoalOwner, '_event', fail), e.instrument(e.support_specs()) as owners:
            actual = n.trajectory(self.root / 'ordinary', self.pair, observed=True)
        self.assertTrue(actual['valid'])
        self.assertTrue(all(o.terminal() is first and o.evaluate(None, None) is first for o in owners))

    def test_b1_no_preference_report_full_recovery_create_r4_parity(self):
        arm, facts = self.recover(calculate_fault=True)
        self.assert_r4_parity(arm, facts)
        self.assertEqual((arm['preference'], arm['post']), ((), ()))
        self.assertIs(arm['persistence'], e.BLOCKED)
        self.assertIs(arm['ledger'].terminal(), e.BLOCKED)
        self.assertEqual(arm['ledger']._outcomes, [])

    def test_b2_registration_fault_still_allows_independent_r2(self):
        control, expected = self.recover(commands=(n.native.RIGHT,))
        arm, actual = self.recover(commands=(n.native.RIGHT,), registration_fault=True)
        self.assertEqual(actual, expected)
        self.assertEqual((arm['physical'], arm['create'], arm['after']), (1, None, None))
        self.assertEqual(arm['preference'], ())
        self.assertIs(arm['pre'], e.BLOCKED)

    def test_b3_registration_fault_still_allows_independent_r3_create_r4(self):
        arm, facts = self.recover(registration_fault=True)
        self.assert_r4_parity(arm, facts)
        self.assertEqual(arm['preference'], ())
        self.assertIs(arm['pre'], e.BLOCKED)

    def test_b4_postcreate_serialization_fault_does_not_cancel_write_or_r4(self):
        scalar = e.scalar
        def fault(o, pref, post, acquisition):
            def fail(value, limit=c.MAX_INPUT):
                if type(value) is tuple and value and value[0] == ('version', e.VERSION):
                    raise RuntimeError('readback report serialization fault')
                return scalar(value, limit)
            self.scalar_patch = patch.object(e, 'scalar', fail)
            self.scalar_patch.start()
        try:
            arm, facts = self.recover(mutation=fault)
        finally:
            self.scalar_patch.stop()
        self.assert_r4_parity(arm, facts)
        self.assertIs(arm['persistence'], e.BLOCKED)

    def test_b5_partial_pre_reports_do_not_substitute_g2_for_missing_g1(self):
        arm, facts = self.recover(calculate_g1_fault=True)
        self.assert_r4_parity(arm, facts)
        self.assertEqual(len(arm['preference']), 3)
        self.assertTrue(all(e.GoalDeclaration(*r.goal).spec[0] == e.G2 for r in arm['preference']))
        self.assertIs(arm['persistence'], e.BLOCKED)
        self.assertTrue(all(r is e.BLOCKED for r in arm['post']))

    def test_c1_correct_g1_request_receipts_and_g2_threshold(self):
        arm = self.control_arm
        self.assertEqual(dict(arm['post'][2])['status'], 'SATISFIED')
        self.assertEqual(dict(arm['post'][3])['status'], 'UNSATISFIED')
        self.assertEqual(dict(arm['persistence'])['status'], 'SATISFIED')
        request = dict(arm['persistence'])['request']
        self.assertEqual(request, c.pack(arm['ledger']._requests[0][0]))
        kinds = [row[2] for row in arm['ledger'].events]
        self.assertLess(kinds.index('CAPTURE'), kinds.index('REQUEST'))
        self.assertLess(kinds.index('REQUEST'), kinds.index('CREATE_RETURN'))
        self.assertLess(kinds.index('CREATE_RETURN'), kinds.index('READBACK'))

    def test_c2_mutually_consistent_foreign_record_one_is_blocked(self):
        from clc.experience.expsm_representation import NFPExpSMRecordV1
        import json
        def fault(o, pref, post, acquisition):
            path = Path(c.decode(post.source)[0].store_identity)
            old = NFPExpSMRecordV1.from_json_data('1', json.loads(path.read_text())['experience']['1'])
            acquisition.create_result = replace(acquisition.create_result, record_id='1', record=old)
            acquisition.readback = replace(acquisition.readback, attempted_record_id='1', record=old)
        arm, facts = self.recover(mutation=fault)
        self.assertIs(arm['persistence'], e.BLOCKED)
        self.assertEqual(dict(arm['post'][2])['status'], 'SATISFIED')
        self.assert_r4_parity(arm, facts)

    def test_c3_correct_id_wrong_context_is_blocked(self):
        from clc.experience.expsm_representation import SerializedNFPContextV1
        def fault(o, pref, post, acquisition):
            wrong = replace(acquisition.create_result.record, context=SerializedNFPContextV1(*n.CENTER_CONTEXT))
            acquisition.create_result = replace(acquisition.create_result, record=wrong)
            acquisition.readback = replace(acquisition.readback, record=wrong)
        arm, facts = self.recover(mutation=fault)
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)

    def test_c4_correct_context_wrong_action_is_blocked(self):
        from clc.experience.expsm_representation import SerializedNFPActionV1
        def fault(o, pref, post, acquisition):
            wrong = replace(acquisition.create_result.record, action=SerializedNFPActionV1(*n.LEFT_ACTION))
            acquisition.create_result = replace(acquisition.create_result, record=wrong)
            acquisition.readback = replace(acquisition.readback, record=wrong)
        arm, facts = self.recover(mutation=fault)
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)

    def test_c5_downstream_request_copy_cannot_replace_upstream(self):
        def fault(o, pref, post, acquisition): acquisition.request = replace(acquisition.request)
        arm, facts = self.recover(mutation=fault)
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)

    def test_c6_request_payload_change_is_detected(self):
        def fault(o, pref, post, acquisition):
            acquisition.request = replace(acquisition.request, request_id='changed-downstream')
        arm, facts = self.recover(mutation=fault)
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)

    def test_c7_byte_equal_readback_from_another_actual_arm_is_blocked(self):
        captured = []
        def save(o, pref, post, acquisition): captured.append(acquisition.readback)
        original, _ = self.recover(mutation=save)
        def substitute(o, pref, post, acquisition):
            self.assertEqual(acquisition.readback, captured[0])
            self.assertIsNot(acquisition.readback, captured[0])
            acquisition.readback = captured[0]
        arm, facts = self.recover(mutation=substitute)
        self.assertEqual(dict(original['persistence'])['status'], 'SATISFIED')
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)

    def test_c8_support_complete_without_create_is_not_g1_completion(self):
        self.assertEqual(dict(self.control_arm['post'][2])['status'], 'SATISFIED')
        self.assertEqual(dict(self.control_arm['post'][3])['status'], 'UNSATISFIED')
        self.assertEqual(dict(self.control_arm['post'][3])['persistence'], 'NO_CONFIRMED_CREATE_READBACK')

    def test_c9_uncertain_or_missing_readback_is_unknown(self):
        from clc.experience.expsm_native_create import ExpSMRecoveryStatus
        for missing in (True, False):
            def fault(o, pref, post, acquisition):
                acquisition.readback = None if missing else replace(acquisition.readback,
                                   status=ExpSMRecoveryStatus.UNRESOLVED_OR_STORE_INVALID)
            arm, facts = self.recover(mutation=fault)
            self.assertEqual(dict(arm['persistence'])['status'], 'UNKNOWN')
            self.assert_r4_parity(arm, facts)

    def test_c10_cross_question_and_wrong_pre_goal_cannot_bind(self):
        arm, facts = self.recover(goal_copy=True)
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)
        wrong = replace(self.control_arm['preference'][-1], goal=self.control_arm['preference'][2].goal)
        self.assertIs(self.control_arm['ledger'].post(wrong, self.control_arm['post_capture']), e.BLOCKED)

    def test_c11_valid_other_g1_question_cannot_use_rightward_create(self):
        arm, facts = self.recover(other_g1=True)
        goal = e.GoalDeclaration(*arm['preference'][-1].goal)
        self.assertEqual(goal.canonical[0][:2], (n.LEFT_CONTEXT, n.LEFT_ACTION))
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)

    def test_d1_missing_precreate_request_receipt_is_not_reconstructed(self):
        arm, facts = self.recover(request_fault=True)
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)
        self.assertEqual(arm['ledger']._requests, [])

    def test_d2_missing_actual_create_return_receipt_is_not_reconstructed(self):
        arm, facts = self.recover(outcome_fault=True)
        self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)
        self.assertEqual(arm['ledger']._outcomes, [])

    def test_d3_first_failure_then_corrupt_request_preserves_first_result(self):
        first = replace(e.BLOCKED, identity='first-before-readback')
        def fault(o, pref, post, acquisition):
            o.failure = first
            acquisition.request = replace(acquisition.request, request_id='corrupt')
        arm, facts = self.recover(mutation=fault)
        self.assertIs(arm['persistence'], first)
        self.assertIs(arm['ledger'].terminal(), first); self.assert_r4_parity(arm, facts)

    def test_d4_native_exception_after_registration_fault_keeps_identity_traceback(self):
        error = RuntimeError('real native R4 exception')
        try:
            self.recover(registration_fault=True, native_error=error)
            self.fail('native exception swallowed')
        except RuntimeError as caught:
            self.assertIs(caught, error)
            names = []; tb = caught.__traceback__
            while tb:
                names.append(tb.tb_frame.f_code.co_name); tb = tb.tb_next
            self.assertIn('original_native_failure', names)

    def test_d8_authority_and_writer_exceptions_remain_native_after_diagnostic_failure(self):
        from scenarios import bounded_epistemic_recovery as r
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        for cls, name in ((r.ExperimentalAuthority, 'issue'), (NFPExpSMCreateWriter, 'create')):
            error = RuntimeError('actual authority/writer error')
            with patch.object(cls, name, side_effect=error):
                with self.assertRaises(RuntimeError) as caught: self.recover(registration_fault=True)
            self.assertIs(caught.exception, error)

    def test_d5_request_and_outcome_ledger_payloads_are_immutable(self):
        o = self.control_arm['ledger']
        for receipt in (o._requests[0][0], o._outcomes[0][0]):
            with self.assertRaises(FrozenInstanceError): receipt.order = 0
            c.bounded(c.pack(receipt))
        self.assertTrue(o._requests[0][0].order < o._outcomes[0][0].order)

    def test_d6_gc_releases_request_acquisition_and_registration_exception(self):
        references = []
        def capture(o, pref, post, acquisition):
            references.extend((weakref.ref(acquisition), weakref.ref(acquisition.request),
                               weakref.ref(acquisition._session_ref())))
        arm, facts = self.recover(mutation=capture)
        gc.collect()
        self.assertTrue(all(ref() is None for ref in references))
        self.assertEqual(dict(arm['persistence'])['status'], 'SATISFIED')
        class Failure(RuntimeError): pass
        errors = []
        def fault(o, kind, payload):
            error = Failure('registration'); errors.append(weakref.ref(error)); raise error
        with patch.object(e.GoalOwner, '_event', fault), e.instrument(e.support_specs()) as owners:
            n.trajectory(self.root / 'gc-ordinary', self.pair, observed=True)
        gc.collect()
        self.assertTrue(all(ref() is None for ref in errors))
        self.assertTrue(all(o.terminal() is e.BLOCKED for o in owners))

    def test_d7_request_and_outcome_event_failure_no_partial_confirmation(self):
        event = self.event
        for stage in ('REQUEST', 'CREATE_RETURN'):
            def fault(o, kind, payload):
                if kind == stage: raise RuntimeError('new receipt event failure')
                return event(o, kind, payload)
            with patch.object(e.GoalOwner, '_event', fault): arm, facts = self.recover()
            self.assertIs(arm['persistence'], e.BLOCKED); self.assert_r4_parity(arm, facts)


class AvailabilityInputSafetyTests(unittest.TestCase):
    """F: real native packet failures and side-effect counters at the public handoff."""
    recover = TargetedCorrectionTests.recover
    status = staticmethod(TargetedCorrectionTests.status)
    event = staticmethod(TargetedCorrectionTests.event)
    register_fault = staticmethod(TargetedCorrectionTests.register_fault)

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd031f-native-')
        cls.root = Path(cls.temp.name)
        cls.pair = n.native.acquire_pair(cls.root / 'training')
        cls.mixed = n.trajectory(cls.root / 'mixed', cls.pair, observed=False)
        driver = cls('runTest'); driver.root = cls.root
        cls.control_arm, cls.control_facts = driver.recover()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='rnd031f-case-')
        self.addCleanup(temp.cleanup); self.root = Path(temp.name)

    def assert_native(self, arm, facts, *, unavailable=True):
        self.assertEqual(facts, self.control_facts)
        self.assertEqual((arm['physical'], arm['create'], arm['readback'], arm['record']),
                         (3, 'created', 'confirmed_persisted', '3'))
        self.assertEqual(facts[-1], ((0, None, None), (0, None, None), (2, '3', .775)))
        for session in facts[0]:
            stop = session[-1]
            self.assertEqual(stop[1], stop[2])
            self.assertEqual(stop[3:], (False, False, False, False))
            self.assertIn(stop[0], ('paused', 'stopped'))
        self.assertTrue(any(row[3] for row in facts[0][-1][0]))  # actual retained R4 T+1
        if unavailable: self.assertIs(arm['after'], e.BLOCKED)
        else: self.assertEqual(arm['after'][-2:], ('3', .775))

    def packet_fault(self, mode, *, stage='R4'):
        import json
        self.packet_calls = []
        if mode == 'evaluation':
            original = n.assess
            def assess(x):
                if '3' in json.loads(x.store_text)['experience']:
                    self.packet_calls.append(x.identity)
                    raise RuntimeError('R4 diagnostic evaluation only')
                return original(x)
            return patch.object(n, 'assess', assess)
        original = n.DiagnosticOwner._capture
        def capture(d, *args):
            result = original(d, *args)
            x = d.inputs[-1]
            is_r4 = '3' in json.loads(x.store_text)['experience']
            if is_r4 == (stage == 'R4'):
                self.packet_calls.append(x.identity)
                if mode in ('results_empty', 'both_empty'): d.results = ()
                if mode in ('inputs_empty', 'both_empty'): d.inputs = ()
                if mode == 'invalid': d.results = (replace(result, integrity_verified=False),)
                if mode == 'incomplete': d.inputs = (replace(x, complete=False),)
                if mode == 'mismatch': d.results = (replace(result, input_fingerprint='0' * 64),)
                if mode == 'no_selection': d.inputs = (replace(x, selected=()),)
            return result
        return patch.object(n.DiagnosticOwner, '_capture', capture)

    def guarded_mutation(self, mutate):
        """Test-only normalization spy installed after actual CREATE; no native call replay."""
        from clc.experience.expsm_representation import ExpSMRecordCreationRequest
        original = ExpSMRecordCreationRequest.materialize_for_validation
        self.normalizations = []
        def mutation(o, pref, post, acquisition):
            undo = mutate(o, pref, post, acquisition)
            def normalize(request, value):
                self.normalizations.append(type(value).__name__)
                return original(request, value)
            watcher = patch.object(ExpSMRecordCreationRequest, 'materialize_for_validation', normalize)
            watcher.start()
            def cleanup():
                watcher.stop()
                if undo is not None: undo()
            return cleanup
        return mutation

    def assert_rejected(self, mutate):
        arm, facts = self.recover(mutation=self.guarded_mutation(mutate))
        self.assertIs(arm['persistence'], e.BLOCKED)
        self.assertEqual(self.normalizations, [])
        self.assert_native(arm, facts, unavailable=False)
        self.assertEqual(dict(arm['post'][2])['status'], 'SATISFIED')
        return arm

    def test_r1_actual_r4_assessment_failure_no_retry_full_native_parity(self):
        with self.packet_fault('evaluation'): arm, facts = self.recover()
        self.assert_native(arm, facts)
        self.assertEqual(len(self.packet_calls), 1)
        self.assertEqual(dict(arm['persistence'])['status'], 'SATISFIED')

    def test_r2_r3_r4_missing_packet_matrix(self):
        for mode in ('results_empty', 'inputs_empty', 'both_empty'):
            with self.subTest(mode=mode), self.packet_fault(mode): arm, facts = self.recover()
            self.assert_native(arm, facts)
            self.assertEqual(len(self.packet_calls), 1)

    def test_r5_present_but_invalid_incomplete_or_mismatched_packets(self):
        for mode in ('invalid', 'incomplete', 'mismatch', 'no_selection'):
            with self.subTest(mode=mode), self.packet_fault(mode): arm, facts = self.recover()
            self.assert_native(arm, facts)
            self.assertEqual(dict(arm['persistence'])['status'], 'SATISFIED')

    def test_r7_calculate_fault_and_missing_r4_packets_do_not_invent_pre(self):
        with self.packet_fault('both_empty'): arm, facts = self.recover(calculate_fault=True)
        self.assert_native(arm, facts)
        self.assertEqual((arm['preference'], arm['post']), ((), ()))
        self.assertIs(arm['persistence'], e.BLOCKED)
        self.assertIs(arm['ledger'].terminal(), e.BLOCKED)

    def test_r8_registration_fault_and_missing_r4_packets(self):
        with self.packet_fault('results_empty'): arm, facts = self.recover(registration_fault=True)
        self.assert_native(arm, facts)
        self.assertEqual(arm['preference'], ())
        self.assertIs(arm['ledger'].terminal(), e.BLOCKED)

    def test_r9_healthy_r4_diagnostics_and_g1_g2_remain_distinct(self):
        arm, facts = self.control_arm, self.control_facts
        self.assert_native(arm, facts, unavailable=False)
        self.assertEqual(dict(arm['post'][2])['status'], 'SATISFIED')
        self.assertEqual(dict(arm['post'][3])['status'], 'UNSATISFIED')
        self.assertEqual(dict(arm['persistence'])['status'], 'SATISFIED')

    def test_r10_native_selector_coordinator_world_errors_outside_suppression(self):
        for point, method in (('selector', 'select_native'), ('coordinator', 'execute'), ('world', 'snapshot')):
            error = RuntimeError('actual R4 native fault')
            try:
                with self.packet_fault('both_empty'):
                    self.recover(calculate_fault=True, native_error=(point, method, error))
                self.fail('native failure swallowed')
            except RuntimeError as caught:
                self.assertIs(caught, error)
                names = []; tb = caught.__traceback__
                while tb: names.append(tb.tb_frame.f_code.co_name); tb = tb.tb_next
                self.assertIn('original_native_failure', names)

    def test_adjacent_missing_pre_packets_do_not_control_native_authorization(self):
        for mode in ('results_empty', 'inputs_empty', 'both_empty', 'invalid'):
            with self.subTest(mode=mode), self.packet_fault(mode, stage='PRE'): arm, facts = self.recover()
            self.assert_native(arm, facts, unavailable=False)
            self.assertIs(arm['persistence'], e.BLOCKED)
            self.assertTrue(all(value is e.BLOCKED for value in arm['post']))

    def test_adjacent_lineage_diagnostic_failure_does_not_cancel_actual_permit(self):
        with patch.object(n, 'bind_recovery', side_effect=RuntimeError('diagnostic lineage unavailable')):
            arm, facts = self.recover()
        self.assert_native(arm, facts, unavailable=False)
        self.assertIs(arm['persistence'], e.BLOCKED)

    def test_adjacent_late_support_projection_fault_is_bounded(self):
        original_after, original_decode = e.r4_after, c.decode
        finished = [False]
        def after(d):
            result = original_after(d); finished[0] = True; return result
        def decode(source):
            if finished[0]: raise RuntimeError('late diagnostic projection')
            return original_decode(source)
        with patch.object(e, 'r4_after', after), patch.object(c, 'decode', decode): arm, facts = self.recover()
        self.assert_native(arm, facts, unavailable=False)
        self.assertEqual(arm['support'], ())
        self.assertIs(arm['ledger'].terminal(), e.BLOCKED)
        self.assertEqual(dict(arm['persistence'])['status'], 'SATISFIED')

    def test_unavailable_after_summary_is_scalar_and_not_success(self):
        import json
        with self.packet_fault('both_empty'): arm, facts = self.recover()
        result = e.summary(dict(parity=True, production_id_resource_parity=True, terminal_validity=(True, True),
                               no_goal='GOAL_UNDEFINED', pre_status='INSUFFICIENT_EVIDENCE',
                               limitations=e.UNKNOWN, arms=(('R3', arm),)))
        self.assertEqual(result['arms'][0][1]['after']['status'], 'PREFERENCE_BLOCKED')
        json.dumps(result)
        self.assert_native(arm, facts)

    def test_full_experiment_keeps_no_goal_failure_distinct_and_finishes_native_arms(self):
        import json
        with self.packet_fault('evaluation'), patch.object(e, 'calculate', side_effect=RuntimeError('diagnostic')):
            result = e.experiment(self.root / 'full-experiment')
        self.assertTrue(result['parity'] and result['production_id_resource_parity'])
        self.assertEqual(result['terminal_validity'], (True, True))
        self.assertEqual((result['no_goal'], result['pre_status']), ('PREFERENCE_BLOCKED', 'PREFERENCE_BLOCKED'))
        arm = dict(result['arms'])['R3']
        self.assertEqual((arm['physical'], arm['record']), (3, '3'))
        self.assertIs(arm['after'], e.BLOCKED)
        self.assertEqual(arm['preference'], ())
        json.dumps(e.summary(result))

    def test_i1_i2_i3_custom_str_repr_hash_eq_format_never_called(self):
        for in_place in (False, True):
            counts = dict(str=0, repr=0, hash=0, eq=0, format=0)
            class Value:
                def __str__(self): counts['str'] += 1; return '3'
                def __repr__(self): counts['repr'] += 1; return '3'
                def __hash__(self): counts['hash'] += 1; return 3
                def __eq__(self, other): counts['eq'] += 1; return True
                def __format__(self, spec): counts['format'] += 1; return '3'
            def mutate(o, pref, post, acquisition):
                if in_place:
                    result = acquisition.create_result; saved = result.record_id
                    object.__setattr__(result, 'record_id', Value())
                    return lambda: object.__setattr__(result, 'record_id', saved)
                acquisition.create_result = replace(acquisition.create_result, record_id=Value())
            self.assert_rejected(mutate)
            self.assertEqual(counts, dict(str=0, repr=0, hash=0, eq=0, format=0))

    def test_i4_exact_string_id_no_integer_float_bool_or_none_coercion(self):
        for value in (3, 3., True, None, '1'):
            def mutate(o, pref, post, acquisition):
                result = acquisition.create_result; saved = result.record_id
                object.__setattr__(result, 'record_id', value)
                return lambda: object.__setattr__(result, 'record_id', saved)
            self.assert_rejected(mutate)

    def test_i5_string_subclass_does_not_activate_methods(self):
        counts = dict(str=0, repr=0, len=0, eq=0, hash=0)
        class Text(str):
            def __str__(self): counts['str'] += 1; return '3'
            def __repr__(self): counts['repr'] += 1; return '3'
            def __len__(self): counts['len'] += 1; return 1
            def __eq__(self, other): counts['eq'] += 1; return True
            def __hash__(self): counts['hash'] += 1; return 3
        def mutate(o, pref, post, acquisition):
            result = acquisition.create_result; saved = result.record_id
            object.__setattr__(result, 'record_id', Text('3'))
            return lambda: object.__setattr__(result, 'record_id', saved)
        self.assert_rejected(mutate)
        self.assertEqual(counts, dict(str=0, repr=0, len=0, eq=0, hash=0))

    def test_i6_oversized_id_rejected_before_normalization(self):
        for length in (n.MAX_TEXT + 1, c.MAX_INPUT + 1):
            def mutate(o, pref, post, acquisition):
                result = acquisition.create_result; saved = result.record_id
                object.__setattr__(result, 'record_id', '3' * length)
                return lambda: object.__setattr__(result, 'record_id', saved)
            self.assert_rejected(mutate)

    def test_i7_missing_or_invalid_typed_result_field_is_bounded(self):
        def mutate(o, pref, post, acquisition):
            result = acquisition.create_result; saved = result.reason
            object.__delattr__(result, 'reason')
            return lambda: object.__setattr__(result, 'reason', saved)
        self.assert_rejected(mutate)

    def test_i8_equal_created_copy_has_no_authoritative_membership(self):
        def mutate(o, pref, post, acquisition):
            original = acquisition.create_result
            acquisition.create_result = replace(original)
            self.assertEqual(acquisition.create_result, original)
            self.assertIsNot(acquisition.create_result, original)
        self.assert_rejected(mutate)

    def test_i9_actual_foreign_arm_created_and_readback_are_rejected(self):
        foreign = []
        def capture(o, pref, post, acquisition): foreign.append((acquisition.create_result, acquisition.readback))
        first, _ = self.recover(mutation=capture)
        self.assertEqual(dict(first['persistence'])['status'], 'SATISFIED')
        def mutate(o, pref, post, acquisition):
            self.assertEqual((acquisition.create_result, acquisition.readback), foreign[0])
            acquisition.create_result, acquisition.readback = foreign[0]
        self.assert_rejected(mutate)

    def test_i11_wrong_record_one_stays_blocked_with_correct_record_three_in_store(self):
        from clc.experience.expsm_representation import NFPExpSMRecordV1
        import json
        def mutate(o, pref, post, acquisition):
            raw = json.loads(Path(c.decode(post.source)[0].store_identity).read_text())
            self.assertIn('3', raw['experience'])
            old = NFPExpSMRecordV1.from_json_data('1', raw['experience']['1'])
            acquisition.create_result = replace(acquisition.create_result, record_id='1', record=old)
            acquisition.readback = replace(acquisition.readback, attempted_record_id='1', record=old)
        self.assert_rejected(mutate)

    def test_i13_other_created_and_readback_fields_cannot_convert_untrusted_values(self):
        counts = dict(str=0, repr=0, eq=0, hash=0)
        class Value:
            def __str__(self): counts['str'] += 1; return '3'
            def __repr__(self): counts['repr'] += 1; return '3'
            def __eq__(self, other): counts['eq'] += 1; return True
            def __hash__(self): counts['hash'] += 1; return 3
        for name, field in (('create_result', 'reason'), ('create_result', 'attempted_record_id'),
                            ('readback', 'attempted_record_id'), ('readback', 'reason')):
            def mutate(o, pref, post, acquisition):
                obj = getattr(acquisition, name); saved = getattr(obj, field)
                object.__setattr__(obj, field, Value())
                return lambda: object.__setattr__(obj, field, saved)
            self.assert_rejected(mutate)
        self.assertEqual(counts, dict(str=0, repr=0, eq=0, hash=0))

    def test_i14_first_failure_short_circuits_even_scalar_inspection(self):
        first = replace(e.BLOCKED, identity='F:first-failure')
        calls = []
        class Value:
            def __str__(self): calls.append('str'); return '3'
        def mutate(o, pref, post, acquisition):
            o.failure = first
            acquisition.create_result = replace(acquisition.create_result, record_id=Value())
        arm, facts = self.recover(mutation=self.guarded_mutation(mutate))
        self.assertIs(arm['persistence'], first)
        self.assertIs(arm['ledger'].terminal(), first)
        self.assertEqual((calls, self.normalizations), ([], []))
        self.assert_native(arm, facts, unavailable=False)

    def test_combined_writer_exception_is_not_a_malformed_handoff_failure(self):
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        error = RuntimeError('actual writer fault'); calls = []
        def mutate(*args): calls.append('handoff')
        with patch.object(NFPExpSMCreateWriter, 'create', side_effect=error):
            with self.assertRaises(RuntimeError) as caught: self.recover(mutation=mutate)
        self.assertIs(caught.exception, error)
        self.assertEqual(calls, [])

    def test_gc_releases_r4_diagnostic_exception_and_native_graph(self):
        import json
        original = n.assess; references = []
        class Failure(RuntimeError): pass
        def assess(x):
            if '3' in json.loads(x.store_text)['experience']:
                error = Failure('R4 diagnostic fault'); references.append(weakref.ref(error)); raise error
            return original(x)
        with patch.object(n, 'assess', assess): arm, facts = self.recover()
        gc.collect()
        self.assertTrue(references and all(ref() is None for ref in references))
        self.assert_native(arm, facts)


if __name__ == '__main__':
    unittest.main(verbosity=2)
