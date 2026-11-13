"""RND-027 native behavioral contracts. All writable fixtures are under /tmp.

Positive observations always come from real acquisition/execution/evaluation.
Altered events and boundary failures below are explicitly negative fixtures.
"""
from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from copy import deepcopy
import gc
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
import weakref

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenarios import native_feedback_shadow_evaluation as n
from clc.consolidation.expsm_store_transaction import ExpSMStoreTransaction
from clc.expsm.nfp_feedback_target import NFPFeedbackTargetCore
from clc.expsm.nfp_native_feedback import NFPFeedbackEvaluationResult, NFPFeedbackEvaluationStatus
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetriever, NFPExpSMRetrievalResult, NFPExpSMRetrievalStatus


def inventory():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT / 'Memory').rglob('*') if p.is_file()}


def changed(event, **changes):
    """Negative fixture: recompute envelope checksum, not underlying evidence."""
    values = event.payload()
    values.update(changes)
    return n.confirmed_event(**values)


class ShadowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.memory = inventory()
        cls.temp = tempfile.TemporaryDirectory(prefix='rnd027-verifier-baseline-')
        cls.base = Path(cls.temp.name)
        cls.pair = n.acquire_pair(cls.base / 'normal')
        cls.mirror = n.acquire_pair(cls.base / 'mirror', mirrored=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
        if inventory() != cls.memory:
            raise AssertionError('Production Memory changed')

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='rnd027-verifier-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.count = 0
        self.experiment = str(uuid4())

    def fresh_observer(self, arm='CENTER', experiment=None):
        return n.ShadowObserver(experiment or self.experiment, arm,
            tuple((r.record_id, n.core_snapshot(r)) for r in self.pair.records))

    def episode(self, *, column=1, observer=True, profile='mutating_memory',
                mode='active', sample_enabled=None, ordinal=0, store_bytes=None):
        self.count += 1
        root = self.root / str(self.count)
        root.mkdir()
        path = root / 'competition.json'
        path.write_bytes(self.pair.store_bytes if store_bytes is None else store_bytes)
        records = tuple(n.authoritative_record(path, r.record_id)[0] for r in self.pair.records)
        ob = self.fresh_observer() if observer is True else observer if observer is not False else None
        session = n.make_episode(root, path, column=column, mode=mode, sample_enabled=sample_enabled)
        owner = n.NativeShadowEpisode(session, root=root, acquired_records=records, column=column,
            experiment=self.experiment, arm='CENTER', ordinal=ordinal, observer=ob, profile=profile)
        return session, owner, ob

    def confirmed(self, **options):
        session, owner, observer = self.episode(**options)
        owner.observe()
        owner.apply()
        owner.deliver()
        self.assertIn(owner.state, ('confirmed_applied', 'reconciled_applied'))
        return session, owner, observer

    def assert_no_retry(self, owner):
        state, result, reason = owner.state, owner.result, owner.reason
        with patch.object(owner._writer, 'apply', side_effect=AssertionError('blind retry')):
            owner.observe()
            owner.apply()
            owner.deliver()
        self.assertEqual((owner.state, owner.result, owner.reason), (state, result, reason))

    def assert_no_shadow(self, owner, observer):
        self.assertEqual(observer.events, ())
        self.assertEqual(observer.forecasts(), self.fresh_observer().forecasts())
        self.assertIsNone(owner.deliver())
        self.assert_no_retry(owner)

    def test_s0_independent_genuine_acquisition(self):
        pair = self.pair
        self.assertEqual(len(pair.records), 2)
        self.assertNotEqual(pair.traces[0].session_id, pair.traces[1].session_id)
        self.assertNotEqual(pair.traces[0].request_id, pair.traces[1].request_id)
        self.assertFalse(set(pair.traces[0].occurrences) & set(pair.traces[1].occurrences))
        self.assertFalse(set(pair.traces[0].evidence_ids) & set(pair.traces[1].evidence_ids))
        for trace in pair.traces:
            self.assertEqual(len(trace.occurrences), 3)
            self.assertEqual(sorted(trace.support_counts), [1, 2])
            self.assertEqual((trace.create_status, trace.readback_status), ('created', 'confirmed_persisted'))
            self.assertTrue(all(trace.exploratory_provenance))
        self.assertEqual({r.action.values for r in pair.records}, {n.LEFT, n.RIGHT})
        self.assertTrue(all(n.metrics(r) == (0, 0, .5, .5) for r in pair.records))

    def test_full_center_s1_s2_parity_and_starvation(self):
        a = n.trajectory(self.root / 'S1', self.pair, observed=False)
        b = n.trajectory(self.root / 'S2', self.pair, observed=True)
        self.assertEqual(n.semantic_trajectory(a), n.semantic_trajectory(b))
        self.assertEqual((b['terminal'], b['occurrences']), ('budget_complete', 64))
        events = b['observer'].events
        self.assertEqual([e.source for e in events[:8]], ['1', '2'] * 4)
        self.assertEqual(sum(e.source == '1' for e in events), 60)
        self.assertEqual(sum(e.source == '2' for e in events), 4)
        self.assertTrue(all(e.outcome == 'hit' for e in events))
        self.assertTrue(all(row['physical_calls'] == 1 for row in b['rows']))
        self.assertEqual(len({e.occurrence for e in events}), 64)

    def test_mixed_real_miss_natural_stop_and_parity(self):
        a = n.trajectory(self.root / 'S1', self.pair, arm='MIXED', observed=False)
        b = n.trajectory(self.root / 'S2', self.pair, arm='MIXED')
        self.assertEqual(n.semantic_trajectory(a), n.semantic_trajectory(b))
        self.assertEqual((b['terminal'], b['occurrences'], len(b['rows'])), ('no_selection', 4, 5))
        events = b['observer'].events
        self.assertEqual([e.outcome for e in events], ['hit', 'miss', 'miss', 'hit'])
        self.assertEqual([r['column'] for r in b['rows']], [1, 0, 2, 1, 0])
        self.assertEqual(b['rows'][-1]['physical_calls'], 0)
        self.assertEqual(b['rows'][-1]['eligible'], ())
        for e in events:
            self.assertEqual(e.actual_effect, tuple(b - a for a, b in zip(e.context, e.actual_values)))

    def test_mirrored_acquisition_writer_ids_and_native_behavior(self):
        self.assertEqual([(r.record_id, r.action.values) for r in self.mirror.records],
                         [('1', n.LEFT), ('2', n.RIGHT)])
        self.assertTrue(set(self.pair.traces[0].occurrences).isdisjoint(self.mirror.traces[0].occurrences))
        for arm in ('CENTER', 'MIXED'):
            a = n.trajectory(self.root / (arm + '-S1'), self.mirror, arm=arm, mirrored=True, observed=False)
            b = n.trajectory(self.root / (arm + '-S2'), self.mirror, arm=arm, mirrored=True)
            self.assertEqual(n.semantic_trajectory(a), n.semantic_trajectory(b))
            self.assertEqual(b['rows'][0]['action'], n.LEFT)
            if arm == 'MIXED':
                self.assertEqual([r['column'] for r in b['rows']], [1, 2, 0, 1, 2])
                self.assertEqual([e.outcome for e in b['observer'].events], ['hit', 'miss', 'miss', 'hit'])

    def test_scalar_immutable_event_and_authoritative_bindings(self):
        session, owner, ob = self.confirmed()
        e = owner.event
        with self.assertRaises(FrozenInstanceError):
            e.outcome = 'miss'
        n.scalar_tree(tuple(getattr(e, f.name) for f in n.fields(e)))
        self.assertEqual(e.occurrence, session.records[0].execution.execution_occurrence_id)
        self.assertEqual(e.transition, session.components.short_memory.snapshot()[0].transition_id)
        self.assertEqual(e.core, n.core_snapshot(self.pair.records[0]))
        self.assertEqual(n.thaw(e.receipt)['evidence_digest'], e.evidence_digest)
        self.assertEqual(e.post, n.metrics(n.authoritative_record(owner.path, e.source)[0]))
        self.assertEqual(e.identity, n._sha256_json(e.payload()))

    def test_pre_event_forecast_before_physical_action_no_future_leak(self):
        session, owner, ob = self.episode()
        real = session.components.world.apply_actuator_signal
        def physical(signal):
            self.assertEqual(ob.events, ())
            self.assertEqual(owner.forecast_rows, ob.forecasts())
            self.assertTrue(all(row[2] == .5 for row in owner.forecast_rows))
            self.assertIsNone(owner.evaluation)
            return real(signal)
        with patch.object(session.components.world, 'apply_actuator_signal', side_effect=physical):
            owner.observe()
        self.assertEqual(ob.events, ())
        owner.apply()
        self.assertEqual(ob.events, ())
        owner.deliver()
        self.assertEqual(len(ob.events), 1)
        self.assertEqual(next(r[2] for r in ob.forecasts() if r[:2] == ('1', 'M1')), 2 / 3)

    def test_unselected_source_unchanged_and_model_math(self):
        session, owner, ob = self.episode()
        before = ob.snapshot()
        owner.observe(); owner.apply(); owner.deliver()
        sid = owner.event.source
        self.assertEqual(tuple(r for r in before if r[0] != sid), tuple(r for r in ob.snapshot() if r[0] != sid))
        rows = {name: (p, std) for source, name, p, std in ob.forecasts() if source == sid}
        self.assertEqual(rows['M1'][0], 2 / 3)
        self.assertEqual(rows['M2'][0], 3 / 5)
        self.assertAlmostEqual(rows['M2'][1], math.sqrt(3 * 2 / (25 * 6)))
        self.assertAlmostEqual(rows['M3'][0], .525)
        self.assertAlmostEqual(rows['M3_alpha20'][0], .6)

    def test_brier_ece_revealed_only_and_context_strata(self):
        result = n.trajectory(self.root / 'mixed', self.pair, arm='MIXED')
        ob = result['observer']; summaries = ob.summaries()
        for group, count in (('all', 4), ('source:1', 2), ('source:2', 2),
                             ('context:1', 2), ('context:0', 1), ('context:2', 1)):
            self.assertEqual(summaries[group]['M1']['observations'], count)
        for name in n.MODEL_NAMES:
            values = [(next(r[2] for r in e.forecasts if r[:2] == (e.source, name)), int(e.outcome == 'hit')) for e in ob.events]
            brier = sum((p - y) ** 2 for p, y in values) / 4
            self.assertAlmostEqual(summaries['all'][name]['brier'], brier)
            bins = {}
            for p, y in values:
                row = bins.setdefault(min(9, int(p * 10)), [0., 0.])
                row[0] += p; row[1] += y
            self.assertAlmostEqual(summaries['all'][name]['ece'], sum(abs(s - y) for s, y in bins.values()) / 4)
        # State remains per SOURCE across contexts, not reset for each context.
        source1 = [e for e in ob.events if e.source == '1']
        self.assertEqual(source1[1].pre, source1[0].post)
        self.assertNotEqual(source1[1].forecasts, source1[0].forecasts)

    def test_rankings_only_eligible_diagnostic_no_authority(self):
        result = n.trajectory(self.root / 'mixed', self.pair, arm='MIXED')
        ob = result['observer']
        for e in ob.events:
            eligible = {r[0] for r in e.eligible}
            self.assertTrue(all(proposal in eligible for _, proposal in e.rankings))
        self.assertEqual(ob.rankings(()), tuple((name, None) for name in n.MODEL_NAMES))
        for sid, models in ob._state[0].items():
            self.assertTrue(all(model.oracle is False for model in models.values()))
        self.assertFalse(any(hasattr(ob, attr) for attr in ('session', 'world', 'writer', 'selector', 'coordinator')))

    def test_duplicate_delivery_no_op_all_state_and_metrics(self):
        _, owner, ob = self.confirmed()
        before = (ob._state, ob.snapshot(), ob.summaries())
        self.assertFalse(ob.accept(owner.event))
        self.assertIs(ob._state, before[0])
        self.assertEqual((ob.snapshot(), ob.summaries()), before[1:])

    def test_changed_evidence_same_key_rejected(self):
        _, owner, ob = self.confirmed()
        e = owner.event
        bad = object.__new__(n.ShadowEvent)
        for f in n.fields(e):
            object.__setattr__(bad, f.name, getattr(e, f.name))
        object.__setattr__(bad, 'outcome', 'miss')
        before = ob._state
        with self.assertRaises(ValueError): ob.accept(bad)
        self.assertIs(ob._state, before)
        self.assertEqual(ob.state, 'stopped')

    def test_same_key_changed_occurrence_or_source_rejected(self):
        _, owner, _ = self.confirmed()
        for changes in ({'occurrence': str(uuid4())}, {'source': '2'}):
            with self.assertRaises(ValueError): changed(owner.event, **changes)

    def test_valid_checksum_changed_duplicate_is_conflict(self):
        _, owner, ob = self.confirmed()
        altered = changed(owner.event, transition='different-retained-transition')
        before = ob._state
        with self.assertRaisesRegex(ValueError, 'event_conflict'): ob.accept(altered)
        self.assertIs(ob._state, before)

    def test_reordered_event_rejected(self):
        _, owner, _ = self.confirmed()
        ob = self.fresh_observer()
        with self.assertRaisesRegex(ValueError, 'event_order'):
            ob.accept(changed(owner.event, ordinal=1))
        self.assertEqual(ob.events, ())

    def test_wrong_source_order_rejected(self):
        _, owner, _ = self.confirmed()
        ob = self.fresh_observer()
        with self.assertRaisesRegex(ValueError, 'source_order'):
            ob.accept(changed(owner.event, source_ordinal=2))
        self.assertEqual(ob.events, ())

    def test_scope_identity_not_global_source_id(self):
        _, owner, _ = self.confirmed()
        for experiment, arm in ((str(uuid4()), 'CENTER'), (self.experiment, 'MIXED')):
            ob = self.fresh_observer(arm, experiment)
            with self.assertRaisesRegex(ValueError, 'scope_mismatch'): ob.accept(owner.event)
            self.assertEqual(ob.events, ())

    def test_core_digest_and_receipt_tampering_rejected(self):
        _, owner, _ = self.confirmed()
        for changes in ({'core_digest': '0' * 64}, {'evidence_digest': '0' * 64},
                        {'receipt_digest': '0' * 64}, {'post': (2, 0, .5, .5)}):
            with self.assertRaises(ValueError): changed(owner.event, **changes)

    def test_event_bounds_exact_scalars_and_no_callbacks(self):
        _, owner, _ = self.confirmed()
        for changes in ({'arm': 'x' * 257}, {'ordinal': True}, {'source': object()},
                        {'context': list(owner.event.context)}, {'similarity': float('nan')},
                        {'rankings': (lambda: None,)}, {'ordinal': 64}):
            with self.assertRaises(ValueError): changed(owner.event, **changes)
        class Text(str): pass
        with self.assertRaises(ValueError): changed(owner.event, arm=Text('CENTER'))
        with self.assertRaises(ValueError): n.scalar_tree((0,) * 257)

    def test_forecast_leakage_or_handcrafted_ranking_rejected(self):
        _, owner, _ = self.confirmed()
        e = owner.event
        for changes in ({'forecasts': tuple((s, m, .99, std) for s, m, p, std in e.forecasts)},
                        {'rankings': tuple((m, '2') for m in n.MODEL_NAMES)},
                        {'eligible': ()}):
            ob = self.fresh_observer()
            with self.assertRaises(ValueError): ob.accept(changed(e, **changes))
            self.assertEqual(ob.events, ())

    def test_atomic_secondary_model_failure_preserves_all_models(self):
        session, owner, ob = self.episode()
        owner.observe(); owner.apply()
        before = ob._state
        original = n.Model.update
        primary = RuntimeError('secondary model failed')
        def failure(model, event, outcome):
            if model.name == 'M2': raise primary
            return original(model, event, outcome)
        with patch.object(n.Model, 'update', failure):
            try:
                owner.deliver()
            except RuntimeError as caught:
                self.assertIs(caught, primary)
            else: self.fail('missing primary error')
        self.assertIs(ob._state, before)
        self.assertEqual(ob.events, ())
        self.assertEqual(owner.state, 'observer_failed')
        self.assertEqual(owner.result.status.value, 'updated')
        self.assert_no_retry(owner)

    def test_atomic_metric_failure_has_no_dedup_marker(self):
        session, owner, ob = self.episode()
        owner.observe(); owner.apply(); before = ob._state
        with patch.object(n.ForecastMetrics, 'add', side_effect=RuntimeError('metric failure')):
            with self.assertRaises(RuntimeError): owner.deliver()
        self.assertIs(ob._state, before)
        self.assertEqual(ob.events, ())

    def test_unconfirmed_event_rejected_even_with_checksum(self):
        _, owner, _ = self.confirmed()
        for status in ('write_failed', 'readback_failed', 'reconciled_not_applied'):
            with self.assertRaisesRegex(ValueError, 'unconfirmed_event'):
                changed(owner.event, confirmation=status)

    def test_guard_denial_has_no_feedback_or_shadow(self):
        session, owner, ob = self.episode(mode='recovery')
        baseline = owner.path.read_bytes()
        owner.observe(); owner.apply()
        self.assertIn('guard_denied', owner.reason)
        self.assertEqual(owner.physical_calls, 0)
        self.assertEqual(owner.path.read_bytes(), baseline)
        self.assert_no_shadow(owner, ob)

    def test_missing_t_plus_1_has_no_feedback_or_shadow(self):
        session, owner, ob = self.episode(sample_enabled=lambda tick: tick == 0)
        owner.observe(); owner.apply()
        self.assertEqual(owner.reason, 'missing_retained_actual_t_plus_1')
        self.assertEqual(owner.physical_calls, 1)
        self.assert_no_shadow(owner, ob)

    def test_unknown_execution_outcome_stops_without_shadow(self):
        session, owner, ob = self.episode()
        real = n.SyntheticClosedLoopVisualWorld.apply_actuator_signal
        def uncertain(world, signal):
            real(world, signal)
            raise OSError('lost physical acknowledgement')
        with patch.object(n.SyntheticClosedLoopVisualWorld, 'apply_actuator_signal', uncertain):
            owner.observe()
        self.assertEqual(owner.physical_calls, 1)
        self.assertEqual(session.components.world.hidden_position, (0, 2))
        self.assertEqual(owner.state, 'stopped')
        self.assertIsNone(owner.evaluation)
        self.assert_no_shadow(owner, ob)

    def test_actual_occurrence_source_mismatch_rejected(self):
        for field, value in (('execution_occurrence_id', str(uuid4())), ('source_experience_id', '2')):
            session, owner, ob = self.episode()
            real = session.components.coordinator.execute
            def changed_execution(*args, **kwargs):
                return replace(real(*args, **kwargs), **{field: value})
            with patch.object(session.components.coordinator, 'execute', side_effect=changed_execution):
                with self.assertRaises(ValueError): owner.observe()
            self.assertIsNone(owner.evaluation)
            self.assert_no_shadow(owner, ob)

    def test_target_core_mismatch_rejected(self):
        session, owner, ob = self.episode()
        real = session.components.coordinator.execute
        wrong_core = NFPFeedbackTargetCore.from_record(self.pair.records[1])
        def wrong(*args, **kwargs): return replace(real(*args, **kwargs), target_core=wrong_core)
        with patch.object(session.components.coordinator, 'execute', side_effect=wrong):
            with self.assertRaisesRegex(ValueError, 'target_core_mismatch'): owner.observe()
        self.assert_no_shadow(owner, ob)

    def test_missing_owned_sensor_journal_rejected(self):
        session, owner, ob = self.episode()
        real = session.run
        def no_journal():
            result = real(); session.delivery.journal.clear(); return result
        with patch.object(session, 'run', side_effect=no_journal):
            with self.assertRaisesRegex(ValueError, 'missing_sensor_provenance'): owner.observe()
        self.assert_no_shadow(owner, ob)

    def test_policy_denied_apply_has_no_shadow(self):
        session, owner, ob = self.episode(profile='safe_demo')
        baseline = owner.path.read_bytes()
        owner.observe(); owner.apply()
        self.assertEqual(owner.result.status.value, 'denied_by_policy')
        self.assertEqual(owner.path.read_bytes(), baseline)
        self.assert_no_shadow(owner, ob)

    def test_readback_failed_reconciled_applied_updates_exactly_once(self):
        session, owner, ob = self.episode()
        owner.observe()
        def lost_ack(stage):
            if stage == 'post_replace_readback': raise OSError('lost ack')
        owner._writer.failure_hook = lost_ack
        owner.apply(); owner.deliver()
        self.assertEqual(owner.result.status.value, 'readback_failed')
        self.assertEqual(owner.state, 'reconciled_applied')
        self.assertEqual(len(ob.events), 1)
        self.assertFalse(ob.accept(owner.event))
        self.assert_no_retry(owner)

    def test_reconciled_not_applied_stops_without_shadow(self):
        session, owner, ob = self.episode()
        baseline = owner.path.read_bytes(); owner.observe()
        def restored(stage):
            if stage == 'post_replace_readback':
                owner.path.write_bytes(baseline)  # isolated persistence fault only
                raise OSError('lost write')
        owner._writer.failure_hook = restored
        owner.apply()
        self.assertEqual(owner.state, 'reconciled_not_applied')
        self.assertEqual(owner.path.read_bytes(), baseline)
        self.assert_no_shadow(owner, ob)

    def test_unresolved_readback_stops_without_shadow(self):
        session, owner, ob = self.episode(); owner.observe()
        def invalid_store(stage):
            if stage == 'post_replace_readback':
                owner.path.write_bytes(b'invalid store')
                raise OSError('unreadable')
        owner._writer.failure_hook = invalid_store
        owner.apply()
        self.assertEqual(owner.state, 'reconciliation_conflict')
        self.assert_no_shadow(owner, ob)

    def test_write_failed_after_replace_is_uncertain_despite_retry_safe(self):
        session, owner, ob = self.episode(); owner.observe()
        with patch.object(ExpSMStoreTransaction, '_fsync_parent_if_supported', side_effect=OSError('fsync')):
            owner.apply()
        self.assertEqual(owner.result.status.value, 'write_failed')
        self.assertTrue(owner.result.retry_safe)
        self.assertEqual(owner.state, 'persistence_uncertain')
        self.assertEqual(n.authoritative_record(owner.path, '1')[0], owner.result.intended_record)
        self.assert_no_shadow(owner, ob)

    def test_pre_replace_failure_also_has_no_blind_retry(self):
        session, owner, ob = self.episode(); owner.observe()
        baseline = owner.path.read_bytes()
        def failure(stage):
            if stage == 'pre_replace': raise OSError('before replace')
        owner._writer.failure_hook = failure; owner.apply()
        self.assertEqual(owner.state, 'persistence_uncertain')
        self.assertEqual(owner.path.read_bytes(), baseline)
        self.assert_no_shadow(owner, ob)

    def test_exception_after_possible_write_preserves_primary_and_stops(self):
        session, owner, ob = self.episode(); owner.observe()
        primary = RuntimeError('post write primary')
        def failure(stage):
            if stage == 'post_replace_readback': raise primary
        owner._writer.failure_hook = failure
        try: owner.apply()
        except RuntimeError as caught:
            self.assertIs(caught, primary)
            names = []; tb = caught.__traceback__
            while tb is not None: names.append(tb.tb_frame.f_code.co_name); tb = tb.tb_next
            self.assertIn('failure', names)
        else: self.fail('missing exception')
        self.assertEqual(owner.state, 'persistence_uncertain')
        self.assertEqual(n.authoritative_record(owner.path, '1')[0].operational.hits, 1)
        self.assert_no_shadow(owner, ob)

    def test_fresh_authoritative_confirmation_cannot_be_bypassed(self):
        session, owner, ob = self.episode(); owner.observe(); owner.apply()
        owner.path.write_bytes(self.pair.store_bytes)  # isolated post-confirmation corruption
        with self.assertRaises(ValueError): owner.deliver()
        self.assertEqual(owner.state, 'observer_failed')
        self.assertEqual(ob.events, ())
        self.assert_no_retry(owner)

    def test_closed_component_metrics_not_mutated_and_m0_parity(self):
        before = self.pair.records
        result = n.trajectory(self.root / 'mixed', self.pair, arm='MIXED')
        self.assertTrue(result['m0_parity'])
        self.assertEqual(self.pair.records, before)
        self.assertTrue(all(n.metrics(r) == (0, 0, .5, .5) for r in before))
        for e in result['observer'].events:
            self.assertNotEqual(e.pre, e.post)

    def test_session_world_gc_after_binding_and_confirmation(self):
        session, owner, ob = self.episode()
        sr, wr = weakref.ref(session), weakref.ref(session.components.world)
        owner.observe()
        del session
        gc.collect()
        self.assertIsNone(sr()); self.assertIsNone(wr())
        owner.apply(); owner.deliver()
        self.assertEqual(len(ob.events), 1)
        gc.collect()
        self.assertIsNone(sr()); self.assertIsNone(wr())

    def test_released_session_before_binding_stops(self):
        session, owner, ob = self.episode()
        del session; gc.collect()
        owner.observe()
        self.assertEqual(owner.reason, 'session_released_before_binding')
        self.assert_no_shadow(owner, ob)

    def test_bounded_diagnostics_never_format_malicious_payload(self):
        class Bad(RuntimeError):
            def __str__(self): raise AssertionError('must not format exception')
        session, owner, ob = self.episode()
        primary = Bad('x' * 1000)
        with patch.object(session.components.short_memory, 'snapshot', side_effect=primary):
            try: owner.observe()
            except Bad as caught: self.assertIs(caught, primary)
            else: self.fail('missing primary')
        self.assertIs(type(owner.reason), str)
        self.assertTrue(1 <= len(owner.reason) <= 256)
        self.assert_no_shadow(owner, ob)

    def test_exception_payload_gc_not_retained_by_owner_observer(self):
        class Payload: pass
        class Failure(RuntimeError): pass
        session, owner, ob = self.episode()
        payload = Payload(); pr = weakref.ref(payload)
        primary = Failure(payload); er = weakref.ref(primary)
        with patch.object(session.components.short_memory, 'snapshot', side_effect=primary):
            try: owner.observe()
            except Failure: pass
        del primary, payload, session
        gc.collect()
        self.assertIsNone(er()); self.assertIsNone(pr())
        self.assertEqual(ob.events, ())

    def test_bounds_and_temporary_confinement(self):
        for bad in (0, 65, True):
            with self.assertRaises(ValueError): n.trajectory(self.root / ('bad-' + str(bad)), self.pair, episodes=bad)
        with self.assertRaises(ValueError): n.temporary_root(Path('/var'))
        with self.assertRaises(ValueError): n.make_episode(self.root, ROOT / 'Memory/ExpSM/ExpSM_data.json')
        with self.assertRaises(ValueError): n.make_episode(self.root, self.base / 'normal/competition.json')
        session, owner, ob = self.episode()
        self.assertEqual((session.heart.max_ticks, session.components.short_memory.max_entries,
                          session.components.short_memory.max_age_ticks, session.delivery.journal.maxlen),
                         (2, 8, 10, 128))
        with self.assertRaises(ValueError):
            n.NativeShadowEpisode(session, root=self.root, acquired_records=self.pair.records,
                                  experiment=self.experiment, column=0)

    def test_no_reuse_of_existing_trajectory_or_acquisition_root(self):
        path = self.root / 'once'
        n.trajectory(path, self.pair, episodes=1)
        snapshot = (path / 'competition.json').read_bytes()
        with self.assertRaises(FileExistsError): n.trajectory(path, self.pair, episodes=1)
        self.assertEqual((path / 'competition.json').read_bytes(), snapshot)
        with self.assertRaises(FileExistsError): n.acquire_pair(self.base / 'normal')

    def test_pending_incomparable_invalid_never_become_miss(self):
        for status in (NFPFeedbackEvaluationStatus.OBSERVATION_PENDING,
                       NFPFeedbackEvaluationStatus.INCOMPARABLE_EFFECT,
                       NFPFeedbackEvaluationStatus.INVALID_ACTUAL_EFFECT):
            session, owner, ob = self.episode()
            with patch.object(n.NFPFeedbackEvaluator, 'evaluate', return_value=NFPFeedbackEvaluationResult(status)):
                owner.observe()
            owner.apply()
            self.assertEqual(owner.reason, 'feedback_evaluation_ineligible')
            self.assertIsNone(owner.result)
            self.assert_no_shadow(owner, ob)

    def test_restart_cannot_silently_seed_ewma_from_lifetime_counts(self):
        _, owner, ob = self.confirmed()
        updated = owner.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'observer_history_continuity'):
            self.episode(store_bytes=updated, observer=self.fresh_observer())

    def test_pre_execution_observer_failure_preserves_primary_no_action(self):
        session, owner, ob = self.episode()
        primary = RuntimeError('forecast failure')
        with patch.object(ob, 'forecasts', side_effect=primary):
            try: owner.observe()
            except RuntimeError as caught: self.assertIs(caught, primary)
            else: self.fail('missing forecast failure')
        self.assertEqual(owner.physical_calls, 0)
        self.assertEqual(ob.events, ())
        self.assertIsNone(owner.result)
        self.assert_no_retry(owner)

    def test_observer_failure_releases_session_world_and_payload(self):
        class Payload: pass
        class Failure(RuntimeError): pass
        session, owner, ob = self.episode()
        sr, wr = weakref.ref(session), weakref.ref(session.components.world)
        owner.observe(); owner.apply()
        payload = Payload(); primary = Failure(payload)
        pr, er = weakref.ref(payload), weakref.ref(primary)
        with patch.object(n.Model, 'update', side_effect=primary):
            try: owner.deliver()
            except Failure: pass
        del primary, payload, session
        gc.collect()
        self.assertIsNone(sr()); self.assertIsNone(wr())
        self.assertIsNone(pr()); self.assertIsNone(er())
        self.assertEqual(ob.events, ())

    def test_receipt_history_cannot_change_during_new_apply(self):
        first_session, first, ob = self.confirmed()
        session, owner, ob = self.episode(observer=ob, ordinal=1, store_bytes=first.path.read_bytes())
        owner.observe()
        def corrupt_old_receipt(stage):
            if stage == 'post_replace_readback':
                data = json.loads(owner.path.read_text())
                receipt = data['native_feedback_receipts']['by_event_key'][first.event.event_key]
                receipt['applied_at_world'] = 'negative-fixture-corruption'
                owner.path.write_text(json.dumps(data))
        owner._writer.failure_hook = corrupt_old_receipt
        with self.assertRaisesRegex(ValueError, 'receipt_history_changed'): owner.apply()
        self.assertEqual(owner.state, 'persistence_uncertain')
        self.assertEqual(len(ob.events), 1)
        self.assert_no_retry(owner)

    def mixed_read_failure(self, name, *, observed=True, message='isolated retrieval read failure'):
        """Original RND-027/C reproducer: real read failure ONLY on episode 5."""
        real = NFPExpSMRetriever.retrieve
        calls = []
        def retrieve(retriever, *args, **kwargs):
            if len(calls) == 4:
                with patch.object(Path, 'read_text', side_effect=OSError(message)):
                    result = real(retriever, *args, **kwargs)
            else:
                result = real(retriever, *args, **kwargs)
            calls.append(result.status.value)
            return result
        with patch.object(NFPExpSMRetriever, 'retrieve', retrieve):
            result = n.trajectory(self.root / name, self.pair, arm='MIXED', observed=observed)
        self.assertEqual(calls, ['ok'] * 4 + ['store_invalid'])
        return result

    def test_natural_mixed_no_selection_has_successful_retrieval(self):
        control = n.trajectory(self.root / 'control', self.pair, arm='MIXED', observed=False)
        shadow = n.trajectory(self.root / 'shadow', self.pair, arm='MIXED')
        self.assertTrue(n.validate_behavioral_parity(control, shadow))
        row = shadow['rows'][-1]
        self.assertEqual((row['retrieval_status'], row['retrieval_category'], row['candidate_count']),
                         ('ok', 'successful', 2))
        self.assertEqual((row['candidate_chain'], row['activation_chain']), ('valid', 'valid'))
        self.assertEqual((row['state'], row['stop_stage'], row['terminal_category']),
                         ('no_selection', 'selection', 'no_eligible_selection'))
        self.assertEqual((shadow['occurrences'], len(shadow['observer'].events)), (4, 4))
        self.assertEqual([e.outcome for e in shadow['observer'].events], ['hit', 'miss', 'miss', 'hit'])
        self.assertEqual(row['physical_calls'], 0)
        self.assertEqual(row['receipt_count'], 4)
        self.assertIsNone(row['outcome'])

    def test_store_invalid_on_fifth_episode_is_failure(self):
        result = self.mixed_read_failure('failed')
        self.assertEqual(result['terminal'], 'retrieval_failed')
        row = result['rows'][-1]
        self.assertEqual((row['retrieval_status'], row['retrieval_category'], row['candidate_count']),
                         ('store_invalid', 'retrieval_failure', 0))
        self.assertEqual((row['stop_stage'], row['terminal_category']), ('retrieval', 'retrieval_store_invalid'))
        self.assertEqual(row['activation_chain'], 'not_checked')
        self.assertEqual(result['occurrences'], 4)
        self.assertEqual(len(result['observer'].events), 4)
        self.assertEqual(sum(r['physical_calls'] for r in result['rows']), 4)
        self.assertEqual(row['receipt_count'], 4)
        self.assertIsNone(row['outcome'])
        self.assertFalse(n.valid_terminal(result))

    def test_original_p2_semantic_equivalence_is_rejected(self):
        natural = n.trajectory(self.root / 'natural', self.pair, arm='MIXED', observed=False)
        faulty = self.mixed_read_failure('faulty')
        self.assertNotEqual(n.semantic_trajectory(natural), n.semantic_trajectory(faulty))
        with self.assertRaisesRegex(ValueError, 'invalid_terminal_outcome'):
            n.validate_behavioral_parity(natural, faulty)

    def test_two_faulty_arms_equal_but_not_successful_parity(self):
        a = self.mixed_read_failure('a', observed=False, message='failure at /tmp/independent-A')
        b = self.mixed_read_failure('b', message='different failure at /tmp/independent-B')
        self.assertNotEqual(a['rows'][-1]['retrieval_reason'], b['rows'][-1]['retrieval_reason'])
        self.assertEqual(n.semantic_trajectory(a), n.semantic_trajectory(b))
        with self.assertRaisesRegex(ValueError, 'invalid_terminal_outcome'):
            n.validate_behavioral_parity(a, b)

    def test_failed_retrieval_never_reaches_activation_or_later_boundaries(self):
        session, owner, ob = self.episode()
        real = session.components.retriever.retrieve
        def failed(*args, **kwargs):
            with patch.object(Path, 'read_text', side_effect=OSError('cannot read')):
                return real(*args, **kwargs)
        with patch.object(session.components.retriever, 'retrieve', side_effect=failed) as retrieval, \
             patch.object(session.components.activation, 'activate_native') as activation, \
             patch.object(session.components.selector, 'select_native') as selection, \
             patch.object(session.components.coordinator, 'execute') as execution, \
             patch.object(n.NFPFeedbackEvaluator, 'evaluate') as evaluation, \
             patch.object(owner._writer, 'apply') as writer:
            owner.observe(); owner.apply(); owner.deliver(); owner.observe()
            self.assertEqual(retrieval.call_count, 1)
            for call in (activation, selection, execution, evaluation, writer): call.assert_not_called()
        self.assert_no_shadow(owner, ob)

    def invalid_retrieval_candidate(self, category, **changes):
        session, owner, ob = self.episode()
        real = session.components.retriever.retrieve
        def invalid(*args, **kwargs):
            result = real(*args, **kwargs)
            return replace(result, candidates=(replace(result.candidates[0], **changes), result.candidates[1]))
        with patch.object(session.components.retriever, 'retrieve', side_effect=invalid), \
             patch.object(session.components.activation, 'activate_native') as activation, \
             patch.object(session.components.selector, 'select_native', return_value=None) as selection:
            owner.observe()
            activation.assert_not_called(); selection.assert_not_called()
        self.assertEqual((owner.state, owner.stop_stage, owner.candidate_chain),
                         ('candidate_chain_failed', 'retrieval', category))
        self.assertEqual(owner.retrieval_status, 'ok')
        self.assertEqual(owner.physical_calls, 0)
        self.assert_no_shadow(owner, ob)

    def test_invalid_candidate_source_cannot_be_no_selection(self):
        self.invalid_retrieval_candidate('invalid_candidate_source', source_experience_id='unknown-source')

    def test_mixed_candidate_sources_cannot_be_no_selection(self):
        self.invalid_retrieval_candidate('mixed_candidate_sources', source_experience_id='2')

    def test_invalid_retrieval_stage_provenance_cannot_be_no_selection(self):
        for changes in ({'target_core': NFPFeedbackTargetCore.from_record(self.pair.records[1])},
                        {'creation_provenance': None}, {'hits': 1}):
            with self.subTest(field=next(iter(changes))):
                self.invalid_retrieval_candidate('invalid_candidate_provenance', **changes)

    def test_invalid_activation_chain_stops_before_selection(self):
        session, owner, ob = self.episode()
        real = session.components.activation.activate_native
        def invalid(*args, **kwargs):
            rows = real(*args, **kwargs)
            return (replace(rows[0], target_core=NFPFeedbackTargetCore.from_record(self.pair.records[1])), rows[1])
        with patch.object(session.components.activation, 'activate_native', side_effect=invalid), \
             patch.object(session.components.selector, 'select_native', return_value=None) as selection:
            owner.observe()
            selection.assert_not_called()
        self.assertEqual((owner.state, owner.stop_stage, owner.activation_chain),
                         ('candidate_chain_failed', 'activation', 'invalid_activation_provenance'))
        self.assert_no_shadow(owner, ob)

    def test_successful_empty_retrieval_is_not_a_retrieval_failure(self):
        empty = NFPExpSMRetrievalResult(NFPExpSMRetrievalStatus.NO_COMPARABLE_RECORDS,
                                        reason='below_native_threshold')
        with patch.object(NFPExpSMRetriever, 'retrieve', return_value=empty):
            result = n.trajectory(self.root / 'empty', self.pair, arm='MIXED')
        row = result['rows'][-1]
        self.assertEqual((row['state'], row['retrieval_status'], row['candidate_count']),
                         ('no_selection', 'no_comparable_records', 0))
        self.assertEqual(row['candidate_chain'], 'valid_empty')
        self.assertEqual(result['terminal_category'], 'no_comparable_records')
        self.assertTrue(n.valid_terminal(result))
        self.assertEqual(result['observer'].events, ())
        self.assertEqual(row['receipt_count'], 0)

    def test_unsuccessful_retrieval_statuses_are_terminal_failures(self):
        for status in NFPExpSMRetrievalStatus:
            if status in (NFPExpSMRetrievalStatus.OK, NFPExpSMRetrievalStatus.NO_COMPARABLE_RECORDS): continue
            session, owner, ob = self.episode()
            result = NFPExpSMRetrievalResult(status, reason='native retrieval diagnostic')
            with patch.object(session.components.retriever, 'retrieve', return_value=result): owner.observe()
            self.assertEqual(owner.state, 'retrieval_failed')
            self.assertEqual(owner.terminal_category, 'retrieval_' + status.value)
            self.assertIs(type(owner.reason), str)
            self.assert_no_shadow(owner, ob)

    def test_semantic_projection_keeps_stable_failure_categories(self):
        result = self.mixed_read_failure('faulty', observed=False)
        for field, value in (('retrieval_status', 'invalid_query'), ('retrieval_category', 'different_failure'),
                             ('candidate_count', 2), ('candidate_chain', 'invalid_candidate_source'),
                             ('activation_chain', 'invalid_activation_provenance'),
                             ('stop_stage', 'selection'), ('terminal_category', 'different_terminal')):
            other = deepcopy(result)
            other['rows'][-1][field] = value
            self.assertNotEqual(n.semantic_trajectory(result), n.semantic_trajectory(other), field)

    def test_retrieval_primary_exception_traceback_and_no_retry(self):
        session, owner, ob = self.episode()
        primary = RuntimeError('unexpected retrieval exception')
        def primary_retrieval_failure(*args, **kwargs): raise primary
        with patch.object(session.components.retriever, 'retrieve', side_effect=primary_retrieval_failure):
            try: owner.observe()
            except RuntimeError as caught:
                self.assertIs(caught, primary)
                names = []; tb = caught.__traceback__
                while tb is not None: names.append(tb.tb_frame.f_code.co_name); tb = tb.tb_next
                self.assertIn('primary_retrieval_failure', names)
            else: self.fail('missing primary exception')
        self.assertEqual((owner.state, owner.stop_stage, owner.terminal_category),
                         ('retrieval_failed', 'retrieval', 'retrieval_exception'))
        self.assert_no_shadow(owner, ob)

    def test_retrieval_terminal_reason_is_bounded_first_and_releases_world(self):
        class MaliciousText(str):
            def __str__(self): raise AssertionError('must not format')
        session, owner, ob = self.episode()
        sr, wr = weakref.ref(session), weakref.ref(session.components.world)
        diagnostic = MaliciousText('x' * 1000)
        diagnostic.world = session.components.world
        result = NFPExpSMRetrievalResult(NFPExpSMRetrievalStatus.STORE_INVALID, reason=diagnostic)
        with patch.object(session.components.retriever, 'retrieve', return_value=result): owner.observe()
        first = (owner.state, owner.reason, owner.stop_stage, owner.terminal_category)
        owner._terminal('no_selection', 'selection', 'later_reason')
        self.assertEqual((owner.state, owner.reason, owner.stop_stage, owner.terminal_category), first)
        self.assertIs(type(owner.reason), str)
        self.assertIs(type(owner.retrieval_reason), str)
        self.assertTrue(1 <= len(owner.reason) <= 256)
        del diagnostic, result, session
        gc.collect()
        self.assertIsNone(sr()); self.assertIsNone(wr())
        self.assert_no_shadow(owner, ob)

    def test_diagnostic_failure_does_not_erase_retrieval_terminal(self):
        session, owner, ob = self.episode()
        result = NFPExpSMRetrievalResult(NFPExpSMRetrievalStatus.STORE_INVALID, reason=object())
        with patch.object(session.components.retriever, 'retrieve', return_value=result), \
             patch.object(n, '_bounded_reason', side_effect=RuntimeError('diagnostic failure')):
            owner.observe()
        self.assertEqual((owner.state, owner.reason, owner.terminal_category),
                         ('retrieval_failed', 'retrieval_store_invalid', 'retrieval_store_invalid'))
        self.assert_no_shadow(owner, ob)


if __name__ == '__main__':
    unittest.main(verbosity=2)
