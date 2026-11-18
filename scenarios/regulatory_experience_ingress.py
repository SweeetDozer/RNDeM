"""RND-034/C: explicit isolated observational candidate admission; no learning writes.

The independent authority must register the live RND-033 owner BEFORE observe().
The private bridge is source-pinned, synchronous and experimental, not a public
production authentication API or protection against a hostile trusted Python owner.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
import hashlib
import json
from pathlib import Path
import time
from types import MethodType
from uuid import uuid4
import weakref

from scenarios import prospective_regulatory_experience as source

PINS = (
    ('prospective_regulatory_experience.py', 'f9ddd263d009dc60b59ed7dee73739be9de150e8b0f09a617e37b06090fbf169'),
    ('native_need_epistemic_grounding.py', '9ed13dc8bc218e318868e8cdc1852198ce7e2e59022e49c7ec218e910a61a472'),
)
_METHODS = tuple((name, getattr(source.CaptureOwner, name)) for name in
                 ('observe', 'finish', 'terminal', '_healthy', '_check_memory'))
MAX_CALLS, MAX_CANDIDATES, MAX_READS = 8, 4, 8
MAX_RETAINED, MAX_NODES, MAX_OUTPUT, LIFETIME = 1048576, 30000, 131072, 60.
PROFILE = 'RND034_ISOLATED_FATIGUE_OBSERVATION_V1'
DOWNSTREAM = (('DRAFT', 'NOT_ATTEMPTED'), ('COMMIT', 'NOT_ATTEMPTED'),
              ('PERSISTED', 'NOT_ATTEMPTED'), ('ACQUIRED_AVAILABLE', 'NOT_ESTABLISHED'),
              ('FUTURE_CONSUMED', 'NOT_ATTEMPTED'), ('BEHAVIOR_CHANGED', 'NOT_ESTABLISHED'),
              ('CAUSAL_LEARNING', 'NOT_ESTABLISHED'))


def _require(condition):
    if not condition:
        raise source.g.Invalid('ingress_integrity')


def _pins():
    root = Path(source.__file__).parent
    return all(hashlib.sha256((root / name).read_bytes()).hexdigest() == pin for name, pin in PINS)


def _tuple_tree(value):
    return tuple(_tuple_tree(v) for v in value) if type(value) is list else value


def _detach(raw):
    # raw has already passed the exact builtin scalar/size/depth preflight.
    return _tuple_tree(json.loads(raw))


@dataclass(frozen=True)
class SourceRegistration:
    identity: str
    issuer: str
    epoch: str
    experiment: str
    arm: str
    owner: str
    session: str
    memory_scope: str
    origin: str
    profile: str = PROFILE


@dataclass(frozen=True)
class EvidenceAdmission:
    identity: str
    ingress: str
    issuer: str
    epoch: str
    occurrence: tuple
    source_digest: str
    capture: str
    cutoff: int
    ordinal: int
    eligibility: str
    origin: str
    profile: str = PROFILE
    authority: str = 'ISOLATED_CANDIDATE_ADMISSION_ONLY'


@dataclass(frozen=True)
class RegulatoryActionExperienceCandidate:
    identity: str
    ingress: str
    issuer: str
    epoch: str
    experiment: str
    arm: str
    occurrence: tuple
    source_payload: tuple
    evidence_digest: str
    classification: str
    raw_delta: float
    deviation_relief: float
    threshold_crossed: bool
    eligibility: str
    admission_binding: tuple
    evidence_version: int = 1
    observed_occurrences: int = 1
    independently_validated_occurrences: str = 'UNKNOWN'
    causal_attribution: str = 'CAUSAL_ATTRIBUTION_UNKNOWN'
    epistemic_status: str = 'OBSERVATIONAL_ASSOCIATION'
    uncertainty: str = 'NOT_ESTIMATED'
    applicability: str = 'OBSERVED_SCOPE_ONLY'
    review: str = 'SINGLE_OBSERVATION_ONLY'
    persistence_intent: str = 'NONE'
    unsupported_dimensions: tuple = ('verified_stability_need', 'global_action_utility',
                                     'generalized_eligibility', 'production_execution_identity')
    downstream: tuple = DOWNSTREAM

    @property
    def evidence(self):
        return dict(self.source_payload)  # fresh view; values are immutable builtins

    @property
    def origin(self):
        return self.evidence['origin']

    @property
    def criterion(self):
        return self.evidence['criterion']

    @property
    def pre(self):
        return dict(self.evidence['action_pre'])['fatigue']

    @property
    def post(self):
        return dict(self.evidence['post'])['fatigue']

    @property
    def action(self):
        return dict(self.evidence['decision'][2])['decision_pattern_id']


@dataclass(frozen=True)
class AdmissionResult:
    status: str
    stages: tuple = ()
    candidate_id: str = ''
    reasons: tuple = ()
    authority: str = 'ISOLATED_CANDIDATE_ADMISSION_ONLY'


@dataclass(frozen=True)
class IngressReport:
    ingress: str
    status: str
    candidate_ids: tuple = ()
    observed_occurrences: int = 0
    independent_occurrences: str = 'UNKNOWN'
    reasons: tuple = ()
    authority: str = 'none'
    downstream: tuple = DOWNSTREAM


_TYPES = (SourceRegistration, EvidenceAdmission, RegulatoryActionExperienceCandidate, AdmissionResult, IngressReport)
_LAYOUTS = {t: tuple(f.name for f in fields(t)) for t in _TYPES}


def _payload(obj):
    t = type(obj)
    _require(any(t is known for known in _TYPES))
    values = vars(obj)
    _require(len(values) == len(_LAYOUTS[t])
             and all(type(k) is str and k in _LAYOUTS[t] for k in values))
    return tuple(getattr(obj, name) for name in _LAYOUTS[t])


def _raw(obj):
    return source.scalar(_payload(obj), MAX_OUTPUT)


def classify_fatigue_transition(pre, post):
    """Pure criterion-local interpretation; never authenticates input evidence."""
    source.scalar((pre, post))
    _require(type(pre) in (int, float) and type(post) in (int, float)
             and 0 <= pre <= 1 and 0 <= post <= 1)
    relief = max(0., pre - .6) - max(0., post - .6)
    status = 'RELIEF' if relief > 0 else 'WORSENING' if relief < 0 else 'NO_RELIEF'
    return status, post-pre, relief, pre > .6 and post <= .6


class RegulatoryIngressAuthority:
    """One pre-capture registration. Never grants persistence or action authority."""

    def __init__(self):
        self.identity = 'ingress-authority:' + str(uuid4())
        self.epoch = 'ingress-epoch:' + str(uuid4())
        self._entry = None
        self._ingress_ref = None
        self._registered_at = None
        self.failed = False

    def register(self, observer, memory, *, experiment, arm, origin):
        if self.failed or self._entry is not None:
            return None
        try:
            _require(_pins())
            _require(type(observer) is source.CaptureOwner and type(memory) is source.g.ContextMemory)
            source.scalar((experiment, arm, origin))
            _require(type(experiment) is str and 0 < len(experiment) <= 256
                     and type(arm) is str and 0 < len(arm) <= 256)
            _require(type(origin) is str and origin in source.ORIGINS)
            _require(observer._memory is None and type(observer._issued) is tuple and len(observer._issued) == 0
                     and type(observer._attempts) is tuple and len(observer._attempts) == 0
                     and observer._active is False and observer.failure is None)
            _require(type(memory.events) is list and len(memory.events) == 0
                     and source.g.tone_payload(memory.tone_state) == source.g.tone_payload(source.g.ToneState()))
            self._methods(observer)
            reg = SourceRegistration('source-binding:' + str(uuid4()), self.identity, self.epoch,
                                     experiment, arm, observer.identity, observer.session, observer.scope, origin)
            self._entry = (reg, _raw(reg), weakref.ref(observer), weakref.ref(memory), id(memory.events))
            self._registered_at = time.monotonic()
            return reg
        except BaseException:
            self.failed = True
            return None

    @staticmethod
    def _methods(observer):
        for name, original in _METHODS:
            method = getattr(observer, name)
            _require(type(method) is MethodType and method.__self__ is observer
                     and method.__func__ is original)

    def _resolve(self, registration, ingress):
        _require(self._ingress_ref is not None and self._ingress_ref() is ingress)
        _require(not self.failed and self._entry is not None
                 and type(self._registered_at) is float and time.monotonic() - self._registered_at <= LIFETIME)
        reg, raw, observer_ref, memory_ref, collection = self._entry
        _require(registration is reg and _raw(reg) == raw)
        _require(self.identity == reg.issuer and self.epoch == reg.epoch)
        observer, memory = observer_ref(), memory_ref()
        _require(observer is not None and memory is not None and _pins())
        self._methods(observer)
        for name, ceiling in (('_issued', source.MAX_CAPTURES), ('_attempts', source.MAX_CAPTURES),
                              ('_reports', source.MAX_EVENTS), ('_frontier', source.MAX_EVENTS)):
            value = getattr(observer, name)
            _require(type(value) is tuple and len(value) <= ceiling)
        source.scalar((observer.identity, observer.session, observer.scope))
        _require((observer.identity, observer.session, observer.scope) == (reg.owner, reg.session, reg.memory_scope))
        _require(id(memory.events) == collection and not observer._active and observer._healthy())
        return observer, memory, reg


class RegulatoryEvidenceIngress:
    """Bounded owner-local candidates; no runtime hooks, writer or consumer API."""

    def __init__(self, authority, registration):
        self.identity = 'regulatory-ingress:' + str(uuid4())
        self._authority = weakref.ref(authority) if type(authority) is RegulatoryIngressAuthority else lambda: None
        self._registration = registration
        self._started = time.monotonic()
        self._calls = self._reads = self._bytes = self._nodes = 0
        self._admissions = ()  # independently issued immutable headers + canonical bytes
        self._records = ()  # (occurrence key, digest, original candidate, original bytes)
        self._outputs = ()  # issued readback/result/report object + original bytes
        self._failure_reason = None
        self._failure = None
        self._terminal = None
        try:
            _require(type(authority) is RegulatoryIngressAuthority)
            # Registration exists before observe; resolving it requires observed memory later.
            _require(authority._entry is not None and authority._entry[0] is registration)
            _require(_raw(registration) == authority._entry[1])
            _require(authority._ingress_ref is None)
            authority._ingress_ref = weakref.ref(self)
        except BaseException:
            self._fail('registration_rejected')

    def _fail(self, reason):
        if self._failure_reason is None:
            self._failure_reason = reason
        # Check exact tiny builtins before equality, independently of serializers.
        expected = (self.identity, 'TERMINAL_BLOCKED', (), 0, 'UNKNOWN',
                    (self._failure_reason,), 'none', DOWNSTREAM)
        def safe(v, depth=0):
            if depth > 5:
                return False
            if type(v) is tuple:
                return len(v) <= 16 and all(safe(i, depth+1) for i in v)
            return type(v) in (str, int) and (type(v) is int or len(v) <= 256)
        valid = type(self._failure) is IngressReport
        if valid:
            values = vars(self._failure)
            valid = (len(values) == len(_LAYOUTS[IngressReport])
                     and all(type(k) is str and k in _LAYOUTS[IngressReport] for k in values))
            if valid:
                actual = tuple(values[k] for k in _LAYOUTS[IngressReport])
                valid = safe(actual) and actual == expected
        if not valid:
            self._failure = IngressReport(self.identity, 'TERMINAL_BLOCKED', reasons=(self._failure_reason,))
        return self._failure

    def _check(self):
        _require(time.monotonic() - self._started <= LIFETIME)
        authority = self._authority()
        _require(authority is not None)
        observer, memory, reg = authority._resolve(self._registration, self)
        observer._check_memory(memory)
        for header, raw in self._admissions:
            _require(_raw(header) == raw)
        for _, _, candidate, raw in self._records:
            _require(_raw(candidate) == raw)
        for obj, raw in self._outputs:
            _require(_raw(obj) == raw)
        return observer, memory, reg

    def _issued(self, obj, *, retained=False):
        raw, nodes = source._encode(_payload(obj), MAX_OUTPUT)
        if retained:
            _require(self._bytes + len(raw) <= MAX_RETAINED and self._nodes + nodes <= MAX_NODES)
            self._bytes += len(raw)
            self._nodes += nodes
        self._outputs += ((obj, raw),)
        return obj

    def admit(self, receipt):
        if self._failure_reason is not None:
            return self._fail(self._failure_reason)
        if self._terminal is not None:
            # Validate even closed outputs, but never reopen admission.
            try:
                self._check()
                return AdmissionResult('REJECTED', reasons=('EPOCH_SEALED',))
            except BaseException:
                return self._fail('integrity_failure')
        try:
            _require(self._calls < MAX_CALLS)
            self._calls += 1
            observer, memory, reg = self._check()
            if type(receipt) is not source.RegulatoryExperienceReceipt:
                return self._issued(AdmissionResult('REJECTED', reasons=('EXACT_ISSUED_RECEIPT_REQUIRED',)), retained=True)
            values = vars(receipt)
            _require(len(values) == len(source._RF)
                     and all(type(k) is str and k in source._RF for k in values))
            raw = source.scalar(source.pack(receipt), MAX_OUTPUT)
            issued = next((saved for obj, saved in observer._issued if obj is receipt), None)
            if issued is None:
                return self._issued(AdmissionResult('SOURCE_REJECTED', reasons=('NOT_ORIGINAL_ISSUED_OBJECT',)), retained=True)
            _require(raw == issued)
            _require((receipt.owner, receipt.session, receipt.memory_scope, receipt.origin) ==
                     (reg.owner, reg.session, reg.memory_scope, reg.origin))
            _require(receipt.authority == 'none' and receipt.source_kind == 'TRUSTED_SERIALIZED_MODULE_OBSERVER')
            observer._check_memory(memory)
            _require(observer._memory() is memory and observer._origin == reg.origin)
            attempt = next((a for a in observer._attempts if a['identity'] == receipt.capture), None)
            _require(attempt is not None and attempt['closed'])
            # No new capture/events/clock work after this POST may borrow its cutoff.
            _require(observer._attempts[-1] is attempt and observer._clock == receipt.post_order)
            if receipt.origin == source.g.FIXTURE:
                return self._issued(AdmissionResult('FIXTURE_DIAGNOSTIC_ONLY', ('SOURCE_VERIFIED',),
                                                   reasons=('ORIGIN_NOT_ADMITTED',)), retained=True)
            if not (receipt.criterion == source.CRITERION and type(receipt.criterion_version) is int
                    and receipt.criterion_version == 1 and receipt.threshold == .6):
                return self._issued(AdmissionResult('UNSUPPORTED', ('SOURCE_VERIFIED',),
                                                   reasons=('CRITERION_NOT_SUPPORTED',)), retained=True)
            if not receipt.complete or receipt.missing:
                return self._issued(AdmissionResult('INCOMPLETE_OBSERVATION', ('SOURCE_VERIFIED',),
                                                   reasons=receipt.missing or ('INCOMPLETE',)), retained=True)
            required = ('PRE_VERIFIED', 'ACTION_OBSERVED', 'ACTION_LINKED_OUTCOME', 'CAUSAL_ATTRIBUTION_UNKNOWN')
            _require(all(flag in receipt.statuses for flag in required))
            _require(receipt.selection_witness and receipt.decision_consumption and receipt.effects
                     and receipt.consumptions and receipt.applications and receipt.execution
                     and receipt.need_source and receipt.action_pre and receipt.post)
            _require(receipt.horizon_declaration == (receipt.capture,) + attempt['horizon'])
            key = (reg.experiment, reg.arm, reg.owner, reg.session, reg.memory_scope, receipt.execution[0])
            digest = hashlib.sha256(raw).hexdigest()
            for existing, old_digest, candidate, _ in self._records:
                if existing == key:
                    _require(digest == old_digest)
                    return self._issued(AdmissionResult('DUPLICATE_OCCURRENCE', ('SOURCE_VERIFIED',),
                                                       candidate.identity), retained=True)
            _require(len(self._records) < MAX_CANDIDATES)
            # Distinct views with overlapping source intervals are not extra support.
            start = dict(receipt.timeline)['T_need_PRE']
            for _, _, old, _ in self._records:
                _require(start > old.evidence['post_order'])
            detached = _detach(raw)
            evidence = tuple(zip(source._RF, detached))
            view = dict(evidence)
            pre, post = dict(view['action_pre'])['fatigue'], dict(view['post'])['fatigue']
            classification, delta, relief, crossed = classify_fatigue_transition(pre, post)
            eligibility = ('ADMITTED_OBSERVATIONAL_COMPOSITION' if reg.origin == source.g.COMPOSITION
                           else 'ADMITTED_OBSERVATIONAL_CONTROLLED')
            binding = EvidenceAdmission('evidence-admission:' + str(uuid4()), self.identity, reg.issuer,
                reg.epoch, key, digest, receipt.capture, receipt.post_order, len(self._records)+1,
                eligibility, reg.origin)
            candidate = RegulatoryActionExperienceCandidate('regulatory-candidate:' + str(uuid4()),
                self.identity, reg.issuer, reg.epoch, reg.experiment, reg.arm, key, evidence, digest,
                classification, delta, relief, crossed, eligibility, _payload(binding))
            packed, nodes = source._encode(_payload(candidate), MAX_OUTPUT)
            binding_raw, binding_nodes = source._encode(_payload(binding), MAX_OUTPUT)
            _require(self._bytes + len(packed) + len(binding_raw) <= MAX_RETAINED
                     and self._nodes + nodes + binding_nodes <= MAX_NODES)
            self._bytes += len(packed) + len(binding_raw)
            self._nodes += nodes + binding_nodes
            self._admissions += ((binding, binding_raw),)
            self._records += ((key, digest, candidate, packed),)
            result = self._issued(AdmissionResult('CANDIDATE_FORMED',
                ('SOURCE_VERIFIED', 'OBSERVATION_ADMISSIBLE', eligibility, 'CANDIDATE_FORMED'),
                candidate.identity), retained=True)
            return result
        except BaseException:
            return self._fail('admission_integrity_or_budget')

    def readback(self, candidate_id):
        if self._failure_reason is not None:
            return self._fail(self._failure_reason)
        try:
            _require(self._reads < MAX_READS)
            self._reads += 1
            self._check()
            if type(candidate_id) is not str:
                return self._issued(AdmissionResult('REJECTED', reasons=('EXACT_LOCAL_ID_REQUIRED',)), retained=True)
            source.scalar((candidate_id,))
            for _, _, candidate, raw in self._records:
                if candidate.identity == candidate_id:
                    copy = replace(candidate)
                    _require(_raw(copy) == raw)
                    # Immutable subtree/raw bytes shared, native aliases never retained.
                    self._outputs += ((copy, raw),)
                    return copy
            return self._issued(AdmissionResult('REJECTED', reasons=('FOREIGN_OR_UNKNOWN_CANDIDATE',)), retained=True)
        except BaseException:
            return self._fail('readback_integrity_or_budget')

    def terminal(self):
        if self._failure_reason is not None:
            return self._fail(self._failure_reason)
        try:
            self._check()
            if self._terminal is None:
                self._terminal = self._issued(IngressReport(self.identity, 'SEALED_IN_MEMORY_CANDIDATES',
                    tuple(row[2].identity for row in self._records), len(self._records)), retained=True)
            return self._terminal
        except BaseException:
            return self._fail('terminal_integrity_or_budget')


def begin(root, *, origin=source.g.COMPOSITION, experiment='RND034C', arm='isolated'):
    """Trusted composition root; creates source and registers BEFORE observe()."""
    x = source.setup(root)
    observer = source.CaptureOwner()
    authority = RegulatoryIngressAuthority()
    registration = authority.register(observer, x['memory'], experiment=experiment, arm=arm, origin=origin)
    ingress = RegulatoryEvidenceIngress(authority, registration)
    return x, observer, authority, ingress


def trajectory(root, *, preserve=False, execute=True, apply=True, post_available=True,
               need=True, horizon_tick=34, deny=False, prediction=False, unknown=False,
               duplicate_outcomes=False):
    """Finite existing native module composition. No ingestion inside native catches."""
    origin = source.g.CONTROLLED if preserve or deny or prediction else source.g.COMPOSITION
    x, observer, authority, ingress = begin(root, origin=origin)
    m, n = x['memory'], x['neuro']
    with observer.observe(*(x[k] for k in ('memory','neuro','homeostasis','active','selector','executor','guard')),
                          origin=origin, horizon_tick=horizon_tick):
        for tick in range(1, 33 if need else 2):
            for op in n.run(tick, m):
                m.add_event(op)
        for op in x['homeostasis'].run(33, m, m.tone_state, x['active']):
            m.add_event(op)
        if preserve:
            x['active'].activate(x['registry'].id('thought_preserve_integrity'), .95, 33, 'CONTROLLED_FIXTURE')
        if deny:
            x['state'].mode = 'consolidation'
        source.ActionProposer(x['registry']).propose(34, m, x['active'], x['candidates'], x['state'])
        decision = x['selector'].select(34, x['candidates'], x['state'], x['guard'])
        if decision:
            m.add_event(decision)
        if deny:
            x['state'].mode = 'active'
        effects = x['executor'].run(34, m, x['state'], x['guard']) if execute else []
        if apply:
            for op in effects:
                m.add_event(op)
            for op in n.run_effects(34, m):
                m.add_event(op)
        if prediction:
            m.add_event(source.g.ContextOperation(x['ids'].next('op'), source.g.OperationMarker.PREDICTION,
                35, 'CONTROLLED_FIXTURE', None, dict(prediction_id='prediction-fixture',
                    expected_tone_delta={'fatigue': -.1}, probability=1.)))
            for op in n.run(35, m):
                m.add_event(op)
        if unknown:
            m.add_event(source.g.ContextOperation(x['ids'].next('op'), source.g.OperationMarker.NEUROMODULATION_UPDATE,
                34, 'UNVERIFIED_FIXTURE', None, {'tone_state':m.tone_state, 'tone_delta':{}}))
        if duplicate_outcomes:
            from clc.outcome.outcome_evaluator import OutcomeEvaluator
            for op in OutcomeEvaluator(x['ids'],x['registry']).run(36,m,x['active']):
                m.add_event(op)
        receipt = observer.finish(m, post_available=post_available)
    result = ingress.admit(receipt)
    return x, observer, authority, ingress, receipt, result


if __name__ == '__main__':
    import tempfile
    with tempfile.TemporaryDirectory(prefix='rnd034c-') as directory:
        for name, preserve in (('P1',False), ('P2',True)):
            x, observer, authority, ingress, receipt, result = trajectory(Path(directory)/name, preserve=preserve)
            candidate = ingress.readback(result.candidate_id) if type(result) is AdmissionResult else None
            print(name, result.status, candidate.classification if type(candidate) is RegulatoryActionExperienceCandidate else '',
                  (candidate.pre, candidate.post, candidate.origin) if type(candidate) is RegulatoryActionExperienceCandidate else '')
