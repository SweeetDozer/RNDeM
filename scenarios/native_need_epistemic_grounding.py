"""RND-032/F: finite passive grounding diagnostics, never action authority.

Two deliberately separate capture paths. No native need/question causal contract
exists. Only a labelled finite support-gated CONTRACT_FIXTURE can be positive.
Trusted serialized instrumentation is not hostile-owner authentication.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, fields
import hashlib
import json
import math
from pathlib import Path
import tempfile
import weakref
from types import MappingProxyType
from uuid import uuid4

from scenarios import native_epistemic_opportunity_comparison as c
from clc.context.context_memory import ContextMemory
from clc.core.ids import IdGenerator
from clc.core.markers import OperationMarker
from clc.core.operations import ContextOperation
from clc.core.pattern_registry import PatternRegistry
from clc.field.active_context_field import ActiveContextField
from clc.homeostasis.homeostasis_module import HomeostasisModule
from clc.neuromodulation.neuromodulation_module import NeuromodulationModule
from clc.neuromodulation.tone_state import ToneState
from clc.evaluation.evaluation_signal_module import EvaluationSignalModule
from clc.evaluation.evaluation_field import EvaluationField
from clc.evaluation.evaluation_field_updater import EvaluationFieldUpdater
from clc.system.system_state import SystemState

n = c.native
MAX_INPUT, MAX_OUTPUT, MAX_NODES, MAX_DEPTH = 1048576, 131072, 30000, 24
MAX_NEEDS, MAX_QUESTIONS, MAX_RELATIONS, MAX_EVENTS = 4, 4, 16, 64
COMPOSITION = 'MODULE_COMPOSITION_OBSERVATION'
CONTROLLED = 'CONTROLLED_INTERVENTION_FIXTURE'
GENUINE = 'GENUINE_NATIVE_OBSERVATION'
FIXTURE = 'CONTRACT_FIXTURE'
UNKNOWN_PRODUCER = 'UNKNOWN_PRODUCER_OBSERVATION'
NO_GOAL = 'NO_VERIFIED_NEED_DERIVED_GOAL'
FIXTURE_CONTRACT = 'FIXTURE_SUPPORT_GATED_RESTORATION_V1'
TONE_KEYS = tuple(f.name for f in fields(ToneState))
_CAPTURE_TOKEN = object()  # private serialized adapter capability, not hostile-Python security


class Invalid(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Invalid(reason)


def bounded(value, limit=MAX_INPUT):
    """Exact scalar preflight BEFORE hash/equality/normalization/downstream code."""
    nodes = size = 0
    def visit(v, depth):
        nonlocal nodes, size
        nodes += 1
        require(nodes <= MAX_NODES and depth <= MAX_DEPTH, 'scalar_budget')
        t = type(v)
        if t is tuple:
            require(len(v) <= MAX_NODES - nodes, 'scalar_budget')
            size += len(v) + 2
            require(size <= limit, 'byte_budget')
            for item in v:
                visit(item, depth + 1)
        elif t is str:
            require(len(v) <= n.MAX_BYTES, 'text_budget')
            size += len(v.encode('utf-8')) + 2
        elif t is int:
            require(v.bit_length() <= 64, 'integer_budget')
            size += 22
        elif t is float:
            require(math.isfinite(v), 'nonfinite')
            size += 26
        elif t is bool or v is None:
            size += 5
        else:
            raise Invalid('non_builtin_scalar')
        require(size <= limit, 'byte_budget')
    visit(value, 0)
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False,
                     separators=(',', ':')).encode('utf-8')
    require(len(raw) <= limit, 'byte_budget')
    return raw


def digest(value):
    return hashlib.sha256(bounded(value)).hexdigest()


@dataclass(frozen=True)
class NeedReceipt:
    identity: str
    owner: str
    scope: str
    origin: str
    source_runtime: str
    source_module: str
    source_event: str
    tick: int
    phase: str
    state: tuple
    criterion: str
    version: int
    observed: float
    threshold: float
    deviation: float
    complete: bool
    provenance: tuple
    correction: tuple
    alternatives: tuple
    alternatives_complete: bool
    order: int
    status: str
    source_binding: tuple = ()
    criterion_status: str = 'UNVERIFIED'
    producer_status: str = 'UNKNOWN'


@dataclass(frozen=True)
class QuestionReceipt:
    identity: str                  # RND-030 question key, unchanged
    snapshot: str
    owner: str
    origin: str
    scope: tuple
    assessment: str
    completion: str
    target: tuple                  # exact canonical RND-030 target
    constraints: tuple
    order: int
    source_binding: tuple = ()


@dataclass(frozen=True)
class BlockerReceipt:
    identity: str
    need: str
    questions: tuple
    scope: tuple
    constraint: str
    alternatives: tuple
    alternatives_complete: bool
    evidence: tuple
    unknowns: tuple
    status: str


@dataclass(frozen=True)
class NeedTargetRelation:
    need: str
    question: str
    snapshot: str
    assessment: str
    completion: str
    hypothesis: tuple
    evidence: tuple
    contradictions: tuple
    alternatives: tuple
    scope: tuple
    temporal: tuple
    status: str
    reason: str
    question_status: str = 'UNKNOWN'


@dataclass(frozen=True)
class FixtureEvidence:
    identity: str
    owner: str
    need: str
    question: str
    snapshot: str
    contract: str
    scope: str
    before: float
    correction: float
    support: int
    required: int
    alternatives: tuple
    order: int
    source_binding: tuple = ()


@dataclass(frozen=True)
class ValueReceipt:
    identity: str
    owner: str
    origin: str
    source_event: str
    tick: int
    scope: str
    dimensions: tuple
    provenance: tuple
    need_binding: str = 'NEED_UNVERIFIED'


@dataclass(frozen=True)
class ProducerReceipt:
    identity: str
    owner: str
    scope: str
    source_event: str
    tick: int
    before: tuple
    after: tuple
    operation: tuple


@dataclass(frozen=True)
class CorrectionReceipt:
    identity: str
    owner: str
    scope: str
    needs: tuple
    source_event: str
    tick: int
    status: str
    pre_state: tuple
    post_state: tuple
    application: tuple
    changes: tuple  # criterion, before, after, threshold_met; never epistemic utility


@dataclass(frozen=True)
class _ApplicationFrontier:
    """Ephemeral private witness, never a report or owner-retained native graph."""
    owner: str
    target: object                 # weak reference
    collection: object             # held only during this synchronous application
    prefix: tuple                  # weak event identities + independently detached payloads
    operation: object              # weak reference to actual producer return
    saved_operation: tuple
    memory_scope: str
    phase: str
    attempt: str


@dataclass(frozen=True)
class CandidateGoal:
    identity: str
    kind: str
    origin: str
    need: str
    blocker: str
    question: str
    snapshot: str
    relation: tuple
    order: int
    authority: str = 'none'


@dataclass(frozen=True)
class GroundingReport:
    status: str
    goal_status: str
    needs: tuple = ()
    blockers: tuple = ()
    questions: tuple = ()
    relations: tuple = ()
    candidates: tuple = ()
    reasons: tuple = ()
    temporal: tuple = ()
    authority: str = 'none'
    corrections: tuple = ()


RECEIPT_TYPES = (NeedReceipt, QuestionReceipt, FixtureEvidence, CandidateGoal,
                 BlockerReceipt, NeedTargetRelation, GroundingReport, ValueReceipt,
                 ProducerReceipt, CorrectionReceipt)


def pack(obj):
    require(type(obj) in RECEIPT_TYPES, 'receipt_type')
    return tuple(getattr(obj, f.name) for f in fields(type(obj)))


BLOCKED = GroundingReport('GROUNDING_BLOCKED', NO_GOAL,
                         reasons=('diagnostic_failure_or_invalid_input',))
_RESOURCE_BLOCKED = GroundingReport('GROUNDING_BLOCKED', NO_GOAL,
                                   reasons=('diagnostic_resource_exhausted',))
_REPORT_TYPE = GroundingReport
_BLOCKER_TYPE = BlockerReceipt
_FAILURE_PAYLOAD = pack(BLOCKED)
_FAILURE_BYTES = bounded(_FAILURE_PAYLOAD, MAX_OUTPUT)
_FAILURE_LIMIT = MAX_OUTPUT
_RESOURCE_FAILURE_PAYLOAD = pack(_RESOURCE_BLOCKED)
bounded(_RESOURCE_FAILURE_PAYLOAD, MAX_OUTPUT)


def failure_matches(report, payload=_FAILURE_PAYLOAD):
    """Fixed-shape reserve check independent of failed hash/serializer helpers."""
    def same(value, expected):
        if type(value) is not type(expected):
            return False
        if type(expected) is tuple:
            return len(value) == len(expected) and all(same(a, b) for a, b in zip(value, expected))
        return value == expected  # exact built-ins only; expected tree is fixed and tiny
    try:
        return type(report) is _REPORT_TYPE and all(
            same(getattr(report, field.name), expected)
            for field, expected in zip(fields(_REPORT_TYPE), payload))
    except BaseException:
        return False


def failure_reserve(payload=_FAILURE_PAYLOAD):
    """Do not trust a caller-visible frozen reserve after object.__setattr__."""
    reserve = _RESOURCE_BLOCKED if payload is _RESOURCE_FAILURE_PAYLOAD else BLOCKED
    if failure_matches(reserve, payload):
        return reserve
    result = object.__new__(_REPORT_TYPE)
    for field, value in zip(fields(_REPORT_TYPE), payload):
        object.__setattr__(result, field.name, value)
    return result


def tone_payload(tone):
    require(type(tone) is ToneState, 'tone_type')
    values = tuple((key, getattr(tone, key)) for key in TONE_KEYS)
    bounded(values)
    require(all(type(v) in (int, float) and 0 <= v <= 1 for _, v in values), 'tone_values')
    return values


def operation_header(op):
    require(type(op) is ContextOperation and type(op.marker) is OperationMarker,
            'operation_type')
    header = (op.op_id, op.tick, op.source_module, op.target)
    bounded(header)
    require(type(op.op_id) is str and 0 < len(op.op_id) <= 1024
            and type(op.source_module) is str and len(op.source_module) <= 1024
            and type(op.tick) is int and op.tick >= 0, 'operation_header')
    return header


def project(value, depth=0, budget=None):
    """Bounded projection of native operation payloads; no arbitrary Mapping."""
    budget = [0] if budget is None else budget
    budget[0] += 1
    require(depth <= MAX_DEPTH and budget[0] <= MAX_NODES, 'projection_depth_or_nodes')
    t = type(value)
    if t is ToneState:
        return tone_payload(value)
    if t is MappingProxyType or t is dict:
        require(len(value) <= 32, 'native_mapping_budget')
        pairs = []
        for key, item in value.items():
            require(type(key) is str and len(key) <= 1024, 'native_key')
            pairs.append((key, project(item, depth + 1, budget)))
        return tuple(pairs)
    if t is tuple or t is list:
        require(len(value) <= 32, 'native_tuple_budget')
        return tuple(project(v, depth + 1, budget) for v in value)
    bounded(value, MAX_OUTPUT)
    return value


class GroundingOwner:
    """No session/world references. Issued-object membership + saved scalar bytes.

    Ledger never evicts. First diagnostic failure is terminal. Reports are views
    of exact historical receipts, not assertions that needs are still current.
    """
    def __init__(self, *, fixture=False):
        require(type(fixture) is bool, 'fixture_flag')
        self.identity = 'rnd032:' + str(uuid4())
        self.fixture = fixture
        self.events = ()
        self._issued = ()
        self._sources = ()
        self._bytes = 0
        self.failure = None
        self.reports = ()
        self._terminal_record = None
        self._failure_record = None
        self._failure_payload = None
        self._memory_scopes = ()  # weak identities only
        self._producer_commits = ()

    def fail(self, reason=None):
        if self._failure_record is not None:
            old = self._failure_record
            if failure_matches(old, self._failure_payload):
                self.failure = old
                return old
        if self._failure_payload is None:
            self._failure_payload = (_RESOURCE_FAILURE_PAYLOAD
                if type(reason) is str and reason == 'diagnostic_resource_exhausted'
                else _FAILURE_PAYLOAD)
        self.failure = failure_reserve(self._failure_payload)
        self._failure_record = self.failure
        return self.failure

    def _setup_failure(self, error):
        resource = (type(error) is Invalid and len(error.args) == 1
                    and type(error.args[0]) is str and error.args[0] == 'memory_scope_budget')
        return self.fail('diagnostic_resource_exhausted' if resource else None)

    @contextmanager
    def _installed_methods(self, bindings):
        """Contain only observer installation; body/native exceptions stay outside."""
        prior = ()
        installed = False
        try:
            prior = tuple((obj, name, name in vars(obj), vars(obj).get(name))
                          for obj, name, replacement in bindings)
            for obj, name, replacement in bindings:
                setattr(obj, name, replacement)
            installed = True
        except BaseException as error:
            for obj, name, had, old in reversed(prior):
                if had: setattr(obj, name, old)
                elif name in vars(obj): delattr(obj, name)
            self._setup_failure(error)
        # The diagnostic exception handler has ended before this yield.
        if not installed:
            yield self
            return
        try:
            yield self
        finally:
            for obj, name, had, old in reversed(prior):
                if had: setattr(obj, name, old)
                elif name in vars(obj): delattr(obj, name)

    def _issue(self, kind, obj):
        payload = bounded(pack(obj))
        require(len(self.events) < MAX_EVENTS and self._bytes + len(payload) <= MAX_INPUT,
                'ledger_budget')
        order = len(self.events) + 1
        self.events += ((order, kind, hashlib.sha256(payload).hexdigest()),)
        self._issued += ((obj, payload),)
        self._bytes += len(payload)
        return obj

    def _member(self, obj, expected):
        require(type(obj) is expected, 'receipt_type')
        # Identity first; caller copies never reach scalar normalization.
        row = next((row for row in self._issued if row[0] is obj), None)
        require(row is not None, 'unissued_receipt')
        raw = bounded(pack(obj))
        require(raw == row[1], 'changed_receipt')
        if expected in (NeedReceipt, QuestionReceipt, FixtureEvidence):
            require(obj.owner == self.identity, 'foreign_owner')
        if expected is NeedReceipt:
            require(type(obj.version) is int and obj.version == 1, 'criterion_version')
        return obj

    def _save_source(self, source):
        raw = bounded(source)
        require(len(self._sources) < 4 and self._bytes + len(raw) <= MAX_INPUT, 'source_budget')
        self._sources += (source,)
        self._bytes += len(raw)

    def _memory_scope(self, memory):
        require(type(memory) is ContextMemory, 'memory_type')
        for ref, scope in self._memory_scopes:
            if ref() is memory:
                return scope
        require(len(self._memory_scopes) < 4, 'memory_scope_budget')
        scope = 'memory:' + str(uuid4())
        self._memory_scopes += ((weakref.ref(memory), scope),)
        return scope

    @staticmethod
    def _operation(op, *, stored=False):
        header = operation_header(op)
        payload = project(op.payload)
        if stored:
            require(dict(payload).get('_event_tick') == op.tick, 'stored_event_tick')
            payload = tuple((k, v) for k, v in payload if k != '_event_tick')
        value = (header, op.marker.value, payload)
        bounded(value)
        return value

    def _application_frontier(self, memory, op, saved, memory_scope, phase):
        """Capture BEFORE the delegated application; no callback-return authority."""
        require(type(memory) is ContextMemory and type(memory.events) is list
                and len(memory.events) < 64, 'application_frontier_budget')
        require(self._memory_scope(memory) == memory_scope, 'application_target_scope')
        require(self._operation(op) == saved, 'application_operation_binding')
        snapshots = tuple(self._operation(event, stored=True) for event in memory.events)
        bounded((saved, snapshots, memory_scope, phase))
        refs = tuple(weakref.ref(event) for event in memory.events)
        return _ApplicationFrontier(self.identity, weakref.ref(memory), memory.events,
            tuple(zip(refs, snapshots)), weakref.ref(op), saved, memory_scope, phase, str(uuid4()))

    def _stored_event(self, memory, op, saved, frontier, memory_scope, phase):
        require(type(frontier) is _ApplicationFrontier and frontier.owner == self.identity
                and frontier.target() is memory and frontier.collection is memory.events
                and frontier.operation() is op and frontier.saved_operation == saved
                and frontier.memory_scope == memory_scope and frontier.phase == phase,
                'application_frontier_binding')
        require(type(memory.events) is list and len(memory.events) == len(frontier.prefix) + 1
                and len(memory.events) <= 64, 'application_fresh_event_count')
        for index, (ref, snapshot) in enumerate(frontier.prefix):
            require(ref() is memory.events[index], 'application_prefix_identity')
            require(bounded(self._operation(memory.events[index], stored=True)) == bounded(snapshot),
                    'application_prefix_content')
        event = memory.events[len(frontier.prefix)]
        require(not any(ref() is event for ref, _ in frontier.prefix), 'application_event_reuse')
        require(self._operation(event, stored=True) == saved, 'application_event_binding')
        require(event is not op, 'application_actual_stored_event')
        # Native add_event preserves the actual ToneState object while cloning
        # the operation. Equal foreign state bytes do not provide this lineage.
        require(type(event.payload.get('tone_state')) is ToneState
                and event.payload.get('tone_state') is op.payload.get('tone_state'),
                'application_native_state_binding')
        return event

    @contextmanager
    def observe_tone_producer(self, module, memory):
        """Actual producer return AND actual ContextMemory commit, weakly bound.

        Initially supports only NeuromodulationModule.run composition. Native
        producer/application calls are delegated once outside diagnostic catches.
        """
        if self.failure is not None:
            yield self
            return
        ready = False
        try:
            require(type(module) is NeuromodulationModule and type(memory) is ContextMemory,
                    'producer_adapter_types')
            scope = self._memory_scope(memory)
            original_run, original_add = module.run, memory.add_event
            ready = True
        except BaseException as error:
            self._setup_failure(error)
        if not ready:
            yield self
            return
        pending = []
        def run(tick, actual_memory):
            before = None
            if self.failure is None:
                try:
                    require(actual_memory is memory and type(tick) is int and tick > 0, 'producer_scope')
                    before = tone_payload(memory.get_current_tone())
                except BaseException:
                    self.fail()
            result = original_run(tick, actual_memory)
            if before is not None and self.failure is None:
                try:
                    require(type(result) is list and len(result) <= 1 and len(pending) < 64,
                            'producer_return_budget')
                    for op in result:
                        saved = self._operation(op)
                        require(op.source_module == 'neuromodulation_module' and op.tick == tick
                                and op.marker == OperationMarker.NEUROMODULATION_UPDATE, 'producer_module')
                        after = tone_payload(op.payload['tone_state'])
                        receipt = ProducerReceipt(digest((scope, saved, len(self.events))), self.identity,
                            scope, op.op_id, tick, before, after, saved)
                        self._issue('ACTUAL_TONE_PRODUCER_RETURN', receipt)
                        pending.append((weakref.ref(op), receipt))
                except BaseException:
                    self.fail()
            return result
        def add(op):
            row = next((v for v in pending if v[0]() is op), None)
            pre = None
            frontier = None
            if row is not None and self.failure is None:
                try:
                    receipt = self._member(row[1], ProducerReceipt)
                    require(self._operation(op) == receipt.operation, 'producer_changed_before_commit')
                    pre = tone_payload(memory.get_current_tone())
                    require(pre == receipt.before, 'producer_pre_application')
                    frontier = self._application_frontier(memory, op, receipt.operation,
                                                          scope, 'TONE_PRODUCER_APPLICATION')
                except BaseException:
                    self.fail()
            original_add(op)
            if pre is not None and self.failure is None:
                try:
                    event = self._stored_event(memory, op, receipt.operation, frontier,
                                               scope, 'TONE_PRODUCER_APPLICATION')
                    require(tone_payload(memory.get_current_tone()) == receipt.after
                            and memory.get_current_tone() is op.payload['tone_state'], 'producer_post_application')
                    require(len(self._producer_commits) < 64, 'producer_commit_budget')
                    raw = bounded(self._operation(event, stored=True))
                    require(self._bytes + len(raw) <= MAX_INPUT, 'producer_byte_budget')
                    require(not any(v[1] == receipt.identity for v in self._producer_commits), 'producer_replay')
                    self._producer_commits += ((scope, receipt.identity, weakref.ref(event), raw,
                                               receipt.before, receipt.after, receipt.tick),)
                    self._bytes += len(raw)
                except BaseException:
                    self.fail()
        try:
            with self._installed_methods(((module, 'run', run), (memory, 'add_event', add))):
                yield self
        finally:
            pending.clear()

    def _producer_history(self, memory, state):
        scope = self._memory_scope(memory)
        commits = tuple(v for v in self._producer_commits if v[0] == scope)
        events = tuple(v for v in memory.events if v.marker == OperationMarker.NEUROMODULATION_UPDATE)
        if not commits or len(events) != len(commits):
            return False, ()
        previous = tone_payload(ToneState())
        refs = []
        for event, row in zip(events, commits):
            if row[2]() is not event:
                return False, ()
            require(bounded(self._operation(event, stored=True)) == row[3], 'changed_producer_source')
            if row[4] != previous:
                return False, ()
            previous = row[5]
            refs.append(row[1])
        complete = previous == state
        return complete, (self.identity, scope, tuple(refs)) if complete else ()

    def _before_homeostasis(self, module, tick, memory, tone, active, scope, origin):
        require(type(module) is HomeostasisModule and type(memory) is ContextMemory
                and type(active) is ActiveContextField and memory.get_current_tone() is tone,
                'capture_dependencies')
        require(type(tick) is int and 0 < tick < 2**63 and module._last_tick != tick,
                'capture_tick')
        state = tone_payload(tone)
        require(len(memory.events) <= 64, 'source_history_budget')
        sources = []
        budget = [0]
        for event in memory.events:
            operation_header(event)
            require(event.tick <= tick, 'source_time')
            if event.marker == OperationMarker.NEUROMODULATION_UPDATE:
                p = project(event.payload, budget=budget)
                sources.append((event.op_id, event.tick, event.source_module, p))
        bounded(tuple(sources))
        producer_complete, binding = self._producer_history(memory, state)
        if origin != CONTROLLED and not producer_complete:
            origin = UNKNOWN_PRODUCER
        risk = module._recent_strong_risk(tick, memory, active)
        confirmed = module._recent_outcomes(tick, memory, 'confirmed')
        require(type(risk) is bool and type(confirmed) is list, 'criterion_inputs')
        return (scope, origin, tick, state, tuple(sources), risk, bool(confirmed), producer_complete, binding)

    def _capture_homeostasis(self, before, result, patterns):
        scope, origin, tick, state, sources, risk, confirmed, producer_complete, binding = before
        require(type(result) is list and len(result) <= 1, 'homeostasis_result')
        returned = ()
        if result:
            op = result[0]
            operation_header(op)
            require(op.marker == OperationMarker.NEUROMODULATION_UPDATE
                    and op.source_module == 'homeostasis_module' and op.tick == tick,
                    'producer_return')
            returned = (op.op_id, op.tick, op.source_module, project(op.payload))
        bounded((before, returned, patterns))
        self._save_source(('HOMEOSTASIS_RETURN', before, returned))
        values = dict(state)
        payload = dict(returned[3]) if returned else {}
        deltas = dict(payload.get('tone_delta', ()))
        pressure = payload.get('homeostasis_patterns', ())
        correction = payload.get('tone_state', ())
        expected_tension = ((.02 if values['fatigue'] > .6 else 0.)
                            + (.03 if values['integrity'] < .9 else 0.)
                            + ((-.06 if confirmed else -.04)
                               if values['tension'] > .5 and not risk else 0.))
        needs = []
        for key, threshold, pattern in (('fatigue', .6, patterns[0]), ('tension', .5, patterns[1])):
            observed = values[key]
            valid = observed > threshold and (key != 'tension' or not risk)
            if valid:
                require(pattern in pressure and correction, 'criterion_return_binding')
                require(deltas.get('tension', 0.) == round(expected_tension, 3),
                        'combined_tension_delta')
                if key == 'fatigue':
                    alternatives = (('action_reduce_load', 'DEFINED_INTERNAL_EFFECT',
                                     (('fatigue', -.08), ('tension', -.05)), 'ADMISSIBILITY_UNKNOWN'),)
                else:
                    expected = -.06 if confirmed else -.04
                    # A corrective component is not necessarily a net restoration
                    # when simultaneous fatigue/integrity pressure counteracts it.
                    net_relief = dict(correction)['tension'] < observed
                    alternatives = (('homeostasis_tension_relief',
                                     'CORRECTION_PROPOSED' if net_relief else 'CORRECTIVE_COMPONENT',
                                     (('tension', expected),),
                                     'CORRECTION_PROPOSED' if net_relief else 'NET_RESTORATION_UNVERIFIED'),)
                status = 'VERIFIED_NEED' if producer_complete or origin == CONTROLLED else 'NEED_UNVERIFIED'
            else:
                alternatives, status = (), 'NEED_UNVERIFIED'
            order = len(self.events) + 1
            body = (self.identity, scope, origin, tick, key, state, returned)
            need = NeedReceipt(digest(body), self.identity, scope, origin, 'CLCRuntime_modules',
                'homeostasis_module', returned[0] if returned else '', tick,
                'BEFORE_HOMEOSTASIS_RETURN', state, 'homeostasis:' + key + ':branch', 1,
                observed, threshold, max(0., observed - threshold), producer_complete,
                (('tone_updates', sources), ('actual_return', returned),
                 ('criterion_inputs', (risk, confirmed))), correction, alternatives, False, order, status,
                binding, 'CRITERION_MET' if valid else 'CRITERION_NOT_MET',
                'VERIFIED_PRODUCER_HISTORY' if producer_complete else 'UNKNOWN')
            self._issue('NEED_CAPTURE', need)
            needs.append(need)
        return tuple(needs)

    @contextmanager
    def observe_homeostasis(self, module, memory, active, *, controlled=False):
        """Instance-only wrapper. Original native call stays OUTSIDE every catch."""
        if self.failure is not None:
            yield self
            return
        ready = False
        try:
            require(type(controlled) is bool and type(module) is HomeostasisModule,
                    'homeostasis_adapter_type')
            origin = CONTROLLED if controlled else COMPOSITION
            scope = 'homeostasis-scope:' + str(uuid4())
            original, original_add = module.run, memory.add_event
            memory_scope = self._memory_scope(memory)
            # Existing IDs only: never registry.id() during diagnostic setup.
            patterns = (module.patterns['reduce_load_pressure'], module.patterns['tension_relief'])
            ready = True
        except BaseException as error:
            self._setup_failure(error)
        if not ready:
            yield self
            return
        pending = []
        def run(tick, actual_memory, tone, actual_active):
            before = None
            if self.failure is None:
                try:
                    require(actual_memory is memory and actual_active is active, 'capture_scope')
                    before = self._before_homeostasis(module, tick, memory, tone, active, scope, origin)
                except BaseException:
                    self.fail()
            result = original(tick, actual_memory, tone, actual_active)
            if before is not None and self.failure is None:
                try:
                    needs = self._capture_homeostasis(before, result, patterns)
                    if result:
                        require(len(pending) < 64, 'correction_pending_budget')
                        pending.append((weakref.ref(result[0]), needs, self._operation(result[0])))
                except BaseException:
                    self.fail()
            return result
        def add(op):
            row = next((v for v in pending if v[0]() is op), None)
            pre = None
            frontier = None
            if row is not None and self.failure is None:
                try:
                    for need in row[1]: self._member(need, NeedReceipt)
                    require(self._operation(op) == row[2], 'changed_correction_before_application')
                    pre = tone_payload(memory.get_current_tone())
                    require(all(need.state == pre for need in row[1]), 'correction_pre_binding')
                    frontier = self._application_frontier(memory, op, row[2], memory_scope,
                                                          'HOMEOSTASIS_APPLICATION')
                except BaseException:
                    self.fail()
            original_add(op)  # genuine application errors propagate unchanged
            if pre is not None and self.failure is None:
                try:
                    event = self._stored_event(memory, op, row[2], frontier, memory_scope,
                                               'HOMEOSTASIS_APPLICATION')
                    require(not any(v.source_event == op.op_id and v.scope == scope
                                    for v in self.corrections), 'correction_replay')
                    # A genuine commit is independently bound even if optional
                    # post-state reading is unavailable. No reconstruction from future data.
                    try:
                        post_object = memory.get_current_tone()
                    except BaseException:
                        post = ()
                    else:
                        post = tone_payload(post_object)
                        require(post_object is op.payload['tone_state'], 'post_state_identity')
                        require(post == dict(row[2][2])['tone_state'], 'post_state_binding')
                    changes = tuple((need.criterion, need.observed,
                                     dict(post)[need.criterion.split(':')[1]],
                                     dict(post)[need.criterion.split(':')[1]] <= need.threshold)
                                    for need in row[1]) if post else ()
                    receipt = CorrectionReceipt(digest((self.identity, scope, row[2], len(self.events))),
                        self.identity, scope, tuple(need.identity for need in row[1]), op.op_id, op.tick,
                        'CORRECTION_EFFECT_OBSERVED' if post else 'CORRECTION_APPLIED_UNCONFIRMED',
                        pre, post, (('actual_stored_event', self._operation(event, stored=True)),
                                    ('memory_scope', memory_scope), ('application_attempt', frontier.attempt),
                                    ('event_frontier', (len(frontier.prefix), len(memory.events))),
                                    ('need_fully_resolved', 'NOT_ESTABLISHED'),
                                    ('additional_knowledge_unnecessary', 'UNKNOWN')), changes)
                    self._issue('CORRECTION_APPLICATION', receipt)
                    if post:
                        raw = bounded(self._operation(event, stored=True))
                        require(len(self._producer_commits) < 64
                                and self._bytes + len(raw) <= MAX_INPUT, 'commit_budget')
                        self._producer_commits += ((memory_scope, receipt.identity, weakref.ref(event),
                                                   raw, pre, post, op.tick),)
                        self._bytes += len(raw)
                except BaseException:
                    self.fail()
        try:
            with self._installed_methods(((module, 'run', run), (memory, 'add_event', add))):
                yield self
        finally:
            pending.clear()

    def _capture_questions(self, x, y, *, request=None, _token=None):
        require(_token is _CAPTURE_TOKEN, 'actual_capture_boundary_required')
        require(type(x) is n.AssessmentInput and type(y) is n.Assessment, 'assessment_types')
        # Combined exact scalar validation before native_source/decode/constructors.
        bounded((c.pack(x), c.pack(y)))
        source = c.native_source(x, y)
        declarations = c.declarations(source, multiple=True) if request is None else request
        return self._questions(source, declarations, GENUINE)

    @contextmanager
    def observe_evaluation(self, module, *, controlled=False):
        """Capture actual value signal returns, never use field.need as deficit."""
        if self.failure is not None:
            yield self
            return
        require(type(module) is EvaluationSignalModule and type(controlled) is bool,
                'evaluation_adapter_type')
        had, previous = 'run' in vars(module), vars(module).get('run')
        original = module.run
        def run(*args, **kwargs):
            result = original(*args, **kwargs)
            if self.failure is None:
                try:
                    require(type(result) is list and len(result) <= 5, 'value_budget')
                    for op in result:
                        operation_header(op)
                        require(op.marker == OperationMarker.EVALUATION_SIGNAL
                                and op.source_module == 'evaluation_signal_module', 'value_source')
                        payload = project(op.payload)
                        p = dict(payload)
                        scope = p['evaluation_scope']
                        categories = ('developer-defined', 'state-derived' if scope == 'internal_state'
                                      else 'outcome-derived' if scope in ('effect', 'outcome', 'expsm_feedback')
                                      else 'developer-defined')
                        receipt = ValueReceipt(op.op_id, self.identity, CONTROLLED if controlled else COMPOSITION,
                            p['source_event_id'] or op.op_id, op.tick, scope,
                            p['evaluation_dimensions'], (('actual_signal', payload),
                            ('classification', tuple(dict.fromkeys(categories))),
                            ('feedback-updated', False)))
                        self._issue('VALUE_CAPTURE', receipt)
                except BaseException:
                    self.fail()
            return result
        module.run = run
        try:
            yield self
        finally:
            if had: module.run = previous
            else: del module.run

    def _questions(self, source, declarations, origin, *, binding=None):
        bounded((source, declarations))
        require(type(declarations) is tuple and len(declarations) <= 4, 'raw_target_budget')
        report = c.compare(c.ComparisonInput((source,), declarations, fixture=origin == FIXTURE), (source,))
        require(type(report) is c.ComparisonReport, 'comparison_type')
        bounded(c.pack(report), MAX_OUTPUT)
        require(report.status != 'COMPARISON_BLOCKED', 'question_grounding')
        self._save_source(source)
        x, y = c.decode(source)
        scope = x.scope if y is not None else x[1]
        assessment = y.identity if y is not None else c.source_id(source)
        if binding is None:
            binding = (self.identity, str(uuid4()), c.source_id(source),
                       x.store_identity if y is not None else x[0], scope)
        questions = []
        for target in report.targets:
            q = QuestionReceipt(target[0], target[1], self.identity, origin, scope,
                assessment, target[2][6], target, c.values(target)['feasibility'], len(self.events) + 1,
                binding)
            self._issue('QUESTION_CAPTURE', q)
            questions.append(q)
        return tuple(questions)

    def fixture_capture(self, request, *, observed=.8):
        """Synthetic truth table ONLY, not a native need or native relation."""
        if self.failure is not None:
            return self.fail()
        try:
            require(self.fixture and type(request) is c.ComparisonInput, 'fixture_boundary')
            bounded((c.pack(request), observed))
            require(request.fixture is True and len(request.sources) == 1
                    and len(request.declarations) <= 4 and not request.edges, 'fixture_shape')
            require(type(observed) is float and 0 <= observed <= 1, 'fixture_value')
            source = request.sources[0]
            require(source[0] == FIXTURE, 'fixture_origin')
            scope = c.decode(source)[0][1]
            binding = (self.identity, str(uuid4()), c.source_id(source), source[1][0], scope)
            order = len(self.events) + 1
            need = NeedReceipt(digest((self.identity, scope, observed, order)), self.identity,
                scope[1], FIXTURE, 'synthetic_finite_model', 'fixture', 'fixture-state', scope[-1],
                'FIXTURE_PRE', (('fatigue', observed),), 'fixture:fatigue', 1, observed, .6,
                max(0., observed - .6), True, (('fixture_scope', scope),), (), (), True, order,
                'VERIFIED_NEED' if observed > .6 else 'NEED_UNVERIFIED', binding,
                'CRITERION_MET' if observed > .6 else 'CRITERION_NOT_MET', 'CONTRACT_FIXTURE')
            self._issue('FIXTURE_NEED', need)
            return need, self._questions(source, request.declarations, FIXTURE, binding=binding)
        except BaseException:
            return self.fail()

    def fixture_evidence(self, need, question, *, contract=FIXTURE_CONTRACT, correction=-.3):
        if self.failure is not None:
            return self.fail()
        try:
            self._member(need, NeedReceipt); self._member(question, QuestionReceipt)
            bounded((contract, correction))
            require(self.fixture and need.origin == question.origin == FIXTURE, 'fixture_only')
            require(contract == FIXTURE_CONTRACT and type(correction) is float
                    and -.5 <= correction < 0, 'unsupported_relation_contract')
            v = c.values(question.target)
            require(question.target[2][3] == 'SUPPORT_CONFIRMATION'
                    and question.completion == c.COMPLETION and type(v['support']) is int
                    and type(v['required']) is int and 0 <= v['support'] <= v['required'],
                    'fixture_support_gate')
            require(need.source_binding and need.source_binding == question.source_binding
                    and need.scope == question.scope[1] and need.tick <= question.scope[-1]
                    and need.order < question.order, 'fixture_temporal_scope')
            require(need.status == 'VERIFIED_NEED' and need.observed + correction <= need.threshold,
                    'fixture_restoration')
            proof = FixtureEvidence(digest((need.identity, question.snapshot, correction)), self.identity,
                need.identity, question.identity, question.snapshot, contract, need.scope,
                need.observed, correction, v['support'], v['required'], (), len(self.events) + 1,
                need.source_binding)
            return self._issue('FIXTURE_RELATION_EVIDENCE', proof)
        except BaseException:
            return self.fail()

    def evaluate(self, needs=(), questions=(), proofs=(), *, conflicts=()):
        """Historical receipts only. No flags can promote unknown native relation."""
        if self.failure is not None:
            return self.fail()
        try:
            require(type(needs) is tuple and len(needs) <= MAX_NEEDS
                    and type(questions) is tuple and len(questions) <= MAX_QUESTIONS
                    and type(proofs) is tuple and len(proofs) <= MAX_RELATIONS
                    and type(conflicts) is tuple and len(conflicts) <= 6, 'raw_receipt_budget')
            for obj in needs: self._member(obj, NeedReceipt)
            for obj in questions: self._member(obj, QuestionReceipt)
            for obj in proofs: self._member(obj, FixtureEvidence)
            corrections = self.corrections
            require(len(corrections) <= 4, 'correction_report_budget')
            for obj in corrections: self._member(obj, CorrectionReceipt)
            bounded((tuple(pack(v) for v in needs), tuple(pack(v) for v in questions),
                     tuple(pack(v) for v in proofs), conflicts))
            # Caller-declared conflicts only RESTRICT. They are not native causal
            # evidence; even a fixture declaration cannot issue a preference.
            require(all(type(pair) is tuple and len(pair) == 2 and pair[0] != pair[1]
                        and all(type(key) is str and any(v.identity == key for v in needs)
                                for key in pair) for pair in conflicts), 'conflict_binding')
            require(len({v.identity for v in needs}) == len(needs), 'duplicate_need')
            require(len({v.snapshot for v in questions}) == len(questions), 'duplicate_question_snapshot')
            # Same question in multiple snapshots must not silently pool evidence.
            require(len({v.identity for v in questions}) == len(questions), 'historical_question_mixing')
            refs = tuple(ref for q in questions for ref in c.values(q.target)['occurrences'])
            require(len(refs) <= 32, 'evidence_reference_budget')
            require(len({(p.need, p.snapshot) for p in proofs}) == len(proofs), 'duplicate_proof')
            require(all(any(p.need == v.identity for v in needs)
                        and any(p.snapshot == q.snapshot for q in questions) for p in proofs),
                    'unused_or_foreign_proof')
            blockers, relations, candidates = [], [], []
            verified = tuple(v for v in needs if v.status == 'VERIFIED_NEED')
            for need in needs:
                need_proofs = tuple(p for p in proofs if p.need == need.identity)
                feasible = not any(v in ('denied', 'exhausted', 'uncertain', 'unresolved', 'stop', 'pause')
                                   for q in questions for _, v in q.constraints)
                bstatus = ('VERIFIED_FIXTURE_BLOCKER' if need_proofs and feasible
                           and all(v != 'unknown' for q in questions for _, v in q.constraints)
                           and len(verified) == 1 and need.alternatives_complete
                           and len(need_proofs) == len(questions)
                           and all(q.source_binding == need.source_binding for q in questions)
                           and all(c.values(q.target)['gap'] != 0 for q in questions)
                           else 'BLOCKER_UNVERIFIED')
                blocker = BlockerReceipt(digest((need.identity, bstatus, tuple(q.snapshot for q in questions))),
                    need.identity, tuple(q.identity for q in questions), (need.scope,), bstatus,
                    need.alternatives, need.alternatives_complete,
                    tuple(('fixture_proof', pack(p)) for p in need_proofs) +
                    tuple(('independent_question_fact', q.identity,
                           c.values(q.target)['selection_relevance'], q.constraints) for q in questions),
                    () if bstatus == 'VERIFIED_FIXTURE_BLOCKER' else
                    ('need_related_failure', 'alternative_admissibility'), bstatus)
                require(type(blocker) is _BLOCKER_TYPE, 'blocker_result_type')
                bounded(pack(blocker))
                blockers.append(blocker)
                for question in questions:
                    scope = (need.scope, question.scope)
                    proof = next((p for p in proofs if p.need == need.identity
                                  and p.snapshot == question.snapshot), None)
                    blocked = any(v in ('denied', 'exhausted', 'uncertain', 'unresolved', 'stop', 'pause')
                                  for _, v in question.constraints)
                    unavailable = any(v == 'unknown' for _, v in question.constraints)
                    reason = ('NEED_UNVERIFIED' if need.status != 'VERIFIED_NEED' else
                              'MANDATORY_CONSTRAINT' if blocked else
                              'CONSTRAINT_UNVERIFIED' if unavailable and proof else
                              'CONFLICTING_NEEDS_NO_METARULE' if conflicts else
                              'NEEDS_NOT_COMPARABLE' if len(verified) > 1 else
                              'FIXTURE_RELATION' if proof else
                              'UNLINKED_SCOPE' if need.origin != FIXTURE or question.origin != FIXTURE
                              or not need.source_binding or need.source_binding != question.source_binding
                              else 'RELATION_UNKNOWN')
                    status = 'VERIFIED' if proof and reason == 'FIXTURE_RELATION' else 'UNKNOWN'
                    facts = c.values(question.target)
                    completed = facts['gap'] == 0 and question.completion == c.COMPLETION
                    require(not proof or (self.fixture and need.origin == question.origin == FIXTURE
                            and proof.contract == FIXTURE_CONTRACT and proof.scope == need.scope
                            and proof.source_binding == need.source_binding == question.source_binding
                            and proof.question == question.identity and proof.order > question.order),
                            'relation_proof_binding')
                    evidence = (pack(proof),) if proof else ()
                    relation = NeedTargetRelation(need.identity, question.identity, question.snapshot,
                        question.assessment, question.completion, question.target[2][4], evidence, (),
                        need.alternatives, scope,
                        (('T_need', need.scope, need.tick, need.order),
                         ('T_unknown', question.scope[1], question.scope[-1], question.order),
                         ('T_relation', len(self.events) + 1),
                         ('T_goal', len(self.events) + 1 if status == 'VERIFIED' else 'NOT_FORMED'),
                         ('T_action', 'UNKNOWN'), ('T_outcome', 'UNKNOWN'), ('T_feedback', 'UNKNOWN')),
                        status, reason, 'COMPLETED' if completed else
                        'UNRESOLVED' if facts['gap'] is not None else 'UNKNOWN')
                    relations.append(relation)
                    if (status == 'VERIFIED' and not completed
                            and blocker.status == 'VERIFIED_FIXTURE_BLOCKER'
                            and blocker.need == need.identity and question.identity in blocker.questions
                            and blocker.scope == (need.scope,) and need.complete
                            and need.origin == question.origin == FIXTURE):
                        # This contract has no genuine native positive implementation.
                        candidates.append(CandidateGoal(digest((pack(blocker), pack(relation))),
                            'CANDIDATE_CONTRACT_FIXTURE_GOAL', FIXTURE, need.identity,
                            blocker.identity, question.identity, question.snapshot, pack(relation),
                            len(self.events) + 1))
            reasons = tuple(dict.fromkeys(r.reason for r in relations))
            if not verified: reasons += ('NEED_UNVERIFIED',)
            if conflicts: reasons += ('DECLARED_CONFLICT_NOT_NATIVE_EVIDENCE',)
            if not questions: reasons += ('NO_INFORMATION_TARGET',)
            if any(c.values(q.target)['gap'] == 0 and q.completion == c.COMPLETION for q in questions):
                reasons += ('QUESTION_COMPLETED',)
            if any(n.alternatives for n in verified) and not questions:
                reasons += ('KNOWN_CORRECTIVE_MECHANISM', 'EPISTEMIC_NECESSITY_UNVERIFIED')
            report = GroundingReport('FIXTURE_ONLY' if candidates else 'LIMITED_GROUNDING_DIAGNOSTIC',
                NO_GOAL, tuple(pack(v) for v in needs), tuple(pack(v) for v in blockers),
                tuple(pack(v) for v in questions), tuple(pack(v) for v in relations),
                tuple(pack(v) for v in candidates), reasons,
                (('evaluation_order', len(self.events) + 1), ('scope', 'HISTORICAL_CAPTURE_ONLY')),
                corrections=tuple(pack(v) for v in corrections
                                  if any(nd.identity in v.needs for nd in needs)))
            bounded(pack(report), MAX_OUTPUT)
            self._issue('REPORT', report)
            self.reports += (report,)
            self._terminal_record = (self.identity, report, self._issued[-1][1])
            return report
        except BaseException:
            return self.fail()

    def terminal(self):
        if self.failure is not None:
            return self.fail()
        if self._terminal_record is None:
            # This ordinary reserve is not published as an authoritative report.
            try:
                report = GroundingReport('NOT_EVALUATED', NO_GOAL)
                self._issue('REPORT', report)
                self._terminal_record = (self.identity, report, self._issued[-1][1])
            except BaseException:
                return self.fail()
        try:
            owner, report, original = self._terminal_record
            require(owner == self.identity, 'terminal_owner_binding')
            self._member(report, _REPORT_TYPE)
            require(bounded(pack(report), MAX_OUTPUT) == original, 'terminal_report_integrity')
            return report
        except BaseException:
            return self.fail()

    def unsupported_relation(self, need, question, contract):
        """Explicit negative contract result; never a promotion interface."""
        if self.failure is not None: return self.fail()
        try:
            self._member(need, NeedReceipt); self._member(question, QuestionReceipt)
            bounded(contract)
            require(type(contract) is str and len(contract) <= 1024, 'contract_type')
            relation = NeedTargetRelation(need.identity, question.identity, question.snapshot,
                question.assessment, question.completion, question.target[2][4], (), (),
                need.alternatives, (need.scope, question.scope), (), 'UNSUPPORTED',
                'NO_NATIVE_RELATION_CONTRACT')
            return self._issue('UNSUPPORTED_RELATION', relation)
        except BaseException:
            return self.fail()

    @property
    def needs(self):
        return tuple(obj for obj, _ in self._issued if type(obj) is NeedReceipt)

    @property
    def questions(self):
        return tuple(obj for obj, _ in self._issued if type(obj) is QuestionReceipt)

    @property
    def corrections(self):
        return tuple(obj for obj, _ in self._issued if type(obj) is CorrectionReceipt)


_UNAVAILABLE_OWNER = GroundingOwner()
_UNAVAILABLE_OWNER.fail()


@contextmanager
def instrument_questions(*, need_owner=None):
    """Trusted RND-029 actual-return boundary, restored on all exits.

    No RND-031 registration. No native selector/coordinator/world catch.
    Owner setup and optional diagnostics alone are contained.
    """
    owners = []
    original = n.DiagnosticOwner
    class Observed(original):
        def __init__(self, session, *, experiment, probes=()):
            super().__init__(session, experiment=experiment, probes=probes)
            owner = _UNAVAILABLE_OWNER
            try:
                owner = GroundingOwner()
            except BaseException:
                pass
            self._need_grounding = owner
            owners.append(owner)

        def _latch(self, *args, **kwargs):
            result = super()._latch(*args, **kwargs)
            owner = getattr(self, '_need_grounding', _UNAVAILABLE_OWNER)
            # Only optional diagnostics: no exception may replace a native error.
            try:
                owner.fail()
            except BaseException:
                pass
            return result

        def _capture(self, *args):
            result = super()._capture(*args)
            owner = self._need_grounding
            if owner is not None and owner.failure is None:
                try:
                    # Select the final owner BEFORE any RND-032 projection or
                    # normalization. Upstream RND-029 work is independently owned.
                    if (type(need_owner) is GroundingOwner and type(result) is n.Assessment
                            and type(result.selection_state) is str
                            and result.selection_state != 'SUFFICIENT'):
                        owner = need_owner
                        self._need_grounding = owner
                        owners[-1] = owner
                    if owner.failure is not None:
                        return result
                    # Optional joint observation, never cross-runtime lineage.
                    # Inspect only after exact scalar preflight, within diagnostics.
                    require(type(result) is n.Assessment, 'assessment_return_type')
                    bounded(c.pack(result))
                    require(self.inputs and self.results and self.results[-1] is result,
                            'missing_actual_assessment')
                    owner._capture_questions(self.inputs[-1], result, _token=_CAPTURE_TOKEN)
                    owner.evaluate(owner.needs, owner.questions)
                except BaseException:
                    owner.fail()
            return result
    n.DiagnosticOwner = Observed
    try:
        yield owners
    finally:
        n.DiagnosticOwner = original


def module_experiment(root, *, tension=None):
    """Explicit composition or controlled intervention, never full native run."""
    root = n.native.temporary_root(root)
    registry = PatternRegistry(root / 'pattern_manifest.json')
    ids = IdGenerator(); memory = ContextMemory(ids, registry); active = ActiveContextField()
    module = HomeostasisModule(ids, registry); owner = GroundingOwner()
    if tension is not None:
        require(type(tension) is float and 0 <= tension <= 1, 'controlled_value')
        memory.tone_state = ToneState(tension=tension)
        ticks = (1,)
    else:
        neuro = NeuromodulationModule(ids, registry)
        with owner.observe_tone_producer(neuro, memory):
            for tick in range(1, 33):
                for op in neuro.run(tick, memory): memory.add_event(op)
        ticks = (33,)
    before = tone_payload(memory.get_current_tone())
    with owner.observe_homeostasis(module, memory, active, controlled=tension is not None):
        for tick in ticks:
            for op in module.run(tick, memory, memory.get_current_tone(), active): memory.add_event(op)
    report = owner.evaluate(owner.needs)
    return owner, report, before, tone_payload(memory.get_current_tone())


def evaluation_experiment(root):
    root = n.native.temporary_root(root)
    registry = PatternRegistry(root / 'pattern_manifest.json')
    ids = IdGenerator(); memory = ContextMemory(ids, registry); active = ActiveContextField()
    memory.tone_state = ToneState(tension=.8)
    state = SystemState(); state.mode = 'active'
    owner = GroundingOwner(); module = EvaluationSignalModule(ids, registry)
    with owner.observe_evaluation(module, controlled=True):
        for op in module.run(1, memory, active, state): memory.add_event(op)
    field = EvaluationField(); EvaluationFieldUpdater().run(1, memory, field)
    entry = field.get(module.tone_targets['tension'])
    values = tuple(pack(obj) for obj, _ in owner._issued if type(obj) is ValueReceipt)
    return dict(origin=CONTROLLED, receipts=values, field_need=entry.need,
                field_priority=entry.priority, report=pack(owner.evaluate()))


def experiment(root):
    root = n.native.temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    composition = module_experiment(root / 'composition')
    controlled = module_experiment(root / 'controlled', tension=.8)
    evaluation = evaluation_experiment(root / 'evaluation')
    require(composition[1] is not BLOCKED and controlled[1] is not BLOCKED
            and math.isclose(evaluation['field_need'], .506, rel_tol=0., abs_tol=1e-12),
            'module_capture_failed')
    pair = n.native.acquire_pair(root / 'acquisition')
    baseline = n.trajectory(root / 'S0', pair, observed=True)
    with instrument_questions(need_owner=composition[0]) as owners:
        observed = n.trajectory(root / 'S1', pair, observed=True)
    require(baseline['valid'] and observed['valid']
            and baseline['semantic'] == observed['semantic'], 'native_parity')
    require(owners and all(o.failure is None and o.terminal().goal_status == NO_GOAL
                          and not o.terminal().candidates for o in owners)
            and 'UNLINKED_SCOPE' in owners[-1].terminal().reasons, 'invalid_diagnostic_terminal')
    # Existing driver performs its own explicit RND-028 authorization. It is
    # outside every RND-032 owner/instrument and never triggered by this report.
    post = n.recovery_case(root / 'S7', observed['store_bytes'], commands=(n.native.RIGHT,))
    # bytes include real occurrence UUIDs/timestamps; compare authoritative native
    # metrics/semantic records above, never pretend unrelated UUIDs are identical.
    return dict(parity=True, production_id_parity=True, resource_parity=True,
        valid_terminal=True, terminal=observed['terminal'],
        outcomes=tuple(row[12] for row in observed['semantic']),
        composition=pack(composition[1]), controlled=pack(controlled[1]),
        evaluation=evaluation,
        tension_before=dict(controlled[2])['tension'], tension_after=dict(controlled[3])['tension'],
        native_goal_statuses=tuple(o.terminal().goal_status for o in owners),
        native_question_count=sum(len(o.questions) for o in owners),
        genuine_positive=False, relation_reasons=owners[-1].terminal().reasons,
        S7=(('separately_authorized_physical_actions', post['physical']),
            ('support', post['supports']), ('pre_unchanged', post['pre_unchanged'])),
        post_limit='NO_SHARED_NEED_QUESTION_LINEAGE', authority='none')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='rnd032-experiment-') as directory:
        print(json.dumps(experiment(Path(directory) / 'run'), ensure_ascii=False, indent=2))
