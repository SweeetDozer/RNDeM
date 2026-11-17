"""RND-033/D: prospective, authority-free, single-memory observational capture.

Only fatigue criterion v1 and serialized module composition are supported. No
learning, persistence, causal hypothesis, utility, goal or selection integration.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
from dataclasses import dataclass, fields
import inspect
import hashlib
import json
from pathlib import Path
import tempfile
from types import MethodType
import weakref
from uuid import uuid4

from scenarios import native_need_epistemic_grounding as g
from clc.action.action_candidate import ActionCandidate
from clc.action.action_candidate_field import ActionCandidateField
from clc.action.action_proposer import ActionProposer
from clc.action.decision_selector import DecisionSelector
from clc.action.internal_action_executor import InternalActionExecutor
from clc.system.mode_action_guard import ModeActionGuard
from clc.field.active_pattern import ActivePattern

MAX_INPUT, MAX_OUTPUT, MAX_NODES, MAX_DEPTH = 1048576, 131072, 30000, 24
MAX_CAPTURES, MAX_ACTIONS, MAX_EFFECTS, MAX_EVENTS, MAX_REFS = 4, 4, 8, 64, 16
CRITERION = 'homeostasis:fatigue:branch'
ORIGINS = (g.COMPOSITION, g.CONTROLLED, g.FIXTURE)
# These native structural keys must never be supplied by source metadata. The
# CLOSED selector merges that metadata into its audit and decision payload.
_RESERVED_SELECTION_KEYS = frozenset((
    'candidate_id', 'action_pattern', 'selected', 'final_score', 'score_breakdown',
    'activation', 'confidence', 'urgency', 'risk', 'cost', 'source_pattern_ids',
    'source_event_ids', 'decision_id', 'decision_pattern_id', 'candidate_score',
    'candidate_activation', 'system_mode_at_selection', 'ttl', 'selected_action',
    'decision_candidate_audit_snapshot', 'guard_candidate_audit_snapshot',
    'expsm_candidate_snapshot'))
_ENTRYPOINTS = ((DecisionSelector, 'select', DecisionSelector.select),
               (InternalActionExecutor, 'run', InternalActionExecutor.run),
               (ModeActionGuard, 'is_allowed', ModeActionGuard.is_allowed),
               (g.NeuromodulationModule, 'run', g.NeuromodulationModule.run),
               (g.NeuromodulationModule, 'run_effects', g.NeuromodulationModule.run_effects),
               (g.NeuromodulationModule, 'run_outcomes', g.NeuromodulationModule.run_outcomes),
               (g.HomeostasisModule, 'run', g.HomeostasisModule.run))


def _encode(value, limit=MAX_INPUT):
    """Reject unknown exact types before any user equality/hash/format hook."""
    nodes = size = 0
    def walk(v, depth):
        nonlocal nodes, size
        nodes += 1
        g.require(nodes <= MAX_NODES and depth <= MAX_DEPTH, 'scalar_budget')
        t = type(v)
        if t is tuple:
            g.require(len(v) <= MAX_NODES - nodes, 'scalar_budget')
            size += len(v) + 2
            for x in v: walk(x, depth + 1)
        elif t is str:
            g.require(len(v) <= 1024, 'text_budget')
            size += len(v.encode('utf-8')) + 2
        elif t is int:
            g.require(v.bit_length() <= 64, 'integer_budget')
            size += 22
        elif t is float:
            g.require(g.math.isfinite(v), 'nonfinite')
            size += 26
        elif t is bool or v is None:
            size += 5
        else:
            raise g.Invalid('non_builtin_scalar')
        g.require(size <= limit, 'byte_budget')
    walk(value, 0)
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False,
                     separators=(',', ':')).encode('utf-8')
    g.require(len(raw) <= limit, 'byte_budget')
    return raw, nodes


def scalar(value, limit=MAX_INPUT):
    return _encode(value, limit)[0]


@dataclass(frozen=True)
class RegulatoryExperienceReceipt:
    identity: str
    owner: str
    session: str
    memory_scope: str
    capture: str
    origin: str
    criterion: str
    criterion_version: int
    threshold: float
    need_pre: tuple
    need_source: tuple
    action_pre: tuple
    pre_order: int
    decision: tuple
    candidate: tuple
    guard: tuple
    execution: tuple
    effects: tuple
    applications: tuple
    post: tuple
    post_event: tuple
    post_order: int
    intervening_events: tuple
    measurements: tuple
    statuses: tuple
    confounders: tuple
    missing: tuple
    complete: bool
    timeline: tuple
    horizon: str = 'EXPLICIT_END_OF_CAPTURE'
    authority: str = 'none'
    context: tuple = ()
    source_kind: str = 'TRUSTED_SERIALIZED_MODULE_OBSERVER'
    consumptions: tuple = ()
    selection_witness: tuple = ()
    horizon_declaration: tuple = ()
    decision_consumption: tuple = ()


@dataclass(frozen=True)
class CaptureReport:
    owner: str
    session: str
    status: str
    receipts: tuple
    source_events: tuple
    reasons: tuple
    distinct_action_occurrences: int
    authority: str = 'none'


_RECEIPT, _REPORT = RegulatoryExperienceReceipt, CaptureReport
_RF = tuple(f.name for f in fields(_RECEIPT))
_TF = tuple(f.name for f in fields(_REPORT))


def pack(obj):
    if type(obj) is _RECEIPT:
        return tuple(getattr(obj, k) for k in _RF)
    g.require(type(obj) is _REPORT, 'report_type')
    g.require(type(obj.receipts) is tuple and len(obj.receipts) <= MAX_CAPTURES, 'receipt_budget')
    return (obj.owner, obj.session, obj.status, tuple(pack(r) for r in obj.receipts),
            obj.source_events, obj.reasons, obj.distinct_action_occurrences, obj.authority)


def _reserve():
    return _REPORT('', '', 'BLOCKED', (), (), ('diagnostic_failure',), 0)


def _safe_failure(obj):
    # Independent of projection/serialization/formatting and public constructors.
    if type(obj) is not _REPORT or not all(k in vars(obj) for k in _TF): return False
    return (type(obj) is _REPORT and type(obj.owner) is str and obj.owner == ''
            and type(obj.session) is str and obj.session == ''
            and type(obj.status) is str and obj.status == 'BLOCKED'
            and type(obj.receipts) is tuple and len(obj.receipts) == 0
            and type(obj.source_events) is tuple and len(obj.source_events) == 0
            and type(obj.reasons) is tuple and len(obj.reasons) == 1
            and type(obj.reasons[0]) is str and obj.reasons[0] == 'diagnostic_failure'
            and type(obj.distinct_action_occurrences) is int and obj.distinct_action_occurrences == 0
            and type(obj.authority) is str and obj.authority == 'none')


def operation(op, stored=False):
    value = g.GroundingOwner._operation(op, stored=stored)
    scalar(value)
    return value


class CaptureOwner:
    """Trusted serialized observer; never a permit or a production memory owner.

    Native objects are held only by local instrumentation closures, or weak refs.
    Private retained canonical payloads authenticate issued caller-visible views.
    """
    def __init__(self):
        self.identity = 'rnd033:' + str(uuid4())
        self.session = 'capture-session:' + str(uuid4())
        self.scope = 'target-memory:' + str(uuid4())
        self.grounding = g.GroundingOwner()
        self.failure = None
        self._failure = None
        self._issued = ()
        self._reports = ()
        self._terminal = None
        self._events = ()
        self._returns = ()
        self._attempts = ()
        self._memory = None
        self._collection = None
        self._frontier = ()
        self._last_tone = ()
        self._tone_ref = None
        self._clock = 0
        self._bytes = 0
        self._nodes = 0
        self._effects = 0
        self._actions = 0
        self._need_calls = 0
        self._active = False
        self._origin = None
        self._effect_inputs = ()
        self._horizon_tick = None
        self._horizon_order = 0
        self._live_effects = ()
        self._selection_pins = ()
        self._live_decisions = ()

    def fail(self):
        self._live_effects = ()
        self._selection_pins = ()
        self._live_decisions = ()
        if self.failure is None:
            self.grounding.fail()
        if not _safe_failure(self._failure): self._failure = _reserve()
        self.failure = self._failure
        return self._failure

    def _healthy(self):
        if self.failure is not None: return False
        for obj, raw in self._issued + self._reports:
            g.require(scalar(pack(obj), MAX_OUTPUT) == raw, 'issued_payload_changed')
        g.require(self.grounding.failure is None, 'need_capture_failure')
        return True

    def _diag(self, fn, *args):
        if self.failure is not None: return None
        result = None
        try:
            if self._healthy(): result = fn(*args)
        except BaseException:
            self.fail()
        return result

    def _order(self):
        self._clock += 1
        return self._clock

    def _retain(self, value):
        raw, nodes = _encode(value)
        g.require(self._bytes + len(raw) <= MAX_INPUT, 'retained_byte_budget')
        g.require(self._nodes + nodes <= MAX_NODES, 'retained_node_budget')
        self._bytes += len(raw)
        self._nodes += nodes
        self._terminal = None

    def _check_memory(self, memory):
        g.require(type(memory) is g.ContextMemory and self._memory is not None
                  and self._memory() is memory, 'foreign_memory')
        g.require(type(memory.events) is list and len(memory.events) <= MAX_EVENTS
                  and id(memory.events) == self._collection, 'event_collection')
        g.require(len(memory.events) == len(self._frontier), 'unobserved_event')
        for event, (ref, raw) in zip(memory.events, self._frontier):
            g.require(ref() is event and scalar(operation(event, True)) == raw, 'prefix_changed')
        g.require(g.tone_payload(memory.tone_state) == self._last_tone, 'unobserved_state')
        g.require(self._tone_ref is not None and self._tone_ref() is memory.tone_state,
                  'foreign_equal_state')

    def _prepare(self, memory, neuro, homeostasis, active, selector, executor, guard, origin):
        g.require(not self._active, 'nested_observer')
        g.require(not any(not a['closed'] for a in self._attempts), 'open_capture_reentry')
        g.require(type(origin) is str and origin in ORIGINS, 'unsupported_origin')
        for obj, cls in ((memory, g.ContextMemory), (neuro, g.NeuromodulationModule),
                         (homeostasis, g.HomeostasisModule), (active, g.ActiveContextField),
                         (selector, DecisionSelector), (executor, InternalActionExecutor),
                         (guard, ModeActionGuard)):
            g.require(type(obj) is cls, 'adapter_types')
        for cls, name, native in _ENTRYPOINTS:
            obj = next(v for v in (selector, executor, guard, neuro, homeostasis) if type(v) is cls)
            method = getattr(obj, name)
            g.require(type(method) is MethodType and method.__self__ is obj
                      and method.__func__ is native, 'ordinary_native_entrypoint_required')
        if self._memory is None:
            g.require(type(memory.events) is list and len(memory.events) == 0
                      and g.tone_payload(memory.tone_state) == g.tone_payload(g.ToneState()),
                      'prospective_empty_default_required')
            self._memory = weakref.ref(memory)
            self._collection = id(memory.events)
            self._last_tone = g.tone_payload(memory.tone_state)
            self._tone_ref = weakref.ref(memory.tone_state)
            self._origin = origin
        else:
            self._check_memory(memory)
            g.require(origin == self._origin, 'origin_changed')

    @staticmethod
    def _native_method(obj, name, native):
        method = getattr(obj, name)
        g.require(type(method) is MethodType and method.__self__ is obj
                  and method.__func__ is native, 'native_input_provider_required')

    def _consumer_pre(self, memory, module, tick):
        # In this serialized native window these exact implementations have no
        # callback between admission and processing of validated builtin packets.
        # Unsupported accessors still run natively, but cannot issue evidence.
        self._native_method(memory, 'get_recent_effects', g.ContextMemory.get_recent_effects)
        self._native_method(memory, 'get_current_tone', g.ContextMemory.get_current_tone)
        self._native_method(memory.tone_state, 'shifted', g.ToneState.shifted)
        g.require(type(memory.effects) is list and len(memory.effects) <= MAX_EFFECTS,
                  'consumer_input_budget')
        inputs, versions = [], []
        for packet in memory.effects[-8:]:
            g.require(type(packet) is dict, 'consumer_packet_type')
            saved = g.project(packet); scalar(saved)
            if packet.get('_event_tick') != tick or packet.get('effect_id') in module._handled_effect_ids:
                continue  # Native-filtered input is never labelled processed.
            source = next((v for v in self._effect_inputs if v[0] == id(packet)), None)
            g.require(any(p is packet for p in self._live_effects) and source is not None
                      and source[1] == saved and source[3]() is not None, 'consumption_unverified')
            event = next((v for v in self._events if v[1][0][0] == source[2]), None)
            g.require(event is not None and event[2] == 'executor.run', 'consumer_source_occurrence')
            inputs.append(packet['effect_id'])
            versions.append((packet['effect_id'], source[2], event[0], saved))
        g.require(len(set(inputs)) == len(inputs), 'duplicate_consumption')
        return tuple(inputs), tuple(versions)

    def _record_consumption(self, pre_order, consumed, versions, result):
        if not consumed: return
        for a in self._attempts:
            if a['closed']: continue
            own = tuple(v[2] for _, v in a['effect_objects'])
            if own and any(v in own for v in consumed):
                g.require(set(consumed) == set(own)
                          and all((v[1], v[2]) in a['effect_commits'] for v in versions),
                          'processed_source_binding')
                witness = (self.scope, pre_order, versions, tuple(op.op_id for op in result),
                           'PROCESSED_NATIVE_SERIALIZED')
                self._retain(witness)
                a['consumptions'] += (witness,)

    def _producer_pre(self, memory, args, kwargs, label):
        self._check_memory(memory)
        actual_memory = args[1] if len(args) > 1 else kwargs.get('memory')
        tick = args[0] if args else kwargs.get('tick')
        g.require(actual_memory is memory and type(tick) is int and tick >= 0, 'producer_call_scope')
        if label == 'homeostasis.run':
            # RND-032 issues both fatigue and tension snapshots per call.
            g.require(self._need_calls < 2, 'underlying_need_budget')
            self._need_calls += 1
        return self._last_tone, self._order()

    def _returned(self, memory, label, before, result, pre_order=0, consumed=(), versions=()):
        self._check_memory(memory)
        g.require(type(result) is list and len(result) <= MAX_EFFECTS, 'native_return_count')
        g.require(len(self._returns) + len(result) <= 64, 'return_budget')
        for op in result:
            saved = operation(op)
            self._retain(saved)
            self._returns += ((weakref.ref(op), saved, label, before, self._order(), pre_order, consumed, versions),)

    def _before_add(self, memory, op):
        self._check_memory(memory)
        g.require(len(memory.events) < MAX_EVENTS, 'event_budget')
        saved = operation(op)
        g.require(not any(p[1][0][0] == op.op_id for p in self._events), 'replayed_operation')
        g.require(not self._events or op.tick >= self._events[-1][1][0][1], 'backdated_event')
        row = next((r for r in self._returns if r[0]() is op), None)
        if row is not None: g.require(saved == row[1], 'changed_return_operation')
        decision_prefix = None
        if op.marker == g.OperationMarker.INTERNAL_DECISION:
            g.require(type(memory.decisions) is list and len(memory.decisions) < MAX_CAPTURES,
                      'decision_side_list_budget')
            decision_prefix = (id(memory.decisions), tuple(memory.decisions),
                               g.project(memory.decisions))
            scalar(decision_prefix[2])
        return (tuple(self._frontier), saved, row, g.tone_payload(memory.tone_state),
                self._order(), decision_prefix)

    def _after_add(self, memory, op, before):
        prefix, saved, row, old_tone, entered, decision_prefix = before
        g.require(self._memory() is memory and type(memory.events) is list
                  and id(memory.events) == self._collection
                  and len(memory.events) == len(prefix) + 1, 'fresh_target_count')
        for event, (ref, raw) in zip(memory.events, prefix):
            g.require(ref() is event and scalar(operation(event, True)) == raw, 'fresh_prefix')
        g.require(operation(op) == saved, 'application_operation_changed')
        event = memory.events[-1]
        g.require(event is not op and not any(ref() is event for ref, _ in prefix)
                  and operation(event, True) == saved, 'fresh_event_membership')
        if op.marker == g.OperationMarker.INTERNAL_ACTION_EFFECT:
            g.require(type(memory.effects) is list and 0 < len(memory.effects) <= MAX_EFFECTS
                      and len(self._effect_inputs) < MAX_EFFECTS,
                      'effect_side_list_budget')
            packet = memory.effects[-1]
            expected = dict(event.payload)
            g.require(type(packet) is dict and g.project(packet) == g.project(expected), 'effect_side_append')
            source_packet = g.project(packet)
            self._retain(source_packet)
            self._effect_inputs += ((id(packet), source_packet, op.op_id, weakref.ref(event)),)
            self._live_effects += (packet,)
        tone = g.tone_payload(memory.tone_state)
        if op.marker == g.OperationMarker.NEUROMODULATION_UPDATE:
            g.require(type(op.payload.get('tone_state')) is g.ToneState
                      and memory.tone_state is op.payload['tone_state']
                      and event.payload['tone_state'] is op.payload['tone_state'], 'actual_tone_identity')
        else:
            g.require(tone == old_tone, 'unrelated_event_changed_state')
        order = self._order()
        source = row[2] if row else 'UNVERIFIED_PRODUCER'
        packet = (order, saved, source, old_tone, tone, entered, row[5] if row else None)
        self._retain(packet)
        self._events += (packet,)
        self._frontier += ((weakref.ref(event), scalar(saved)),)
        self._last_tone = tone
        self._tone_ref = weakref.ref(memory.tone_state)
        for a in self._attempts:
            if a['closed']: continue
            if a['decision_ref'] is not None and a['decision_ref']() is op:
                # Native add_event legitimately materializes a new stored event
                # and a mutable side-list packet. Witness that actual transfer;
                # neither equal bytes nor a caller-copyable token issues it.
                collection, previous, previous_payload = decision_prefix
                g.require(row is not None and row[2] == 'selector.select'
                          and type(memory.decisions) is list
                          and id(memory.decisions) == collection
                          and len(memory.decisions) == len(previous) + 1
                          and all(v is p for v, p in zip(memory.decisions, previous))
                          and g.project(memory.decisions[:-1]) == previous_payload,
                          'decision_native_handoff')
                decision_packet = memory.decisions[-1]
                transferred = g.project(decision_packet); scalar(transferred)
                g.require(type(decision_packet) is dict
                          and transferred == g.project(dict(event.payload))
                          and a['selection_witness'], 'issued_decision_transfer')
                g.require(len(self._live_decisions) < MAX_CAPTURES, 'decision_pin_budget')
                self._live_decisions += (decision_packet,)
                a['decision_packet_id'] = id(decision_packet)
                a['decision_collection'] = collection
                a['decision_handoff'] = (self.identity, self.session, a['identity'], self.scope,
                    a['selection_witness'], op.op_id, order, transferred)
                self._retain(a['decision_handoff'])
                a['decision_commit'] = (op.op_id, order)
            for ref, effect in a['effect_objects']:
                if ref() is op: a['effect_commits'] += ((op.op_id, order),)
            if op.marker == g.OperationMarker.NEUROMODULATION_UPDATE and row is not None:
                effect_ids = tuple(v[2] for _, v in a['effect_objects'])
                ids = op.payload.get('based_on_effect_ids', ())
                g.project(ids)
                scalar(tuple(ids))
                if row[2] == 'neuro.run_effects' and effect_ids and any(i in effect_ids for i in ids):
                    g.require(type(ids) in (tuple, list) and len(ids) == len(set(ids))
                              and tuple(ids) == row[6] and set(ids) == set(effect_ids),
                              'exact_consumption_required')
                    g.require(len(a['effect_commits']) == len(a['effect_objects']), 'effect_not_applied')
                    g.require(all((v[1], v[2]) in a['effect_commits'] for v in row[7]),
                              'processed_source_binding')
                    g.require(any(v[1] == row[5] and v[2] == row[7] and op.op_id in v[3]
                                  for v in a['consumptions']), 'consumption_invocation_binding')
                    a['applications'] += ((op.op_id, order, self.scope, source,
                                            old_tone, tone, tuple(ids), len(prefix), len(memory.events)),)

    def _selector_pre(self, memory, tick, field, state, guard, expected_guard, active, selector_config):
        self._check_memory(memory)
        scalar((tick,))
        g.require(type(tick) is int and tick >= 0 and type(field) is ActionCandidateField
                  and type(state) is g.SystemState and guard is expected_guard, 'selector_scope')
        g.require(not any(not a['closed'] for a in self._attempts), 'overlapping_capture')
        g.require(len(self._attempts) < MAX_CAPTURES, 'capture_budget')
        g.require(type(active) is g.ActiveContextField and type(active._patterns) is dict
                  and len(active._patterns) <= MAX_REFS, 'context_budget')
        context = []
        for key, pattern in active._patterns.items():
            g.require(type(key) is str and type(pattern) is ActivePattern, 'context_type')
            context.append(tuple((f.name, g.project(getattr(pattern, f.name))) for f in fields(ActivePattern)))
        context = (('active_patterns', tuple(context)), ('system_state', g.project(vars(state))),
                   ('selector_config', selector_config))
        scalar(context)
        self._native_method(field, 'get_top_candidates', ActionCandidateField.get_top_candidates)
        self._native_method(field, 'is_suppressed', ActionCandidateField.is_suppressed)
        self._native_method(field, 'suppress', ActionCandidateField.suppress)
        self._native_method(guard, 'adjust_candidate', ModeActionGuard.adjust_candidate)
        g.require(type(field._candidates) is dict and len(field._candidates) <= 20, 'candidate_budget')
        candidates, members = [], []
        for key, candidate in field._candidates.items():
            g.require(type(key) is str and type(candidate) is ActionCandidate, 'candidate_type')
            packet = tuple((f.name, g.project(getattr(candidate, f.name))) for f in fields(ActionCandidate))
            scalar(packet)
            metadata = dict(dict(packet)['source_metadata'])
            g.require(not any(k in _RESERVED_SELECTION_KEYS for k in metadata), 'reserved_source_metadata')
            candidates.append(packet)
            members.append((key, weakref.ref(candidate)))
        candidate_ids = tuple(dict(v)['candidate_id'] for v in candidates)
        g.require(all(type(v) is str for v in candidate_ids)
                  and len(set(candidate_ids)) == len(candidate_ids), 'ambiguous_candidate_identity')
        self._selection_pins = tuple(field._candidates.values())
        need = None
        for obj in reversed(self.grounding.needs):
            self.grounding._member(obj, g.NeedReceipt)
            if obj.criterion == CRITERION and obj.status == 'VERIFIED_NEED':
                need = obj
                break
        missing = []
        if need is not None:
            g.require(need.version == 1 and type(need.version) is int
                      and type(need.source_binding) is tuple and len(need.source_binding) == 3
                      and need.source_binding[1] == self.grounding._memory_scope(memory)
                      and need.complete and need.threshold == .6, 'need_contract_binding')
            row = next((p for p in self._events if p[1][0][0] == need.source_event), None)
            g.require(row is not None and row[2] == 'homeostasis.run'
                      and row[3] == need.state and type(row[6]) is int
                      and tick >= need.tick, 'need_source_application')
            g.require(dict(self._last_tone)['fatigue'] == need.observed, 'need_stale')
        else: missing.append('NO_VERIFIED_NEED_PRE')
        start = next(i for i, p in enumerate(self._events) if p is row) if need else len(self._events)
        order = self._order()
        a = dict(identity='capture:' + str(uuid4()), need=g.pack(need) if need else (),
                 need_state=need.state if need else (), need_order=row[6] if need else order,
                 action_pre=self._last_tone, pre_order=order, start=start,
                 decision=(), decision_ref=None, decision_commit=(), candidates=tuple(candidates),
                 decision_packet_id=None, decision_collection=None,
                 decision_handoff=(), decision_consumption=(),
                 context=context, field_ref=weakref.ref(field), members=tuple(members),
                 horizon=(self.identity, self.session, self._horizon_order, self._horizon_tick),
                 selection_witness=(), consumptions=(),
                 candidate=(), guards=(), execution=(), effect_objects=(), effects=(),
                 effect_commits=(), applications=(), closed=False, missing=tuple(missing),
                 decision_order=0, tick=tick)
        self._attempts += (a,)
        self._retain((a['need'], a['action_pre'], a['candidates'], context, a['horizon']))
        return a

    def _selector_post(self, a, op):
        if op is None:
            self._selection_pins = ()
            return
        # Capture the original return before the caller can inspect/replace it.
        # The native audit is structural evidence only in this admitted scope:
        # metadata collisions were rejected and field input stayed unchanged.
        saved = operation(op)
        field = a['field_ref']()
        g.require(field is not None and type(field._candidates) is dict
                  and len(field._candidates) == len(a['members']), 'selection_field_membership')
        g.require(all(type(k) is str and type(v) is ActionCandidate
                      for k, v in field._candidates.items()), 'selection_member_types')
        selected_action = op.payload.get('decision_pattern_id')
        for (key, ref), original in zip(a['members'], a['candidates']):
            candidate = field._candidates.get(key)
            g.require(ref() is not None and type(candidate) is ActionCandidate, 'selection_member_changed')
            current = tuple((f.name, g.project(getattr(candidate, f.name))) for f in fields(ActionCandidate))
            scalar(current)
            # The unchanged native suppress() replaces every candidate of the
            # selected action with activation * .35. This is an explicit native
            # transformation, not source mutation or a new selected occurrence.
            if dict(original)['pattern_id'] == selected_action:
                expected = tuple((k, max(0., min(1., v * .35))) if k == 'activation' else (k, v)
                                 for k, v in original)
            else:
                g.require(candidate is ref(), 'selection_foreign_member')
                expected = original
            g.require(current == expected, 'selection_input_changed')
        g.require(op.marker == g.OperationMarker.INTERNAL_DECISION
                  and op.source_module == 'decision_selector' and op.tick == a['tick'], 'ordinary_decision')
        audit = op.payload.get('decision_candidate_audit_snapshot', ())
        detached = g.project(audit); scalar(detached)
        selected = tuple(dict(v) for v in detached if dict(v).get('selected') is True)
        g.require(len(selected) == 1, 'selected_candidate_witness')
        chosen = selected[0]
        candidate = next((v for v in a['candidates'] if dict(v)['candidate_id'] == chosen['candidate_id']), None)
        g.require(candidate is not None and dict(candidate)['pattern_id'] == op.payload['decision_pattern_id'],
                  'candidate_source')
        original = dict(candidate)
        for key in ('source_pattern_ids', 'source_event_ids', 'activation', 'risk', 'cost'):
            g.require(g.project(original[key]) == chosen[key], 'selected_input_source')
        metadata = dict(original['source_metadata'])
        g.require(all(chosen.get(k) == v for k, v in metadata.items())
                  and chosen.get('source') == metadata.get('source'), 'selected_metadata')
        g.require(original['created_at_tick'] <= a['tick'] and original['updated_at_tick'] <= a['tick']
                  and (original['expires_at_tick'] is None or original['expires_at_tick'] >= a['tick']),
                  'stale_candidate')
        for key in ('activation', 'confidence', 'urgency', 'risk', 'cost'):
            g.require(op.payload.get(key) == round(chosen[key], 3), 'decision_selected_values')
        for key in ('source_pattern_ids', 'source_event_ids'):
            g.require(g.project(op.payload.get(key)) == chosen[key], 'decision_selected_source')
        g.require(all(g.project(op.payload.get(k)) == v for k, v in metadata.items()), 'decision_source_metadata')
        a['candidate'] = candidate
        a['decision'] = saved
        a['decision_ref'] = weakref.ref(op)
        a['decision_order'] = self._order()
        a['selection_witness'] = (self.identity, self.session, a['identity'], a['pre_order'],
            a['decision_order'], original['candidate_id'], op.payload['decision_id'], op.op_id,
            'ORIGINAL_NATIVE_SELECTOR_RETURN')
        self._retain(a['selection_witness'])
        self._returned_decision(op, saved)
        self._selection_pins = ()

    def _returned_decision(self, op, saved):
        self._retain(saved)
        self._returns += ((weakref.ref(op), saved, 'selector.select', (), self._clock, self._clock),)

    def _executor_pre(self, memory, tick, state, guard, expected_guard, executor):
        self._check_memory(memory)
        scalar((tick,)); g.require(type(tick) is int and type(state) is g.SystemState
                                 and guard is expected_guard, 'executor_scope')
        pending = tuple(a for a in self._attempts if not a['closed'] and a['decision']
                        and not a['execution'])
        g.require(len(pending) <= 1, 'ambiguous_executor_scope')
        if not pending: return None
        a = pending[0]
        g.require(a['decision_commit'] and a['selection_witness']
                  and a['selection_witness'][6] == dict(a['decision'][2])['decision_id']
                  and tick >= a['tick'], 'decision_not_committed')
        self._native_method(memory, 'get_recent_decisions', g.ContextMemory.get_recent_decisions)
        g.require(type(memory.decisions) is list and len(memory.decisions) <= MAX_CAPTURES
                  and id(memory.decisions) == a['decision_collection']
                  and type(executor.handled_decision_ids) is set
                  and len(executor.handled_decision_ids) <= MAX_EVENTS
                  and all(type(v) is str for v in executor.handled_decision_ids)
                  and type(executor.actions) is dict, 'executor_input_scope')
        eligible = []
        # Exact native getter returns this bounded slice with original members.
        # In the trusted serialized native implementation there is no callback
        # before each packet's decision/action fields are read and marked handled.
        for packet in memory.decisions[-8:]:
            g.require(type(packet) is dict, 'decision_input_type')
            snapshot = g.project(packet); scalar(snapshot)
            decision_id, action = packet.get('decision_id'), packet.get('decision_pattern_id')
            if not decision_id or decision_id in executor.handled_decision_ids:
                continue
            if executor.actions.get(action) is None: continue
            g.require(a['decision_handoff']
                      and id(packet) == a['decision_packet_id']
                      and any(packet is p for p in self._live_decisions)
                      and snapshot == a['decision_handoff'][7], 'unverified_executor_decision')
            eligible.append(snapshot)
        g.require(len(eligible) <= 1, 'ambiguous_consumed_decision')
        if not eligible: return None
        order = self._order()
        return a, order, g.project(vars(state)), eligible[0]

    def _guard_result(self, entry, action, state, tick, result):
        if entry is None: return
        scalar((action, tick, result))
        g.require(type(result) is bool and type(state) is g.SystemState, 'guard_return')
        a = entry[0]
        g.require(action == dict(a['decision'][2])['decision_pattern_id'], 'guard_action_binding')
        a['guards'] += ((action, tick, result, self._order(), g.project(vars(state))),)

    def _executor_post(self, memory, entry, result, executor):
        if entry is None: return
        a, order, state, consumed = entry
        self._check_memory(memory)
        self._native_method(memory, 'get_recent_decisions', g.ContextMemory.get_recent_decisions)
        g.require(type(memory.decisions) is list and len(memory.decisions) <= MAX_CAPTURES
                  and id(memory.decisions) == a['decision_collection'], 'decision_consumption_window')
        packet = next((p for p in memory.decisions if id(p) == a['decision_packet_id']), None)
        g.require(packet is not None and any(packet is p for p in self._live_decisions)
                  and g.project(packet) == consumed and type(executor.handled_decision_ids) is set
                  and dict(consumed)['decision_id'] in executor.handled_decision_ids,
                  'decision_not_consumed')
        g.require(type(result) is list and len(result) <= MAX_EFFECTS, 'effect_return_budget')
        decision_id = dict(a['decision'][2])['decision_id']
        matches = []
        for op in result:
            saved = operation(op)
            if op.marker == g.OperationMarker.INTERNAL_ACTION_EFFECT:
                g.require(op.source_module == 'internal_action_executor'
                          and op.payload.get('source_decision_id') == decision_id
                          and op.payload.get('source_action_pattern_id') == dict(a['decision'][2])['decision_pattern_id'],
                          'effect_decision_binding')
                matches.append((op, saved))
        if matches:
            g.require(len(a['guards']) == 1 and a['guards'][0][2] is True, 'actual_guard_missing')
            g.require(self._actions < MAX_ACTIONS and self._effects + len(matches) <= MAX_EFFECTS, 'action_effect_budget')
            self._actions += 1; self._effects += len(matches)
            a['execution'] = ('execution:' + str(uuid4()), order, state, self._order())
            a['effect_objects'] = tuple((weakref.ref(op), (saved, self._clock, op.payload['effect_id'])) for op, saved in matches)
            a['effects'] = tuple((saved, self._clock, op.payload['effect_id']) for op, saved in matches)
        g.require(len(a['guards']) == 1, 'decision_processing_guard')
        a['decision_consumption'] = (a['decision_handoff'], order, self._order(), consumed,
            a['guards'], a['execution'][0] if a['execution'] else None,
            tuple(op.op_id for op in result), 'PROCESSED_NATIVE_DECISION')
        self._retain(a['decision_consumption'])
        self._returned(memory, 'executor.run', self._last_tone, result)

    @contextmanager
    def observe(self, memory, neuro, homeostasis, active, selector, executor, guard, *, origin=g.COMPOSITION, horizon_tick=None):
        """All delegates/body outside diagnostic catches; setup failure passes once."""
        if self.failure is not None:
            yield self
            return
        stack = ExitStack(); installed = []; ready = False
        try:
            g.require(horizon_tick is None or type(horizon_tick) is int and horizon_tick >= 0, 'horizon_tick')
            scalar((horizon_tick,))
            self._prepare(memory, neuro, homeostasis, active, selector, executor, guard, origin)
            self._horizon_tick = horizon_tick
            self._horizon_order = self._order()
            stack.enter_context(self.grounding.observe_tone_producer(neuro, memory))
            stack.enter_context(self.grounding.observe_homeostasis(homeostasis, memory, active,
                                                                  controlled=origin != g.COMPOSITION))
            g.require(self.grounding.failure is None, 'need_observer_setup')
            def bind(obj, name, replacement):
                installed.append((obj, name, name in vars(obj), vars(obj).get(name)))
                setattr(obj, name, replacement)
            # Native signatures validate calls; internal RND-032 adapters receive
            # canonical positional arguments. Invalid calls go to the captured
            # native method, preserving its own TypeError and single execution.
            def adapter(native, delegate, before, after):
                signature = inspect.signature(native)
                def call(*args, **kwargs):
                    if self.failure is not None: return native(*args, **kwargs)
                    valid = True
                    try:
                        bound = signature.bind(*args, **kwargs)
                        bound.apply_defaults()
                    except TypeError:
                        valid = False
                    if not valid: return native(*args, **kwargs)
                    values = tuple(bound.arguments.values())
                    entry = self._diag(before, *values) if before else None
                    result = delegate(*values)
                    if entry is not None and after:
                        self._diag(after, entry, result)
                    return result
                return call
            original_add = memory.add_event
            def add_before(event):
                return event, self._before_add(memory, event)
            def add_after(entry, result):
                event, pre = entry
                self._after_add(memory, event, pre)
            bind(memory, 'add_event', adapter(g.ContextMemory.add_event.__get__(memory),
                                             original_add, add_before, add_after))
            def producer_adapter(obj, name, label):
                delegate = getattr(obj, name)
                native = next(v for cls, key, v in _ENTRYPOINTS if type(obj) is cls and key == name).__get__(obj)
                def before(*values):
                    pre = self._producer_pre(memory, values, {}, label)
                    consumed, versions = self._consumer_pre(memory, obj, values[0]) if name == 'run_effects' else ((), ())
                    return pre, consumed, versions
                def after(entry, result):
                    pre, consumed, versions = entry
                    if name == 'run_effects':
                        g.require(self._consumer_pre(memory, obj, -1) == ((), ()), 'consumer_window')
                        for _, source_id, _, snapshot in versions:
                            current = next((p for p in memory.effects if id(p) == next(v[0] for v in self._effect_inputs if v[2] == source_id)), None)
                            g.require(current is not None and g.project(current) == snapshot, 'processed_version_changed')
                        g.require(all(i in obj._handled_effect_ids for i in consumed), 'consumer_not_processed')
                        for op in result:
                            g.require(tuple(op.payload.get('based_on_effect_ids', ())) == consumed,
                                      'consumer_result_binding')
                    self._returned(memory, label, pre[0], result, pre[1], consumed, versions)
                    if name == 'run_effects':
                        self._record_consumption(pre[1], consumed, versions, result)
                return adapter(native, delegate, before, after)
            for obj, name, label in ((neuro, 'run', 'neuro.run'), (neuro, 'run_effects', 'neuro.run_effects'),
                                     (neuro, 'run_outcomes', 'neuro.run_outcomes'),
                                     (homeostasis, 'run', 'homeostasis.run')):
                bind(obj, name, producer_adapter(obj, name, label))
            original_select = selector.select
            def select_before(tick, candidate_field, system_state, mode_action_guard):
                return self._selector_pre(memory, tick, candidate_field, system_state, mode_action_guard,
                                          guard, active, (selector.decision_threshold, selector.cooldown_ticks))
            bind(selector, 'select', adapter(original_select, original_select, select_before, self._selector_post))
            executing = [None]
            original_allowed = guard.is_allowed
            def guard_after(entry, result):
                self._guard_result(executing[0], *entry, result)
            bind(guard, 'is_allowed', adapter(original_allowed, original_allowed,
                                             lambda *v: v, guard_after))
            original_execute = executor.run
            def execute_before(tick, memory, system_state, mode_action_guard):
                return self._executor_pre(memory, tick, system_state, mode_action_guard, guard, executor)
            execute_signature = inspect.signature(original_execute)
            def execute(*args, **kwargs):
                if self.failure is not None: return original_execute(*args, **kwargs)
                valid = True
                try:
                    bound = execute_signature.bind(*args, **kwargs)
                    bound.apply_defaults()
                except TypeError:
                    valid = False
                if not valid: return original_execute(*args, **kwargs)
                entry = self._diag(execute_before, *bound.arguments.values())
                executing[0] = entry
                try:
                    result = original_execute(*args, **kwargs)
                finally:
                    executing[0] = None
                if entry is not None: self._diag(self._executor_post, memory, entry, result, executor)
                return result
            bind(executor, 'run', execute)
            self._active = True; ready = True
        except BaseException:
            self.fail()
        if not ready:
            for obj, name, had, old in reversed(installed):
                if had: setattr(obj, name, old)
                elif name in vars(obj): delattr(obj, name)
            stack.close()
            yield self
            return
        try:
            yield self
        finally:
            self._live_effects = ()
            self._selection_pins = ()
            self._live_decisions = ()
            self._active = False
            for obj, name, had, old in reversed(installed):
                if had: setattr(obj, name, old)
                elif name in vars(obj): delattr(obj, name)
            stack.close()

    def _finish(self, memory, post_available):
        g.require(type(post_available) is bool, 'post_flag')
        self._check_memory(memory)
        pending = tuple(a for a in self._attempts if not a['closed'])
        g.require(len(pending) == 1, 'single_open_capture_required')
        a = pending[0]
        post = ()
        if post_available:
            unavailable = False
            try:
                actual_post = memory.get_current_tone()
            except BaseException:
                unavailable = True
            if not unavailable:
                g.require(actual_post is memory.tone_state, 'post_native_state_identity')
                post = g.tone_payload(actual_post)
        self._check_memory(memory)
        post_order = self._order()
        g.require(all(p[0] < post_order for p in self._events), 'post_frontier')
        if post: g.require(post == self._last_tone, 'post_source')
        intervening = self._events[a['start']:]
        confounders = tuple(('OTHER_TONE_PRODUCER', p[0], p[2], p[1][0][0]) for p in intervening
                            if p[1][1] == g.OperationMarker.NEUROMODULATION_UPDATE.value
                            and not any(v[0] == p[1][0][0] for v in a['applications']))
        g.require(len(confounders) <= MAX_REFS, 'confounder_budget')
        declared_horizon = a['horizon'][3]
        horizon_complete = (declared_horizon is None or bool(self._events)
                            and self._events[-1][1][0][1] == declared_horizon)
        missing = list(a['missing'])
        if not horizon_complete: missing.append('DECLARED_HORIZON_INCOMPLETE')
        if not a['decision']: missing.append('NO_ORDINARY_DECISION')
        if not a['execution']: missing.append('NO_GUARDED_ACTION')
        if not a['decision_consumption']: missing.append('NO_VERIFIED_DECISION_CONSUMPTION')
        if not a['applications']: missing.append('NO_FRESH_ACTION_TONE_APPLICATION')
        if a['effects'] and not a['consumptions']: missing.append('NO_VERIFIED_CONSUMPTION')
        if not post: missing.append('POST_UNAVAILABLE_BY_PROTOCOL')
        statuses = []
        if post and declared_horizon is not None:
            statuses.append('POST_AT_DECLARED_HORIZON' if horizon_complete else 'PARTIAL_CHECKPOINT')
        if a['need']: statuses.append('PRE_VERIFIED')
        if a['execution']: statuses.append('ACTION_OBSERVED')
        if a['applications'] and a['need']: statuses.append('ACTION_LINKED_OUTCOME')
        measures = ()
        if post and a['need']:
            before = dict(a['action_pre'])['fatigue']; after = dict(post)['fatigue']
            measures = (('pre_value', before), ('post_value', after), ('threshold', .6),
                        ('pre_deviation', max(0., before - .6)), ('post_deviation', max(0., after - .6)),
                        ('raw_delta', round(after - before, 3)),
                        ('deviation_relief', round(max(0., before-.6) - max(0., after-.6), 3)),
                        ('need_active_post', after > .6), ('branch_resolved', after <= .6),
                        ('full_target_reached', after <= .15))
            statuses.append('OBSERVED_STATE_CHANGE' if after != before else 'OBSERVED_NO_CHANGE')
            statuses.append('CAUSAL_ATTRIBUTION_UNKNOWN')
        unknown_producers = any(p[1][1] == g.OperationMarker.NEUROMODULATION_UPDATE.value
                                and p[2] == 'UNVERIFIED_PRODUCER' for p in intervening)
        if unknown_producers: missing.append('UNVERIFIED_INTERVENING_PRODUCER')
        complete = bool(a['need'] and a['execution'] and a['decision_consumption']
                        and a['applications'] and post and not unknown_producers and horizon_complete)
        if not complete: statuses.append('INCOMPLETE' if a['need'] else 'UNSUPPORTED')
        timeline = (('T_need_PRE', a['need_order']), ('T_action_PRE', a['pre_order']),
                    ('T_decision', a['decision_order'] or None),
                    ('T_action', a['execution'][1] if a['execution'] else None),
                    ('T_effect', a['effects'][0][1] if a['effects'] else None),
                    ('T_application', a['applications'][0][1] if a['applications'] else None),
                    ('T_need_POST', post_order if post else None))
        if complete:
            times = tuple(v for _, v in timeline)
            g.require(all(type(v) is int for v in times) and times == tuple(sorted(times))
                      and times[0] < times[2], 'temporal_order')
        receipt = _RECEIPT('receipt:' + str(uuid4()), self.identity, self.session, self.scope,
            a['identity'], self._origin, CRITERION, 1, .6, a['need_state'], a['need'],
            a['action_pre'], a['pre_order'], a['decision'], a['candidate'], a['guards'],
            a['execution'], a['effects'], a['applications'], post,
            (self._events[-1][1][0][0], self._events[-1][0], post_order) if post and self._events else (),
            post_order, intervening, measures, tuple(statuses), confounders, tuple(missing), complete, timeline,
            context=a['context'], horizon=('EXPLICIT_END_OF_CAPTURE' if declared_horizon is None
                else 'POST_AT_DECLARED_HORIZON:' + str(declared_horizon)),
            consumptions=a['consumptions'], selection_witness=a['selection_witness'],
            horizon_declaration=(a['identity'],) + a['horizon'],
            decision_consumption=a['decision_consumption'])
        raw = scalar(pack(receipt), MAX_OUTPUT)
        self._retain(pack(receipt))
        self._issued += ((receipt, raw),)
        a['closed'] = True; self._terminal = None
        return receipt

    def finish(self, memory, *, post_available=True):
        result = self._diag(self._finish, memory, post_available)
        return self.terminal() if self.failure is not None else result

    def terminal(self):
        if self.failure is not None: return self.fail()
        def build():
            if self._terminal is not None: return self._terminal
            obj = _REPORT(self.identity, self.session, 'LIMITED_OBSERVATIONAL_CAPTURE',
                          tuple(v[0] for v in self._issued), self._events, (), self._actions)
            raw = scalar(pack(obj), MAX_OUTPUT)
            self._retain(pack(obj))
            self._reports += ((obj, raw),)
            self._terminal = obj
            return obj
        result = self._diag(build)
        return self.fail() if self.failure is not None else result


def setup(root):
    root = g.n.native.temporary_root(Path(root)); root.mkdir(parents=True, exist_ok=True)
    registry = g.PatternRegistry(root / 'manifest.json'); ids = g.IdGenerator()
    id_order, id_trace_complete = [], [True]
    original_next = ids.next
    def next_id(prefix):
        result = original_next(prefix)
        if len(id_order) < 256: id_order.append((prefix, result))
        else: id_trace_complete[0] = False
        return result
    ids.next = next_id  # driver-only bounded parity trace, identical in both arms
    memory = g.ContextMemory(ids, registry)
    return dict(memory=memory, neuro=g.NeuromodulationModule(ids, registry),
                homeostasis=g.HomeostasisModule(ids, registry), active=g.ActiveContextField(),
                selector=DecisionSelector(ids), executor=InternalActionExecutor(ids, registry),
                guard=ModeActionGuard(registry), ids=ids, registry=registry,
                candidates=ActionCandidateField(ids), state=g.SystemState(),
                id_order=id_order, id_trace_complete=id_trace_complete)


def trajectory(root, *, observed=True, preserve=False, apply=True, post_available=True,
               unrelated=False, multiple=False, deny=False, execute=True, setup_fault=False,
               foreign_post=False, duplicate_outcomes=False):
    """Bounded module composition. Controlled active thought for E2, no learned record."""
    x = setup(root); owner = CaptureOwner(); native = {}
    if setup_fault:
        def broken(*args): raise g.Invalid('controlled_setup_fault')
        owner._prepare = broken
    @contextmanager
    def plain(): yield owner
    context = owner.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
                            origin=g.CONTROLLED if preserve or unrelated or multiple or deny else g.COMPOSITION) if observed else plain()
    with context:
        m = x['memory']; n = x['neuro']; h = x['homeostasis']; ids = x['ids']; reg = x['registry']
        for tick in range(1, 33):
            for op in n.run(tick, m): m.add_event(op)
        for op in h.run(33, m, m.tone_state, x['active']): m.add_event(op)
        if preserve:
            # Existing ordinary thought input, explicitly controlled, not a learned association.
            x['active'].activate(reg.id('thought_preserve_integrity'), .95, 33, 'CONTROLLED_FIXTURE')
        pre = g.tone_payload(m.tone_state)
        if deny: x['state'].mode = 'consolidation'
        ActionProposer(reg).propose(34, m, x['active'], x['candidates'], x['state'])
        decision = x['selector'].select(34, x['candidates'], x['state'], x['guard'])
        if decision: m.add_event(decision)
        if deny:
            # Controlled mode change: the previously allowed exit is denied in active mode.
            x['state'].mode = 'active'
        effects = x['executor'].run(34, m, x['state'], x['guard']) if execute else []
        if apply:
            for op in effects: m.add_event(op)
            for op in n.run_effects(34, m): m.add_event(op)
        if unrelated or multiple:
            # Native prediction consumer changes tone; input is explicitly a controlled fixture.
            m.add_event(g.ContextOperation(ids.next('op'), g.OperationMarker.PREDICTION, 35,
                'CONTROLLED_FIXTURE', None, dict(prediction_id='controlled-prediction',
                    expected_tone_delta={'fatigue': -.1}, probability=1.)))
            for op in n.run(35, m): m.add_event(op)
        if duplicate_outcomes:
            from clc.outcome.outcome_evaluator import OutcomeEvaluator
            for op in OutcomeEvaluator(ids, reg).run(36, m, x['active']): m.add_event(op)
        post = g.tone_payload(m.tone_state)
        if observed:
            target = setup(Path(root)/'foreign')['memory'] if foreign_post else m
            owner.finish(target, post_available=post_available)
        native = dict(action=reg.debug_name(decision.payload['decision_pattern_id']) if decision else None,
            pre=pre, post=post, events=tuple(operation(op, True) for op in m.events),
            ids=tuple(sorted(ids._counters.items())),
            id_order=tuple(x['id_order']), id_trace_complete=x['id_trace_complete'][0],
            handled=tuple(sorted(x['executor'].handled_decision_ids)),
            cooldown=g.project(x['candidates'].cooldowns),
            guard=(g.project(x['guard']._recent_events), g.project(x['guard']._recent_candidate_audit)),
            tick_order=tuple(op.tick for op in m.events), effect_count=len(m.effects),
            tone_update_count=len(m.neuromodulation_updates))
    report = owner.terminal() if observed else None
    return owner, report, native


def experiment(root):
    root = g.n.native.temporary_root(Path(root)); root.mkdir(parents=True, exist_ok=True)
    base = trajectory(root/'plain', observed=False)
    observed = trajectory(root/'E1')
    g.require(base[2]['id_trace_complete'] and observed[2]['id_trace_complete'], 'id_trace_overflow')
    g.require(base[2] == observed[2], 'passive_parity')
    e2 = trajectory(root/'E2', preserve=True)
    e3 = trajectory(root/'E3', execute=False)
    e4 = trajectory(root/'E4', deny=True)
    e5 = trajectory(root/'E5', foreign_post=True)
    e6 = trajectory(root/'E6', execute=False, unrelated=True)
    e7 = trajectory(root/'E7', multiple=True)
    e8 = trajectory(root/'E8', duplicate_outcomes=True)
    e9 = trajectory(root/'E9', post_available=False)
    fault = trajectory(root/'setup-fault', setup_fault=True)
    g.require(base[2] == fault[2], 'setup_fault_parity')
    def summary(case):
        owner, report, native = case
        return (report.status, report.distinct_action_occurrences,
                tuple((v.origin, v.criterion, v.criterion_version, v.action_pre, v.post,
                       v.measurements, v.statuses, v.missing, v.complete, v.timeline,
                       v.confounders) for v in report.receipts),
                native['action'], len(native['events']))
    return dict(E1=summary(observed), E2=summary(e2), E3=summary(e3), E4=summary(e4),
                E5=summary(e5), E6=summary(e6), E7=summary(e7), E8=summary(e8), E9=summary(e9),
                E10=(('semantic_event_resource_tick_id_parity', True), ('setup_failure_native_parity', True)),
                scientific_limit='OBSERVATION_NOT_LEARNING_OR_EPISTEMIC_RELEVANCE', authority='none')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='rnd033d-') as directory:
        print(json.dumps(experiment(Path(directory)/'experiment'), ensure_ascii=False, indent=2))
