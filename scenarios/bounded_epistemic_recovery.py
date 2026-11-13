"""RND-028 isolated trusted serialized recovery; never a production hook.

The detector cannot issue permits. Authority and ledger live for one experiment;
reconstructed owners cannot import a permit. No hostile-Python security claim.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import time
from uuid import uuid4
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scenarios import native_feedback_shadow_evaluation as native
from clc.expsm.nfp_feedback_target import NFPFeedbackTargetCore
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetrievalQuery
from clc.expsm.nfp_operational_retrieval import LivePersistentNFPContextSimilarity

RIGHT, LEFT = native.RIGHT, native.LEFT


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def store_digest(path):
    # Strict authoritative validation precedes fingerprinting, never an empty fallback.
    from clc.consolidation.expsm_store_transaction import ExpSMStoreTransaction
    state = ExpSMStoreTransaction(path).load_strict()
    return hashlib.sha256(path.read_bytes()).hexdigest(), state


def configuration(c):
    from clc.expsm.expsm_activation_module import (MIN_MATCH_SCORE, LEGACY_CONFIDENCE_SOFT_CAP,
                                                  MAX_ACTIVATIONS_PER_TICK)
    return digest((c.retrieval_config.context_similarity_threshold,
                   c.selector.decision_threshold, MIN_MATCH_SCORE,
                   LEGACY_CONFIDENCE_SOFT_CAP, MAX_ACTIVATIONS_PER_TICK))


def context_key(window):
    return (window.topology.shape, tuple(f.values for f in window.frames))


@dataclass(frozen=True)
class RecoveryTrigger:
    identity: str
    owner: str
    binding: str
    store: str
    config: str
    context: tuple
    sources: tuple
    category: str = 'no_eligible_selection'

    def __post_init__(self):
        native.scalar_tree((self.identity, self.owner, self.binding, self.store, self.config,
                            self.context, self.sources, self.category))
        require(len(self.owner) <= 128 and self.category == 'no_eligible_selection'
                and len(self.sources) == 2 and len({s[0] for s in self.sources}) == 2,
                'trigger_bounds')
        for value in (self.identity, self.binding, self.store, self.config,
                      *(s[1] for s in self.sources)):
            require(type(value) is str and len(value) == 64
                    and all(c in '0123456789abcdef' for c in value), 'trigger_fingerprint')
        require(self.context == ((1, 3), ((1., 0., 0.),)), 'trigger_context_envelope')


def detect(session, owner, experiment_owner):
    """Only a completed genuine RND-027 B outcome, revalidated against live state."""
    require(type(experiment_owner) is str and 0 < len(experiment_owner) <= 128, 'owner_identity')
    c = session.components
    require(c.retrieval_config.context_similarity_threshold == 1 / 3
            and c.selector.decision_threshold == .35, 'changed_trigger_configuration')
    require(owner._session() is session and owner.state == 'no_selection'
            and owner.retrieval_status == 'ok' and owner.candidate_count == 2
            and owner.candidate_chain == owner.activation_chain == 'valid'
            and owner.terminal_category == owner.reason == 'no_eligible_selection'
            and owner.stop_stage == 'selection' and owner.physical_calls == 0
            and owner.selected_source is None, 'forbidden_trigger')
    report = session.stop_report()
    require(not report.pending and not report.unresolved_occurrences
            and not report.in_flight and not report.synchronization_blocked
            and all(r.execution is None for r in session.records), 'unresolved_trigger')
    window = session.records[0].observation
    require(window is not None, 'missing_trigger_context')
    fingerprint, state = store_digest(c.retriever.store_path)
    result = c.retriever.retrieve(NFPExpSMRetrievalQuery(window), c.retrieval_config)
    require(result.status.value == 'ok' and len(result.candidates) == 2, 'retrieval_failure')
    sources = []
    require({x.source_experience_id for x in result.candidates} == set(owner._records),
            'candidate_sources')
    for candidate in result.candidates:
        record, _ = native.authoritative_record(c.retriever.store_path, candidate.source_experience_id)
        comparison = LivePersistentNFPContextSimilarity.compare(window, record.context)
        require(record == owner._records[candidate.source_experience_id]
                and candidate.target_core == NFPFeedbackTargetCore.from_record(record)
                and candidate.action == record.action and candidate.effect == record.effect
                and candidate.creation_provenance == record.creation_metadata
                and comparison.comparable and candidate.context_similarity == comparison.score
                and (candidate.hits, candidate.misses, candidate.confidence, candidate.repeatability)
                == native.metrics(record), 'candidate_provenance')
        sources.append((record.record_id, digest(native.core_snapshot(record))))
    activated = c.activation.activate_native(result.candidates)
    require(not activated and c.selector.select_native(activated) is None, 'eligible_trigger')
    snapshot = (session.session_id, window.window_id, window.end_tick,
                tuple(f.frame_id for f in window.frames), context_key(window),
                tuple(sources), fingerprint, configuration(c), owner.terminal_category)
    return RecoveryTrigger(digest(snapshot), experiment_owner, digest(snapshot), fingerprint,
                           configuration(c), context_key(window), tuple(sources))


@dataclass(frozen=True)
class RecoveryPermit:
    identity: str
    trigger: RecoveryTrigger
    commands: tuple
    max_intents: int
    max_actions: int
    max_ticks: int
    expires: float

    def __post_init__(self):
        require(type(self.trigger) is RecoveryTrigger, 'permit_trigger')
        native.scalar_tree((self.identity, self.commands, self.max_intents,
                            self.max_actions, self.max_ticks, self.expires))
        require(type(self.identity) is str and len(self.identity) == 36
                and self.commands in ((RIGHT,), (RIGHT, LEFT, RIGHT))
                and type(self.max_actions) is int and self.max_actions == len(self.commands)
                and type(self.max_intents) is int and self.max_intents == self.max_actions
                and type(self.max_ticks) is int and self.max_ticks == self.max_actions + 1
                and type(self.expires) is float and self.expires > 0, 'permit_bounds')


class ExperimentalAuthority:
    """Separately invoked opt-in authority. Identity registry, not digest authority.

    At most 8 permits/triggers; no eviction and no budget reset by a new session.
    Restart has an empty registry and rejects all previously issued objects.
    """
    def __init__(self):
        self._permits = {}
        self._triggers = set()

    def __copy__(self):
        raise TypeError('recovery_authority_noncopyable')

    def __deepcopy__(self, memo):
        raise TypeError('recovery_authority_noncopyable')

    def issue(self, trigger, *, owner, commands, opt_in=False, lifetime=30.):
        require(opt_in is True and type(trigger) is RecoveryTrigger and trigger.owner == owner,
                'authorization_denied')
        require(trigger.identity not in self._triggers and len(self._permits) < 8,
                'trigger_consumed')
        native.scalar_tree(commands)
        require(commands in ((RIGHT,), (RIGHT, LEFT, RIGHT)) and type(commands) is tuple,
                'schedule_denied')
        require(type(lifetime) in (float, int) and 0 < lifetime <= 60, 'lifetime_denied')
        permit = RecoveryPermit(str(uuid4()), trigger, commands, len(commands), len(commands),
                                len(commands) + 1, time.monotonic() + lifetime)
        self._permits[permit.identity] = (permit, 'issued')
        self._triggers.add(trigger.identity)
        return permit

    def reserve(self, permit, *, owner, trigger, store, config, context):
        require(type(permit) is RecoveryPermit, 'permit_missing')
        entry = self._permits.get(permit.identity)
        require(entry is not None and entry[0] is permit and entry[1] == 'issued', 'permit_replay')
        self._permits[permit.identity] = (permit, 'consumed')
        require(permit.trigger is trigger and trigger.owner == owner, 'permit_scope')
        require(time.monotonic() < permit.expires, 'permit_expired')
        require((store, config, context) == (trigger.store, trigger.config, trigger.context),
                'permit_stale')
        return permit


from clc.runtime.native_bounded_delivery import NativeDeliverySession
from clc.runtime.native_heart_session import NativeHeartTick
from clc.actuation.synthetic_exploration import (SyntheticExplorationPolicy,
    SyntheticExplorationConfig, SyntheticExplorationAuthorization)
from clc.transduction import VisualFieldTransducer
from clc.patterns import NFPWindow


class RecoverySession(NativeDeliverySession):
    """Separate explicit experimental driver, NOT NativeHeartSession fallback.

    Reuses delivery's owned sensor, coordinator and time adapter. The isolated
    driver owns pulse orchestration and the genuine journal/record handoff needed
    by RND-021. It never substitutes a retrieval result or a selector return value.
    """
    def __init__(self, components, *, authority, trigger, permit, owner):
        require(type(trigger) is RecoveryTrigger, 'trigger_type')
        self.authority, self.trigger, self.permit, self.owner_identity = authority, trigger, permit, owner
        self.state = 'new'
        self.physical_calls = 0
        self.observed = 0
        self._expected = trigger.context
        self._occurrences = set()
        self._acquisition_attempted = False
        require(permit is None or (type(permit) is RecoveryPermit
                and permit.max_actions in (1, 3) and permit.max_intents == permit.max_actions
                and permit.max_ticks == permit.max_actions + 1), 'permit_bounds')
        super().__init__(components, max_ticks=4 if permit is None else permit.max_ticks)

    def __copy__(self):
        raise TypeError('recovery_session_noncopyable')

    def __deepcopy__(self, memo):
        raise TypeError('recovery_session_noncopyable')

    def _deny_lifecycle(self, tick, window=None, recent=None):
        """Cancel this cycle for either control; never restart a paused permit.

        The pulse may retain genuine T+1 for a PREVIOUS action. If no such
        observation arrived, pending/unresolved stay intact, never claimed absent.
        No new actuator execution has begun at any caller of this method.
        """
        advancement = self.time_adapter.finish(actuator_advanced=False)
        self.state = 'lifecycle_denied'
        self.diagnostic = 'recovery_lifecycle_denied'
        self.records.append(NativeHeartTick(tick, window, recent, None, None,
                                            advancement, self.diagnostic))
        # Experimental terminal policy: STOP cancels; PAUSE also cancels this
        # finite recovery cycle. This does not change production Heart semantics.
        self.heart.stop(self.diagnostic)

    def _pulse(self, tick):
        self._inside_pulse = True
        c, intent = self.components, None
        try:
            self.time_adapter.open(tick)
            if tick == 0:
                # Burn before any external sensor/read/validation may fail. These
                # declared bindings are followed by actual fresh validation below.
                self.authority.reserve(self.permit, owner=self.owner_identity, trigger=self.trigger,
                    store=self.trigger.store, config=self.trigger.config, context=self.trigger.context)
            snapshot = self.sensor(tick)
            admission_after_dispatch = self.heart.admission_open
            if not admission_after_dispatch and snapshot is None:
                return self._deny_lifecycle(tick)
            require(snapshot is not None and snapshot.active_tick == tick
                    and snapshot.snapshot_id not in self._seen_snapshots, 'missing_actual_observation')
            frame = VisualFieldTransducer().transduce(snapshot, frame_id=f'{self.session_id}:visual:{tick}')
            window = NFPWindow(f'{self.session_id}:window:{tick}', (frame,))
            require(context_key(window) == self._expected, 'stale_context')
            self._seen_snapshots.add(snapshot.snapshot_id)
            recent = c.context_manager.observe_external_sensory_window(window)
            if tick:
                require(recent is not None and recent.execution_occurrence_id in self._unresolved
                        and recent.observation_tick == recent.action_tick + 1 == tick,
                        'missing_actual_t_plus_one')
                c.short_memory.remember(recent, current_tick=tick)
                self._unresolved.remove(recent.execution_occurrence_id)
                self.exploration.observe(recent)
                self.observed += 1
            self.delivery._trace(self._delivered_visual, 'native_admitted', window.window_id)
            if recent is not None:
                self.delivery._trace(self._delivered_visual, 'causal_observed', recent.transition_id)
            if not admission_after_dispatch or not self.heart.admission_open:
                return self._deny_lifecycle(tick, window, recent)
            fingerprint, _ = store_digest(c.retriever.store_path)
            require(fingerprint == self.trigger.store and configuration(c) == self.trigger.config,
                    'stale_state')
            if tick == 0:
                self.exploration = SyntheticExplorationPolicy(
                    SyntheticExplorationConfig(self.permit.identity, self.permit.commands,
                                               self.permit.max_intents, self.permit.max_actions),
                    SyntheticExplorationAuthorization(self.owner_identity, self.permit.identity,
                                                       self.permit.identity), self.session_id, c.world)
                self.state = 'reserved'
            require(time.monotonic() < self.permit.expires, 'permit_expired')
            execution = None
            if tick < self.permit.max_actions:
                if not self.heart.admission_open:
                    return self._deny_lifecycle(tick, window, recent)
                intent = self.exploration.issue(window, tick=tick,
                    pending=c.context_manager.pending_causal_transition, unresolved=self._unresolved)
                require(intent is not None and intent.command == self.permit.commands[tick], 'intent_denied')
                if not self.heart.admission_open:
                    return self._deny_lifecycle(tick, window, recent)
                execution = c.coordinator.execute_exploratory(intent, policy=self.exploration,
                    context_manager=c.context_manager, world=c.world, system_state=c.system_state)
                require(execution.status.value == 'action_executed_observation_pending'
                        and not execution.detail and execution.guard_passed
                        and execution.pending_transition is not None, 'execution_denied_or_uncertain')
                occurrence = execution.execution_occurrence_id
                require(occurrence not in self._occurrences, 'duplicate_occurrence')
                self._occurrences.add(occurrence)
                self._unresolved.add(occurrence)
                # Authorized deterministic synthetic sequence envelope. Checking the
                # next ACTUAL observation against this is a gate, not fabricated T+1.
                values = list(window.frames[0].values)
                column = values.index(1.)
                drive = intent.command[1] - intent.command[0]
                target = min(2, column + 1) if drive > 0 else max(0, column - 1)
                self._expected = ((1, 3), (tuple(float(i == target) for i in range(3)),))
            advancement = self.time_adapter.finish(actuator_advanced=execution is not None)
            self.records.append(NativeHeartTick(tick, window, recent, None, execution,
                                                advancement, 'scoped_recovery'))
            if execution is None:
                self.state = 'budget_complete'
        except BaseException:
            self.state = 'stopped'
            self.diagnostic = 'recovery_failed_no_retry'
            self.time_adapter.block()
            self.heart.stop('recovery_failed_no_retry')
            if self.exploration is not None and intent is not None:
                receipt = self.exploration.execution_receipt
                if receipt and receipt.apply_entry and receipt.execution_occurrence_id:
                    self._unresolved.add(receipt.execution_occurrence_id)
                self.exploration.recover_interruption(intent)
            raise
        finally:
            self._inside_pulse = False


def recovery_session(root, path, authority, trigger, permit, *, owner='owner', mode='active',
                     sample_enabled=None):
    template = native.make_episode(root, path, column=0, mode=mode, sample_enabled=sample_enabled)
    session = RecoverySession(template.components, authority=authority, trigger=trigger,
                              permit=permit, owner=owner)
    session.sample_enabled = sample_enabled
    original = session.components.world.apply_actuator_signal
    def apply(signal):
        session.physical_calls += 1
        return original(signal)
    # Instance-local factual instrumentation, not a new execution route.
    session.components.world.apply_actuator_signal = apply
    return session


def novelty(path, request, expected_fingerprint):
    fingerprint, state = store_digest(path)
    require(fingerprint == expected_fingerprint, 'stale_novelty_state')
    proposed = request.materialize_for_validation('0')
    for identity in state['experience']:
        record, _ = native.authoritative_record(path, identity)
        if record.context == proposed.context and record.action == proposed.action:
            require(record.effect != proposed.effect, 'semantic_duplicate')
            raise ValueError('semantic_conflict')
    return tuple(state['experience'])


def acquire(session, root, path, *, profile='mutating_memory', hook=None):
    from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
    from clc.experience.expsm_native_create import NFPExpSMCreateWriter
    from clc.runtime.memory_mutation_policy import policy_for_profile
    require(session.state == 'budget_complete' and not session._unresolved, 'incomplete_recovery')
    require(not session._acquisition_attempted, 'acquisition_already_attempted')
    session._acquisition_attempted = True
    writer = NFPExpSMCreateWriter(path, policy_for_profile(profile, memory_root=root,
                                 memory_is_temporary=True), failure_hook=hook)
    acquisition = BoundedNativeAcquisition(session, isolated_root=root, writer=writer)
    for transition in session.components.short_memory.snapshot():
        require(acquisition.admit(transition).status == 'admitted', 'admission_failed')
    acquisition.seal()
    supported = [c for c in acquisition.candidates if c.support_count >= 2]
    if len(supported) != 1:
        return acquisition, writer
    request = acquisition.prepare(supported[0].candidate_id)
    require(request is not None, 'proposal_denied')
    old_ids = novelty(path, request, session.trigger.store)
    old = tuple(native.authoritative_record(path, i)[0] for i in old_ids)
    # Single call only. WRITE_FAILED is terminal regardless of retry_safe.
    result = acquisition.create(test_owner_authorized=True)
    require(result is not None and result.status.value in ('created', 'readback_failed')
            and acquisition.readback is not None
            and acquisition.readback.status.value == 'confirmed_persisted', 'create_unconfirmed_no_retry')
    require(tuple(native.authoritative_record(path, i)[0] for i in old_ids) == old,
            'old_record_changed')
    return acquisition, writer


def reevaluate(root, path):
    """Fresh declared left context, ordinary session, one guarded remembered action."""
    session = native.make_episode(root, path, column=0)
    traces = {}
    from contextlib import ExitStack
    with ExitStack() as stack:
        for obj, name, key in ((session.components.retriever, 'retrieve', 'retrieval'),
                               (session.components.activation, 'activate_native', 'activation'),
                               (session.components.selector, 'select_native', 'selection'),
                               (session.components.coordinator, 'execute', 'execution'),
                               (session.components.world, 'apply_actuator_signal', 'physical')):
            stack.enter_context(native._observe_once(obj, name, traces, key))
        session.run()
    return session, traces


def experiment(root):
    """Explicit R0-R4 demonstration. R5-R7 are permanent verifier/regression cases."""
    root = native.temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    pair = native.acquire_pair(root / 'acquisition')
    baseline = native.trajectory(root / 'R0', pair, arm='MIXED', observed=False)
    snapshot = (root / 'R0/competition.json').read_bytes()
    result = {'R0': {k: baseline[k] for k in ('terminal', 'occurrences', 'rows')}}
    for name, commands in (('R1', None), ('R2', (RIGHT,)), ('R3', (RIGHT, LEFT, RIGHT))):
        arm = root / name
        arm.mkdir()
        path = arm / 'store.json'
        path.write_bytes(snapshot)
        terminal = native.make_episode(arm, path, column=0)
        records = tuple(native.authoritative_record(path, i)[0] for i in ('1', '2'))
        owner = native.NativeShadowEpisode(terminal, root=arm, acquired_records=records,
            column=0, experiment=str(uuid4()), arm='MIXED', ordinal=4)
        owner.observe()
        trigger = detect(terminal, owner, name)
        authority = ExperimentalAuthority()
        permit = None if commands is None else authority.issue(trigger, owner=name,
                                                          commands=commands, opt_in=True)
        session = recovery_session(arm, path, authority, trigger, permit, owner=name)
        if commands is None:
            try:
                session.run()
            except ValueError as error:
                require(str(error) == 'permit_missing', 'unexpected_denial')
            require(session.physical_calls == 0 and path.read_bytes() == snapshot, 'denial_mutation')
            result[name] = {'state': session.state, 'physical': 0}
            continue
        session.run()
        acquisition, writer = acquire(session, arm, path)
        result[name] = dict(state=session.state, physical=session.physical_calls,
            observations=session.observed, occurrences=sorted(session._occurrences),
            supports=[c.support_count for c in acquisition.candidates],
            create=acquisition.create_result.status.value if acquisition.create_result else None,
            record=acquisition.create_result.record_id if acquisition.create_result else None,
            readback=acquisition.readback.status.value if acquisition.readback else None,
            transitions=[dict(occurrence=t.execution_occurrence_id, action=t.action_frame.values,
                before=t.before_sensory_window.frames[0].values,
                after=t.after_sensory_window.frames[0].values,
                ticks=(t.action_tick, t.observation_tick)) for t in session.components.short_memory.snapshot()])
        if name == 'R3':
            ordinary, traces = reevaluate(arm, path)
            selected = traces['selection'][1]
            result['R4'] = dict(source=selected.source_experience_id if selected else None,
                activation=selected.activation if selected else None,
                candidates=len(traces['retrieval'][1].candidates),
                actual_t_plus_one=[t.after_sensory_window.frames[0].values
                                   for t in ordinary.components.short_memory.snapshot()],
                ordinary_execution='physical' in traces, exploration=ordinary.exploration is not None)
    return result


if __name__ == '__main__':
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory(prefix='rnd028-experiment-') as directory:
        print(json.dumps(experiment(Path(directory) / 'run'), ensure_ascii=False, indent=2))

