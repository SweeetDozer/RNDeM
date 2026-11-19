"""RND-034/M: pre-capture enrolled, owner-local diagnostic handoff, never a permit.

Construction is a trusted composition-root operation, not a public source lookup.
Only original C readback is projected; caller bytes cannot choose the source.
No production review operation, writer, execution callback or native graph retained.
"""
from dataclasses import dataclass, fields, replace
import gc
import hashlib
from pathlib import Path
import time
from types import MappingProxyType, MethodType
from uuid import uuid4
import weakref

from scenarios import regulatory_experience_ingress as c
from scenarios import versioned_regulatory_experience as g

MAX_CALLS, MAX_READS, MAX_CANDIDATES = 8, 8, 4
MAX_BYTES, MAX_NODES, MAX_RETAINED, LIFETIME = 131072, 30000, 1048576, 60.0
PINS = (('regulatory_experience_ingress.py', 'ddee82d47c345192f234701c59b388e0e4c2965845b1aa110b71a166d240f87d'),
        ('versioned_regulatory_experience.py', 'dec6b717b97d10ad29ad5a7f93cc8da8a61d3b1a527e3f84d4f9bb627e6f1e41'))
_G_METHODS = tuple((name, getattr(g.RepresentationCodec, name)) for name in ('project', 'encode', 'decode'))
_G_EQUIVALENT = g.equivalent
STAGES = ('FORMAT_VALID', 'SOURCE_BOUND', 'EVIDENCE_PRESERVED', 'DIAGNOSTIC_REVIEW_READY')
_METHODS = ((c.RegulatoryEvidenceIngress, 'readback', c.RegulatoryEvidenceIngress.readback),
            (c.RegulatoryEvidenceIngress, '_check', c.RegulatoryEvidenceIngress._check),
            (c.RegulatoryIngressAuthority, '_resolve', c.RegulatoryIngressAuthority._resolve),
            (c.RegulatoryIngressAuthority, '_methods', c.RegulatoryIngressAuthority._methods))


class Invalid(ValueError):
    pass


def _need(condition, reason='INTEGRITY_OR_BUDGET'):
    if not condition:
        raise Invalid(reason)


def _pins():
    root = Path(c.__file__).parent
    return all(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest for name, digest in PINS)


@dataclass(frozen=True, slots=True)
class DiagnosticReviewInput:
    identity: str
    candidate_values: tuple
    binding: tuple  # owner, enrollment, C ingress/issuer/epoch, occurrence, two actual read steps

    @property
    def schema(self):
        return 'RND034_DIAGNOSTIC_REVIEW_INPUT_V1'

    @property
    def status(self):
        return 'DIAGNOSTIC_REVIEW_READY'

    @property
    def authority(self):
        return 'none'

    @property
    def review_status(self):
        return 'NOT_EXECUTED'

    @property
    def candidate(self):
        return dict(zip(g.CANDIDATE_FIELDS, self.candidate_values))

    @property
    def evidence(self):
        return dict(self.candidate['source_payload'])


@dataclass(frozen=True, slots=True)
class HandoffResult:
    status: str
    stages: tuple = ()
    review_input: DiagnosticReviewInput | None = None
    reason: str = ''
    authority: str = 'none'


def _input_payload(obj):
    _need(type(obj) is DiagnosticReviewInput, 'EXACT_INPUT_REQUIRED')
    values = (obj.identity, obj.candidate_values, obj.binding)
    g._scan(values)
    return values


def _result_payload(obj):
    _need(type(obj) is HandoffResult)
    # Exact types before any comparison or scalar serialization of caller data.
    record = None if obj.review_input is None else _input_payload(obj.review_input)
    values = (obj.status, obj.stages, record, obj.reason, obj.authority)
    g._scan(values)
    return values


def _raw(value):
    nodes = g._scan(value)
    _need(nodes <= MAX_NODES, 'NODE_LIMIT')
    data = g._canonical(value)
    _need(len(data) <= MAX_BYTES, 'BYTE_LIMIT')
    return data, nodes


# This preflight deliberately does not call C/G serializers. In particular,
# vars(exact_dataclass) may itself return a dict subclass supplied by its caller.
def _storage(obj):
    values = vars(obj)
    _need(type(values) is dict, 'UNSUPPORTED_STORAGE')
    _need(len(values) <= 128, 'STORAGE_LIMIT')
    for key in values:
        _need(type(key) is str and len(key) <= 1024, 'UNSUPPORTED_STORAGE')
    return values


def _safe_source_view(source, authority, observer, memory):
    """Bound precisely the graph traversed by C._check/readback, before delegation.

    Weak references remain leaves. Native memory services/registries are never
    traversed or retained. Mapping proxies must wrap an exact builtin dict;
    gc.get_referents inspects that backing store without mapping dispatch.
    """
    native = c.source.g
    for obj, cls in ((source, c.RegulatoryEvidenceIngress),
                     (authority, c.RegulatoryIngressAuthority),
                     (observer, c.source.CaptureOwner), (memory, native.ContextMemory)):
        _need(type(obj) is cls, 'ORIGINAL_SOURCE_REQUIRED')
        _storage(obj)
    layouts = tuple((cls, tuple(f.name for f in fields(cls))) for cls in
                    c._TYPES + (c.source.RegulatoryExperienceReceipt, c.source.CaptureReport,
                                native.ContextOperation, native.ToneState))
    seen, budget = set(), [0, 0]
    def visit(value, depth=0):
        _need(depth <= 24, 'STORAGE_DEPTH_LIMIT')
        budget[0] += 1
        _need(budget[0] <= MAX_NODES, 'STORAGE_NODE_LIMIT')
        t = type(value)
        if value is None or t is bool:
            return
        if t is str or t is bytes:
            _need(len(value) <= (1024 if t is str else MAX_BYTES), 'STORAGE_BYTE_LIMIT')
            budget[1] += len(value)
        elif t is int:
            _need(value.bit_length() <= 128, 'STORAGE_INTEGER_LIMIT')
            budget[1] += 26
        elif t is float:
            _need(native.math.isfinite(value), 'STORAGE_FLOAT_REQUIRED')
            budget[1] += 26
        elif t is weakref.ReferenceType:
            return
        elif t is native.OperationMarker:
            visit(value.value, depth + 1)
        else:
            if id(value) in seen:
                return
            seen.add(id(value))
            if t is tuple or t is list:
                _need(len(value) <= MAX_NODES, 'STORAGE_CONTAINER_LIMIT')
                for item in value:
                    visit(item, depth + 1)
            elif t is dict or t is MappingProxyType:
                if t is MappingProxyType:
                    refs = gc.get_referents(value)
                    _need(len(refs) == 1 and type(refs[0]) is dict, 'UNSUPPORTED_STORAGE')
                    value = refs[0]
                _need(len(value) <= 128, 'STORAGE_CONTAINER_LIMIT')
                for key, item in value.items():
                    _need(type(key) is str and len(key) <= 1024, 'UNSUPPORTED_STORAGE')
                    visit(item, depth + 1)
            else:
                layout = next((names for cls, names in layouts if t is cls), None)
                _need(layout is not None, 'UNSUPPORTED_STORAGE')
                data = _storage(value)
                _need(len(data) == len(layout)
                      and all(key in layout for key in data), 'UNSUPPORTED_STORAGE')
                for name in layout:
                    visit(data[name], depth + 1)
        _need(budget[1] <= MAX_RETAINED, 'STORAGE_BYTE_LIMIT')
    # Only these fields are read by the delegated validation graph.
    for obj, names in (
        (source, ('identity', '_authority', '_registration', '_started', '_calls', '_reads',
                  '_admissions', '_records', '_outputs', '_failure_reason', '_failure', '_terminal')),
        (authority, ('identity', 'epoch', '_entry', '_ingress_ref', '_registered_at', 'failed')),
        (observer, ('identity', 'session', 'scope', 'failure', '_active', '_issued', '_reports',
                    '_frontier', '_memory', '_collection', '_last_tone', '_tone_ref', '_clock')),
        (memory, ('events', 'tone_state'))):
        data = _storage(obj)
        for name in names:
            visit(data[name])
    for obj, name, ceiling in ((source, '_admissions', c.MAX_CALLS),
                               (source, '_records', MAX_CANDIDATES),
                               (source, '_outputs', c.MAX_CALLS + c.MAX_READS + 4),
                               (observer, '_issued', c.source.MAX_CAPTURES),
                               (observer, '_reports', c.source.MAX_EVENTS),
                               (observer, '_frontier', c.source.MAX_EVENTS),
                               (observer, '_attempts', c.source.MAX_CAPTURES)):
        value = vars(obj)[name]
        _need(type(value) is tuple and len(value) <= ceiling, 'STORAGE_CONTAINER_LIMIT')
    _need(type(memory.events) is list and len(memory.events) <= c.source.MAX_EVENTS)
    _need(type(source._authority) is weakref.ReferenceType
          and type(authority._ingress_ref) is weakref.ReferenceType)
    _need(observer._memory is None or type(observer._memory) is weakref.ReferenceType)
    _need(observer._tone_ref is None or type(observer._tone_ref) is weakref.ReferenceType)
    _need(type(observer.grounding) is native.GroundingOwner)
    _storage(observer.grounding)
    _need(observer.grounding.failure is None, 'SOURCE_TERMINAL')
    _need(type(authority.failed) is bool and not authority.failed, 'SOURCE_TERMINAL')
    _need(type(observer._active) is bool and not observer._active, 'SOURCE_TERMINAL')


class RegulatoryAdmissionHandoff:
    """Root enrolls this exact C ingress BEFORE capture; no late rebinding registry."""
    def __init__(self, source):
        self.identity = 'diagnostic-handoff-owner:' + str(uuid4())
        self._born = time.monotonic()
        self._source = self._authority = self._observer = self._memory = lambda: None
        self._registration = ()
        self._registered_at = None
        self._failure = None
        self._closed = False
        self._inflight = False
        self._calls = self._reads = self._bytes = self._nodes = 0
        self._last_source_reads = self._last_source_calls = self._last_clock = 0
        self._records = ()  # immutable input + canonical bytes, local membership only
        self._outputs = ()  # original issued result + canonical bytes
        try:
            _need(type(source) is c.RegulatoryEvidenceIngress, 'ORIGINAL_SOURCE_REQUIRED')
            _storage(source)
            _need(_pins(), 'SOURCE_PIN_MISMATCH')
            _need(type(source._authority) is weakref.ReferenceType)
            authority = source._authority()
            _need(type(authority) is c.RegulatoryIngressAuthority)
            _storage(authority)
            _need(type(authority._entry) is tuple and len(authority._entry) == 5)
            reg, raw, observer_ref, memory_ref, collection = authority._entry
            _need(type(observer_ref) is weakref.ReferenceType and type(memory_ref) is weakref.ReferenceType)
            observer, memory = observer_ref(), memory_ref()
            _need(type(observer) is c.source.CaptureOwner and type(memory) is c.source.g.ContextMemory)
            _safe_source_view(source, authority, observer, memory)
            g._scan(c._payload(reg))
            _need(source._registration is reg and c._raw(reg) == raw)
            _need(type(authority._ingress_ref) is weakref.ReferenceType
                  and authority._ingress_ref() is source
                  and type(authority.failed) is bool and not authority.failed)
            g._scan((source.identity, source._calls, source._reads, observer._active, observer.failure))
            _need(type(source._records) is tuple and type(source._outputs) is tuple
                  and type(source._admissions) is tuple and type(observer._issued) is tuple
                  and type(observer._attempts) is tuple and type(memory.events) is list)
            _need(source._failure_reason is None and source._terminal is None
                  and source._calls == 0 and source._reads == 0 and not source._records
                  and not source._outputs and not source._admissions, 'PRE_CAPTURE_ENROLLMENT_REQUIRED')
            _need(observer._memory is None and not observer._issued and not observer._attempts
                  and not observer._active and observer.failure is None and not memory.events,
                  'PRE_CAPTURE_ENROLLMENT_REQUIRED')
            _need(id(memory.events) == collection)
            _need(type(authority._registered_at) is float
                  and self._born - authority._registered_at <= LIFETIME)
            self._source, self._authority = weakref.ref(source), weakref.ref(authority)
            self._observer, self._memory = weakref.ref(observer), weakref.ref(memory)
            self._registration = tuple(c._payload(reg))
            self._registered_at = authority._registered_at
            self._source_identity = source.identity
            self._methods(source, authority)
        except Exception as exc:
            self._reject_exception(exc)

    @staticmethod
    def _methods(source, authority):
        _need(g.equivalent is _G_EQUIVALENT, 'DEPENDENCY_CHANGED')
        for name, original in _G_METHODS:
            _need(getattr(g.RepresentationCodec, name) is original, 'DEPENDENCY_CHANGED')
        for cls, name, original in _METHODS:
            # _methods is a staticmethod; all other bridge methods must remain bound originals.
            obj = source if cls is c.RegulatoryEvidenceIngress else authority
            method = getattr(obj, name)
            if name == '_methods':
                _need(method is original)
            else:
                _need(type(method) is MethodType and method.__self__ is obj and method.__func__ is original)

    def _fail(self, reason):
        if self._failure is None:
            self._failure = reason
        return HandoffResult('TERMINAL_BLOCKED', reason=self._failure)

    def _reject_exception(self, exc):
        reason = (exc.args[0] if type(exc) is Invalid and exc.args and type(exc.args[0]) is str
                  and len(exc.args[0]) <= 80 else 'INTEGRITY_OR_BUDGET')
        return self._fail(reason)  # no exception text, traceback or native dependency retained

    def _guard(self):
        _need(not self._closed, 'OWNER_SEALED')
        _need(time.monotonic() - self._born <= LIFETIME, 'OWNER_EXPIRED')
        # No fallible dependency work follows the sticky-failure check.
        _need(self._failure is None, self._failure or 'TERMINAL_BLOCKED')

    def _enter(self):
        self._guard()
        _need(not self._inflight, 'REENTRY_NOT_SUPPORTED')
        self._inflight = True

    def _borrow(self):
        self._guard()
        _need(not self._closed, 'OWNER_SEALED')
        _need(time.monotonic() - self._born <= LIFETIME, 'OWNER_EXPIRED')
        source, authority, observer, memory = (self._source(), self._authority(), self._observer(), self._memory())
        _need(source is not None and authority is not None and observer is not None and memory is not None,
              'SOURCE_UNAVAILABLE')
        _safe_source_view(source, authority, observer, memory)
        _need(_pins(), 'SOURCE_PIN_MISMATCH')
        self._methods(source, authority)
        g._scan((source.identity, authority._registered_at))
        _need(type(source.identity) is str and source.identity == self._source_identity
              and source._authority() is authority)
        _need(type(authority._registered_at) is float and authority._registered_at == self._registered_at)
        registration = c._payload(source._registration)
        g._scan(registration)
        _need(registration == self._registration)
        _need(source._failure_reason is None, 'SOURCE_TERMINAL')
        _need(type(source._reads) is int and self._last_source_reads <= source._reads <= c.MAX_READS)
        _need(type(source._calls) is int and self._last_source_calls <= source._calls <= c.MAX_CALLS)
        _need(type(observer._clock) is int and observer._clock >= self._last_clock)
        self._last_source_reads, self._last_source_calls = source._reads, source._calls
        self._last_clock = observer._clock
        for record, raw in self._records:
            _need(_raw(_input_payload(record))[0] == raw, 'OUTPUT_MUTATED')
        for result, raw in self._outputs:
            _need(_raw(_result_payload(result))[0] == raw, 'OUTPUT_MUTATED')
        _safe_source_view(source, authority, observer, memory)
        # C checks issuer registration, original objects, source method pins and canonical history.
        actual_observer, actual_memory, reg = source._check()
        _need(actual_observer is observer and actual_memory is memory)
        self._guard()
        _need(not authority.failed and source._failure_reason is None and observer.failure is None,
              'SOURCE_TERMINAL')
        return source

    def _source_read(self, source, candidate_id):
        self._borrow()
        before = source._reads
        candidate = source.readback(candidate_id)  # actual original C handoff, not caller candidate data
        _need(type(candidate) is c.RegulatoryActionExperienceCandidate, 'SOURCE_MEMBERSHIP_REQUIRED')
        _need(source._reads == before + 1)
        self._borrow()
        self._guard()
        self._last_source_reads = source._reads
        return candidate, (before, source._reads)

    def _issue(self, result, *, record=None):
        packed, nodes = _raw(_result_payload(result))
        extra_bytes = extra_nodes = 0
        if record is not None:
            saved, extra_nodes = _raw(_input_payload(record))
            extra_bytes = len(saved)
        _need(self._bytes + len(packed) + extra_bytes <= MAX_RETAINED, 'RETAINED_BYTE_LIMIT')
        _need(self._nodes + nodes + extra_nodes <= MAX_NODES, 'RETAINED_NODE_LIMIT')
        records = self._records + (((record, saved),) if record is not None else ())
        outputs = self._outputs + ((result, packed),)
        total_bytes = self._bytes + len(packed) + extra_bytes
        total_nodes = self._nodes + nodes + extra_nodes
        # All serialization/allocation precedes the final live source checkpoint.
        source = self._borrow()
        self._guard()
        _need(not self._authority().failed and source._failure_reason is None
              and self._observer().failure is None, 'SOURCE_TERMINAL')
        _need(self._failure is None, self._failure or 'TERMINAL_BLOCKED')
        self._records, self._outputs = records, outputs
        self._bytes, self._nodes = total_bytes, total_nodes
        return result

    def handoff(self, candidate_id, *, encoded=None):
        if self._failure is not None:
            return self._fail(self._failure)
        entered = False
        try:
            self._enter()
            entered = True
            _need(self._calls < MAX_CALLS, 'CALL_LIMIT')
            self._calls += 1
            _need(type(candidate_id) is str and 0 < len(candidate_id) <= g.MAX_TEXT, 'LOCAL_ID_REQUIRED')
            g._scan(candidate_id)
            if encoded is not None:
                _need(type(encoded) is bytes and len(encoded) <= MAX_BYTES, 'BOUNDED_BYTES_REQUIRED')
            source = self._borrow()
            original, first_step = self._source_read(source, candidate_id)
            projected = g.RepresentationCodec().project(original)
            self._borrow()
            _need(projected.status == 'CONTENT_VALID_UNBOUND', 'FORMAT_INVALID')
            original_bytes = _raw(c._payload(original))[0]
            _need(_raw(projected.record.candidate_values)[0] == original_bytes, 'PROJECTION_CHANGED')
            decoded = g.RepresentationCodec().decode(projected.data if encoded is None else encoded)
            self._borrow()
            _need(decoded.status == 'CONTENT_VALID_UNBOUND', 'FORMAT_INVALID')
            _need(g.equivalent(projected.record, decoded.record)
                  and _raw(decoded.record.candidate_values)[0] == original_bytes, 'SOURCE_CONTENT_MISMATCH')
            for previous, _ in self._records:
                if previous.candidate['occurrence'] == original.occurrence:
                    _need(g.equivalent(g.RegulatoryExperienceRecordV1(previous.candidate_values), decoded.record),
                          'OCCURRENCE_CONFLICT')
                    return self._issue(HandoffResult('DUPLICATE_HANDOFF', reason='OCCURRENCE_ALREADY_HANDED_OFF'))
            _need(len(self._records) < MAX_CANDIDATES, 'CANDIDATE_LIMIT')
            source = self._borrow()  # independent live validation after codec work
            rebound, second_step = self._source_read(source, candidate_id)
            verified = g.RepresentationCodec().project(rebound)
            self._borrow()
            _need(verified.status == 'CONTENT_VALID_UNBOUND'
                  and g.equivalent(decoded.record, verified.record)
                  and _raw(c._payload(rebound))[0] == original_bytes, 'REBINDING_FAILED')
            evidence = rebound.evidence
            binding = (self.identity, self._registration, source.identity, rebound.identity,
                       evidence['identity'], rebound.occurrence, first_step, second_step,
                       evidence['post_order'], len(self._records) + 1)
            record = DiagnosticReviewInput('diagnostic-review-input:' + str(uuid4()),
                                           g._freeze(decoded.record.candidate_values), binding)
            return self._issue(HandoffResult('DIAGNOSTIC_REVIEW_READY', STAGES, record), record=record)
        except Exception as exc:
            return self._reject_exception(exc)
        finally:
            if entered:
                self._inflight = False

    def readback(self, input_id):
        if self._failure is not None:
            return self._fail(self._failure)
        entered = False
        try:
            self._enter()
            entered = True
            _need(self._reads < MAX_READS, 'READ_LIMIT')
            self._reads += 1
            _need(type(input_id) is str and 0 < len(input_id) <= g.MAX_TEXT, 'LOCAL_ID_REQUIRED')
            source = self._borrow()
            record = next((r for r, _ in self._records if r.identity == input_id), None)
            _need(record is not None, 'LOCAL_MEMBERSHIP_REQUIRED')
            candidate, step = self._source_read(source, record.candidate['identity'])
            fresh = g.RepresentationCodec().project(candidate)
            self._borrow()
            _need(fresh.status == 'CONTENT_VALID_UNBOUND'
                  and g.equivalent(g.RegulatoryExperienceRecordV1(record.candidate_values), fresh.record), 'REBINDING_FAILED')
            return self._issue(HandoffResult('DIAGNOSTIC_REVIEW_READY', STAGES, replace(record)))
        except Exception as exc:
            return self._reject_exception(exc)
        finally:
            if entered:
                self._inflight = False

    def terminal(self):
        if self._failure is not None:
            return self._fail(self._failure)
        entered = False
        try:
            self._enter()
            entered = True
            self._borrow()
            self._closed = True
            return HandoffResult('OWNER_SEALED', reason='DIAGNOSTIC_ONLY')
        except Exception as exc:
            return self._reject_exception(exc)
        finally:
            if entered:
                self._inflight = False
