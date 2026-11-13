"""RND-029 diagnostic contracts. Genuine fixtures and labelled negative controls.

All writable fixtures are dedicated /tmp children. No production mutations.
"""
from dataclasses import FrozenInstanceError, fields, replace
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenarios import native_epistemic_need_assessment as e
from scenarios import native_feedback_shadow_evaluation as n
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetrievalResult, NFPExpSMRetrievalStatus


def inventory():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT / 'Memory').rglob('*') if p.is_file()}


def codes(result):
    return tuple(f[2] for f in result.findings)


def constraints(x, **changes):
    values = dict(x.constraints)
    values.update(changes)
    return replace(x, constraints=tuple((k, values[k]) for k in e.CONSTRAINT_KEYS))


class AssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.memory = inventory()
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd029-verifier-base-')
        root = Path(cls.temp.name)
        cls.pair = n.acquire_pair(root / 'acquire')
        cls.control = e.trajectory(root / 'S0', cls.pair, observed=False)
        cls.observed = e.trajectory(root / 'S1', cls.pair, observed=True)
        cls.pre = cls.observed['inputs'][-1]
        cls.result = cls.observed['results'][-1]
        cls.r2 = e.recovery_case(root / 'R2', cls.observed['store_bytes'], commands=(n.RIGHT,))
        cls.r3 = e.recovery_case(root / 'R3', cls.observed['store_bytes'], commands=(n.RIGHT, n.LEFT, n.RIGHT))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
        if inventory() != cls.memory:
            raise AssertionError('Production Memory changed')

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='rnd029-case-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def session(self, *, store=None, column=1, mode='active'):
        path = self.root / 'store.json'
        path.write_bytes(self.pair.store_bytes if store is None else store)
        s = n.make_episode(self.root, path, column=column, mode=mode)
        o = e.DiagnosticOwner(s, experiment='verifier', probes=e.DEFAULT_PROBES)
        return s, o, path

    def boundary_result(self, transform):
        s, o, path = self.session()
        actual = e._assess
        def inspect(x):
            return actual(transform(x))
        with patch.object(e, '_assess', inspect), o.observe():
            s.run()
        return o.failure or o.results[0]

    def test_e0_genuine_selection(self):
        x, result = self.observed['inputs'][0], self.observed['results'][0]
        self.assertEqual(result.selection_state, 'SUFFICIENT')
        self.assertEqual(result.reason, 'SUFFICIENT_FOR_CURRENT_SELECTION')
        self.assertEqual(x.selected[3], '1')
        self.assertIn('utility', result.unknown)

    def test_s0_s1_semantic_parity_and_terminal_validity(self):
        self.assertTrue(self.control['valid'] and self.observed['valid'])
        self.assertEqual(self.control['semantic'], self.observed['semantic'])
        self.assertEqual(self.control['terminal'], 'no_selection')
        self.assertEqual([r[12] for r in self.observed['semantic']], ['hit', 'miss', 'miss', 'hit', None])

    def test_production_id_counters_and_downstream_allocations(self):
        for control, observed in zip(self.control['semantic'], self.observed['semantic']):
            self.assertEqual(control[6:8], observed[6:8])
            self.assertEqual(control[7], 'rnd029_parity_sentinel_001')
            self.assertEqual(control[3:6], observed[3:6])
            self.assertEqual(control[-1], observed[-1])
            self.assertTrue(any(call[0] == 'nfp_expsm_selection' for call in observed[-1])
                            or not observed[5])

    def test_two_faulty_equal_trajectories_are_not_valid(self):
        with patch.object(n.NativeShadowEpisode, 'observe', return_value=None):
            with self.assertRaisesRegex(ValueError, 'invalid_trajectory_terminal'):
                e.trajectory(self.root / 'bad', self.pair, observed=False, episodes=1)

    def test_e2_genuine_mixed_fifth_episode(self):
        self.assertEqual(self.pre.retrieval[0], 'ok')
        self.assertEqual(len(self.pre.retrieval[2]), 2)
        self.assertFalse(self.pre.activated or self.pre.selected)
        self.assertEqual(self.result.selection_state, 'LOW_ELIGIBILITY')
        self.assertEqual(self.result.reason, 'below_activation_threshold')
        self.assertAlmostEqual(self.result.scores[0][1], .34548333333333336)
        self.assertAlmostEqual(self.result.scores[1][1], .34448333333333336)
        self.assertEqual(self.result.coverage[0][3], ())

    def test_e1_genuine_empty_successful_retrieval(self):
        s, o, path = self.session(store=b'{"experience":{},"reflexes":{}}')
        with o.observe():
            s.run()
        result, = o.results
        self.assertEqual(result.selection_state, 'MISSING_COMPARABLE')
        self.assertEqual(result.reason, 'no_structurally_comparable_native_records')
        self.assertFalse(s.components.short_memory.snapshot())

    def test_e1_structural_vs_below_threshold_detached_controls(self):
        # Explicit detached logic fixtures; no claimed physical experiment.
        x = replace(self.pre, configuration=(.5, *self.pre.configuration[1:]))
        x = replace(x, configuration_fingerprint=e.digest(x.configuration),
                    retrieval=('no_comparable_records', 'below_native_threshold', ()))
        self.assertEqual(e.assess(x).reason, 'below_native_threshold')
        x = replace(x, current_context=('visual', (1, 2), ((1., 0.),)),
                    retrieval=('no_comparable_records', 'no_structurally_comparable_native_records', ()))
        obs = (*x.selection_observation[:4], x.current_context, x.selection_observation[5])
        x = replace(x, observation_context=x.current_context, observations=(obs,), selection_observation=obs)
        self.assertEqual(e.assess(x).reason, 'no_structurally_comparable_native_records')

    def test_source_target_core_and_full_snapshot_binding(self):
        records = e._records(self.pre.store_text)
        self.assertEqual(tuple(v[0] for v in self.result.sources), ('1', '2'))
        for source, record in zip(self.result.sources, records):
            self.assertEqual(source[1], record[5])
            self.assertEqual(source[2], e.digest(record[5]))
        self.assertEqual(hashlib.sha256(self.pre.store_text.encode()).hexdigest(), self.pre.store_fingerprint)

    def test_malformed_candidate_reaches_capture_boundary(self):
        s, o, path = self.session()
        original = s.components.retriever.retrieve
        def malformed(*args):
            result = original(*args)
            bad = replace(result.candidates[0], source_experience_id='999')
            return replace(result, candidates=(bad, *result.candidates[1:]))
        with patch.object(s.components.retriever, 'retrieve', malformed), o.observe():
            s.run()
        self.assertEqual(o.results[0].assessment_status, 'BLOCKED')
        self.assertEqual(o.results[0].reason, 'candidate_provenance')

    def test_activation_provenance_reaches_capture_boundary(self):
        result = self.boundary_result(lambda x: replace(x, activated=(
            (*x.activated[0][:4], .8, *x.activated[0][5:]), *x.activated[1:])))
        self.assertEqual(result.reason, 'activation_provenance')

    def test_selection_provenance_reaches_capture_boundary(self):
        result = self.boundary_result(lambda x: replace(x, selected=(*x.selected[:3], '999', *x.selected[4:])))
        self.assertEqual(result.reason, 'selection_provenance')

    def test_store_invalid_real_retrieval_boundary(self):
        s, o, path = self.session(store=b'{broken')
        with o.observe():
            s.run()
        self.assertEqual(o.results[0].assessment_status, 'BLOCKED')
        self.assertEqual(o.results[0].selection_state, 'UNKNOWN')
        self.assertFalse(s.components.short_memory.snapshot())

    def test_invalid_query_native_result_boundary(self):
        s, o, path = self.session()
        original = s.components.retriever.retrieve
        def invalid(query, cfg):
            return original(None, cfg)
        with patch.object(s.components.retriever, 'retrieve', invalid), o.observe():
            s.run()
        self.assertEqual(o.results[0].reason, 'retrieval_invalid_query')

    def test_unsupported_native_memory_boundary(self):
        raw = json.loads(self.pair.store_bytes)
        raw['experience']['1']['representation_version'] = 999  # negative store fixture
        s, o, path = self.session(store=json.dumps(raw).encode())
        with o.observe():
            s.run()
        self.assertEqual(o.results[0].assessment_status, 'BLOCKED')
        self.assertFalse(s.components.short_memory.snapshot())

    def test_incomplete_snapshot_at_capture_boundary(self):
        result = self.boundary_result(lambda x: replace(x, complete=False))
        self.assertEqual((result.assessment_status, result.selection_state), ('BLOCKED', 'UNKNOWN'))
        self.assertEqual(result.reason, 'incomplete_snapshot')

    def test_unstable_snapshot_at_capture_boundary(self):
        result = self.boundary_result(lambda x: replace(x, stable=False))
        self.assertEqual(result.reason, 'unstable_snapshot')

    def test_snapshot_fingerprint_mismatch_at_boundary(self):
        result = self.boundary_result(lambda x: replace(x, store_fingerprint='0' * 64))
        self.assertEqual(result.reason, 'snapshot_fingerprint_mismatch')

    def test_config_fingerprint_mismatch_at_boundary(self):
        result = self.boundary_result(lambda x: replace(x, configuration_fingerprint='0' * 64))
        self.assertEqual(result.reason, 'configuration_mismatch')

    def test_pre_target_is_conditional_and_effect_unknown(self):
        target, = self.result.targets
        self.assertEqual(target[1:3], (e.LEFT_CONTEXT, e.RIGHT_ACTION))
        self.assertEqual(target[3], 'missing_exact_persisted_pair')
        self.assertIn('future_effect', target[-1])
        self.assertIn(('target', 'CONDITIONAL', 'missing_exact_persisted_pair', (target[0],)), self.result.findings)
        self.assertFalse(self.pre.evidence or self.pre.retained or self.pre.disagreements)

    def test_unknown_constraints_suppress_positive_information_conclusion(self):
        self.assertEqual(self.result.assessment_status, 'PARTIAL')
        self.assertEqual(self.result.information_assessment, 'INSUFFICIENT_EVIDENCE_TO_ASSESS')
        self.assertIn('constraints_unavailable', codes(self.result))
        self.assertTrue(self.result.targets)

    def test_explicit_detached_constraint_facts_allow_conditional_information_target(self):
        # Trusted declared experimental statuses, no permission created by these scalars.
        x = constraints(self.r3['post_input'], lifecycle='open', policy='allowed', guard='passed',
                        persistence='confirmed', budget='available')
        result = e.assess(x)
        self.assertEqual(result.assessment_status, 'COMPLETE')
        self.assertEqual(result.information_assessment, 'POTENTIAL_NOVEL_OBSERVATION')
        self.assertIn('future_effect', result.unknown)

    def test_r2_actual_t_plus_one_support_gap_before_create(self):
        arm = self.r2
        self.assertEqual((arm['physical'], arm['supports'], arm['create']), (1, (1,), None))
        group, = arm['post'].support
        self.assertEqual(group[3:6], (1, 2, 1))
        self.assertEqual(group[2][2], (-1., 1., 0.))
        self.assertIn('independent_support_gap', codes(arm['post']))
        self.assertEqual(arm['comparison'][0][1], 1)

    def test_r3_genuine_acquisition_and_r4_selection(self):
        arm = self.r3
        self.assertEqual((arm['physical'], sorted(arm['supports'])), (3, [1, 2]))
        self.assertEqual((arm['create'], arm['readback'], arm['record']), ('created', 'confirmed_persisted', '3'))
        self.assertEqual(arm['after'].selection_state, 'SUFFICIENT')
        self.assertEqual(arm['after_input'].selected[3], '3')
        self.assertAlmostEqual(arm['after_input'].selected[5], .775)
        self.assertEqual(arm['actual'][0][5][2], (-1., 1., 0.))

    def test_r3_occurrences_and_sequence_are_real_and_independent(self):
        rows = self.r3['post_input'].evidence
        self.assertEqual(len({r[0] for r in rows}), 3)
        self.assertEqual([r[3][2][0] for r in rows], [(1., 0., 0.), (0., 1., 0.), (1., 0., 0.)])
        self.assertEqual([r[4][2] for r in rows], [n.RIGHT, n.LEFT, n.RIGHT])
        self.assertTrue(all(r[6][1] == r[6][0] + 1 for r in rows))
        self.assertEqual(self.r3['comparison'][0][1], 2)

    def test_no_future_leakage_and_original_pre_not_replaced(self):
        for arm in (self.r2, self.r3):
            self.assertTrue(arm['pre_unchanged'])
            self.assertFalse(arm['pre_input'].evidence or arm['pre_input'].disagreements)
            self.assertEqual(arm['pre'].input_fingerprint, e.input_digest(arm['pre_input']))
            self.assertNotEqual(arm['pre'].input_fingerprint, arm['post'].input_fingerprint)
            self.assertIn('future_effect', arm['pre'].targets[0][-1])

    def test_future_evidence_in_pre_is_blocked(self):
        x = replace(self.r2['post_input'], phase='PRE')
        self.assertEqual(e.assess(x).reason, 'pre_scope_mismatch')

    def test_future_observation_tick_is_blocked(self):
        x = replace(self.r2['post_input'], scope=(*self.r2['post_input'].scope[:4], 0))
        self.assertEqual(e.assess(x).reason, 'observation_scope_mismatch')

    def test_compare_rejects_changed_pre_binding(self):
        arm = self.r2
        with self.assertRaisesRegex(ValueError, 'comparison_binding'):
            e.compare(replace(arm['pre_input'], identity='replacement'), arm['pre'], arm['post_input'], arm['post'])

    def test_replay_does_not_increment_independent_support(self):
        x = self.r2['post_input']
        result = e.assess(replace(x, evidence=x.evidence * 2))
        self.assertEqual(result.support[0][3:6], (1, 2, 1))

    def test_changed_occurrence_replay_is_blocked(self):
        x = self.r2['post_input']
        row = x.evidence[0]
        bad = (*row[:2], 'changed_evidence', *row[3:])
        result = e.assess(replace(x, evidence=(row, bad)))
        self.assertEqual(result.assessment_status, 'BLOCKED')

    def test_unretained_or_wrong_session_evidence_is_blocked(self):
        x = self.r2['post_input']
        self.assertEqual(e.assess(replace(x, retained=())).reason, 'unretained_evidence')
        row = (*x.evidence[0][:-1], 'wrong-session')
        self.assertEqual(e.assess(replace(x, evidence=(row,), retained=(row,))).reason, 'retained_session_or_order')

    def test_known_pair_is_potential_redundancy_not_uselessness(self):
        x = replace(self.observed['inputs'][0], probes=(('known', e.CENTER_CONTEXT, e.RIGHT_ACTION),))
        result = e.assess(x)
        self.assertIn('potential_redundancy', codes(result))
        self.assertEqual(result.coverage[0][3], ('1',))
        self.assertIn('future_effect', result.unknown)

    def test_repetition_can_add_support_despite_known_pair(self):
        # Genuine remembered execution over the already acquired pair. No APPLY
        # yet: the same authoritative PRE store remains unchanged for admission.
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        from clc.runtime.memory_mutation_policy import policy_for_profile
        session, diagnostic, path = self.session()
        writer = NFPExpSMCreateWriter(path, policy_for_profile('mutating_memory', memory_root=self.root,
                                                              memory_is_temporary=True))
        with diagnostic.observe():
            session.run()
        acquisition = BoundedNativeAcquisition(session, isolated_root=self.root, writer=writer)
        first = session.components.short_memory.snapshot()[0]
        self.assertEqual(acquisition.admit(first).status, 'admitted')
        pre = replace(diagnostic.inputs[0], probes=(('known-replication', e.CENTER_CONTEXT, e.RIGHT_ACTION),))
        known = e.post_observation(pre, session, acquisition)
        result = e.assess(known)
        self.assertIn('potential_redundancy', codes(result))
        self.assertIn('independent_support_gap', codes(result))
        self.assertEqual(result.targets[0][3], 'support_confirmation')

    def test_different_actions_are_not_conflicting_predictions(self):
        self.assertNotIn('exact_prediction_divergence', codes(self.observed['results'][0]))

    def test_exact_prediction_divergence_negative_store_fixture(self):
        # Pure logic negative fixture; never a learned record or world observation.
        raw = json.loads(self.pre.store_text)
        record = e._records(self.pre.store_text)[0]
        self.assertEqual(record[2], e.RIGHT_ACTION)
        # Schema-native fixture built through dataclass serialization, not persisted.
        parsed = n.authoritative_record(Path(self.temp.name) / 'S1/store.json', '1')[0]
        changed = replace(parsed, record_id='2', effect=replace(parsed.effect, delta_values=(0., 0., 0.)))
        raw['experience']['2'] = changed.to_json_data()
        text = json.dumps(raw)
        # Rebuild actual candidate projections for detached pure diagnostic logic.
        x = replace(self.pre, store_text=text, store_fingerprint=hashlib.sha256(text.encode()).hexdigest())
        records = e._records(text)
        cs = tuple((old[0], r[0], e.similarity(x.current_context, r[1]), r[2], r[3], r[4], r[5], r[6])
                   for old, r in zip(x.retrieval[2], records))
        # Both low scores remain below activation; no production call is substituted.
        x = replace(x, retrieval=('ok', '', cs))
        self.assertIn('exact_prediction_divergence', codes(e.assess(x)))

    def test_genuine_miss_is_prediction_observation_disagreement(self):
        s, diagnostic, path = self.session(column=0)
        records = tuple(n.authoritative_record(path, sid)[0] for sid in ('1', '2'))
        owner = n.NativeShadowEpisode(s, root=self.root, acquired_records=records, column=0,
                    experiment=str(n.uuid4()), arm='MIXED', ordinal=0)
        with diagnostic.observe():
            owner.observe()
        self.assertEqual(owner.evaluation.status.value, 'miss')
        post = e.terminal_snapshot(diagnostic.inputs[0], s, owner)
        self.assertIn('prediction_observation_disagreement', codes(e.assess(post)))

    def test_exact_observed_conflict_is_only_labelled_negative_logic_fixture(self):
        # Consistent NEGATIVE scalar timeline, not a claimed physical outcome.
        x = self.r3['post_input']
        ctx = ('visual', (1, 3), ((0., 0., 1.),))
        obs = (*x.observations[-1][:4], ctx, x.observations[-1][5])
        old = x.evidence[-1]
        row = (*old[:5], ('visual', (1, 3), (-1., 0., 1.)), *old[6:])
        result = e.assess(replace(x, observation_context=ctx, observations=(*x.observations[:-1], obs),
                                 evidence=(*x.evidence[:-1], row), retained=(*x.retained[:-1], row)))
        self.assertIn('scoped_observed_conflict', codes(result))

    def test_stop_pause_guard_policy_uncertainty_and_budgets_at_boundary(self):
        cases = (('lifecycle', 'stop'), ('lifecycle', 'pause'), ('guard', 'denied'),
                 ('policy', 'denied'), ('pending', 'unresolved'), ('execution', 'uncertain'),
                 ('persistence', 'uncertain'), ('budget', 'exhausted'))
        for key, value in cases:
            with self.subTest(key=key, value=value):
                # Fresh scope for every production-boundary invocation.
                child = self.root / (key + value)
                child.mkdir()
                path = child / 'store.json'
                path.write_bytes(self.pair.store_bytes)
                s = n.make_episode(child, path)
                o = e.DiagnosticOwner(s, experiment=key)
                original = e.assess
                with patch.object(e, 'assess', lambda x: original(constraints(x, **{key: value}))), o.observe():
                    s.run()
                result = o.failure or o.results[0]
                self.assertEqual(result.assessment_status, 'BLOCKED')
                self.assertEqual(result.information_assessment, 'INSUFFICIENT_EVIDENCE_TO_ASSESS')

    def test_real_stop_and_pause_do_not_open_capture_or_actions(self):
        from clc.runtime.native_bounded_delivery import Control
        for control in (Control.STOP, Control.PAUSE):
            child = self.root / control.value
            child.mkdir()
            path = child / 'store.json'
            path.write_bytes(self.pair.store_bytes)
            s = n.make_episode(child, path)
            original = s.ingress
            def ingress(tick, delivery):
                if tick == 0:
                    delivery.accept(control, source_id='rnd029-negative', stream_id='control')
                elif original is not None:
                    original(tick, delivery)
            s.ingress = ingress
            o = e.DiagnosticOwner(s, experiment=control.value)
            with o.observe():
                s.run()
            self.assertFalse(o.results)
            self.assertFalse(any(r.execution for r in s.records))
            self.assertEqual(o.terminal().assessment_status, 'BLOCKED')

    def test_real_guard_denial_terminal_diagnostics(self):
        s, o, path = self.session(mode='passive')
        with o.observe():
            s.run()
        post = e.terminal_snapshot(o.inputs[0], s)
        result = e.assess(post)
        self.assertEqual(dict(post.constraints)['guard'], 'denied')
        self.assertEqual(result.assessment_status, 'BLOCKED')
        self.assertFalse(s.components.short_memory.snapshot())

    def test_no_target_no_demonstrable_gain_is_not_uselessness(self):
        x = constraints(replace(self.r2['post_input'], probes=()), lifecycle='open', policy='allowed',
                        guard='passed', persistence='confirmed', budget='available')
        result = e.assess(x)
        self.assertEqual(result.information_assessment, 'NO_DEMONSTRABLE_INFORMATION_GAIN')
        self.assertIn('utility', result.unknown)

    def test_history_retention_and_small_support_are_explicit(self):
        x = replace(self.r2['post_input'], evidence_complete=False, history_scope='retention_truncated')
        result = e.assess(x)
        self.assertIn('observation_history_gap', codes(result))
        self.assertEqual(result.support[0][3], 1)
        self.assertNotEqual(result.assessment_status, 'COMPLETE')

    def test_partial_metrics_are_not_silently_defaulted(self):
        c = self.pre.retrieval[2][0]
        bad = (*c[:5], (None, *c[5][1:]), *c[6:])
        result = e.assess(replace(self.pre, retrieval=('ok', '', (bad, self.pre.retrieval[2][1]))))
        self.assertEqual(result.reason, 'candidate_provenance')

    def test_starvation_has_no_unselected_counterfactual(self):
        a = e.trajectory(self.root / 'center0', self.pair, observed=False, arm='CENTER', episodes=16)
        b = e.trajectory(self.root / 'center1', self.pair, observed=True, arm='CENTER', episodes=16)
        self.assertEqual(a['semantic'], b['semantic'])
        self.assertEqual([r[5][3] for r in b['semantic']][-8:], ['1'] * 8)
        self.assertEqual(b['semantic'][-1][13][1][1], b['semantic'][7][13][1][1])
        self.assertEqual(b['semantic'][-1][13][1][1][0], 4)
        self.assertTrue(all('unselected_and_future_outcomes_unknown' in codes(r) for r in b['results']))

    def test_contract_immutable_and_only_detached_scalars(self):
        with self.assertRaises(FrozenInstanceError):
            self.pre.phase = 'POST_OBSERVATION'
        for obj in (self.pre, self.result):
            for f in fields(obj):
                e.scalars(getattr(obj, f.name), text_limit=e.MAX_BYTES)
        with self.assertRaisesRegex(ValueError, 'non_scalar_input'):
            replace(self.pre, probes=(lambda: None,))
        class Text(str):
            pass
        with self.assertRaises(ValueError):
            replace(self.pre, identity=Text('subclass'))

    def test_malicious_diagnostic_input_not_stringified(self):
        class Evil:
            def __str__(self):
                raise AssertionError('stringified')
            def __repr__(self):
                raise AssertionError('represented')
        result = self.boundary_result(lambda x: replace(x, history_scope=Evil()))
        self.assertEqual(result.reason, 'non_scalar_input')
        self.assertEqual(result.assessment_status, 'BLOCKED')

    def test_unbounded_snapshot_fails_closed_before_native_retrieval(self):
        s, o, path = self.session(store=b' ' * (e.MAX_BYTES + 1))
        with o.observe():
            s.run()
        self.assertEqual(o.failure.assessment_status, 'BLOCKED')
        self.assertEqual(o.failure.reason, 'snapshot_byte_budget')
        self.assertFalse(any(r.execution for r in s.records))
        self.assertEqual(s.heart.tick, 2)
        self.assertFalse(s.stop_report().synchronization_blocked)

    def test_record_budget_and_target_transition_limits(self):
        raw = json.loads(self.pre.store_text)
        raw['experience'] = {str(i): next(iter(raw['experience'].values())) for i in range(1, 18)}
        text = json.dumps(raw)
        result = e.assess(replace(self.pre, store_text=text, store_fingerprint=hashlib.sha256(text.encode()).hexdigest()))
        self.assertEqual(result.reason, 'record_budget')
        with self.assertRaisesRegex(ValueError, 'target_budget'):
            replace(self.pre, probes=e.DEFAULT_PROBES * 5)
        with self.assertRaisesRegex(ValueError, 'transition_budget'):
            replace(self.r2['post_input'], evidence=self.r2['post_input'].evidence * 9)

    def test_pair_budget_is_bounded(self):
        with patch.object(e, 'MAX_PAIRS', 0):
            self.assertEqual(e.assess(self.pre).reason, 'pair_budget')

    def test_event_budget_and_reentry(self):
        s, o, path = self.session()
        with patch.object(e, 'MAX_EVENTS', 0), o.observe():
            s.run()
        self.assertEqual(o.failure.reason, 'assessment_event_budget')
        self.assertFalse(o.results)
        self.assertEqual(len(s.components.short_memory.snapshot()), 1)
        with o.observe(), self.assertRaisesRegex(ValueError, 'capture_reentry'):
            with o.observe():
                pass

    def test_assessor_has_zero_authorization_or_production_call_capability(self):
        from clc.expsm.expsm_activation_module import ExpSMActivationModule
        from clc.action.decision_selector import DecisionSelector
        from clc.core.ids import IdGenerator
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        from scenarios.bounded_epistemic_recovery import ExperimentalAuthority
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        from clc.expsm.nfp_native_feedback_apply import NFPFeedbackApplyWriter
        with (patch.object(ExpSMActivationModule, 'activate_native', side_effect=AssertionError('activation')),
             patch.object(DecisionSelector, 'select_native', side_effect=AssertionError('selector')),
             patch.object(IdGenerator, 'next', side_effect=AssertionError('ID')),
             patch.object(BoundedNativeAcquisition, 'admit', side_effect=AssertionError('admit')),
             patch.object(BoundedNativeAcquisition, 'seal', side_effect=AssertionError('seal')),
             patch.object(BoundedNativeAcquisition, 'prepare', side_effect=AssertionError('prepare')),
             patch.object(ExperimentalAuthority, 'issue', side_effect=AssertionError('permit')),
             patch.object(NFPFeedbackApplyWriter, 'apply', side_effect=AssertionError('APPLY')),
             patch.object(NFPExpSMCreateWriter, 'create', side_effect=AssertionError('CREATE'))):
            self.assertEqual(e.assess(self.pre), self.result)

    def test_real_policy_denial_is_terminal_and_cannot_be_authorization(self):
        s, diagnostic, path = self.session()
        records = tuple(n.authoritative_record(path, sid)[0] for sid in ('1', '2'))
        owner = n.NativeShadowEpisode(s, root=self.root, acquired_records=records, column=1,
                    experiment=str(n.uuid4()), arm='CENTER', ordinal=0, profile='safe_demo')
        with diagnostic.observe():
            owner.observe()
        owner.apply()
        self.assertEqual(owner.state, 'denied_by_policy')
        post = e.terminal_snapshot(diagnostic.inputs[0], s, owner)
        self.assertEqual(dict(post.constraints)['policy'], 'denied')
        self.assertEqual(e.assess(post).assessment_status, 'BLOCKED')

    def test_live_snapshot_change_is_detected_by_capture(self):
        s, o, path = self.session()
        original = s.components.retriever.retrieve
        def changed(*args):
            value = original(*args)
            path.write_bytes(path.read_bytes() + b'\n') # negative external modification, /tmp only
            return value
        with patch.object(s.components.retriever, 'retrieve', changed), o.observe():
            s.run()
        self.assertEqual(o.results[0].reason, 'unstable_snapshot')

    def test_capture_preserves_primary_exception_if_failure_reporting_fails(self):
        s, o, path = self.session()
        primary = RuntimeError('primary')
        secondary = patch.object(e, 'digest', side_effect=ValueError('secondary'))
        def fail(x):
            secondary.start()
            raise primary
        try:
            with self.assertRaises(RuntimeError) as caught:
                with patch.object(s.components.selector, 'select_native', fail), o.observe():
                    s.run()
        finally:
            secondary.stop()
        self.assertIs(caught.exception, primary)

    def test_exception_identity_traceback_and_wrapper_restoration(self):
        s, o, path = self.session()
        c = s.components
        before = tuple(name in vars(obj) for obj, name in
                       ((c.retriever, 'retrieve'), (c.activation, 'activate_native'), (c.selector, 'select_native')))
        failure = RuntimeError('private payload never retained')
        def fail(x):
            raise failure
        try:
            with patch.object(s.components.selector, 'select_native', fail), o.observe():
                s.run()
        except RuntimeError as error:
            self.assertIs(error, failure)
            self.assertIn('fail', [f.name for f in traceback.extract_tb(error.__traceback__)])
        else:
            self.fail('exception swallowed')
        after = tuple(name in vars(obj) for obj, name in
                      ((c.retriever, 'retrieve'), (c.activation, 'activate_native'), (c.selector, 'select_native')))
        self.assertEqual(before, after)
        self.assertEqual(o.reason, 'native_exception')
        self.assertNotIn('private', o.failure.reason)

    def test_gc_owner_and_reports_do_not_retain_session_or_world(self):
        s, o, path = self.session()
        with o.observe():
            s.run()
        sw, ww = weakref.ref(s), weakref.ref(s.components.world)
        result = o.results[0]
        del s
        gc.collect()
        self.assertIsNone(sw())
        self.assertIsNone(ww())
        self.assertEqual(result.selection_state, 'SUFFICIENT')
        self.assertIsNone(o._session())

class CorrectionTests(unittest.TestCase):
    """D1-L5-T5-G4-F5 controls, including five pre-correction reproducers."""
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd029-corrections-base-')
        root = Path(cls.temp.name)
        cls.pair = n.acquire_pair(root / 'acquire')
        cls.mixed = e.trajectory(root / 'mixed', cls.pair, observed=True)
        cls.snapshot = cls.mixed['store_bytes']

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='rnd029-correction-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def pre(self, name, *, column=0, store=None, mode='active'):
        root = self.root / name
        root.mkdir()
        path = root / 'store.json'
        path.write_bytes(self.snapshot if store is None else store)
        s = n.make_episode(root, path, column=column, mode=mode)
        d = e.DiagnosticOwner(s, experiment=name, probes=e.DEFAULT_PROBES)
        return root, path, s, d

    def live(self, name, commands=(n.RIGHT,)):
        from scenarios import bounded_epistemic_recovery as r
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        from clc.runtime.memory_mutation_policy import policy_for_profile
        root, path, terminal, d = self.pre(name)
        records = tuple(n.authoritative_record(path, sid)[0] for sid in ('1', '2'))
        native_owner = n.NativeShadowEpisode(terminal, root=root, acquired_records=records, column=0,
                          experiment=str(n.uuid4()), arm='MIXED', ordinal=4)
        with d.observe():
            native_owner.observe()
        trigger = r.detect(terminal, native_owner, name)
        authority = r.ExperimentalAuthority()
        permit = authority.issue(trigger, owner=name, commands=commands, opt_in=True)
        s = r.recovery_session(root, path, authority, trigger, permit, owner=name)
        # Compatibility only for running the five bug regressions on old source.
        link = e.bind_recovery(d.inputs[0], terminal, s) if hasattr(e, 'bind_recovery') else None
        s.run()
        writer = NFPExpSMCreateWriter(path, policy_for_profile('mutating_memory', memory_root=root,
                                                              memory_is_temporary=True))
        a = BoundedNativeAcquisition(s, isolated_root=root, writer=writer)
        for t in s.components.short_memory.snapshot():
            self.assertEqual(a.admit(t).status, 'admitted')
        a.seal()
        return dict(root=root, path=path, terminal=terminal, diagnostic=d, session=s, acquisition=a,
                    writer=writer, link=link)

    def post(self, arm, pre=None):
        pre = arm['diagnostic'].inputs[0] if pre is None else pre
        kw = {'lineage': arm['link']} if hasattr(e, 'bind_recovery') else {}
        return e.post_observation(pre, arm['session'], arm['acquisition'], **kw)

    def ordinary_miss(self, name='miss'):
        root, path, s, d = self.pre(name, store=self.pair.store_bytes)
        owner = n.NativeShadowEpisode(s, root=root, acquired_records=self.pair.records, column=0,
                        experiment=str(n.uuid4()), arm='MIXED', ordinal=0)
        with d.observe():
            owner.observe()
        self.assertEqual(owner.evaluation.status.value, 'miss')
        return s, d, owner

    def failed_budget(self):
        root, path, s, d = self.pre('budget', column=1, store=b' ' * (e.MAX_BYTES + 1))
        try:
            with d.observe():
                s.run()
        except e.DiagnosticInvalid:
            pass  # Preserved old source raises; correction must contain it.
        return s, d

    def test_d1_diagnostic_fault_production_parity(self):
        control = e.trajectory(self.root / 'control', self.pair, observed=False)
        with patch.object(e, 'assess', side_effect=RuntimeError('diagnostic-only')):
            observed = e.trajectory(self.root / 'observed', self.pair, observed=True)
        self.assertTrue(control['valid'] and observed['valid'])
        self.assertEqual(control['semantic'], observed['semantic'])
        self.assertTrue(observed['results'])
        self.assertTrue(all(r.assessment_status == 'BLOCKED' and r.selection_state == 'UNKNOWN'
                            and not r.targets and not r.support for r in observed['results']))

    def test_d2_native_coordinator_exception_keeps_identity_and_state(self):
        rows = []
        for name, observed in (('control', False), ('observed', True)):
            root, path, s, d = self.pre(name, column=1, store=self.pair.store_bytes)
            failure = RuntimeError('native-execution')
            def native_failure(*args, **kw):
                raise failure
            try:
                with patch.object(s.components.coordinator, 'execute', native_failure):
                    if observed:
                        with d.observe():
                            s.run()
                    else:
                        s.run()
            except RuntimeError as caught:
                self.assertIs(caught, failure)
                self.assertIn('native_failure', [f.name for f in traceback.extract_tb(caught.__traceback__)])
            else:
                self.fail('native exception swallowed')
            report = s.stop_report()
            rows.append((report.heart_tick, report.world_tick, report.heart_state,
                         report.synchronization_blocked, dict(s.components.selector.id_gen._counters)))
            if observed:
                self.assertEqual(d.failure.failure_origin, 'native')
        self.assertEqual(rows[0], rows[1])

    def test_d3_fault_at_select_return_does_not_cancel_action(self):
        root, path, s, d = self.pre('selected', column=1, store=self.pair.store_bytes)
        seen = []
        def diagnostic_failure(x):
            self.assertTrue(x.selected)
            self.assertEqual(s.components.world.hidden_position, (0, 1))
            seen.append(x.selected[3])
            raise RuntimeError('diagnostic-at-select-return')
        with patch.object(e, 'assess', diagnostic_failure), d.observe():
            s.run()
        self.assertEqual(seen, ['1'])
        self.assertEqual(len(s.components.short_memory.snapshot()), 1)
        self.assertEqual(s.heart.tick, 2)
        self.assertFalse(s.stop_report().synchronization_blocked)
        self.assertEqual(d.terminal().failure_origin, 'diagnostic')
        self.assertFalse(d.terminal().targets)

    def test_l1_explicit_fresh_context_lineage_has_own_observation_ids(self):
        arm = self.live('valid')
        pre = arm['diagnostic'].inputs[0]
        post = self.post(arm)
        actual = arm['session'].records[-1].observation
        result = e.assess(post)
        self.assertTrue(result.integrity_verified)
        self.assertNotEqual(pre.scope[1], post.scope[1])
        self.assertEqual(post.scope[1], arm['session'].session_id)
        self.assertEqual(post.scope[2:5], (actual.window_id, tuple(f.frame_id for f in actual.frames), actual.end_tick))
        self.assertEqual(post.selection_scope, pre.scope)
        self.assertEqual(post.assessment_tick, arm['session'].heart.tick)
        self.assertEqual(dict(post.lineage)['pre_fingerprint'], e.input_digest(pre))
        self.assertEqual(result.support[0][3:6], (1, 2, 1))

    def test_l2_cross_arm_substitution_reproducer(self):
        a = self.live('arm-A')
        b = self.live('arm-B', (n.RIGHT, n.LEFT, n.RIGHT))
        pre_a, before = a['diagnostic'].inputs[0], a['diagnostic'].results[0]
        self.assertEqual(pre_a.store_fingerprint, b['diagnostic'].inputs[0].store_fingerprint)
        with self.assertRaises(ValueError):
            wrong = self.post(b, pre=pre_a)
            e.compare(pre_a, before, wrong, e.assess(wrong))
        self.assertEqual(e.assess(pre_a), before)

    def test_l3_mixed_detached_identity_is_blocked(self):
        arm = self.live('scope')
        post = self.post(arm)
        pre = arm['diagnostic'].inputs[0]
        mixed = replace(post, scope=(post.scope[0], post.scope[1], pre.scope[2], pre.scope[3], post.scope[4]))
        result = e.assess(mixed)
        self.assertFalse(result.integrity_verified)
        self.assertEqual(result.assessment_status, 'BLOCKED')
        self.assertFalse(result.support)

    def test_l4_independent_recovery_histories_cannot_be_merged(self):
        a, b = self.live('one'), self.live('three', (n.RIGHT, n.LEFT, n.RIGHT))
        pa, pb = self.post(a), self.post(b)
        wrong = replace(pa, evidence=pa.evidence + pb.evidence[:1], retained=pa.retained + pb.retained[:1])
        result = e.assess(wrong)
        self.assertFalse(result.integrity_verified)
        self.assertFalse(result.support)
        self.assertEqual([g[3] for g in e.assess(pa).support], [1])
        self.assertEqual(sorted(g[3] for g in e.assess(pb).support), [1, 2])

    def test_l5_nominal_r3_create_and_r4_remain_genuine(self):
        arm = e.recovery_case(self.root / 'nominal', self.snapshot, commands=(n.RIGHT, n.LEFT, n.RIGHT))
        self.assertEqual((arm['physical'], sorted(arm['supports'])), (3, [1, 2]))
        self.assertEqual((arm['create'], arm['readback'], arm['record']), ('created', 'confirmed_persisted', '3'))
        self.assertTrue(arm['post'].integrity_verified)
        self.assertEqual(arm['after_input'].selected[3], '3')
        self.assertAlmostEqual(arm['after_input'].selected[5], .775)
        self.assertEqual(arm['actual'][0][5][2], (-1., 1., 0.))

    def test_lineage_is_required_not_inferred_from_equal_bytes(self):
        arm = self.live('no-implicit-proof')
        with self.assertRaisesRegex(ValueError, 'recovery_lineage_required'):
            e.post_observation(arm['diagnostic'].inputs[0], arm['session'], arm['acquisition'])

    def test_lineage_rejects_wrong_parent_and_consumed_binding_recreation(self):
        arm = self.live('binding')
        pre = arm['diagnostic'].inputs[0]
        with self.assertRaises(ValueError):
            self.post(arm, replace(pre, identity='different-assessment'))
        with self.assertRaisesRegex(ValueError, 'lineage_before_execution_required'):
            e.bind_recovery(pre, arm['terminal'], arm['session'])
        post = self.post(arm)
        tampered = replace(post, parent_input_fingerprint='0' * 64)
        self.assertEqual(e.assess(tampered).assessment_status, 'BLOCKED')

    def test_t1_future_retained_pre_reproducer_correct_session(self):
        s, d, owner = self.ordinary_miss()
        pre = d.inputs[0]
        row = e.transition_row(s.components.short_memory.snapshot()[0], s.session_id)
        self.assertEqual(row[8], pre.scope[1])
        self.assertEqual((pre.scope[4], row[6][1]), (0, 1))
        result = e.assess(replace(pre, retained=(row,)))
        self.assertEqual(result.assessment_status, 'BLOCKED')
        self.assertFalse(result.sources or result.support or result.targets)

    def test_t2_future_genuine_miss_never_becomes_fact(self):
        s, d, owner = self.ordinary_miss()
        post = e.terminal_snapshot(d.inputs[0], s, owner)
        # Detached negative timestamps only; actual world outcome is untouched.
        changes = {'assessment_tick': 0} if hasattr(post, 'assessment_tick') else {'scope': (*post.scope[:4], 0)}
        result = e.assess(replace(post, **changes))
        self.assertNotIn('prediction_observation_disagreement', codes(result))
        self.assertEqual(result.assessment_status, 'BLOCKED')

    def test_t3_genuine_historical_retained_pre_is_preserved(self):
        root, path, s, d = self.pre('historical', store=self.pair.store_bytes)
        s.ingress = None  # Declared two-action ordinary experiment, no pause injection.
        with d.observe():
            s.run()
        self.assertEqual(len(d.inputs), 2)
        pre, result = d.inputs[1], d.results[1]
        self.assertEqual(pre.assessment_tick, 1)
        self.assertEqual(len(pre.retained), 1)
        self.assertEqual(pre.retained[0][6], (0, 1))
        self.assertTrue(result.integrity_verified)

    def test_t4_malformed_retained_scope_order_and_frame_are_blocked(self):
        arm = self.live('temporal', (n.RIGHT, n.LEFT, n.RIGHT))
        post = self.post(arm)
        row = post.retained[0]
        changes = [(*row[:-1], 'wrong-session'),
                   (*row[:6], (1, 1), *row[7:]),
                   (*row[:7], (row[7][0], 'wrong-action-frame', *row[7][2:]), row[8]),
                   ('00000000-0000-4000-8000-000000000000', *row[1:])]
        for bad in changes:
            with self.subTest(bad=bad[0]):
                x = replace(post, retained=(bad, *post.retained[1:]), evidence=(bad, *post.evidence[1:]))
                result = e.assess(x)
                self.assertFalse(result.integrity_verified)
                self.assertFalse(result.support)
        result = e.assess(replace(post, retained=(post.retained[1], post.retained[0], post.retained[2])))
        self.assertFalse(result.integrity_verified)

    def test_t5_genuine_post_disagreement_uses_actual_observation_time(self):
        s, d, owner = self.ordinary_miss()
        post = e.terminal_snapshot(d.inputs[0], s, owner)
        result = e.assess(post)
        self.assertTrue(result.integrity_verified)
        self.assertIn('prediction_observation_disagreement', codes(result))
        self.assertEqual(post.scope[4], 1)
        self.assertGreaterEqual(post.assessment_tick, post.retained[0][6][1])

    def test_g1_empty_execution_guard_reproducer(self):
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        from clc.runtime.memory_mutation_policy import policy_for_profile
        root, path, s, d = self.pre('no-execution')
        with d.observe():
            s.run()
        self.assertFalse(any(r.execution is not None for r in s.records))
        writer = NFPExpSMCreateWriter(path, policy_for_profile('mutating_memory', memory_root=root,
                                                              memory_is_temporary=True))
        a = BoundedNativeAcquisition(s, isolated_root=root, writer=writer)
        a.seal()
        post = e.post_observation(d.inputs[0], s, a)
        self.assertEqual(dict(post.constraints)['guard'], 'unknown')
        self.assertEqual(dict(e.terminal_snapshot(d.inputs[0], s).constraints)['guard'], 'unknown')

    def test_g2_verified_action_guard_is_passed(self):
        arm = self.live('guard-passed')
        self.assertEqual(dict(self.post(arm).constraints)['guard'], 'passed')
        self.assertEqual(arm['session'].physical_calls, 1)

    def test_g3_explicit_native_guard_denial_is_denied(self):
        root, path, s, d = self.pre('guard-denied', column=1, store=self.pair.store_bytes, mode='passive')
        with d.observe():
            s.run()
        post = e.terminal_snapshot(d.inputs[0], s)
        self.assertEqual(dict(post.constraints)['guard'], 'denied')
        self.assertFalse(s.components.short_memory.snapshot())

    def test_g4_unavailable_or_not_reached_guard_is_unknown(self):
        from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionResult, NFPRememberedActionExecutionStatus
        # Negative status controls: a pre-guard rejection is not a guard denial.
        self.assertEqual(e.guard_status(()), 'unknown')
        self.assertEqual(e.guard_status((NFPRememberedActionExecutionResult(
            NFPRememberedActionExecutionStatus.ACTUATOR_INCOMPATIBLE),)), 'unknown')
        self.assertEqual(e.guard_status((NFPRememberedActionExecutionResult(
            NFPRememberedActionExecutionStatus.ACTUATOR_INCOMPATIBLE, guard_passed=True),)), 'unknown')
        self.assertEqual(e.guard_status((None,)), 'unknown')
        # Bare status text cannot prove pass when no actual guard result exists.
        result = e.assess(constraints(self.mixed['inputs'][-1], guard='passed'))
        self.assertEqual(result.assessment_status, 'BLOCKED')
        self.assertEqual(result.reason, 'guard_evidence_unavailable')

    def test_f1_first_failure_reproducer_and_terminal_identity(self):
        s, d = self.failed_budget()
        first = d.failure
        self.assertEqual(first.reason, 'snapshot_byte_budget')
        self.assertIs(d.terminal(), first)
        self.assertEqual(d.terminal().reason, 'snapshot_byte_budget')

    def test_f2_secondary_native_and_post_failures_do_not_replace_first(self):
        s, d = self.failed_budget()
        first = d.failure
        secondary = RuntimeError('secondary-native')
        with self.assertRaises(RuntimeError) as caught:
            with d.observe():
                raise secondary
        self.assertIs(caught.exception, secondary)
        self.assertIs(d.failure, first)
        self.assertEqual(d.native_failure.failure_origin, 'native')
        with patch.object(e, 'post_observation', side_effect=AssertionError('must not retry diagnostics')):
            self.assertIs(d.assess_post(None, None), first)
        self.assertIs(d.terminal(), first)

    def test_f3_repeated_terminal_is_idempotent_without_reads_or_ids(self):
        s, d = self.failed_budget()
        before = dict(s.components.selector.id_gen._counters)
        with patch.object(e, 'bounded_read', side_effect=AssertionError('retry')):
            for _ in range(10):
                self.assertIs(d.terminal(), d.failure)
        self.assertEqual(dict(s.components.selector.id_gen._counters), before)

    def test_f4_native_retriever_exception_not_misclassified(self):
        root, path, s, d = self.pre('native-retrieval', store=self.pair.store_bytes)
        failure = RuntimeError('native-retrieval-failure')
        with self.assertRaises(RuntimeError) as caught:
            with patch.object(s.components.retriever, 'retrieve', side_effect=failure), d.observe():
                s.run()
        self.assertIs(caught.exception, failure)
        self.assertEqual(d.failure.failure_origin, 'native')
        self.assertEqual(d.failure.reason, 'native_exception')

    def test_f5_fault_report_retains_neither_exception_nor_world(self):
        root, path, s, d = self.pre('gc-fault', column=1, store=self.pair.store_bytes)
        refs = []
        class Payload:
            pass
        def fail(x):
            failure = RuntimeError('diagnostic')
            failure.payload = Payload()
            refs.append(weakref.ref(failure.payload))
            raise failure
        with patch.object(e, 'assess', fail), d.observe():
            s.run()
        world, session = weakref.ref(s.components.world), weakref.ref(s)
        del s
        gc.collect()
        self.assertIsNone(refs[0]())
        self.assertIsNone(world())
        self.assertIsNone(session())
        for f in fields(d.failure):
            e.scalars(getattr(d.failure, f.name))

    def test_failure_report_construction_fault_is_contained(self):
        root, path, s, d = self.pre('formatting', column=1, store=self.pair.store_bytes)
        with patch.object(e, 'Assessment', side_effect=RuntimeError('formatting-failure')), d.observe():
            s.run()
        self.assertEqual(s.heart.tick, 2)
        self.assertEqual(len(s.components.short_memory.snapshot()), 1)
        self.assertEqual(d.failure.assessment_status, 'BLOCKED')
        self.assertFalse(d.failure.targets or d.failure.support)

    def test_lineage_receipt_does_not_retain_live_graph(self):
        arm = self.live('gc-lineage')
        link = arm['link']
        post, result = self.post(arm), e.assess(self.post(arm))
        session, world = weakref.ref(arm['session']), weakref.ref(arm['session'].components.world)
        del arm
        gc.collect()
        self.assertIsNone(session())
        self.assertIsNone(world())
        self.assertIsNone(link._session())
        self.assertTrue(result.integrity_verified)
        e.scalars(post.lineage)

    def test_blocked_diagnostics_do_not_issue_external_authority(self):
        from scenarios import bounded_epistemic_recovery as r
        root, path, terminal, d = self.pre('independent-authority')
        records = tuple(n.authoritative_record(path, sid)[0] for sid in ('1', '2'))
        owner = n.NativeShadowEpisode(terminal, root=root, acquired_records=records, column=0,
                       experiment=str(n.uuid4()), arm='MIXED', ordinal=4)
        with patch.object(e, 'assess', side_effect=RuntimeError('diagnostic-only')), d.observe():
            owner.observe()
        self.assertEqual(d.terminal().assessment_status, 'BLOCKED')
        # Separate explicit trusted authority, never reachable through d.failure.
        trigger = r.detect(terminal, owner, 'external-only')
        authority = r.ExperimentalAuthority()
        permit = authority.issue(trigger, owner='external-only', commands=(n.RIGHT,), opt_in=True)
        session = r.recovery_session(root, path, authority, trigger, permit, owner='external-only')
        session.run()
        self.assertEqual(session.physical_calls, 1)
        self.assertIs(d.terminal(), d.failure)
        self.assertFalse(d.failure.targets)

class GuardClockTests(unittest.TestCase):
    """RND-029/F: exact native decision binding and independent session clocks."""
    pre = CorrectionTests.pre
    live = CorrectionTests.live
    post = CorrectionTests.post
    ordinary_miss = CorrectionTests.ordinary_miss

    @classmethod
    def setUpClass(cls):
        cls.memory = inventory()
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd029f-base-')
        root = Path(cls.temp.name)
        cls.pair = n.acquire_pair(root / 'acquire')
        cls.mixed = e.trajectory(root / 'mixed', cls.pair, observed=True)
        cls.snapshot = cls.mixed['store_bytes']

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
        if inventory() != cls.memory:
            raise AssertionError('Production Memory changed')

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='rnd029f-case-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def empty_post(self, name='empty'):
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        from clc.runtime.memory_mutation_policy import policy_for_profile
        root, path, s, d = self.pre(name)
        with d.observe():
            s.run()
        writer = NFPExpSMCreateWriter(path, policy_for_profile('mutating_memory', memory_root=root,
                                                              memory_is_temporary=True))
        a = BoundedNativeAcquisition(s, isolated_root=root, writer=writer)
        a.seal()
        return s, d, a, writer, e.post_observation(d.inputs[0], s, a)

    def offset_session(self, name, start, *, blob=None, column=0, pulses=2, pause=True):
        from clc.runtime.native_bounded_delivery import NativeDeliverySession, Control
        root, path, template, unused = self.pre(name, column=column, store=blob)
        c = template.components
        # Native idle advancement and initial_tick, not relabelled observations.
        for tick in range(start):
            c.world.advance_idle(expected_tick=tick)
        def ingress(tick, delivery):
            if pause and tick == start + pulses - 1:
                delivery.accept(Control.PAUSE, source_id='rnd029f-offset', stream_id='control')
        s = NativeDeliverySession(c, max_ticks=pulses, initial_tick=start, ingress=ingress)
        d = e.DiagnosticOwner(s, experiment=name, probes=e.DEFAULT_PROBES)
        return root, path, s, d

    def offset_recovery(self, name, start, commands=(n.RIGHT,)):
        from types import SimpleNamespace
        from scenarios import bounded_epistemic_recovery as r
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        from clc.runtime.memory_mutation_policy import policy_for_profile
        root, path, terminal, d = self.offset_session(name, start)
        with d.observe():
            terminal.run()
        pre = d.inputs[0]
        self.assertEqual(d.results[0].selection_state, 'LOW_ELIGIBILITY')
        self.assertTrue(d.results[0].integrity_verified)
        records = {sid: n.authoritative_record(path, sid)[0] for sid in ('1', '2')}
        # Factual trusted adapter for the detector's existing owner interface.
        # Every field derives from actual native returns; no selected result,
        # observed value, transition or physical outcome is fabricated.
        owner = SimpleNamespace(_session=weakref.ref(terminal), state='no_selection',
            retrieval_status=pre.retrieval[0], candidate_count=len(pre.retrieval[2]),
            candidate_chain='valid', activation_chain='valid', reason='no_eligible_selection',
            terminal_category='no_eligible_selection', stop_stage='selection', selected_source=None,
            physical_calls=sum(row.execution is not None for row in terminal.records), _records=records)
        trigger = r.detect(terminal, owner, name)
        authority = r.ExperimentalAuthority()
        permit = authority.issue(trigger, owner=name, commands=commands, opt_in=True)
        s = r.recovery_session(root, path, authority, trigger, permit, owner=name)
        link = e.bind_recovery(pre, terminal, s)
        s.run()
        writer = NFPExpSMCreateWriter(path, policy_for_profile('mutating_memory', memory_root=root,
                                                              memory_is_temporary=True))
        a = BoundedNativeAcquisition(s, isolated_root=root, writer=writer)
        for t in s.components.short_memory.snapshot():
            self.assertEqual(a.admit(t).status, 'admitted')
        a.seal()
        return dict(root=root, path=path, terminal=terminal, diagnostic=d, session=s, acquisition=a,
                    writer=writer, link=link)

    def assert_guard_rejected(self, x):
        q = e.assess(x)
        self.assertFalse(q.integrity_verified)
        self.assertEqual(q.assessment_status, 'BLOCKED')
        self.assertNotEqual(dict(q.constraints)['guard'], 'passed')
        self.assertFalse(q.support or q.targets)
        return q

    def test_f_guard_relabel_no_execution_reproducer(self):
        b = self.live('guard-source')
        pb = self.post(b)
        s, d, a, writer, zero = self.empty_post()
        self.assertEqual(sum(row.execution is not None for row in s.records), 0)
        foreign = (s.session_id, *pb.guard_results[0][1:])
        bad = constraints(replace(zero, guard_results=(foreign,)), guard='passed')
        # Full assessor boundary; old source accepted this as integrity-verified.
        self.assert_guard_rejected(bad)

    def test_f_guard_completed_binding_is_exact(self):
        arm = self.live('completed')
        post = self.post(arm)
        q = e.assess(post)
        self.assertTrue(q.integrity_verified)
        self.assertEqual(dict(q.constraints)['guard'], 'passed')
        decision, = post.decisions
        actual = arm['session'].records[0].execution
        self.assertEqual(decision[:4], (arm['session'].session_id, actual.execution_occurrence_id,
                                       actual.action_frame.frame_id, actual.action_frame.active_tick))
        self.assertEqual(decision[4], actual.before_context_at_T.window_id)
        self.assertEqual(decision[7], e.action(actual.action_frame))
        self.assertEqual(decision[8], actual.status.value)
        self.assertEqual(decision[14][2], 1)
        self.assertEqual(q.decisions, post.decisions)

    def test_f_guard_wrong_occurrence_rejected(self):
        arm = self.live('occurrence')
        post = self.post(arm)
        row = post.guard_results[0]
        bad = (row[0], str(n.uuid4()), *row[2:])
        self.assertEqual(self.assert_guard_rejected(replace(post, guard_results=(bad,))).reason,
                         'guard_decision_binding')

    def test_f_guard_frame_action_and_context_substitutions_rejected(self):
        arm = self.live('frame', (n.RIGHT, n.LEFT, n.RIGHT))
        post = self.post(arm)
        row = post.guard_results[0]
        bad = (*row[:2], post.guard_results[1][2], *row[3:])
        self.assert_guard_rejected(replace(post, guard_results=(bad, *post.guard_results[1:])))
        d = post.decisions[0]
        variants = [(*d[:5], ('wrong-sensory-frame',), *d[6:]),
                    (*d[:6], e.CENTER_CONTEXT, *d[7:]),
                    (*d[:7], e.LEFT_ACTION, *d[8:]),
                    (*d[:13], (*d[13][:2], 'wrong-permit', *d[13][3:]), d[14])]
        for decision in variants:
            with self.subTest(kind=decision[7]):
                self.assert_guard_rejected(replace(post, decisions=(decision, *post.decisions[1:])))

    def test_f_guard_execution_status_cannot_be_upgraded(self):
        arm = self.live('status')
        post = self.post(arm)
        row = post.guard_results[0]
        self.assertEqual(row[4], 'action_executed_observation_pending')
        bad = (*row[:4], 'executed_and_observed', row[5])
        self.assert_guard_rejected(replace(post, guard_results=(bad,)))
        decision = (*post.decisions[0][:8], 'world_execution_failed', *post.decisions[0][9:])
        self.assert_guard_rejected(replace(post, decisions=(decision,), guard_results=((*row[:4], 'world_execution_failed', row[5]),)))

    def test_f_guard_denial_has_issued_action_not_fake_completion(self):
        root, path, s, d = self.pre('denied', column=1, store=self.pair.store_bytes, mode='passive')
        with d.observe():
            s.run()
        post = e.terminal_snapshot(d.inputs[0], s)
        q = e.assess(post)
        self.assertTrue(q.integrity_verified)
        self.assertEqual(dict(q.constraints)['guard'], 'denied')
        decision, = post.decisions
        self.assertEqual(decision[8:10], ('guard_denied', False))
        self.assertTrue(decision[1] and decision[2] and decision[4] and decision[7])
        self.assertEqual((decision[10], decision[11], decision[14]), ((), (), ()))
        self.assertFalse(post.retained or post.execution_bindings)

    def test_f_guard_pending_is_not_completed(self):
        root, path, s, d = self.offset_session('pending', 0, blob=self.pair.store_bytes,
                                             column=1, pulses=1, pause=False)
        with d.observe():
            s.run()
        post = e.terminal_snapshot(d.inputs[0], s)
        q = e.assess(post)
        self.assertTrue(q.integrity_verified)
        self.assertEqual(q.assessment_status, 'BLOCKED')
        self.assertEqual(dict(q.constraints)['pending'], 'unresolved')
        self.assertEqual(dict(q.constraints)['guard'], 'passed')
        decision, = post.decisions
        self.assertEqual(decision[8], 'action_executed_observation_pending')
        self.assertTrue(decision[10] and decision[11])
        self.assertFalse(decision[14] or post.retained or post.execution_bindings)
        # No invented actual T+1 or completed status to substantiate the guard.
        upgraded = (*decision[:8], 'executed_and_observed', *decision[9:])
        row = post.guard_results[0]
        bad = replace(post, decisions=(upgraded,), guard_results=((*row[:4], 'executed_and_observed', row[5]),))
        self.assert_guard_rejected(bad)

    def test_f_uncertain_apply_retains_guard_fact_without_completion(self):
        root, path, s, d = self.pre('uncertain', column=1, store=self.pair.store_bytes)
        original = s.components.world.apply_actuator_signal
        def uncertain(signal):
            original(signal)
            raise RuntimeError('after actual native apply')
        with patch.object(s.components.world, 'apply_actuator_signal', uncertain), d.observe():
            s.run()
        post = e.terminal_snapshot(d.inputs[0], s)
        q = e.assess(post)
        self.assertTrue(q.integrity_verified)
        self.assertEqual(q.assessment_status, 'BLOCKED')
        self.assertEqual(dict(q.constraints)['execution'], 'uncertain')
        self.assertEqual(post.decisions[0][8], 'world_execution_failed')
        self.assertFalse(post.decisions[0][14] or post.retained)

    def test_f_zero_guard_decisions_stay_unknown(self):
        s, d, a, writer, post = self.empty_post()
        self.assertFalse(post.decisions or post.guard_results or post.execution_bindings)
        q = e.assess(post)
        self.assertTrue(q.integrity_verified)
        self.assertEqual(dict(q.constraints)['guard'], 'unknown')

    def test_f_historical_guard_is_scoped_to_its_own_occurrence(self):
        root, path, s, d = self.offset_session('historical-guard', 0, blob=self.pair.store_bytes, pause=False)
        with d.observe():
            s.run()
        pre, q = d.inputs[1], d.results[1]
        self.assertTrue(q.integrity_verified)
        self.assertEqual(pre.decisions[0][1], pre.retained[0][0])
        self.assertEqual(pre.guard_results[0][1], pre.decisions[0][1])
        self.assertEqual(pre.decisions[0][14][2], 1)
        # The previous actual pass does not claim approval for the next action.
        self.assertEqual(dict(q.constraints)['guard'], 'unknown')

    def test_f_independent_clocks_10_0_reproducer(self):
        arm = self.offset_recovery('clock-10', 10)
        pre = arm['diagnostic'].inputs[0]
        before = e.input_digest(pre)
        post = self.post(arm)
        q = e.assess(post)
        self.assertEqual((pre.scope[4], post.scope[4], post.assessment_tick), (10, 1, 2))
        self.assertEqual(arm['session'].records[0].tick, 0)
        # Old source rejects this genuine, correctly authorized T+1 as future.
        self.assertTrue(q.integrity_verified, q.reason)
        self.assertEqual(q.support[0][3:6], (1, 2, 1))
        self.assertNotEqual(q.reason, 'observation_after_cutoff')
        self.assertEqual(post.selection_cutoff, 10)
        self.assertEqual(dict(post.lineage)['pre_cutoff'], 10)
        self.assertEqual(e.input_digest(pre), before)

    def test_f_same_session_future_stays_rejected(self):
        s, d, owner = self.ordinary_miss()
        pre = d.inputs[0]
        row = e.transition_row(s.components.short_memory.snapshot()[0], s.session_id)
        q = e.assess(replace(pre, retained=(row,)))
        self.assertFalse(q.integrity_verified)
        self.assertFalse(q.sources or q.support or q.targets)

    def test_f_recovery_future_stays_rejected_with_valid_lineage(self):
        arm = self.offset_recovery('recovery-future', 10, (n.RIGHT, n.LEFT, n.RIGHT))
        post = self.post(arm)
        self.assertTrue(e.assess(post).integrity_verified)
        self.assertEqual(post.retained[-1][6][1], 3)
        q = e.assess(replace(post, assessment_tick=2))
        self.assertFalse(q.integrity_verified)
        self.assertFalse(q.support)
        self.assertEqual(post.selection_cutoff, 10)

    def test_f_cross_arm_rejected_independently_of_clock_offsets(self):
        a = self.offset_recovery('clock-A', 10)
        b = self.offset_recovery('clock-B', 25)
        with self.assertRaisesRegex(ValueError, 'recovery_lineage_mismatch'):
            self.post(b, a['diagnostic'].inputs[0])
        self.assertTrue(e.assess(self.post(a)).integrity_verified)
        self.assertTrue(e.assess(self.post(b)).integrity_verified)

    def test_f_valid_historical_pre_with_nonzero_origin(self):
        root, path, s, d = self.offset_session('historical-10', 10, blob=self.pair.store_bytes, pause=False)
        with d.observe():
            s.run()
        self.assertEqual(len(d.inputs), 2)
        pre, q = d.inputs[1], d.results[1]
        self.assertEqual((pre.assessment_tick, pre.selection_cutoff), (11, 11))
        self.assertEqual(pre.retained[0][6], (10, 11))
        self.assertTrue(q.integrity_verified)

    def test_f_offset_configurations_have_equivalent_semantic_findings(self):
        rows = []
        for start in (0, 10, 25):
            arm = self.offset_recovery('origin-' + str(start), start)
            q = e.assess(self.post(arm))
            self.assertTrue(q.integrity_verified)
            rows.append((q.selection_state, q.information_assessment,
                         tuple(g[:6] for g in q.support), tuple((f[0], f[1], f[2]) for f in q.findings)))
        self.assertEqual(rows[0], rows[1])
        self.assertEqual(rows[1], rows[2])

    def test_f_parent_and_post_scopes_keep_real_identities(self):
        arm = self.offset_recovery('identity-10', 10)
        pre, post = arm['diagnostic'].inputs[0], self.post(arm)
        self.assertEqual(post.selection_scope, pre.scope)
        self.assertEqual(post.selection_observation, pre.selection_observation)
        self.assertNotEqual(post.scope[1], pre.scope[1])
        latest = arm['session'].records[-1].observation
        self.assertEqual(post.scope[2:5], (latest.window_id, tuple(f.frame_id for f in latest.frames), latest.end_tick))
        self.assertEqual(post.selection_scope[4], 10)
        self.assertEqual(post.scope[4], 1)
        self.assertTrue(e.assess(post).integrity_verified)

    def test_f_offset_miss_is_fact_only_after_its_own_observation(self):
        from clc.expsm.nfp_native_feedback import NFPFeedbackEvaluator, NFPFeedbackEvaluationConfig
        root, path, s, d = self.offset_session('miss-10', 10, blob=self.pair.store_bytes)
        with d.observe():
            s.run()
        transition, = s.components.short_memory.snapshot()
        ev = NFPFeedbackEvaluator.evaluate(s.records[0].execution, transition, NFPFeedbackEvaluationConfig(.75)).evidence
        self.assertEqual(ev.classification.value, 'miss')
        post = e.terminal_snapshot(d.inputs[0], s)
        disagreement = (ev.source_experience_id, ev.execution_occurrence_id, transition.transition_id,
                        e.effect(ev.predicted_effect), e.effect(ev.actual_effect), ev.agreement_threshold, ev.effect_similarity)
        post = replace(post, disagreements=(disagreement,))
        q = e.assess(post)
        self.assertTrue(q.integrity_verified)
        self.assertIn('prediction_observation_disagreement', codes(q))
        self.assertEqual(transition.observation_tick, 11)
        earlier = e.assess(replace(post, assessment_tick=10))
        self.assertFalse(earlier.integrity_verified)
        self.assertNotIn('prediction_observation_disagreement', codes(earlier))

    def test_f_cutoff_lineage_cannot_be_relabelled(self):
        arm = self.offset_recovery('cutoff-10', 10)
        post = self.post(arm)
        q = e.assess(replace(post, selection_cutoff=0))
        self.assertFalse(q.integrity_verified)
        self.assertFalse(q.support)
        altered = tuple((key, 99 if key == 'pre_cutoff' else value) for key, value in post.lineage)
        q = e.assess(replace(post, lineage=altered))
        self.assertFalse(q.integrity_verified)

    def test_f_failure_latch_blocks_later_guard_reprocessing(self):
        root, path, s, d = self.pre('latched', column=1, store=self.pair.store_bytes)
        with patch.object(e, 'assess', side_effect=RuntimeError('diagnostic')), d.observe():
            s.run()
        first = d.terminal()
        with patch.object(e, 'post_observation', side_effect=AssertionError('must not process foreign guard')):
            self.assertIs(d.assess_post(None, None), first)
        self.assertIs(d.terminal(), first)
        self.assertEqual(len(s.components.short_memory.snapshot()), 1)

    def test_f_decision_snapshot_is_detached_bounded_and_has_no_authority(self):
        arm = self.live('bounded')
        post = self.post(arm)
        for row in post.decisions:
            e.scalars(row)
        with self.assertRaisesRegex(ValueError, 'observation_budget'):
            replace(post, decisions=post.decisions * 9)
        from clc.core.ids import IdGenerator
        from scenarios.bounded_epistemic_recovery import ExperimentalAuthority
        with patch.object(IdGenerator, 'next', side_effect=AssertionError('ID')), patch.object(ExperimentalAuthority, 'issue', side_effect=AssertionError('permit')):
            self.assertTrue(e.assess(post).integrity_verified)


if __name__ == '__main__':
    unittest.main(verbosity=2)
