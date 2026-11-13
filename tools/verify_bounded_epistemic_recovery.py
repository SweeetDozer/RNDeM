"""RND-028 permanent authority and genuine integration controls; fixtures /tmp only."""
from dataclasses import replace
import copy
import gc
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import weakref

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenarios import bounded_epistemic_recovery as r
from scenarios import native_feedback_shadow_evaluation as n


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd028-base-')
        root = Path(cls.temp.name)
        cls.pair = n.acquire_pair(root / 'acquire')
        cls.baseline = n.trajectory(root / 'baseline', cls.pair, arm='MIXED', observed=False)
        cls.snapshot = (root / 'baseline/competition.json').read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='rnd028-case-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'store.json'
        self.path.write_bytes(self.snapshot)
        self.session = n.make_episode(self.root, self.path, column=0)
        records = tuple(n.authoritative_record(self.path, x)[0] for x in ('1', '2'))
        self.owner = n.NativeShadowEpisode(self.session, root=self.root, acquired_records=records,
            column=0, experiment=str(r.uuid4()), arm='MIXED', ordinal=4)
        self.owner.observe()
        self.trigger = r.detect(self.session, self.owner, 'owner')
        self.authority = r.ExperimentalAuthority()

    def permit(self, commands=(r.RIGHT,)):
        return self.authority.issue(self.trigger, owner='owner', commands=commands, opt_in=True)

    def reserve(self, permit, **changes):
        args = dict(owner='owner', trigger=self.trigger, store=self.trigger.store,
                    config=self.trigger.config, context=self.trigger.context)
        args.update(changes)
        return self.authority.reserve(permit, **args)

    def test_exact_natural_trigger(self):
        self.assertEqual((self.baseline['occurrences'], self.baseline['terminal']), (4, 'no_selection'))
        self.assertEqual([x['outcome'] for x in self.baseline['rows']], ['hit', 'miss', 'miss', 'hit', None])
        self.assertEqual(self.trigger.context, ((1, 3), ((1., 0., 0.),)))
        self.assertEqual(len(self.trigger.sources), 2)

    def test_default_disabled(self):
        with self.assertRaisesRegex(ValueError, 'authorization_denied'):
            self.authority.issue(self.trigger, owner='owner', commands=(r.RIGHT,))

    def test_reservation_single_use(self):
        p = self.permit()
        self.assertIs(self.reserve(p), p)
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            self.reserve(p)

    def test_copied_permit_not_authority(self):
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            self.reserve(replace(self.permit()))

    def test_restarted_authority_rejects(self):
        p = self.permit()
        self.authority = r.ExperimentalAuthority()
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            self.reserve(p)

    def test_trigger_cannot_receive_second_permit(self):
        self.permit()
        with self.assertRaisesRegex(ValueError, 'trigger_consumed'):
            self.permit()

    def test_expired_burned(self):
        p = self.permit()
        with patch.object(r.time, 'monotonic', return_value=p.expires + 1):
            with self.assertRaisesRegex(ValueError, 'permit_expired'):
                self.reserve(p)
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            self.reserve(p)

    def test_stale_bindings_burned(self):
        for key in ('store', 'config', 'context', 'owner', 'trigger'):
            self.authority = r.ExperimentalAuthority()
            p = self.permit()
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.reserve(p, **{key: 'changed'})
            with self.assertRaisesRegex(ValueError, 'permit_replay'):
                self.reserve(p)

    def test_forbidden_trigger_categories(self):
        for field, value in [('retrieval_status', 'store_invalid'), ('candidate_chain', 'invalid'),
                             ('activation_chain', 'invalid'), ('state', 'guard_denied'),
                             ('reason', 'policy_denied'), ('physical_calls', 1)]:
            previous = getattr(self.owner, field)
            setattr(self.owner, field, value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                r.detect(self.session, self.owner, 'owner')
            setattr(self.owner, field, previous)

    def recover(self, commands=(r.RIGHT,), **options):
        return r.recovery_session(self.root, self.path, self.authority, self.trigger,
                                  self.permit(commands), **options)

    def test_one_action_level_one(self):
        s = self.recover()
        s.run()
        self.assertEqual((s.state, s.physical_calls, s.observed), ('budget_complete', 1, 1))
        t, = s.components.short_memory.snapshot()
        x = s.records[0].execution
        self.assertIs(x.exploratory_intent, s.exploration.diagnostics[0].intent)
        self.assertIsNone(x.source_experience_id)
        self.assertIsNone(x.target_core)
        self.assertEqual(t.after_sensory_window.frames[0].values, (0., 1., 0.))
        self.assertEqual(t.execution_occurrence_id, x.execution_occurrence_id)
        self.assertEqual((t.action_tick, t.observation_tick), (0, 1))
        a, writer = r.acquire(s, self.root, self.path)
        self.assertIsNone(a.request)
        self.assertFalse(a.attempted)
        self.assertEqual(self.path.read_bytes(), self.snapshot)

    def test_three_actions_acquisition_and_restored_selection(self):
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        s.run()
        self.assertEqual((s.physical_calls, s.observed), (3, 3))
        self.assertEqual(len({t.execution_occurrence_id for t in s.components.short_memory.snapshot()}), 3)
        a, writer = r.acquire(s, self.root, self.path)
        self.assertEqual(sorted(c.support_count for c in a.candidates), [1, 2])
        self.assertEqual((a.create_result.record_id, a.readback.status.value), ('3', 'confirmed_persisted'))
        self.assertTrue(all(e.exploratory_provenance for e in a.envelopes))
        ordinary, traces = r.reevaluate(self.root, self.path)
        selected = traces['selection'][1]
        self.assertEqual(selected.source_experience_id, '3')
        self.assertAlmostEqual(selected.activation, .775)
        self.assertEqual(len(traces['retrieval'][1].candidates), 3)
        self.assertIsNone(ordinary.exploration)
        self.assertEqual(len(ordinary.components.short_memory.snapshot()), 1)

    def test_missing_permit_no_action(self):
        s = r.recovery_session(self.root, self.path, self.authority, self.trigger, None)
        with self.assertRaisesRegex(ValueError, 'permit_missing'):
            s.run()
        self.assertEqual(s.physical_calls, 0)
        self.assertEqual(self.path.read_bytes(), self.snapshot)

    def test_guard_denial_no_fallback_and_consumes_admission(self):
        s = self.recover(mode='idle')
        with self.assertRaisesRegex(ValueError, 'execution_denied_or_uncertain'):
            s.run()
        self.assertEqual(s.physical_calls, 0)
        self.assertTrue(s.exploration.diagnostics[0].admitted)
        self.assertTrue(s.exploration.diagnostics[0].denied)
        s.run()
        self.assertEqual(s.physical_calls, 0)

    def test_missing_t_plus_one_stops_no_retry(self):
        s = self.recover(sample_enabled=lambda tick: tick == 0)
        with self.assertRaisesRegex(ValueError, 'missing_actual_observation'):
            s.run()
        self.assertEqual((s.physical_calls, s.observed), (1, 0))
        self.assertTrue(s.stop_report().unresolved_occurrences)
        s.run()
        self.assertEqual(s.physical_calls, 1)

    def test_unknown_apply_preserves_exception_and_burns_permit(self):
        s = self.recover()
        original = s.components.world.apply_actuator_signal
        error = KeyboardInterrupt('x' * 10000)
        def fail(signal):
            original(signal)
            raise error
        s.components.world.apply_actuator_signal = fail
        try:
            s.run()
        except KeyboardInterrupt as caught:
            self.assertIs(caught, error)
            names = []
            tb = caught.__traceback__
            while tb:
                names.append(tb.tb_frame.f_code.co_name)
                tb = tb.tb_next
            self.assertIn('fail', names)
        else:
            self.fail('expected original error')
        self.assertEqual(s.state, 'stopped')
        self.assertLess(len(s.diagnostic), 100)
        self.assertEqual(s.physical_calls, 1)
        s.run()
        self.assertEqual(s.physical_calls, 1)

    def test_session_recreation_cannot_reuse_permit(self):
        p = self.permit()
        a = r.recovery_session(self.root, self.path, self.authority, self.trigger, p)
        a.run()
        b = r.recovery_session(self.root, self.path, self.authority, self.trigger, p)
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            b.run()
        self.assertEqual(b.physical_calls, 0)

    def test_stale_store_zero_apply(self):
        s = self.recover()
        self.path.write_bytes(self.snapshot + b' ')
        with self.assertRaisesRegex(ValueError, 'stale_state'):
            s.run()
        self.assertEqual(s.physical_calls, 0)

    def test_changed_selector_zero_apply(self):
        s = self.recover()
        s.components.selector.decision_threshold = .34
        with self.assertRaisesRegex(ValueError, 'stale_state'):
            s.run()
        self.assertEqual(s.physical_calls, 0)

    def test_stale_actual_context_zero_apply(self):
        s = self.recover()
        s.components.world._column = 2
        with self.assertRaisesRegex(ValueError, 'stale_context'):
            s.run()
        self.assertEqual(s.physical_calls, 0)

    def test_novelty_duplicate_and_conflict(self):
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        s.run()
        a, writer = r.acquire(s, self.root, self.path)
        fingerprint, _ = r.store_digest(self.path)
        with self.assertRaisesRegex(ValueError, 'semantic_duplicate'):
            r.novelty(self.path, a.request, fingerprint)
        conflict = replace(a.request, effect=replace(a.request.effect, delta_values=(0., 0., 0.)))
        with self.assertRaisesRegex(ValueError, 'semantic_conflict'):
            r.novelty(self.path, conflict, fingerprint)

    def test_policy_denied_create_terminal(self):
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        s.run()
        with self.assertRaisesRegex(ValueError, 'create_unconfirmed_no_retry'):
            r.acquire(s, self.root, self.path, profile='safe_demo')
        self.assertEqual(self.path.read_bytes(), self.snapshot)

    def test_readback_reconciliation_is_read_only(self):
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        s.run()
        def hook(stage):
            if stage == 'post_replace_readback':
                raise OSError('readback unavailable')
        a, writer = r.acquire(s, self.root, self.path, hook=hook)
        self.assertEqual(a.create_result.status.value, 'readback_failed')
        self.assertEqual(a.readback.status.value, 'confirmed_persisted')

    def test_no_selection_after_probe_without_acquisition(self):
        s = self.recover()
        s.run()
        ordinary, traces = r.reevaluate(self.root, self.path)
        self.assertIsNone(traces['selection'][1])
        self.assertNotIn('physical', traces)

    def test_session_world_gc(self):
        s = self.recover()
        s.run()
        ref, world = weakref.ref(s), weakref.ref(s.components.world)
        del s
        gc.collect()
        self.assertIsNone(ref())
        self.assertIsNone(world())

    def test_repeated_detection_same_trigger_identity(self):
        again = r.detect(self.session, self.owner, 'owner')
        self.assertEqual(again.identity, self.trigger.identity)
        self.permit()
        with self.assertRaisesRegex(ValueError, 'trigger_consumed'):
            self.authority.issue(again, owner='owner', commands=(r.RIGHT,), opt_in=True)

    def test_real_retrieval_failure_statuses_rejected(self):
        from clc.expsm.nfp_operational_retrieval import NFPExpSMRetrievalStatus as S, NFPExpSMRetrievalResult
        for status in (S.STORE_INVALID, S.INVALID_QUERY, S.UNSUPPORTED_MEMORY_PRESENT):
            with self.subTest(status=status), patch.object(self.session.components.retriever, 'retrieve',
                    return_value=NFPExpSMRetrievalResult(status)), self.assertRaisesRegex(ValueError, 'retrieval_failure'):
                r.detect(self.session, self.owner, 'owner')

    def test_corrupted_targetcore_rejected(self):
        retriever = self.session.components.retriever
        result = retriever.retrieve(r.NFPExpSMRetrievalQuery(self.session.records[0].observation),
                                    self.session.components.retrieval_config)
        bad = replace(result, candidates=(replace(result.candidates[0], target_core=None), result.candidates[1]))
        with patch.object(retriever, 'retrieve', return_value=bad), self.assertRaisesRegex(ValueError, 'candidate_provenance'):
            r.detect(self.session, self.owner, 'owner')

    def test_pending_uncertainty_and_policy_are_forbidden(self):
        report = self.session.stop_report()
        for values in (dict(pending=object()), dict(in_flight=True), dict(synchronization_blocked=True),
                       dict(unresolved_occurrences=('unknown',))):
            with self.subTest(values=values), patch.object(self.session, 'stop_report',
                    return_value=replace(report, **values)), self.assertRaisesRegex(ValueError, 'unresolved_trigger'):
                r.detect(self.session, self.owner, 'owner')
        for state in ('guard_denied', 'denied_by_policy', 'persistence_uncertain', 'create_uncertain'):
            self.owner.state = state
            with self.subTest(state=state), self.assertRaisesRegex(ValueError, 'forbidden_trigger'):
                r.detect(self.session, self.owner, 'owner')

    def test_no_fake_retrieval_or_threshold_change(self):
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        retriever = s.components.retriever
        original = retriever.retrieve
        with patch.object(retriever, 'retrieve', wraps=original) as observed:
            s.run()
        self.assertEqual(observed.call_count, 0)  # separate authorized driver; no fallback invocation
        self.assertEqual(s.components.retrieval_config.context_similarity_threshold, 1 / 3)
        self.assertEqual(s.components.selector.decision_threshold, .35)
        self.assertEqual(self.path.read_bytes(), self.snapshot)

    def test_full_set_conflict_stops_before_create(self):
        from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        s.run()
        # Explicit negative boundary fixture: conflict admission cannot be bypassed.
        with patch.object(BoundedNativeAcquisition, '_conflicts', return_value=True), \
                self.assertRaisesRegex(ValueError, 'proposal_denied'):
            r.acquire(s, self.root, self.path)
        self.assertEqual(self.path.read_bytes(), self.snapshot)
        with self.assertRaisesRegex(ValueError, 'acquisition_already_attempted'):
            r.acquire(s, self.root, self.path)

    def test_possible_replace_write_failed_no_retry(self):
        from clc.consolidation.expsm_store_transaction import ExpSMStoreTransaction
        original = ExpSMStoreTransaction.write_complete_store
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        s.run()
        calls = []
        def after_replace(transaction, *args, **kwargs):
            calls.append(1)
            original(transaction, *args, **kwargs)
            raise OSError('possible persisted write')
        with patch.object(ExpSMStoreTransaction, 'write_complete_store', after_replace), \
                self.assertRaisesRegex(ValueError, 'create_unconfirmed_no_retry'):
            r.acquire(s, self.root, self.path)
        self.assertEqual(len(calls), 1)
        self.assertIsNotNone(n.authoritative_record(self.path, '3')[0])
        with self.assertRaisesRegex(ValueError, 'acquisition_already_attempted'):
            r.acquire(s, self.root, self.path)

    def test_declared_sequence_actual_observation_mismatch_stops(self):
        s = self.recover((r.RIGHT, r.LEFT, r.RIGHT))
        original = s.components.world.apply_actuator_signal
        def wrong(signal):
            original(signal)
            s.components.world._column = 2  # negative world fault, never counted as genuine evidence
        s.components.world.apply_actuator_signal = wrong
        with self.assertRaisesRegex(ValueError, 'stale_context'):
            s.run()
        self.assertEqual(s.physical_calls, 1)
        self.assertEqual(s.observed, 0)

    def test_one_and_three_action_exhaustion(self):
        for commands in ((r.RIGHT,), (r.RIGHT, r.LEFT, r.RIGHT)):
            self.authority = r.ExperimentalAuthority()
            s = self.recover(commands)
            s.run()
            s.run()
            self.assertIsNone(s.step())
            self.assertEqual((s.physical_calls, len(s.exploration.diagnostics)), (len(commands), len(commands)))
            self.assertFalse(s.stop_report().unresolved_occurrences)

    def test_stale_failure_burns_permit_for_new_session(self):
        p = self.permit()
        s = r.recovery_session(self.root, self.path, self.authority, self.trigger, p)
        s.components.selector.decision_threshold = .34
        with self.assertRaises(ValueError):
            s.run()
        fresh = r.recovery_session(self.root, self.path, self.authority, self.trigger, p)
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            fresh.run()
        self.assertEqual(fresh.physical_calls, 0)

    def test_scalar_bounds_reject_live_objects_and_subclasses(self):
        class Payload(str):
            pass
        with self.assertRaises(ValueError):
            replace(self.trigger, owner=Payload('owner'))
        with self.assertRaises(ValueError):
            replace(self.trigger, sources=(('1', object()), ('2', 'x')))
        with self.assertRaises(ValueError):
            replace(self.permit(), max_actions=64)

    def test_experiment_r0_to_r4_report(self):
        report = r.experiment(self.root / 'complete')
        self.assertEqual(report['R1']['physical'], 0)
        self.assertEqual((report['R2']['physical'], report['R2']['create']), (1, None))
        self.assertEqual((report['R3']['record'], report['R3']['readback']), ('3', 'confirmed_persisted'))
        self.assertEqual((report['R4']['source'], report['R4']['activation']), ('3', .775))

    def lifecycle(self, control, *, tick=0, sample_enabled=None):
        s = self.recover((r.RIGHT,) if tick == 0 else (r.RIGHT, r.LEFT, r.RIGHT),
                         sample_enabled=sample_enabled)
        accepted = []
        def ingress(now, delivery):
            if now == tick:
                accepted.append(delivery.accept(control, source_id='rnd028-lifecycle',
                                                stream_id='control').status)
        s.ingress = ingress
        s.run()
        self.assertEqual(accepted, ['accepted'])
        self.assertEqual(s.state, 'lifecycle_denied')
        self.assertEqual(s.diagnostic, 'recovery_lifecycle_denied')
        self.assertIs(type(s.diagnostic), str)
        self.assertFalse(s.heart.admission_open)
        self.assertEqual(s.physical_calls, tick)
        self.assertEqual(len(s._occurrences), tick)
        self.assertEqual(self.path.read_bytes(), self.snapshot)
        with self.assertRaisesRegex(ValueError, 'incomplete_recovery'):
            r.acquire(s, self.root, self.path)
        s.resume()
        s.run()
        self.assertEqual(s.physical_calls, tick)
        fresh = r.recovery_session(self.root, self.path, self.authority, self.trigger, s.permit)
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            fresh.run()
        self.assertEqual(fresh.physical_calls, 0)
        return s

    def test_stop_before_first_action_end_to_end(self):
        from clc.runtime.native_bounded_delivery import Control
        s = self.lifecycle(Control.STOP)
        self.assertEqual((s.observed, len(s.components.short_memory.snapshot())), (0, 0))
        self.assertIsNone(s.stop_report().pending)
        self.assertFalse(s.stop_report().unresolved_occurrences)
        self.assertIsNone(s.exploration)

    def test_pause_before_first_action_end_to_end(self):
        from clc.runtime.native_bounded_delivery import Control
        s = self.lifecycle(Control.PAUSE)
        self.assertEqual((s.observed, len(s.components.short_memory.snapshot())), (0, 0))
        self.assertIsNone(s.stop_report().pending)
        self.assertIsNone(s.exploration)

    def test_control_sensor_same_pulse_precedes_execution(self):
        from clc.runtime.native_bounded_delivery import Control
        s = self.recover()
        def ingress(tick, delivery):
            delivery.accept(Control.STOP, source_id='review-control', stream_id='control')
        s.ingress = ingress
        guard = s.components.coordinator.mode_action_guard
        with patch.object(guard, 'is_native_action_allowed', wraps=guard.is_native_action_allowed) as called:
            s.run()
        self.assertEqual(called.call_count, 0)
        delivered = [x.event for x in s.delivery.journal if x.stage == 'delivered']
        self.assertEqual(delivered[0].payload, Control.STOP)
        self.assertTrue(any(x.source_id == s.delivery.VISUAL_SOURCE for x in delivered))
        self.assertIsNotNone(s.records[0].observation)
        self.assertIsNone(s.records[0].recent)
        self.assertIsNone(s.records[0].execution)
        self.assertEqual(s.physical_calls, 0)

    def test_stop_multistep_retains_completed_first_occurrence(self):
        from clc.runtime.native_bounded_delivery import Control
        s = self.lifecycle(Control.STOP, tick=1)
        self.assertEqual(s.observed, 1)
        self.assertEqual(len(s.components.short_memory.snapshot()), 1)
        self.assertIsNone(s.stop_report().pending)
        self.assertFalse(s.stop_report().unresolved_occurrences)
        self.assertEqual(len(s.exploration.diagnostics), 1)

    def test_pause_multistep_retains_completed_first_occurrence(self):
        from clc.runtime.native_bounded_delivery import Control
        s = self.lifecycle(Control.PAUSE, tick=1)
        self.assertEqual(s.observed, 1)
        self.assertIsNone(s.stop_report().pending)
        self.assertEqual(len(s.exploration.diagnostics), 1)

    def test_lifecycle_after_apply_without_t1_preserves_pending(self):
        from clc.runtime.native_bounded_delivery import Control
        s = self.lifecycle(Control.STOP, tick=1, sample_enabled=lambda tick: tick == 0)
        self.assertEqual(s.observed, 0)
        self.assertIsNotNone(s.stop_report().pending)
        self.assertEqual(len(s.stop_report().unresolved_occurrences), 1)
        self.assertFalse(s.components.short_memory.snapshot())

    def test_lifecycle_rechecked_before_intent_issue(self):
        s = self.recover()
        original = r.store_digest
        def pause_after_validation(path):
            result = original(path)
            s.pause()
            return result
        with patch.object(r, 'store_digest', side_effect=pause_after_validation):
            s.run()
        self.assertEqual((s.state, s.physical_calls), ('lifecycle_denied', 0))
        self.assertFalse(s.exploration.diagnostics)

    def test_lifecycle_rechecked_immediately_before_execution(self):
        s = self.recover()
        original = r.SyntheticExplorationPolicy.issue
        def pause_after_issue(policy, *args, **kwargs):
            result = original(policy, *args, **kwargs)
            s.pause()
            return result
        with patch.object(r.SyntheticExplorationPolicy, 'issue', pause_after_issue):
            s.run()
        self.assertEqual((s.state, s.physical_calls), ('lifecycle_denied', 0))
        self.assertEqual(len(s.exploration.diagnostics), 1)
        self.assertFalse(s.exploration.diagnostics[0].admitted)
        self.assertIsNone(s.stop_report().pending)

    def assert_copy_rejected(self, value):
        for operation in (copy.copy, copy.deepcopy):
            with self.subTest(operation=operation.__name__), self.assertRaisesRegex(TypeError, 'noncopyable'):
                operation(value)

    def test_authority_copy_and_deepcopy_before_consumption(self):
        p = self.permit()
        self.assert_copy_rejected(self.authority)
        s = r.recovery_session(self.root, self.path, self.authority, self.trigger, p)
        s.run()
        self.assertEqual(s.physical_calls, 1)

    def test_authority_copy_and_deepcopy_after_consumption(self):
        p = self.permit()
        self.reserve(p)
        self.assert_copy_rejected(self.authority)
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            self.reserve(p)

    def test_whole_graph_deepcopy_rejected_without_consuming_original(self):
        p = self.permit()
        with self.assertRaisesRegex(TypeError, 'noncopyable'):
            copy.deepcopy((self.authority, self.trigger, p))
        s = r.recovery_session(self.root, self.path, self.authority, self.trigger, p)
        s.run()
        self.assertEqual(s.physical_calls, 1)
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            self.reserve(p)

    def test_consumed_whole_graph_deepcopy_rejected(self):
        p = self.permit()
        self.reserve(p)
        with self.assertRaisesRegex(TypeError, 'noncopyable'):
            copy.deepcopy((self.authority, self.trigger, p))
        with self.assertRaisesRegex(ValueError, 'permit_replay'):
            self.reserve(p)

    def test_session_copy_graph_rejected_before_and_after_run(self):
        s = self.recover()
        self.assert_copy_rejected(s)
        s.run()
        self.assert_copy_rejected(s)
        self.assertEqual(s.physical_calls, 1)

    def test_token_copy_alone_cannot_duplicate_authorization(self):
        p = self.permit()
        for operation in (copy.copy, copy.deepcopy):
            duplicate = operation(p)
            with self.assertRaisesRegex(ValueError, 'permit_replay'):
                self.reserve(duplicate)
            copied_trigger = operation(self.trigger)
            with self.assertRaisesRegex(ValueError, 'trigger_consumed'):
                self.authority.issue(copied_trigger, owner='owner', commands=(r.RIGHT,), opt_in=True)
        self.assertIs(self.reserve(p), p)

    def test_other_genuine_trigger_permit_still_works(self):
        first = self.recover()
        first.run()
        # Fresh genuine native no-selection session on the same authoritative state.
        source = n.make_episode(self.root, self.path, column=0)
        records = tuple(n.authoritative_record(self.path, x)[0] for x in ('1', '2'))
        owner = n.NativeShadowEpisode(source, root=self.root, acquired_records=records,
            column=0, experiment=str(r.uuid4()), arm='MIXED', ordinal=4)
        owner.observe()
        trigger = r.detect(source, owner, 'owner')
        self.assertNotEqual(trigger.identity, self.trigger.identity)
        p = self.authority.issue(trigger, owner='owner', commands=(r.RIGHT,), opt_in=True)
        second = r.recovery_session(self.root, self.path, self.authority, trigger, p)
        second.run()
        self.assertEqual(second.physical_calls, 1)

    def test_lifecycle_and_rejected_copy_gc(self):
        from clc.runtime.native_bounded_delivery import Control
        s = self.lifecycle(Control.PAUSE)
        self.assert_copy_rejected(s)
        session, world = weakref.ref(s), weakref.ref(s.components.world)
        del s
        gc.collect()
        self.assertIsNone(session())
        self.assertIsNone(world())


if __name__ == '__main__':
    unittest.main(verbosity=2)
