"""RND-030 first pass: passive, scoped comparison; no action preference/authority.

The pure boundary consumes detached tuples plus an independently retained capture
allowlist. Capture authenticity relies on the trusted serialized experiment owner,
not hashes or hostile-Python security. Fixtures are explicitly non-native.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, fields, replace
import hashlib
import json
import math
from pathlib import Path
import tempfile
import time

from scenarios import native_epistemic_need_assessment as native

VERSION = 2
PROFILE = 'CONFIRMED_SUPPORT_COMPLETION_GAP:v1'
MAX_SOURCES, MAX_TARGETS, MAX_PAIRS, MAX_REFS, MAX_EDGES = 4, 4, 6, 32, 12
MAX_INPUT, MAX_OUTPUT, MAX_NODES, MAX_DEPTH, MAX_EVENTS = 1048576, 131072, 120000, 32, 64
KINDS = ('MISSING_ASSOCIATION', 'SUPPORT_CONFIRMATION', 'DISAGREEMENT_VERIFICATION')
EDGE_KINDS = ('KNOWN_STRUCTURAL_DEPENDENCY', 'CONDITIONAL_DEPENDENCY',
              'POTENTIAL_OVERLAP', 'OBSERVED_OVERLAP', 'UNKNOWN')
COMPLETION = 'MATCHING_INDEPENDENT_SUPPORT_THRESHOLD'
COMPLETIONS = {'SUPPORT_CONFIRMATION': COMPLETION,
               'MISSING_ASSOCIATION': 'EXACT_PERSISTED_ASSOCIATION',
               'DISAGREEMENT_VERIFICATION': 'INDEPENDENT_DISAGREEMENT_VERIFICATION'}
UNKNOWN = ('physical_cost', 'future_effect', 'matching_next_observation',
           'future_authorization', 'future_create', 'future_selection', 'utility')


class Invalid(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Invalid(reason)


def bounded(value, limit=MAX_INPUT):
    """Reject before canonicalization; no user serialization, iteration or repr."""
    nodes, size = 0, 0
    def visit(v, depth):
        nonlocal nodes, size
        nodes += 1
        require(nodes <= MAX_NODES and depth <= MAX_DEPTH, 'scalar_budget')
        t = type(v)
        if t is tuple:
            require(len(v) <= MAX_NODES - nodes, 'scalar_budget')
            size += 2 + len(v)
            require(size <= limit, 'payload_budget')
            for item in v:
                visit(item, depth + 1)
        elif t is str:
            require(len(v) <= native.MAX_BYTES, 'text_budget')
            size += len(v.encode('utf-8')) + 2
        elif t is int:
            require(v.bit_length() <= 64, 'integer_width')
            size += 22
        elif t is float:
            require(math.isfinite(v), 'nonfinite')
            size += 26
        elif t is bool or v is None:
            size += 5
        else:
            raise Invalid('non_builtin_scalar')
        require(size <= limit, 'payload_budget')
    visit(value, 0)
    raw = json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    require(len(raw) <= limit, 'payload_budget')
    return raw, nodes


def digest(value):
    return hashlib.sha256(bounded(value)[0]).hexdigest()


def pack(obj):
    return tuple(getattr(obj, f.name) for f in fields(obj))


def source_id(source):
    return digest(source)


def canonical_patterns(ctx, act, hypotheses):
    """Native normalization on detached copies, then collapse equal signed zeros.

    Conversion belongs to the existing native constructors, after exact scalar
    and shape/value validation. No tolerance, rounding or arbitrary coercion.
    Source packets and their authoritative byte fingerprints stay untouched.
    """
    bounded((ctx, act, hypotheses))
    native.validate_pair(ctx, act)
    require(type(hypotheses) is tuple and len(hypotheses) <= 2, 'hypothesis_budget')
    c = native.SerializedNFPContextV1(*ctx)
    a = native.SerializedNFPActionV1(*act)
    effects = tuple(native.SerializedObservedEffectV1(*h) for h in hypotheses)
    def zeros(values):
        return tuple(0.0 if v == 0.0 else v for v in values)
    return ((c.modality, c.topology, tuple(zeros(frame) for frame in c.frames)),
            (a.modality, a.topology, zeros(a.values)),
            tuple((h.modality, h.topology, zeros(h.delta_values)) for h in effects))


def native_source(x, result):
    """Trusted capture adapter; call at the actual diagnostic capture boundary."""
    require(type(x) is native.AssessmentInput and type(result) is native.Assessment,
            'source_types')
    source = ('NATIVE_CAPTURE', pack(x), pack(result))
    bounded(source)
    verified = native.assess(x)
    require(verified.integrity_verified and result == verified, 'source_assessment_binding')
    return source


def decode(source):
    bounded(source)
    require(type(source) is tuple and len(source) == 3, 'source_shape')
    origin, xp, yp = source
    if origin == 'NATIVE_CAPTURE':
        require(len(xp) == len(fields(native.AssessmentInput))
                and len(yp) == len(fields(native.Assessment)), 'source_shape')
        x, y = native.AssessmentInput(*xp), native.Assessment(*yp)
        verified = native.assess(x)
        require(verified.integrity_verified and y == verified, 'source_assessment_binding')
        return x, y
    require(origin == 'CONTRACT_FIXTURE' and yp == (), 'source_origin')
    require(len(xp) == 9, 'fixture_shape')
    namespace, scope, store, cfg, contract, rows, complete, constraints, known = xp
    require(type(namespace) is str and namespace and len(namespace) <= 1024
            and len(scope) == 5 and type(scope[-1]) is int and scope[-1] >= 0,
            'fixture_scope')
    require(type(store) is str and type(cfg) is str and type(complete) is bool,
            'fixture_types')
    require(len(rows) <= 8 and len(known) <= 16, 'fixture_evidence_budget')
    validate_contract(contract)
    require(tuple(k for k, v in constraints) == native.CONSTRAINT_KEYS, 'constraint_keys')
    require(all(v in native.ALLOWED_CONSTRAINTS[k] for k, v in constraints), 'constraint_values')
    seen = {}
    for occurrence, ctx, act, eff in rows:
        require(type(occurrence) is str and occurrence and len(occurrence) <= 1024,
                'fixture_occurrence')
        native.validate_pair(ctx, act)
        native.SerializedObservedEffectV1(*eff)
        require(occurrence not in seen or seen[occurrence] == (ctx, act, eff), 'occurrence_collision')
        seen[occurrence] = (ctx, act, eff)
    return xp, None


def validate_contract(c):
    require(c == () or (len(c) == 4 and all(type(v) is float and v == 1. for v in c[:3])
            and type(c[3]) is int and 1 <= c[3] <= 64), 'unsupported_evidence_contract')


def declaration(source, label, kind, ctx, act, hypotheses=(), completion=None):
    """Descriptor only. It cannot contain executable commands or permission."""
    x, y = decode(source)
    contract = x.grouping_policy if y is not None else x[4]
    require(kind in KINDS, 'question_kind')
    return (source_id(source), label, kind, ctx, act, hypotheses, contract,
            COMPLETIONS[kind] if completion is None else completion)


def declarations(source, *, multiple=False):
    x, y = decode(source)
    require(y is not None, 'native_adapter_required')
    if multiple:
        # Externally supplied descriptors grounded solely in current native candidates.
        actions = tuple(dict.fromkeys(c[3] for c in x.retrieval[2]))
        probes = tuple((f'candidate-action-{i}', x.current_context, a) for i, a in enumerate(actions))
        supplement = replace(x, probes=probes)
        result = native.assess(supplement)
        require(result.integrity_verified, 'descriptor_reassessment')
    else:
        result = y
    out = []
    for t in result.targets:
        kind = 'SUPPORT_CONFIRMATION' if t[3] == 'support_confirmation' else 'MISSING_ASSOCIATION'
        groups = tuple(g for g in y.support if g[:2] == t[1:3] and g[5] > 0)
        hypotheses = (groups[0][2],) if kind == 'SUPPORT_CONFIRMATION' and len(groups) == 1 else ()
        out.append(declaration(source, t[0], kind, t[1], t[2], hypotheses))
    require(len(out) <= MAX_TARGETS, 'target_budget')
    return tuple(out)


@dataclass(frozen=True)
class ComparisonInput:
    sources: tuple = ()
    declarations: tuple = ()
    edges: tuple = ()  # declaration labels, kind, declaration labels; labels never enter result identity
    mode: str = 'CURRENT'  # HISTORICAL uses exact native PRE/POST lineage; never current dominance
    fixture: bool = False
    version: int = VERSION


@dataclass(frozen=True)
class ComparisonReport:
    identity: str
    status: str
    profile: str
    mode: str
    sources: tuple = ()
    targets: tuple = ()
    pairs: tuple = ()
    edges: tuple = ()
    rejected: tuple = ()
    failures: tuple = ()
    unknown: tuple = UNKNOWN
    usage: tuple = ()
    origin: str = 'NATIVE_CAPTURE'
    version: int = VERSION
    canonical_input: tuple = ()  # verified canonical declarations and complete graph, not caller POST data

    def __post_init__(self):
        bounded(pack(self), MAX_OUTPUT)
        require(self.status in ('COMPLETE', 'NO_TARGETS', 'SINGLE_TARGET', 'COMPARISON_BLOCKED'),
                'report_status')
        require(type(self.version) is int and self.version == VERSION, 'report_version')


FAILURE_REASONS = ('comparison_invalid', 'scalar_budget', 'payload_budget', 'source_budget',
                  'target_budget', 'edge_budget', 'incoherent_current_snapshot',
                  'untrusted_capture', 'dependency_cycle', 'source_assessment_binding',
                  'unsupported_evidence_contract', 'non_builtin_scalar', 'contract_substitution',
                  'duplicate_conflict', 'diagnostic_exception', 'capture_failure', 'pre_contract_missing',
                  'pre_contract_sources_unavailable', 'pre_contract_version_unsupported',
                  'pre_contract_version_invalid', 'pre_contract_binding', 'pre_report_binding',
                  'pre_contract_budget', 'pre_contract_endpoint')
_FAILURE_REPORTS = tuple((why, ComparisonReport('rnd030:blocked:' + why,
    'COMPARISON_BLOCKED', PROFILE, 'UNAVAILABLE', failures=(why,),
    rejected=(('ALL_DECLARATIONS', why),))) for why in FAILURE_REASONS)


def blocked(reason='comparison_invalid'):
    # Prevalidated scalar-only reserve: failure of report construction, hashing or
    # canonicalization cannot escape diagnostics. No exception formatting/callbacks.
    if type(reason) is str:
        for code, report in _FAILURE_REPORTS:
            if reason == code:
                return report
    return _FAILURE_REPORTS[0][1]


def facts(source, d, decoded=None):
    """Detached adapter, independently revalidated against the supplied capture."""
    sid, label, kind, ctx, act, hypotheses, declared_contract, completion = d
    require(type(label) is str and 0 < len(label) <= 1024 and kind in KINDS,
            'declaration_shape')
    require(completion == COMPLETIONS[kind], 'unsupported_completion')
    ctx, act, hypotheses = canonical_patterns(ctx, act, hypotheses)
    x, y = decode(source) if decoded is None else decoded
    if y is not None:
        contract = x.grouping_policy
        validate_contract(contract)
        require(declared_contract == contract, 'contract_substitution')
        records = native._records(x.store_text)
        known = tuple(r[0] for r in records if r[1:3] == (ctx, act))
        groups = tuple(g for g in y.support if g[:2] == (ctx, act))
        represented = tuple(g[2] for g in groups) + tuple(r[3] for r in records if r[1:3] == (ctx, act))
        represented += tuple(row[5] for row in x.retained if row[3:5] == (ctx, act))
        require(all(h in represented for h in hypotheses), 'unrepresented_hypothesis')
        existing = any(t[1:3] == (ctx, act) for t in y.targets)
        candidate_grounded = ctx == x.current_context and any(c[3] == act for c in x.retrieval[2])
        group_grounded = bool(groups)
        if kind == 'MISSING_ASSOCIATION':
            require(not known and (existing or candidate_grounded or group_grounded), 'ungrounded_coverage')
        elif kind == 'SUPPORT_CONFIRMATION':
            require(len(hypotheses) == 1 and any(g[2] == hypotheses[0] for g in groups),
                    'ungrounded_support')
        else:
            # Only represented, exact-context alternatives or native MISS with execution binding.
            divergent = any(r[1:3] == (ctx, act) and any(s[1:3] == (ctx, act) and s[3] != r[3]
                            for s in records) for r in records)
            miss = any(any(row[0] == occ and row[3:5] == (ctx, act) for row in x.retained)
                       for _, occ, *_ in x.disagreements)
            require(divergent or miss, 'ungrounded_disagreement')
        rows = tuple((row[0], row[3], row[4], row[5]) for row in x.evidence)
        namespace, scope, store, cfg = x.store_identity, x.scope, x.store_fingerprint, x.configuration_fingerprint
        complete, constraints, cutoff = x.evidence_complete, x.constraints, x.assessment_tick
        selection_scope, parent = x.selection_scope, x.parent_input_fingerprint
        input_fp = native.input_digest(x)
        source_identity = y.identity
        history = x.history_scope
        relevance = 'CURRENT_SELECTION_GAP' if (ctx == x.current_context and not x.selected
                    and candidate_grounded and x.phase == 'PRE') else 'NO_CONFIRMED_CURRENT_LINK'
        relevant_occurrences = {row[0] for row in x.retained if row[3:5] == (ctx, act)}
        relevant_records = {r[0] for r in records if r[1:3] == (ctx, act)}
        disagreement = tuple(f for f in y.findings if f[0] == 'E3' and (
            (f[2] == 'prediction_observation_disagreement' and f[3][1] in relevant_occurrences)
            or (f[2] == 'exact_prediction_divergence' and all(sid in relevant_records for sid in f[3]))
            or (f[2] == 'scoped_observed_conflict' and all(occ in relevant_occurrences for occ in f[3]))))
        ceilings = dict(x.lineage).get('permit', ()) if x.lineage else ()
    else:
        namespace, scope, store, cfg, contract, rows, complete, constraints, known_rows = x
        require(declared_contract == contract, 'contract_substitution')
        known = tuple(k[0] for k in known_rows if k[1:3] == (ctx, act))
        cutoff, input_fp, source_identity = scope[-1], sid, sid
        selection_scope, parent, history = scope, '', 'ISOLATED_CONTRACT_FIXTURE'
        relevance, disagreement = 'FIXTURE_ONLY', ()
        ceilings = ()
        require(kind != 'DISAGREEMENT_VERIFICATION' or len(hypotheses) == 2,
                'fixture_hypotheses')
    selected_rows = tuple(row for row in rows if row[1:3] == (ctx, act)
                          and len(hypotheses) == 1 and row[3] == hypotheses[0])
    refs = tuple(sorted(set(row[0] for row in selected_rows)))
    evidence_fp = digest((rows, complete, history))
    support = len(refs) if len(hypotheses) == 1 and complete else None
    required = contract[3] if contract else None
    gap = max(0, required - support) if required is not None and support is not None else None
    hypothesis_refs = tuple(f[2:4] for f in disagreement) if kind == 'DISAGREEMENT_VERIFICATION' else ()
    qbody = (namespace, ctx, act, kind, hypotheses, contract, completion, hypothesis_refs)
    qkey = digest(qbody)
    snapbody = (qkey, source_identity, input_fp, store, cfg, evidence_fp, scope, cutoff)
    snap = digest(snapbody)
    # Named rows keep every fact's epistemic status explicit and report inspectable.
    return (qkey, snap, qbody, snapbody, (
        ('source', 'FACT', sid), ('origin', 'FACT', source[0]),
        ('coverage', 'FACT', known), ('support', 'DERIVED' if support is not None else 'UNKNOWN', support),
        ('required', 'FACT' if required is not None else 'UNKNOWN', required),
        ('gap', 'DERIVED' if gap is not None else 'UNKNOWN', gap),
        ('occurrences', 'FACT', refs), ('evidence_complete', 'FACT', complete),
        ('contract', 'FACT' if contract else 'UNKNOWN', contract),
        ('feasibility', 'FACT', constraints), ('history', 'UNKNOWN', history),
        ('selection_relevance', 'DERIVED', relevance),
        ('potential_redundancy', 'CONDITIONAL', bool(known)),
        ('disagreement', 'FACT', disagreement), ('physical_cost', 'UNKNOWN', None),
        ('resource_ceiling', 'FACT' if ceilings else 'UNKNOWN', ceilings or None), ('parent', 'FACT', parent),
        ('selection_scope', 'FACT', selection_scope)))


def values(t):
    return {k: v for k, status, v in t[4]}


def compatible_observation(a, b):
    if a[2][1:3] != b[2][1:3]:
        return False
    ah, bh = a[2][4], b[2][4]
    return not ah or not bh or bool(set(ah) & set(bh))


def relation(a, b, *, historical=False):
    av, bv = values(a), values(b)
    # Direction means completion proximity only. No C1-C7 weighted aggregation.
    if historical:
        return 'INCOMPARABLE', ('historical_not_current_order',)
    if (a[2][0], a[3][3:]) != (b[2][0], b[3][3:]):
        return 'COMPARISON_BLOCKED', ('incoherent_current_snapshot',)
    if a[2][3] != b[2][3]:
        return 'INCOMPARABLE', ('different_objectives',)
    if a[2][3] != 'SUPPORT_CONFIRMATION':
        return 'INSUFFICIENT_EVIDENCE', ('no_support_completion_question',)
    if not av['contract'] or not bv['contract']:
        return 'INSUFFICIENT_EVIDENCE', ('required_support_unknown',)
    if av['contract'] != bv['contract']:
        return 'INCOMPARABLE', ('different_evidence_contracts',)
    if av['gap'] is None or bv['gap'] is None:
        return 'INSUFFICIENT_EVIDENCE', ('incomplete_support',)
    if av['gap'] == bv['gap']:
        return 'EQUIVALENT_WITHIN_SCOPE', ('equal_confirmed_deficit',)
    return ('A_DOMINATES_B' if av['gap'] < bv['gap'] else 'B_DOMINATES_A'), ('support_deficit_only',)


def _compare(request, trusted):
    require(type(request) is ComparisonInput, 'input_type')
    require(type(request.version) is int and request.version == VERSION, 'version')
    require(type(request.fixture) is bool and request.mode in ('CURRENT', 'HISTORICAL'), 'mode')
    require(type(request.sources) is tuple and len(request.sources) <= MAX_SOURCES, 'source_budget')
    require(type(request.declarations) is tuple and len(request.declarations) <= MAX_TARGETS, 'target_budget')
    require(type(request.edges) is tuple and len(request.edges) <= MAX_EDGES, 'edge_budget')
    require(type(trusted) is tuple and len(trusted) <= MAX_SOURCES, 'trusted_source_budget')
    raw, nodes = bounded((pack(request), trusted))
    require(len({source_id(s) for s in request.sources}) == len(request.sources), 'source_collision')
    sources, decoded_sources = {}, {}
    states = []
    for s in request.sources:
        require(any(s == ref for ref in trusted), 'untrusted_capture')
        require(s[0] == ('CONTRACT_FIXTURE' if request.fixture else 'NATIVE_CAPTURE'), 'origin_mismatch')
        x, y = decode(s)
        sid = source_id(s)
        sources[sid] = s
        decoded_sources[sid] = (x, y)
        state = (x.store_identity, x.store_fingerprint, x.configuration_fingerprint, x.scope,
                 x.assessment_tick, digest((x.evidence, x.retained, x.evidence_complete))) if y else (
                 x[0], x[2], x[3], x[1], x[1][-1], digest((x[5], x[6])))
        states.append(state)
    if request.mode == 'CURRENT':
        require(not states or all(s == states[0] for s in states), 'incoherent_current_snapshot')
    else:
        require(not request.fixture and len(sources) == 2, 'historical_sources')
        decoded = tuple(decoded_sources.values())
        pres = [(x, y) for x, y in decoded if x.phase == 'PRE']
        posts = [(x, y) for x, y in decoded if x.phase == 'POST_OBSERVATION']
        require(len(pres) == len(posts) == 1, 'historical_phases')
        native.compare(pres[0][0], pres[0][1], posts[0][0], posts[0][1])
    targets, labels, refs = {}, {}, set()
    question_payloads, snapshot_payloads = {}, {}
    for d in request.declarations:
        require(type(d) is tuple and len(d) == 8 and type(d[0]) is str and d[0] in sources,
                'declaration_source')
        t = facts(sources[d[0]], d, decoded_sources[d[0]])
        require(t[0] not in question_payloads or question_payloads[t[0]] == t[2], 'duplicate_conflict')
        require(t[1] not in snapshot_payloads or snapshot_payloads[t[1]] == t[3], 'duplicate_conflict')
        question_payloads[t[0]], snapshot_payloads[t[1]] = t[2], t[3]
        key = t[:2]
        declaration_ref = (d[0], d[1])
        require(declaration_ref not in labels or labels[declaration_ref] == key, 'label_collision')
        labels[declaration_ref] = key
        require(key not in targets or targets[key] == t, 'duplicate_conflict')
        targets[key] = t
        refs.update(values(t)['occurrences'])
    # Include every authoritative evidence reference, not merely selected target refs.
    for x, y in decoded_sources.values():
        refs.update(row[0] for row in (x.retained if y else x[5]))
    require(len(refs) <= MAX_REFS, 'evidence_reference_budget')
    ordered = tuple(targets[k] for k in sorted(targets))
    pairs, graph = [], set()
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            require(len(pairs) < MAX_PAIRS, 'pair_budget')
            rel, reason = relation(a, b, historical=request.mode == 'HISTORICAL')
            av, bv = values(a), values(b)
            criteria = (('support_gap', av['gap'], bv['gap']),
                        ('coverage', av['coverage'], bv['coverage']),
                        ('physical_cost', 'UNKNOWN', 'UNKNOWN'),
                        ('feasibility', av['feasibility'], bv['feasibility']))
            pairs.append((a[:2], b[:2], rel, reason, criteria))
            shared = tuple(sorted(set(av['occurrences']) & set(bv['occurrences'])))
            if shared:
                graph.add((a[:2], 'OBSERVED_OVERLAP', b[:2], shared))
            if compatible_observation(a, b):
                graph.add((a[:2], 'POTENTIAL_OVERLAP', b[:2], ('conditional_observation_only',)))
    def resolve(ref):
        if type(ref) is tuple and ref in labels:
            return labels[ref]
        require(type(ref) is str, 'edge_binding')
        matches = {key for (_, label), key in labels.items() if label == ref}
        require(len(matches) == 1, 'ambiguous_edge_binding')
        return next(iter(matches))
    for left, kind, right in request.edges:
        require(kind in EDGE_KINDS, 'edge_binding')
        a, b = targets[resolve(left)], targets[resolve(right)]
        if kind == 'KNOWN_STRUCTURAL_DEPENDENCY':
            require(values(a)['contract'] and values(a)['contract'] == values(b)['contract']
                    and a[2][1:3] == b[2][1:3]
                    and compatible_observation(a, b)
                    and a[2][3] == 'SUPPORT_CONFIRMATION' and b[2][3] == 'MISSING_ASSOCIATION',
                    'unsupported_structural_dependency')
            reason = ('support_before_proposal_separate_create_and_selection_not_guaranteed',)
        elif kind == 'CONDITIONAL_DEPENDENCY':
            require(compatible_observation(a, b) and values(a)['gap'] is not None
                    and values(a)['gap'] > 0, 'unsupported_conditional_dependency')
            reason = ('if_new_independent_matching_observation',)
        elif kind in ('POTENTIAL_OVERLAP', 'OBSERVED_OVERLAP'):
            require(compatible_observation(a, b), 'overlap_predicate')
            shared = tuple(sorted(set(values(a)['occurrences']) & set(values(b)['occurrences'])))
            require(kind != 'OBSERVED_OVERLAP' or shared, 'unobserved_overlap')
            reason = shared if kind == 'OBSERVED_OVERLAP' else ('conditional_observation_only',)
        else:
            reason = ('dependency_unestablished',)
        graph.add((a[:2], kind, b[:2], reason))
    require(len(graph) <= MAX_EDGES, 'edge_budget')
    # Bounded transitive closure solely to reject prerequisite cycles, never plan.
    reach = {(a, b) for a, kind, b, _ in graph if kind in
             ('KNOWN_STRUCTURAL_DEPENDENCY', 'CONDITIONAL_DEPENDENCY')}
    for k in targets:
        reach |= {(a, b) for a in targets for b in targets if (a, k) in reach and (k, b) in reach}
    require(not any(a == b for a, b in reach), 'dependency_cycle')
    status = 'NO_TARGETS' if not ordered else 'SINGLE_TARGET' if len(ordered) == 1 else 'COMPLETE'
    # Input-byte accounting excludes repeated labels/order from semantic identity.
    # Keep exact sources bounded in INPUT; result references retain exact fingerprints/scopes.
    summaries = []
    for sid, source, state in sorted(zip(sources, sources.values(), states), key=lambda row: row[0]):
        x, y = decoded_sources[sid]
        provenance = (('assessment_identity', y.identity), ('input_fingerprint', native.input_digest(x)),
                      ('phase', x.phase), ('actual_context', x.observation_context),
                      ('selection_scope', x.selection_scope), ('selection_cutoff', x.selection_cutoff),
                      ('lineage', x.lineage), ('observations', x.observations),
                      ('execution_bindings', x.execution_bindings), ('guard_results', x.guard_results),
                      ('snapshot_complete_stable', (x.complete, x.stable)),
                      ('evidence_origin', x.history_scope)) if y is not None else (
                      ('evidence_origin', 'ISOLATED_CONTRACT_FIXTURE'), ('cutoff', x[1][-1]))
        summaries.append((sid, source[0], state, provenance))
    summaries = tuple(summaries)
    canonical_declarations = tuple((values(t)['source'], t[2][3], t[2][1], t[2][2],
                                    t[2][4], t[2][5], t[2][6]) for t in ordered)
    canonical_input = (VERSION, PROFILE, request.mode, request.fixture,
                       tuple(sorted(sources)), canonical_declarations, tuple(sorted(graph)))
    semantic = (VERSION, PROFILE, request.mode, request.fixture, summaries, ordered,
                tuple(pairs), tuple(sorted(graph)), canonical_input)
    identity = digest(semantic)
    return ComparisonReport(identity, status, PROFILE, request.mode, summaries, ordered,
                            tuple(pairs), tuple(sorted(graph)), usage=(('sources', len(sources)),
                            ('raw_declarations', len(request.declarations)), ('targets', len(ordered)),
                            ('pairs', len(pairs)), ('evidence_references', len(refs)), ('edges', len(graph)),
                            ('input_bytes', len(raw)), ('scalar_nodes', nodes),
                            ('source_validations', len(decoded_sources))),
                            origin='CONTRACT_FIXTURE' if request.fixture else 'NATIVE_CAPTURE',
                            canonical_input=canonical_input)


def compare(request, trusted=()):
    """Fault containment covers diagnostics only. There are no native calls here.

    Revalidation invokes the detached RND-029 assessor, never production retrieval,
    activation, selection or acquisition. No exception/traceback is retained.
    """
    try:
        return _compare(request, trusted)
    except Invalid as exc:
        reason = exc.args[0] if exc.args and type(exc.args[0]) is str else 'comparison_invalid'
        allowed = {'scalar_budget', 'payload_budget', 'source_budget', 'target_budget', 'edge_budget',
                   'incoherent_current_snapshot', 'untrusted_capture', 'dependency_cycle',
                   'source_assessment_binding', 'unsupported_evidence_contract', 'non_builtin_scalar',
                   'contract_substitution', 'duplicate_conflict'}
        return blocked(reason if reason in allowed else 'comparison_invalid')
    except Exception:
        return blocked('diagnostic_exception')


class ComparisonOwner:
    """Experimental scalar-only terminal latch. Never retains a diagnostic/session."""
    def __init__(self):
        self.reports = ()
        self.failure = None
        self.elapsed_ns = ()

    def observe(self, x, result, *, multiple=False):
        if self.failure is not None:
            return self.failure
        try:
            started = time.perf_counter_ns()
            require(len(self.reports) < MAX_EVENTS, 'event_budget')
            source = native_source(x, result)
            report = compare(ComparisonInput((source,), declarations(source, multiple=multiple)), (source,))
            elapsed = time.perf_counter_ns() - started
        except Exception:
            report = blocked('capture_failure')
            elapsed = 0
        if report.status == 'COMPARISON_BLOCKED':
            self.failure = report
        else:
            self.reports += (report,)
        self.elapsed_ns += (elapsed,)
        return report

    def terminal(self):
        return self.failure or (self.reports[-1] if self.reports else None)


@contextmanager
def instrument(owner, *, multiple=False):
    """Trusted serialized experiment adapter; temporary class factory, restored.

    Original native calls/exceptions stay in RND-029; only detached comparison
    runs after its capture. No broad containment around a production pulse.
    """
    original = native.DiagnosticOwner
    class Observed(original):
        def _capture(self, *args):
            result = super()._capture(*args)
            owner.observe(self.inputs[-1], result, multiple=multiple)
            return result
    native.DiagnosticOwner = Observed
    try:
        yield
    finally:
        native.DiagnosticOwner = original


def _validate_pre_contract(pre_source, pre_report):
    """Comparator-owned validation only; native source/lineage checks stay outside."""
    require(type(pre_report) is ComparisonReport, 'pre_report_binding')
    require(type(pre_report.sources) is tuple
            and all(type(row) is tuple and len(row) >= 1 for row in pre_report.sources),
            'pre_report_binding')
    require(pre_report.mode == 'CURRENT'
            and pre_report.status != 'COMPARISON_BLOCKED'
            and any(s[0] == source_id(pre_source) for s in pre_report.sources), 'pre_report_binding')
    # Replay the verified PRE contract, not the caller's displayed/mutated graph.
    # Canonical endpoint references include both question and snapshot identities.
    if type(pre_report.canonical_input) is tuple and pre_report.canonical_input == ():
        return blocked('pre_contract_missing')
    contract = pre_report.canonical_input
    require(type(contract) is tuple and len(contract) == 7, 'pre_contract_binding')
    # Constant-work discriminator: never coerce a malformed version, migrate an
    # unsupported contract, traverse its graph or retain its payload in failure.
    if type(contract[0]) is not int:
        return blocked('pre_contract_version_invalid')
    if contract[0] != VERSION:
        return blocked('pre_contract_version_unsupported')
    bounded(pack(pre_report), MAX_OUTPUT)
    version, profile, mode, fixture, source_ids, declarations_, graph = contract
    require(profile == PROFILE and mode == 'CURRENT' and fixture is False, 'pre_contract_binding')
    if source_ids != (source_id(pre_source),):
        return blocked('pre_contract_sources_unavailable')
    require(type(declarations_) is tuple and len(declarations_) <= MAX_TARGETS
            and type(graph) is tuple and len(graph) <= MAX_EDGES
            and type(pre_report.targets) is tuple
            and len(pre_report.targets) == len(declarations_), 'pre_contract_budget')
    require(all(type(row) is tuple and len(row) == 7 for row in declarations_)
            and all(type(row) is tuple and len(row) == 4 for row in graph),
            'pre_contract_binding')
    require(type(pre_report.targets) is tuple
            and all(type(t) is tuple and len(t) == 5 for t in pre_report.targets),
            'pre_report_binding')
    ds = tuple((row[0], str(i), *row[1:]) for i, row in enumerate(declarations_))
    endpoints = {t[:2]: str(i) for i, t in enumerate(pre_report.targets)}
    require(len(endpoints) == len(pre_report.targets), 'pre_contract_endpoint')
    edges = []
    for left, kind, right, reason in graph:
        require(left in endpoints and right in endpoints, 'pre_contract_endpoint')
        edges.append((endpoints[left], kind, endpoints[right]))
    expected = compare(ComparisonInput((pre_source,), ds, tuple(edges)), (pre_source,))
    require(expected.status != 'COMPARISON_BLOCKED', 'pre_contract_binding')
    expected_payload = tuple(getattr(expected, f.name) for f in fields(expected) if f.name != 'usage')
    original_payload = tuple(getattr(pre_report, f.name) for f in fields(expected) if f.name != 'usage')
    require(bounded(expected_payload, MAX_OUTPUT)[0] == bounded(original_payload, MAX_OUTPUT)[0],
            'pre_report_binding')
    return None


def post_evaluation(pre_source, pre_report, post_source):
    """Separate POST report; expected PRE validation rejects are bounded failures."""
    px, py = decode(pre_source)
    qx, qy = decode(post_source)
    require(px.phase == 'PRE', 'pre_report_binding')
    # Catch only the local comparator validator, never native decode/lineage or a
    # production call. No exception object or traceback enters the failure report.
    try:
        failure = _validate_pre_contract(pre_source, pre_report)
    except Invalid as exc:
        reason = exc.args[0] if exc.args and type(exc.args[0]) is str else 'pre_contract_binding'
        allowed = ('pre_contract_binding', 'pre_report_binding', 'pre_contract_budget',
                   'pre_contract_endpoint', 'scalar_budget', 'payload_budget')
        return blocked(reason if reason in allowed else 'pre_contract_binding')
    if failure is not None:
        return failure
    observations = native.compare(px, py, qx, qy)
    rows = []
    for t in pre_report.targets:
        ctx, act = t[2][1:3]
        before = tuple(r for r in px.evidence if r[3:5] == (ctx, act))
        after = tuple(r for r in qx.evidence if r[3:5] == (ctx, act))
        old, new = {r[0] for r in before}, {r[0] for r in after}
        groups = tuple(g[3:6] for g in qy.support if g[:2] == (ctx, act))
        support_complete = any(g[2] == 0 for g in groups)
        question_complete = support_complete if t[2][3] == 'SUPPORT_CONFIRMATION' else False
        rows.append((t[:2], len(new - old), groups,
                     ('SUPPORT_THRESHOLD', 'OBSERVED' if support_complete else 'UNRESOLVED'),
                     ('QUESTION_COMPLETION', 'RESOLVED' if question_complete else 'UNRESOLVED'),
                     ('PERSISTED_PAIR', 'STILL_ABSENT'), tuple(sorted(new))))
    return (pre_report.identity, source_id(post_source), tuple(rows), observations,
            ('physical_actions_observed', len(qx.execution_bindings)),
            ('session_tick_cutoff', qx.assessment_tick), ('physical_cost', 'UNKNOWN'))


def experiment(root):
    """Explicit external harness alone owns sessions/actions/authority in /tmp."""
    root = native.native.temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    pair = native.native.acquire_pair(root / 'training')
    control = native.trajectory(root / 'S0', pair, observed=False)
    observer = ComparisonOwner()
    with instrument(observer):
        measured = native.trajectory(root / 'S1', pair, observed=True)
    native.require(control['valid'] and measured['valid']
                   and control['semantic'] == measured['semantic'], 'comparison_parity')
    px, py = measured['inputs'][-1], measured['results'][-1]
    pre_source = native_source(px, py)
    single = compare(ComparisonInput((pre_source,), declarations(pre_source)), (pre_source,))
    multiple = compare(ComparisonInput((pre_source,), declarations(pre_source, multiple=True)), (pre_source,))
    arms = []
    for name, commands in (('R2', (native.native.RIGHT,)),
                           ('R3', (native.native.RIGHT, native.native.LEFT, native.native.RIGHT))):
        before = ComparisonOwner()
        # PRE comparison happens at capture, before recovery_case invokes authority.issue().
        with instrument(before):
            result = native.recovery_case(root / name, measured['store_bytes'], commands=commands)
        s = native_source(result['pre_input'], result['pre'])
        pre_report = before.reports[0]
        post = native_source(result['post_input'], result['post'])
        evaluation = post_evaluation(s, pre_report, post)
        post_declarations = tuple(declaration(post, f'group-{i}', 'SUPPORT_CONFIRMATION', g[0], g[1], (g[2],))
                                  for i, g in enumerate(result['post'].support))
        completion = compare(ComparisonInput((post,), post_declarations), (post,))
        arms.append((name, tuple(g[3:6] for g in result['post'].support), evaluation,
                     completion, result['physical'], result['create'], result['record']))
    return dict(parity=True, terminal_validity=(control['valid'], measured['valid']),
                production_id_parity=True, single=single, multiple=multiple,
                arms=tuple(arms), diagnostic_reports=len(observer.reports),
                diagnostic_elapsed_ns=observer.elapsed_ns,
                limitations=UNKNOWN)


if __name__ == '__main__':
    from dataclasses import asdict
    with tempfile.TemporaryDirectory(prefix='rnd030-experiment-') as directory:
        result = experiment(Path(directory) / 'run')
        print(json.dumps(result, default=lambda v: asdict(v), ensure_ascii=False, indent=2))
