"""RND-034/G: detached observational format, never an authority or store record.

Exact C candidate fields and all 37 source fields are retained. A successful
codec result establishes structure/consistency only, not truth or source binding.
No owner, exception, runtime object, store handle or permit is retained.
"""
from dataclasses import dataclass, fields
import hashlib
import json
import math
import time

from scenarios import regulatory_experience_ingress as ingress

SCHEMA = 'RND034_REGULATORY_OBSERVATION'
VERSION = 1
MAX_BYTES = 131072
MAX_NODES = 30000
MAX_DEPTH = 32  # C's 24-level source plus named candidate/envelope overhead.
MAX_TEXT = 1024
MAX_CALLS = 8
MAX_CANDIDATES = 4
MAX_TOTAL_BYTES = 1048576
MAX_TOTAL_NODES = 120000
MAX_REFERENCES = 64  # source event ceiling; effect/application lists retain C's 8.
LIFETIME = 60.0
CANDIDATE_FIELDS = tuple(f.name for f in fields(ingress.RegulatoryActionExperienceCandidate))
SOURCE_FIELDS = ingress.source._RF


class Invalid(ValueError):
    pass


def _need(ok, reason='INVALID_CONTENT'):
    if not ok:
        raise Invalid(reason)


def _scan(value):
    """Exact builtin types; canonical byte/tree budgets before full normalization."""
    nodes = size = 0
    def walk(v, depth):
        nonlocal nodes, size
        nodes += 1
        _need(nodes <= MAX_NODES and depth <= MAX_DEPTH, 'TREE_LIMIT')
        t = type(v)
        if t is tuple or t is list or t is dict:
            _need(len(v) <= MAX_NODES - nodes, 'TREE_LIMIT')
            size += 2 + max(0, len(v) - 1)  # delimiters and commas
            if t is dict:
                size += len(v)  # colons; keys/values are counted below
                for k, x in v.items():
                    _need(type(k) is str, 'INVALID_TYPE')
                    walk(k, depth + 1)
                    walk(x, depth + 1)
            else:
                for x in v:
                    walk(x, depth + 1)
        elif t is str:
            _need(len(v) <= MAX_TEXT, 'TEXT_LIMIT')
            size += len(_canonical(v))  # includes escaping and UTF-8 byte width
        elif t is bool or v is None:
            size += len(_canonical(v))
        elif t is int:
            _need(v.bit_length() <= 64, 'INVALID_NUMBER')
            size += len(_canonical(v))
        elif t is float:
            _need(math.isfinite(v), 'INVALID_NUMBER')
            size += len(_canonical(v))
        else:
            raise Invalid('INVALID_TYPE')
        _need(size <= MAX_BYTES, 'BYTE_LIMIT')
    walk(value, 0)
    return nodes


def _freeze(v):
    if type(v) is list or type(v) is tuple:
        return tuple(_freeze(x) for x in v)
    return v


def _pairs(v, keys=None):
    _need(type(v) is tuple)
    _need(all(type(p) is tuple and len(p) == 2 and type(p[0]) is str for p in v))
    names = tuple(p[0] for p in v)
    _need(len(set(names)) == len(names))
    if keys is not None:
        _need(names == keys)
    return dict(v)


def _canonical(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')


def _immutable(value):
    if type(value) is tuple:
        for child in value:
            _immutable(child)
    else:
        _need(type(value) is str or type(value) is int or type(value) is float
              or type(value) is bool or value is None, 'INVALID_TYPE')


def _validate(values):
    _immutable(values)
    _need(type(values) is tuple and len(values) == len(CANDIDATE_FIELDS))
    c = dict(zip(CANDIDATE_FIELDS, values))
    s = _pairs(c['source_payload'], SOURCE_FIELDS)
    for name in ('identity', 'ingress', 'issuer', 'epoch', 'experiment', 'arm', 'evidence_digest'):
        _need(type(c[name]) is str and bool(c[name]))
    for name in ('identity', 'owner', 'session', 'memory_scope', 'capture'):
        _need(type(s[name]) is str and bool(s[name]))
    _need(type(c['evidence_version']) is int and c['evidence_version'] == 1)
    _need(s['criterion'] == ingress.source.CRITERION)
    _need(type(s['criterion_version']) is int and s['criterion_version'] == 1)
    _need((type(s['threshold']) is int or type(s['threshold']) is float) and s['threshold'] == .6)
    _need(s['origin'] in (ingress.source.g.COMPOSITION, ingress.source.g.CONTROLLED))
    _need(s['authority'] == 'none' and s['source_kind'] == 'TRUSTED_SERIALIZED_MODULE_OBSERVER')
    _need(type(s['complete']) is bool and s['complete'] and s['missing'] == ())
    for key in ('need_pre', 'action_pre', 'post'):
        tone = _pairs(s[key])
        _need('fatigue' in tone)
        for number in tone.values():
            _need((type(number) is int or type(number) is float) and 0 <= number <= 1, 'INVALID_NUMBER')
    pre, post = _pairs(s['action_pre'])['fatigue'], _pairs(s['post'])['fatigue']
    expected = ingress.classify_fatigue_transition(pre, post)
    _need((type(c['raw_delta']) is int or type(c['raw_delta']) is float)
          and (type(c['deviation_relief']) is int or type(c['deviation_relief']) is float))
    _need(type(c['threshold_crossed']) is bool)
    _need((c['classification'], c['raw_delta'], c['deviation_relief'], c['threshold_crossed']) == expected)
    for key in ('decision', 'candidate', 'execution', 'effects', 'applications', 'consumptions',
                'selection_witness', 'decision_consumption', 'need_source', 'post_event'):
        _need(type(s[key]) is tuple and bool(s[key]))
    for key in ('effects', 'applications', 'consumptions'):
        _need(len(s[key]) <= 8, 'REFERENCE_LIMIT')
    for key in ('intervening_events', 'measurements', 'context', 'confounders', 'statuses'):
        _need(type(s[key]) is tuple and len(s[key]) <= MAX_REFERENCES, 'REFERENCE_LIMIT')
    _need(all(flag in s['statuses'] for flag in
              ('PRE_VERIFIED', 'ACTION_OBSERVED', 'ACTION_LINKED_OUTCOME', 'CAUSAL_ATTRIBUTION_UNKNOWN')))
    _need(type(s['horizon']) is str and bool(s['horizon']))
    h = s['horizon_declaration']
    _need(type(h) is tuple and len(h) == 5 and h[0] == s['capture'])
    _need(type(h[3]) is int and h[3] >= 0)
    _need(h[4] is None or type(h[4]) is int and h[4] >= 0)
    _need(s['horizon'] == ('EXPLICIT_END_OF_CAPTURE' if h[4] is None else 'POST_AT_DECLARED_HORIZON:' + str(h[4])))
    _need(type(s['pre_order']) is int and type(s['post_order']) is int
          and h[3] < s['pre_order'] < s['post_order'])
    _pairs(s['timeline'])
    _need(c['occurrence'] == (c['experiment'], c['arm'], s['owner'], s['session'],
                               s['memory_scope'], s['execution'][0]))
    binding = c['admission_binding']
    _need(type(binding) is tuple and len(binding) == len(fields(ingress.EvidenceAdmission)))
    b = dict(zip((f.name for f in fields(ingress.EvidenceAdmission)), binding))
    for key in ('ingress', 'issuer', 'epoch', 'occurrence', 'eligibility'):
        _need(b[key] == c[key])
    _need(b['source_digest'] == c['evidence_digest'] and b['capture'] == s['capture']
          and b['cutoff'] == s['post_order'] and b['origin'] == s['origin'])
    _need(type(b['ordinal']) is int and 1 <= b['ordinal'] <= ingress.MAX_CANDIDATES)
    _need(b['profile'] == ingress.PROFILE and b['authority'] == 'ISOLATED_CANDIDATE_ADMISSION_ONLY')
    _need(c['eligibility'] == ('ADMITTED_OBSERVATIONAL_COMPOSITION' if s['origin'] == ingress.source.g.COMPOSITION
                               else 'ADMITTED_OBSERVATIONAL_CONTROLLED'))
    _need(type(c['observed_occurrences']) is int and c['observed_occurrences'] == 1)
    fixed = dict(independently_validated_occurrences='UNKNOWN', causal_attribution='CAUSAL_ATTRIBUTION_UNKNOWN',
                 epistemic_status='OBSERVATIONAL_ASSOCIATION', uncertainty='NOT_ESTIMATED',
                 applicability='OBSERVED_SCOPE_ONLY', review='SINGLE_OBSERVATION_ONLY', persistence_intent='NONE',
                 unsupported_dimensions=('verified_stability_need', 'global_action_utility',
                                         'generalized_eligibility', 'production_execution_identity'),
                 downstream=ingress.DOWNSTREAM)
    _need(all(c[k] == v for k, v in fixed.items()))
    # Integrity consistency only: a forger can recompute this checksum.
    raw = ingress.source.scalar(tuple(s[k] for k in SOURCE_FIELDS), MAX_BYTES)
    _need(hashlib.sha256(raw).hexdigest() == c['evidence_digest'], 'DIGEST_MISMATCH')
    return c


@dataclass(frozen=True, slots=True)
class RegulatoryExperienceRecordV1:
    """All fields immutable builtins. Constructing this type authenticates nothing."""
    candidate_values: tuple

    @property
    def source_binding(self):
        return 'NOT_REBOUND'

    @property
    def authority(self):
        return 'none'

    @property
    def candidate(self):
        return dict(zip(CANDIDATE_FIELDS, self.candidate_values))

    @property
    def evidence(self):
        return dict(self.candidate['source_payload'])


@dataclass(frozen=True, slots=True)
class CodecResult:
    status: str
    record: RegulatoryExperienceRecordV1 | None = None
    data: bytes | None = None
    reason: str = ''
    authority: str = 'none'


def _envelope(record):
    _need(type(record) is RegulatoryExperienceRecordV1, 'INVALID_TYPE')
    values = record.candidate_values
    _scan(values)  # reject arbitrary objects before semantic validation
    c = _validate(values)
    envelope = {'schema': SCHEMA, 'version': VERSION, 'candidate': c}
    return envelope, _scan(envelope)  # same tree budget as the decoder


def equivalent(left, right):
    """Full canonical content equivalence, never authentication or independence."""
    try:
        a, _ = _envelope(left)
        b, _ = _envelope(right)
        return _canonical(a) == _canonical(b)
    except (ValueError, TypeError, OverflowError, RecursionError, AttributeError):
        return False


def _json_preflight(raw):
    _need(type(raw) is bytes, 'INVALID_TYPE')
    _need(len(raw) <= MAX_BYTES, 'BYTE_LIMIT')
    depth = tokens = 0
    quoted = escaped = False
    for char in raw:
        if quoted:
            if escaped:
                escaped = False
            elif char == 92:
                escaped = True
            elif char == 34:
                quoted = False
        elif char == 34:
            quoted = True
            tokens += 1
        elif char in (91, 123):
            depth += 1
            tokens += 1
            _need(depth <= MAX_DEPTH, 'TREE_LIMIT')
        elif char in (93, 125):
            depth -= 1
        elif char == 44:
            tokens += 1
        _need(tokens <= MAX_NODES, 'TREE_LIMIT')


def _object(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, 'DUPLICATE_KEY')
        result[key] = value
    return result


class RepresentationCodec:
    """Finite scalar-only codec owner; first failure seals it, with no retries."""
    def __init__(self):
        self._calls = self._bytes = self._nodes = 0
        self._born = time.monotonic()
        self._failure = None
        self._identities = ()

    def _run(self, operation, value):
        if self._failure is not None:
            return CodecResult('TERMINAL_BLOCKED', reason=self._failure)
        try:
            _need(self._calls < MAX_CALLS and time.monotonic() - self._born <= LIFETIME, 'OWNER_LIMIT')
            self._calls += 1
            if operation == 'project':
                _need(type(value) is ingress.RegulatoryActionExperienceCandidate, 'INVALID_TYPE')
                obj = vars(value)
                _scan(obj)  # keys/values preflight before membership/hash/comparison
                _need(set(obj) == set(CANDIDATE_FIELDS))
                values = tuple(obj[k] for k in CANDIDATE_FIELDS)
                _validate(values)
                record = RegulatoryExperienceRecordV1(_freeze(values))
                envelope, nodes = _envelope(record)
            elif operation == 'encode':
                record = value
                envelope, nodes = _envelope(record)
            else:
                _json_preflight(value)
                envelope = json.loads(value.decode('utf-8'), object_pairs_hook=_object,
                                      parse_constant=lambda _: (_ for _ in ()).throw(Invalid('INVALID_NUMBER')))
                nodes = _scan(envelope)
                _need(type(envelope) is dict and set(envelope) == {'schema', 'version', 'candidate'}, 'SCHEMA_MISMATCH')
                _need(type(envelope['schema']) is str and envelope['schema'] == SCHEMA, 'SCHEMA_MISMATCH')
                _need(type(envelope['version']) is int, 'INVALID_VERSION')
                _need(envelope['version'] == VERSION, 'UNSUPPORTED_VERSION')
                c = envelope['candidate']
                _need(type(c) is dict and set(c) == set(CANDIDATE_FIELDS))
                values = tuple(_freeze(c[k]) for k in CANDIDATE_FIELDS)
                _validate(values)
                record = RegulatoryExperienceRecordV1(values)
            raw = _canonical(envelope)
            _json_preflight(raw)  # producer output must pass decoder's raw gate
            _need(len(raw) <= MAX_BYTES and self._bytes + len(raw) <= MAX_TOTAL_BYTES, 'BYTE_LIMIT')
            _need(self._nodes + nodes <= MAX_TOTAL_NODES, 'TREE_LIMIT')
            identity = (record.candidate['issuer'], record.candidate['epoch'], record.candidate['identity'])
            if identity not in self._identities:
                _need(len(self._identities) < MAX_CANDIDATES, 'CANDIDATE_LIMIT')
                self._identities += (identity,)
            self._bytes += len(raw)
            self._nodes += nodes
            return CodecResult('CONTENT_VALID_UNBOUND', record, raw)
        except Exception as exc:
            # Keep no caller exception, arbitrary message, traceback or native graph.
            reason = exc.args[0] if type(exc) is Invalid and exc.args and type(exc.args[0]) is str else 'INVALID_CONTENT'
            self._failure = reason
            return CodecResult('REJECTED', reason=reason)

    def project(self, candidate):
        """Caller obtains original candidate via C live readback; no trust is restored."""
        return self._run('project', candidate)

    def encode(self, record):
        return self._run('encode', record)

    def decode(self, raw):
        return self._run('decode', raw)
