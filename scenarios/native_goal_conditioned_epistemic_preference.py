"""RND-031/B: trusted serialized external goals; passive conditional diagnostics.

No hostile-owner authentication, concurrency or native motivation claim. The
ledger, not caller timestamps/digests, owns registration/capture/report order.
Only the explicit experiment driver below owns recovery/acquisition authority.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import json
import tempfile
import weakref
from uuid import uuid4

from scenarios import native_epistemic_opportunity_comparison as c

n = c.native
VERSION = 1
SOURCE = 'EXPLICIT_EXTERNAL_EXPERIMENTAL_GOAL'
G1, G2 = 'EXACT_PERSISTED_ASSOCIATION', 'INDEPENDENT_SUPPORT_COMPLETION'
PROXIMITY, UNRESOLVED = 'CONFIRMED_COMPLETION_PROXIMITY', 'VERIFIED_UNRESOLVED_DEFICIT'
MAX_GOALS, MAX_EVENTS = 8, 64
UNKNOWN = c.UNKNOWN + ('endogenous_motivation', 'optimality', 'complete_observation_overlap')


def require(ok, reason):
    if not ok:
        raise c.Invalid(reason)


def scalar(value, limit=c.MAX_INPUT):
    return c.bounded(value, limit)


@dataclass(frozen=True)
class GoalSpec:
    predicate: str
    questions: tuple  # exact (context, action, effect hypotheses); ALL completion
    rule: str = PROXIMITY
    evidence_contract: tuple = ()
    source: str = SOURCE
    version: int = VERSION
    rule_version: int = 1
    label: str = 'external experimental goal'  # display only


def validate_spec(spec):
    require(type(spec) is GoalSpec, 'goal_type')
    require(type(spec.questions) is tuple and 1 <= len(spec.questions) <= 4, 'goal_question_budget')
    scalar(c.pack(spec))
    require(type(spec.evidence_contract) is tuple, 'goal_evidence_contract_type')
    require(type(spec.version) is int and spec.version == VERSION, 'goal_version')
    require(spec.source == SOURCE, 'goal_source')
    require(type(spec.rule_version) is int and spec.rule_version == 1, 'rule_version')
    require(spec.predicate in (G1, G2), 'unsupported_goal_predicate')
    require(spec.rule in (PROXIMITY, UNRESOLVED), 'unsupported_rule')
    require(type(spec.label) is str and len(spec.label) <= 1024, 'goal_label')
    c.validate_contract(spec.evidence_contract)
    canonical = []
    for row in spec.questions:
        require(type(row) is tuple and len(row) == 3, 'goal_question_shape')
        ctx, act, hypotheses = c.canonical_patterns(*row)
        require((spec.predicate == G1 and not hypotheses and spec.evidence_contract == ())
                or (spec.predicate == G2 and len(hypotheses) == 1 and bool(spec.evidence_contract)),
                'goal_completion_contract')
        canonical.append((ctx, act, hypotheses))
    require(len(set(canonical)) == len(canonical), 'duplicate_goal_question')
    return tuple(canonical)


@dataclass(frozen=True)
class GoalDeclaration:
    identity: str
    owner_scope: tuple  # issuer, ledger UUID, experiment, original session, namespace
    event: str
    order: int
    validity: tuple  # registration event -> this owner's subsequent captures only
    spec: tuple
    canonical: tuple
    version: int = VERSION


@dataclass(frozen=True)
class Capture:
    identity: str
    order: int
    source: tuple
    request: tuple
    comparison: tuple
    parent: str = ''


@dataclass(frozen=True)
class PreferenceReport:
    identity: str
    status: str
    goal: tuple = ()
    capture: tuple = ()
    comparison: tuple = ()
    relevance: tuple = ()
    criteria: tuple = ()
    pairs: tuple = ()
    feasibility: tuple = ()
    reasons: tuple = ()
    usage: tuple = ()
    unknown: tuple = UNKNOWN
    version: int = VERSION


# Prevalidated fallback has no constructor/hash/exception formatting dependency.
BLOCKED = PreferenceReport('rnd031:blocked', 'PREFERENCE_BLOCKED', reasons=('diagnostic_or_contract_failure',))


class UnavailableDiagnostics:
    """Prevalidated reserve when preference-owner initialization itself failed."""
    failure = BLOCKED
    _captures = _reports = _goals = events = ()

    def fail(self):
        return self.failure

    def terminal(self):
        return self.failure

    def evaluate(self, *args, **kwargs):
        return self.failure

    observe_post = post = observe_request = observe_created = observe_readback = evaluate


UNAVAILABLE = UnavailableDiagnostics()


@dataclass(frozen=True)
class RequestBinding:
    identity: str
    order: int
    preference: str
    goal: tuple
    post_capture: str
    request: tuple
    evidence: tuple


@dataclass(frozen=True)
class OutcomeBinding:
    identity: str
    order: int
    request_identity: str
    created: tuple
    readback: tuple


def request_payload(request):
    """All typed request fields; no digest-only or mutable JSON binding."""
    from clc.experience.expsm_representation import ExpSMRecordCreationRequest, ExpSMOperationalMetadataV1
    require(type(request) is ExpSMRecordCreationRequest, 'request_type')
    require(type(request.context) is n.SerializedNFPContextV1 and type(request.action) is n.SerializedNFPActionV1
            and type(request.effect) is n.SerializedObservedEffectV1
            and type(request.requested_operational) is ExpSMOperationalMetadataV1, 'request_field_types')
    payload = (request.request_id, n.context(request.context), n.action(request.action),
               n.effect(request.effect), c.pack(request.requested_operational), n.frozen(request.creation_metadata))
    scalar(payload)
    return payload


def record_payload(record):
    from clc.experience.expsm_representation import NFPExpSMRecordV1, ExpSMOperationalMetadataV1
    require(type(record) is NFPExpSMRecordV1, 'outcome_record_type')
    require(type(record.context) is n.SerializedNFPContextV1 and type(record.action) is n.SerializedNFPActionV1
            and type(record.effect) is n.SerializedObservedEffectV1
            and type(record.operational) is ExpSMOperationalMetadataV1, 'outcome_record_field_types')
    handoff_text(record.record_id)
    handoff_text(record.created_at_world, optional=True)
    handoff_text(record.updated_at_world, optional=True)
    require(type(record.status) is int and type(record.operational.hits) is int
            and type(record.operational.misses) is int, 'outcome_integer_types')
    require(type(record.creation_metadata) is n.NFPExpSMCreationMetadataV1
            and type(record.creation_metadata.source_support_count) is int
            and type(record.creation_metadata.created_active_tick) is int, 'outcome_creation_integer_types')
    payload = (record.record_id, n.context(record.context), n.action(record.action), n.effect(record.effect),
               c.pack(record.operational), n.frozen(record.creation_metadata), record.status,
               record.created_at_world, record.updated_at_world)
    scalar(payload)
    return payload


def handoff_text(value, *, optional=False, empty=False):
    # Exact built-ins only: no conversion, subclass methods, hashing or formatting.
    require((optional and value is None) or (type(value) is str
            and (0 if empty else 1) <= len(value) <= n.MAX_TEXT), 'handoff_text_type_or_bound')


def created_payload(created):
    from clc.experience.expsm_native_create import (
        ExpSMCreateResult, ExpSMCreateStatus, ExpSMAuthorityState,
    )
    require(type(created) is ExpSMCreateResult, 'created_type')
    require(type(created.status) is ExpSMCreateStatus
            and type(created.authority_state) is ExpSMAuthorityState, 'outcome_status_types')
    handoff_text(created.reason, empty=True)
    handoff_text(created.record_id, optional=created.status is not ExpSMCreateStatus.CREATED)
    handoff_text(created.attempted_record_id, optional=True)
    require(created.status is not ExpSMCreateStatus.CREATED or created.record is not None, 'created_record_missing')
    payload = (created.status.value, created.reason, created.record_id,
               record_payload(created.record) if created.record is not None else None,
               created.attempted_record_id, created.authority_state.value)
    scalar(payload)
    return payload


def readback_payload(readback):
    from clc.experience.expsm_native_create import ExpSMRecoveryResult, ExpSMRecoveryStatus
    require(type(readback) is ExpSMRecoveryResult and type(readback.status) is ExpSMRecoveryStatus, 'readback_type')
    handoff_text(readback.attempted_record_id)
    handoff_text(readback.reason, empty=True)
    require(readback.status is not ExpSMRecoveryStatus.CONFIRMED_PERSISTED or readback.record is not None,
            'readback_record_missing')
    payload = (readback.status.value, readback.attempted_record_id,
               record_payload(readback.record) if readback.record is not None else None, readback.reason)
    scalar(payload)
    return payload


def outcome_payload(created, readback):
    payload = (created_payload(created), readback_payload(readback))
    scalar(payload)
    return payload


def relation(goal, target):
    """Structural relevance is separate from conditional future observation effect."""
    spec = GoalSpec(*goal.spec)
    ctx, act, kind, hypotheses, contract, completion = target[2][1:7]
    matching = tuple(q for q in goal.canonical if q[:2] == (ctx, act))
    if not matching:
        return 'NO_VERIFIED_RELATION', ('exact_goal_pair_not_in_scope',)
    if spec.predicate == G1:
        if kind == 'MISSING_ASSOCIATION' and completion == c.COMPLETIONS[kind]:
            return 'VERIFIED_RELEVANCE', ('exact_persisted_pair_predicate',)
        return 'NO_VERIFIED_RELATION', ('different_completion_predicate',)
    if kind == 'MISSING_ASSOCIATION':
        return 'CONDITIONAL_RELEVANCE', ('independent_matching_effect_and_authoritative_grouping_required',)
    if kind != 'SUPPORT_CONFIRMATION' or completion != c.COMPLETION:
        return 'NO_VERIFIED_RELATION', ('different_completion_predicate',)
    if not contract:
        return 'UNKNOWN_RELEVANCE', ('grouping_unavailable',)
    if contract != spec.evidence_contract:
        return 'NO_VERIFIED_RELATION', ('different_grouping_contract',)
    if not any(q[2] == hypotheses for q in matching):
        return 'NO_VERIFIED_RELATION', ('different_effect_hypothesis',)
    return 'VERIFIED_RELEVANCE', ('exact_hypothesis_completion_contract',)


def calculate(goal, capture, report):
    """Pure bounded calculation after owner ledger validation. No live dependencies."""
    targets = report.targets
    relevance = tuple((t[:2], *relation(goal, t)) for t in targets) if goal else ()
    facts = tuple((t[:2], c.values(t)['support'], c.values(t)['required'], c.values(t)['gap'],
                   'UNKNOWN' if c.values(t)['gap'] is None else
                   'COMPLETED' if c.values(t)['gap'] == 0 else 'UNRESOLVED') for t in targets)
    feasibility = tuple((t[:2], c.values(t)['feasibility'], ('physical_cost', 'UNKNOWN')) for t in targets)
    pairs = []
    reasons = ()
    if goal is None:
        status, reasons = 'GOAL_UNDEFINED', ('no_registered_goal',)
    elif not targets:
        status, reasons = 'NO_TARGETS', ('empty_domain',)
    elif len(targets) == 1:
        status, reasons = 'PAIR_REQUIRED', ('single_question',)
    else:
        spec = GoalSpec(*goal.spec)
        for i, a in enumerate(targets):
            for j in range(i + 1, len(targets)):
                b = targets[j]
                av, bv = c.values(a), c.values(b)
                result, why = 'NO_JUSTIFIED_PREFERENCE', 'no_supported_order'
                if any(relevance[k][1] in ('UNKNOWN_RELEVANCE', 'CONDITIONAL_RELEVANCE') for k in (i, j)):
                    result, why = 'INSUFFICIENT_EVIDENCE', 'relevance_or_completion_unknown'
                elif any(relevance[k][1] != 'VERIFIED_RELEVANCE' for k in (i, j)):
                    why = 'both_targets_must_be_relevant'
                elif spec.predicate != G2:
                    why = 'no_persisted_pair_order_rule'
                else:
                    base, _ = c.relation(a, b)
                    if base == 'COMPARISON_BLOCKED':
                        raise c.Invalid('comparison_integrity')
                    if base == 'INSUFFICIENT_EVIDENCE':
                        result, why = base, 'criterion_facts_unavailable'
                    elif base == 'INCOMPARABLE':
                        why = 'incomparable_objectives'
                    elif spec.rule == UNRESOLVED and (av['gap'] == 0 or bv['gap'] == 0):
                        why = 'completed_target_excluded_from_rule_domain'
                    else:
                        result = ('GOAL_CONDITIONAL_EQUIVALENCE' if av['gap'] == bv['gap'] else
                                  'A_PREFERRED_UNDER_GOAL' if av['gap'] < bv['gap'] else 'B_PREFERRED_UNDER_GOAL')
                        why = 'confirmed_deficit_only_under_external_goal'
                pairs.append((a[:2], b[:2], result, why))
        statuses = {p[2] for p in pairs}
        status = ('COMPLETE' if statuses & {'A_PREFERRED_UNDER_GOAL', 'B_PREFERRED_UNDER_GOAL',
                                          'GOAL_CONDITIONAL_EQUIVALENCE'} else
                  'INSUFFICIENT_EVIDENCE' if 'INSUFFICIENT_EVIDENCE' in statuses else 'NO_JUSTIFIED_PREFERENCE')
    payload = (VERSION, c.pack(goal) if goal else (), c.pack(capture), c.pack(report),
               relevance, facts, tuple(pairs), feasibility, status, reasons)
    raw, nodes = scalar(payload)
    result = PreferenceReport(c.digest(payload), status, c.pack(goal) if goal else (),
                              (capture.identity, capture.order, capture.parent), c.pack(report),
                              relevance, facts, tuple(pairs), feasibility, reasons,
                              (('input_bytes', len(raw)), ('scalar_nodes', nodes), ('targets', len(targets)),
                               ('pairs', len(pairs)), ('relations', len(relevance))))
    scalar(c.pack(result), c.MAX_OUTPUT)
    return result


class GoalOwner:
    """Finite in-process trust root. Never retains a session, acquisition or exception.

    Public evaluate/post boundaries require exact ledger-issued objects AND full
    retained scalar payloads. A matching digest or two caller tuples is insufficient.
    Native captures enter only the active instrument's actual DiagnosticOwner call.
    Fixture capture is an explicitly different public boundary.
    """
    def __init__(self, issuer, experiment, session, namespace, *, fixture=False):
        scalar((issuer, experiment, session, namespace, fixture))
        require(all(type(v) is str and 0 < len(v) <= 1024 for v in
                    (issuer, experiment, session, namespace)) and type(fixture) is bool, 'owner_scope')
        self.scope = (issuer, str(uuid4()), experiment, session, namespace)
        self.fixture = fixture
        self._goals, self._captures, self._reports = [], [], []
        self._requests = []  # scalar receipts plus weak references, never strong live owners
        self._outcomes = []
        self._capture_started = False
        self.events = ()
        self.failure = None

    def fail(self):
        self._capture_started = True
        self.failure = self.failure or BLOCKED
        return self.failure

    def _event(self, kind, payload):
        require(len(self.events) < MAX_EVENTS, 'event_budget')
        scalar(payload)
        order = len(self.events) + 1
        identity = c.digest((self.scope, order, kind, payload))
        self.events += ((order, identity, kind, payload),)
        return order, identity

    def register(self, spec):
        """No supplied registration time/order/identity; closed after first capture."""
        require(not self._capture_started and self.failure is None, 'registration_after_capture')
        require(len(self._goals) < MAX_GOALS, 'registration_budget')
        canonical = validate_spec(spec)
        order, event = self._event('REGISTER', (c.pack(spec), canonical))
        goal = GoalDeclaration(c.digest((self.scope, event)), self.scope, event, order,
                               ('SUBSEQUENT_OWNER_CAPTURES', self.scope[2:]), c.pack(spec), canonical)
        self._goals.append((goal, c.pack(goal)))
        return goal

    def _goal(self, goal, capture):
        require(type(goal) is GoalDeclaration, 'goal_declaration_type')
        require(any(g is goal and saved == c.pack(goal) for g, saved in self._goals), 'foreign_or_changed_goal')
        require(goal.owner_scope == self.scope and goal.order < capture.order, 'goal_order')
        require(self.events[goal.order - 1] ==
                (goal.order, goal.event, 'REGISTER', (goal.spec, goal.canonical)), 'registration_ledger')

    def _capture(self, source, request, *, parent=''):
        self._capture_started = True
        require(len(self._captures) < MAX_EVENTS, 'capture_budget')
        require(type(request) is c.ComparisonInput, 'comparison_input_type')
        require(type(request.sources) is tuple and len(request.sources) <= 4
                and type(request.declarations) is tuple and len(request.declarations) <= 4
                and type(request.edges) is tuple and len(request.edges) <= 12, 'raw_input_budget')
        require(request.sources == (source,) and request.fixture is self.fixture, 'capture_source_binding')
        scalar((source, c.pack(request)))
        report = c.compare(request, (source,))
        require(report.status != 'COMPARISON_BLOCKED' and report.mode == 'CURRENT', 'comparison_blocked')
        order, identity = self._event('CAPTURE', (source, c.pack(request), c.pack(report), parent))
        receipt = Capture(identity, order, source, c.pack(request), c.pack(report), parent)
        self._captures.append((receipt, c.pack(receipt)))
        return receipt

    def capture_fixture(self, request):
        """Labelled synthetic contract input, never native acquisition evidence."""
        if self.failure is not None:
            return self.failure
        self._capture_started = True
        try:
            require(self.fixture and type(request) is c.ComparisonInput
                    and type(request.sources) is tuple and len(request.sources) == 1, 'fixture_boundary')
            require(type(request.declarations) is tuple and len(request.declarations) <= 4
                    and type(request.edges) is tuple and len(request.edges) <= 12, 'raw_input_budget')
            source = request.sources[0]
            scalar(c.pack(request))
            x, y = c.decode(source)
            require(y is None and (x[1][0], x[1][1], x[0]) == self.scope[2:], 'fixture_scope')
            return self._capture(source, request)
        except Exception:
            self.failure = BLOCKED
            return self.failure

    def _receipt(self, capture):
        require(type(capture) is Capture, 'capture_type')
        require(any(x is capture and saved == c.pack(capture) for x, saved in self._captures),
                'unregistered_or_changed_capture')
        require(self.events[capture.order - 1] == (capture.order, capture.identity, 'CAPTURE',
                (capture.source, capture.request, capture.comparison, capture.parent)), 'capture_ledger')

    def evaluate(self, goal, capture, comparison=None):
        """Diagnostic boundary: all rejection is bounded; no partial positive output."""
        if self.failure is not None:
            return self.failure
        try:
            require(type(capture) is Capture and (goal is None or type(goal) is GoalDeclaration)
                    and (comparison is None or type(comparison) is c.ComparisonReport), 'public_input_types')
            # Bound caller payloads before equality against retained full packets.
            scalar((c.pack(goal) if goal else (), c.pack(capture),
                    c.pack(comparison) if comparison is not None else ()))
            self._receipt(capture)
            if goal is not None:
                self._goal(goal, capture)
            require(comparison is None or (type(comparison) is c.ComparisonReport
                    and c.pack(comparison) == capture.comparison), 'comparison_report_binding')
            report = c.compare(c.ComparisonInput(*capture.request), (capture.source,))
            require(c.pack(report) == capture.comparison and report.status != 'COMPARISON_BLOCKED',
                    'comparison_replay_binding')
            result = calculate(goal, capture, report)
            self._event('PREFERENCE', c.pack(result))
            self._reports.append((result, c.pack(result), goal, capture))
            return result
        except Exception:
            self.failure = BLOCKED
            return self.failure

    def terminal(self):
        return self.failure or (self._reports[-1][0] if self._reports else None)

    def observe_post(self, pre, session, acquisition, *, lineage):
        """Actual independent POST capture; does not run actions/admission/writers."""
        if self.failure is not None:
            return self.failure
        try:
            require(type(pre) is Capture, 'post_capture_type')
            scalar(c.pack(pre))
            self._receipt(pre)
            px, _ = c.decode(pre.source)
            require(not self.fixture and px.phase == 'PRE', 'post_requires_native_pre')
            x = n.post_observation(px, session, acquisition, lineage=lineage)
            y = n.assess(x)
            source = c.native_source(x, y)
            ds = tuple(c.declaration(source, f'group-{i}', 'SUPPORT_CONFIRMATION', g[0], g[1], (g[2],))
                       for i, g in enumerate(y.support))
            return self._capture(source, c.ComparisonInput((source,), ds), parent=pre.identity)
        except Exception:
            self.failure = self.failure or BLOCKED
            return self.failure

    def post(self, preference, post_capture):
        """Evaluate the original ALL predicate; never recompute PRE preference."""
        try:
            require(type(preference) is PreferenceReport and type(post_capture) is Capture, 'post_input_types')
            scalar((c.pack(preference), c.pack(post_capture)))
            saved = next((row for row in self._reports if row[0] is preference), None)
            require(saved is not None and saved[1] == c.pack(preference), 'pre_preference_binding')
            _, _, goal, pre = saved
            require(goal is not None, 'post_goal_undefined')
            self._receipt(pre)
            self._receipt(post_capture)
            self._goal(goal, pre)
            require(post_capture.parent == pre.identity, 'post_parent')
            px, py = c.decode(pre.source)
            qx, qy = c.decode(post_capture.source)
            require(not self.fixture, 'post_native_required')
            evaluation = c.post_evaluation(pre.source, c.ComparisonReport(*pre.comparison), post_capture.source)
            require(type(evaluation) is tuple, 'post_comparison_blocked')
            spec = GoalSpec(*goal.spec)
            states, refs = [], set()
            for ctx, act, hypotheses in goal.canonical:
                if spec.predicate == G2:
                    if qx.grouping_policy != spec.evidence_contract or not qx.evidence_complete:
                        states.append('UNKNOWN')
                        continue
                    rows = tuple(row for row in qx.evidence if row[3:6] == (ctx, act, hypotheses[0]))
                    ids = {row[0] for row in rows}
                    refs.update(ids)
                    states.append('SATISFIED' if len(ids) >= spec.evidence_contract[3] else 'UNSATISFIED')
                else:
                    known = tuple(r for r in n._records(qx.store_text) if r[1:3] == (ctx, act))
                    states.append('UNKNOWN' if known else 'UNSATISFIED')
            status = ('UNSATISFIED' if 'UNSATISFIED' in states else
                      'UNKNOWN' if 'UNKNOWN' in states else 'SATISFIED')
            result = (('version', VERSION), ('preference', preference.identity), ('goal', c.pack(goal)),
                      ('status', status), ('predicate_results', tuple(states)),
                      ('confirmed_occurrences', tuple(sorted(refs))), ('native_post', evaluation),
                      ('persistence', 'NO_CONFIRMED_CREATE_READBACK'), ('optimality', 'UNKNOWN'))
            scalar(result, c.MAX_OUTPUT)
            self._event('POST', result)
            return result
        except Exception:
            return BLOCKED

    def observe_request(self, preference, post_capture, acquisition):
        """Capture the genuine prepared upstream request BEFORE the sole CREATE.

        Read-only: never prepares a proposal, invokes a writer or grants authority.
        Weak object membership and full scalar payloads survive downstream handoff
        substitution without retaining acquisition/session/request object graphs.
        """
        if self.failure is not None:
            return self.failure
        try:
            from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
            from clc.experience.expsm_representation import ExpSMRecordCreationRequestBuilder
            require(type(preference) is PreferenceReport and type(post_capture) is Capture, 'request_input_types')
            scalar((c.pack(preference), c.pack(post_capture)))
            saved = next((row for row in self._reports if row[0] is preference), None)
            require(saved is not None and saved[1] == c.pack(preference), 'pre_preference_binding')
            goal, pre = saved[2:]
            require(goal is not None and GoalSpec(*goal.spec).predicate == G1, 'request_goal_kind')
            require(type(self.post(preference, post_capture)) is tuple, 'request_post_binding')
            require(type(acquisition) is BoundedNativeAcquisition and acquisition.state == 'prepared'
                    and not acquisition.attempted and acquisition.create_result is None
                    and acquisition.readback is None, 'request_before_create')
            require(len(self._requests) < MAX_EVENTS and not any(row[2]() is acquisition
                    for row in self._requests), 'request_registration_budget')
            qx, _ = c.decode(post_capture.source)
            session = acquisition._session_ref()
            require(session is not None and session.session_id == qx.scope[1]
                    and str(Path(session.components.retriever.store_path).resolve()) == qx.store_identity
                    and n.admitted_snapshot(session, acquisition) == qx.evidence, 'request_acquisition_lineage')
            require(n.bounded_read(qx.store_identity).decode('utf-8') == qx.store_text,
                    'request_precreate_store')
            request = acquisition.request
            payload = request_payload(request)
            pair = payload[1:3]
            require(pair in tuple(q[:2] for q in goal.canonical), 'request_goal_question')
            comparison = c.ComparisonReport(*pre.comparison)
            require(any(t[2][1:3] == pair and t[2][3] == 'MISSING_ASSOCIATION'
                        and relation(goal, t)[0] == 'VERIFIED_RELEVANCE' for t in comparison.targets),
                    'request_pre_target')
            proposal = acquisition.proposal
            require(proposal is not None and qx.grouping_policy, 'request_proposal')
            rows = tuple(row for row in qx.evidence if row[3:6] == (*pair, payload[3]))
            require(set(proposal.supporting_evidence_ids) == {row[2] for row in rows}
                    and proposal.support_count == len({row[0] for row in rows}) >= qx.grouping_policy[3],
                    'request_support_binding')
            representative = next((env.evidence for env in acquisition.envelopes
                                   if env.evidence_id == proposal.representative_evidence_id), None)
            expected = ExpSMRecordCreationRequestBuilder.build(proposal, representative,
                                    request_id=f'{qx.scope[1]}:bounded-acquisition')
            require(request == expected and payload == request_payload(expected), 'request_native_builder_binding')
            evidence = tuple((row[0], row[2]) for row in qx.evidence)
            body = (preference.identity, c.pack(goal), post_capture.identity, payload, evidence)
            scalar(body)
            order, identity = self._event('REQUEST', body)
            binding = RequestBinding(identity, order, *body)
            self._requests.append((binding, c.pack(binding), weakref.ref(acquisition), weakref.ref(request)))
            return binding
        except Exception:
            return BLOCKED

    def _request_binding(self, preference, post_capture, acquisition, goal):
        bindings = tuple(row for row in self._requests if row[2]() is acquisition
                         and row[0].preference == preference.identity
                         and row[0].post_capture == post_capture.identity)
        require(len(bindings) == 1, 'readback_request_unavailable')
        binding, payload, _, request_ref = bindings[0]
        require(c.pack(binding) == payload and binding.goal == c.pack(goal)
                and request_ref() is acquisition.request and request_ref() is not None
                and request_payload(acquisition.request) == binding.request, 'readback_upstream_request_binding')
        qx, _ = c.decode(post_capture.source)
        require(binding.evidence == tuple((row[0], row[2]) for row in qx.evidence), 'request_evidence_binding')
        body = (binding.preference, binding.goal, binding.post_capture, binding.request, binding.evidence)
        require(self.events[binding.order - 1] == (binding.order, binding.identity, 'REQUEST', body)
                and binding.order > post_capture.order and acquisition.attempted, 'readback_request_order')
        return binding

    def observe_created(self, preference, post_capture, acquisition, created):
        """Observe actual CREATE return/readback immediately before diagnostic handoff.

        No CREATE/reconciliation call is made here. Object identity is needed as
        local record/proposal IDs and even full record bytes can match across arms.
        """
        if self.failure is not None:
            return self.failure
        try:
            from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
            require(type(preference) is PreferenceReport and type(post_capture) is Capture, 'created_input_types')
            require(type(acquisition) is BoundedNativeAcquisition, 'created_acquisition_type')
            scalar((c.pack(preference), c.pack(post_capture)))
            saved = next((row for row in self._reports if row[0] is preference), None)
            require(saved is not None and saved[1] == c.pack(preference), 'created_preference_binding')
            self._receipt(post_capture)
            binding = self._request_binding(preference, post_capture, acquisition, saved[2])
            require(acquisition.create_result is created and len(self._outcomes) < MAX_EVENTS
                    and not any(row[0].request_identity == binding.identity for row in self._outcomes),
                    'created_return_binding')
            readback = acquisition.readback
            payload = outcome_payload(created, readback)
            scalar((c.pack(preference), c.pack(post_capture), payload))
            require(payload[0][0] == 'created' and payload[1][0] == 'confirmed_persisted', 'created_status')
            expected = acquisition.request.materialize_for_validation(created.record_id)
            require(created.record == readback.record == expected
                    and created.record_id == readback.attempted_record_id, 'created_request_payload')
            body = (binding.identity, *payload)
            order, identity = self._event('CREATE_RETURN', body)
            receipt = OutcomeBinding(identity, order, *body)
            self._outcomes.append((receipt, c.pack(receipt), weakref.ref(created), weakref.ref(readback)))
            return receipt
        except Exception:
            return BLOCKED

    def observe_readback(self, preference, post_capture, acquisition):
        """Separate G1 satisfaction after actual CREATE/readback, read-only observer.

        The live acquisition is borrowed only here, never retained. Its genuine
        recovery session/occurrences must bind to the already validated POST.
        No writer/reconciliation/admission call is made by this observer.
        """
        if self.failure is not None:
            return self.failure
        try:
            require(type(preference) is PreferenceReport and type(post_capture) is Capture, 'readback_input_types')
            scalar((c.pack(preference), c.pack(post_capture)))
            from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
            from clc.experience.expsm_native_create import (
                ExpSMCreateStatus, ExpSMRecoveryStatus, ExpSMCreateResult, ExpSMRecoveryResult,
            )
            saved = next((row for row in self._reports if row[0] is preference), None)
            require(saved is not None and saved[1] == c.pack(preference), 'pre_preference_binding')
            goal = saved[2]
            require(goal is not None and GoalSpec(*goal.spec).predicate == G1, 'readback_goal_kind')
            base = self.post(preference, post_capture)
            require(type(base) is tuple and type(acquisition) is BoundedNativeAcquisition, 'readback_parent')
            qx, _ = c.decode(post_capture.source)
            require(acquisition._session_id == qx.scope[1], 'readback_session')
            actual = tuple((e.execution_occurrence_id, e.evidence_id) for e in acquisition._envelopes.values())
            require(set(actual) == {(r[0], r[2]) for r in qx.evidence}, 'readback_evidence_binding')
            created, readback = acquisition.create_result, acquisition.readback
            require((created is None or (type(created) is ExpSMCreateResult
                    and type(created.status) is ExpSMCreateStatus))
                    and (readback is None or (type(readback) is ExpSMRecoveryResult
                    and type(readback.status) is ExpSMRecoveryStatus)), 'readback_result_types')
            if created is None and not acquisition.attempted:
                require(readback is None, 'readback_without_create')
                return base
            binding = self._request_binding(preference, post_capture, acquisition, goal)
            outcomes = tuple(row for row in self._outcomes if row[0].request_identity == binding.identity)
            require(len(outcomes) <= 1, 'readback_return_ambiguous')
            if (created is not None and created.status is ExpSMCreateStatus.CREATED
                    and readback is not None and readback.status is ExpSMRecoveryStatus.CONFIRMED_PERSISTED):
                require(len(outcomes) == 1, 'readback_return_unavailable')
            if outcomes:
                receipt, saved_payload, created_ref, readback_ref = outcomes[0]
                # Authenticate available handoff objects by identity before looking
                # at their IDs or performing value comparisons/native normalization.
                require(c.pack(receipt) == saved_payload
                        and (created is None or created_ref() is created)
                        and (readback is None or readback.status is not ExpSMRecoveryStatus.CONFIRMED_PERSISTED
                             or readback_ref() is readback), 'readback_return_object_membership')
                require(self.events[receipt.order - 1] == (receipt.order, receipt.identity, 'CREATE_RETURN',
                        (receipt.request_identity, receipt.created, receipt.readback))
                        and receipt.order > binding.order, 'readback_return_order')
            cp = created_payload(created) if created is not None else None
            rp = readback_payload(readback) if readback is not None else None
            scalar((c.pack(preference), c.pack(post_capture), cp, rp))
            if outcomes:
                # Built-in JSON bytes distinguish bool/int and other scalar types;
                # full captured values bind before any native constructor is called.
                require(created is None or scalar(cp)[0] == scalar(receipt.created)[0], 'created_payload_binding')
                require(readback is None or readback.status is not ExpSMRecoveryStatus.CONFIRMED_PERSISTED
                        or scalar(rp)[0] == scalar(receipt.readback)[0], 'readback_payload_binding')
            if (created is None or created.status is not ExpSMCreateStatus.CREATED or readback is None
                    or readback.status is not ExpSMRecoveryStatus.CONFIRMED_PERSISTED):
                result = (('version', VERSION), ('preference', preference.identity), ('goal', c.pack(goal)),
                          ('status', 'UNKNOWN'), ('predicate_results', tuple('UNKNOWN' for _ in goal.canonical)),
                          ('persistence', 'UNCONFIRMED_CREATE_READBACK'), ('request', c.pack(binding)),
                          ('optimality', 'UNKNOWN'))
                scalar(result, c.MAX_OUTPUT)
                self._event('READBACK_UNKNOWN', result)
                return result
            require(len(outcomes) == 1, 'readback_return_unavailable')
            expected = acquisition.request.materialize_for_validation(created.record_id)
            require(cp[3] == record_payload(expected), 'readback_result_request_binding')
            require((cp, rp) == (receipt.created, receipt.readback),
                    'readback_return_object_binding')
            path = Path(qx.store_identity).resolve()
            require(path == acquisition._dependency_paths[0].resolve()
                    and path.is_relative_to(Path(tempfile.gettempdir()).resolve()), 'readback_store')
            raw = n.bounded_read(path).decode('utf-8')
            records = n._records(raw)
            state = json.loads(raw)
            require(created.record_id == readback.attempted_record_id
                    and created.record == readback.record
                    and readback.record == expected
                    and state['experience'][created.record_id] == readback.record.to_json_data(), 'readback_record')
            pair = (n.context(readback.record.context), n.action(readback.record.action))
            require(pair == binding.request[1:3] and pair in tuple(q[:2] for q in goal.canonical),
                    'readback_goal_question')
            states = tuple('SATISFIED' if q[:2] == pair else
                           'UNKNOWN' if any(r[1:3] == q[:2] for r in records) else 'UNSATISFIED'
                           for q in goal.canonical)
            result = (('version', VERSION), ('preference', preference.identity), ('goal', c.pack(goal)),
                      ('status', 'UNSATISFIED' if 'UNSATISFIED' in states else
                       'UNKNOWN' if 'UNKNOWN' in states else 'SATISFIED'),
                      ('predicate_results', states), ('persistence', 'CONFIRMED_CREATE_READBACK'),
                      ('record', created.record_id), ('request', c.pack(binding)),
                      ('store_bytes', raw), ('optimality', 'UNKNOWN'))
            scalar(result, c.MAX_OUTPUT)
            self._event('READBACK', result)
            return result
        except Exception:
            return BLOCKED


@contextmanager
def instrument(specs=(), *, issuer='trusted-rnd031-experiment', multiple=True):
    """Install only an experimental diagnostic factory, restore in finally.

    Register at construction against the actual session, before the actual
    DiagnosticOwner capture. Exceptions in native calls remain outside the
    diagnostic boundary. Owners/captures retain no live session references.
    """
    initialization_failed = False
    try:
        require(type(specs) is tuple and len(specs) <= MAX_GOALS, 'raw_goal_budget')
        for spec in specs:
            validate_spec(spec)
    except Exception:
        # This is diagnostic preflight, not native session initialization. Do not
        # retain malformed inputs or reinterpret failure as an intentionally empty goal.
        specs, initialization_failed = (), True
    owners = []
    original = n.DiagnosticOwner
    class Observed(original):
        def __init__(self, session, *, experiment, probes=()):
            super().__init__(session, experiment=experiment, probes=probes)
            owner, goals = UNAVAILABLE, ()
            try:
                if not initialization_failed:
                    owner = GoalOwner(issuer, experiment, session.session_id,
                                      str(Path(session.components.retriever.store_path).resolve()))
                    goals = tuple(owner.register(spec) for spec in specs)
            except Exception:
                # Only new diagnostic setup is contained. Original DiagnosticOwner
                # construction and all native calls keep their own failure semantics.
                owner.fail()
            self._preference_owner, self._registered_goals = owner, goals
            owners.append(owner)

        def _latch(self, reason, origin, *, phase='PRE'):
            result = super()._latch(reason, origin, phase=phase)
            owner = getattr(self, '_preference_owner', None)
            if owner is not None:
                owner.fail()
            return result

        def _capture(self, *args):
            result = super()._capture(*args)
            owner = self._preference_owner
            if owner.failure is not None:
                return result
            try:
                x = self.inputs[-1]
                require((x.scope[0], x.scope[1], x.store_identity) == owner.scope[2:], 'native_capture_scope')
                source = c.native_source(x, result)
                request = c.ComparisonInput((source,), c.declarations(source, multiple=multiple))
                capture = owner._capture(source, request)
                for goal in self._registered_goals or (None,):
                    owner.evaluate(goal, capture)
            except Exception:
                owner.fail()
            return result
    n.DiagnosticOwner = Observed
    try:
        yield owners
    finally:
        n.DiagnosticOwner = original
        # No retained subclass/closure in the owner ledger or reports.


def support_specs():
    # External hypotheses declared before observation, not supplied as evidence.
    questions = ((n.LEFT_CONTEXT, n.RIGHT_ACTION, (('visual', (1, 3), (-1., 1., 0.)),)),
                 (n.CENTER_CONTEXT, n.LEFT_ACTION, (('visual', (1, 3), (1., -1., 0.)),)))
    return (GoalSpec(G2, questions, PROXIMITY, (1., 1., 1., 2)),
            GoalSpec(G2, questions, UNRESOLVED, (1., 1., 1., 2)))


def assessment_packets(diagnostic):
    """Validate already captured packets only; never recapture or query native state.

    The original diagnostic/session is borrowed locally. An unavailable packet
    pair is not evidence of native execution failure or of missing knowledge.
    """
    try:
        require(diagnostic.failure is None and diagnostic.native_failure is None, 'diagnostic_unavailable')
        require(type(diagnostic.inputs) is tuple and len(diagnostic.inputs) == 1
                and type(diagnostic.results) is tuple and len(diagnostic.results) == 1, 'packet_pair_unavailable')
        x, y = diagnostic.inputs[0], diagnostic.results[0]
        require(type(x) is n.AssessmentInput and type(y) is n.Assessment, 'packet_types')
        scalar((c.pack(x), c.pack(y)))
        require(type(diagnostic._session) is weakref.ReferenceType, 'packet_owner')
        session = diagnostic._session()
        require(session is not None and x.scope[0] == diagnostic.experiment
                and x.scope[1] == session.session_id
                and x.store_identity == str(Path(session.components.retriever.store_path).resolve())
                and x.phase == 'PRE' and y.assessment_status in ('COMPLETE', 'PARTIAL'), 'packet_scope')
        c.native_source(x, y)  # detached verification; not another native capture
        return x, y
    except Exception:
        return BLOCKED


def r4_after(diagnostic):
    """Optional scalar R4 diagnostic projection after ordinary.run has returned."""
    packets = assessment_packets(diagnostic)
    if packets is BLOCKED:
        return BLOCKED
    try:
        x, y = packets
        require(type(x.selected) is tuple and len(x.selected) == 12, 'r4_selection_packet')
        result = (y.selection_snapshot, y.scores, x.selected[3], x.selected[5])
        scalar(result, c.MAX_OUTPUT)
        return result
    except Exception:
        return BLOCKED


def last_diagnostic(owners):
    return (owners[-1].terminal() or BLOCKED) if owners else BLOCKED


def recovery_experiment(root, snapshot, commands):
    """Explicit driver alone issues permits, runs recovery and acquires evidence."""
    from scenarios import bounded_epistemic_recovery as r
    from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition
    from clc.experience.expsm_native_create import NFPExpSMCreateWriter
    from clc.runtime.memory_mutation_policy import policy_for_profile
    root = n.native.temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    path = root / 'store.json'
    path.write_bytes(snapshot)
    terminal = n.native.make_episode(root, path, column=0)
    records = tuple(n.native.authoritative_record(path, sid)[0] for sid in ('1', '2'))
    native_owner = n.native.NativeShadowEpisode(terminal, root=root, acquired_records=records,
                     column=0, experiment=str(uuid4()), arm='MIXED', ordinal=4)
    right = support_specs()[0].questions[:1]
    specs = support_specs() + (GoalSpec(G2, right, evidence_contract=(1., 1., 1., 2)),
                              GoalSpec(G1, ((n.LEFT_CONTEXT, n.RIGHT_ACTION, ()),)))
    experiment_scope = str(uuid4())
    with instrument(specs) as ledgers:
        diagnostic = n.DiagnosticOwner(terminal, experiment=experiment_scope, probes=n.DEFAULT_PROBES)
        with diagnostic.observe():
            native_owner.observe()
    ledger = ledgers[0] if ledgers else UNAVAILABLE
    pre = ledger._captures[0][0] if ledger._captures else BLOCKED
    pre_reports = tuple(row[0] for row in ledger._reports)
    saved = tuple(c.pack(report) for report in pre_reports)
    # Existing native evidence, not successful preference diagnostics, binds the
    # independently authorized trajectory. Never reconstruct a preference from POST.
    packets = assessment_packets(diagnostic)
    px = packets[0] if packets is not BLOCKED else None
    if px is None:
        ledger.fail()
    trigger = r.detect(terminal, native_owner, experiment_scope)
    authority = r.ExperimentalAuthority()
    permit = authority.issue(trigger, owner=trigger.owner, commands=commands, opt_in=True)
    session = r.recovery_session(root, path, authority, trigger, permit, owner=trigger.owner)
    lineage = None
    if px is not None:
        try:
            lineage = n.bind_recovery(px, terminal, session)
        except Exception:
            ledger.fail()  # diagnostic receipt only; actual permit validation remains native
    session.run()
    require(session.state == 'budget_complete' and not session._unresolved, 'recovery_incomplete')
    session._acquisition_attempted = True
    writer = NFPExpSMCreateWriter(path, policy_for_profile('mutating_memory', memory_root=root,
                                                        memory_is_temporary=True))
    acquisition = BoundedNativeAcquisition(session, isolated_root=root, writer=writer)
    for transition in session.components.short_memory.snapshot():
        require(acquisition.admit(transition).status == 'admitted', 'admission_failed')
    acquisition.seal()
    post_capture = (ledger.observe_post(pre, session, acquisition, lineage=lineage)
                    if px is not None and lineage is not None else ledger.terminal() or BLOCKED)
    posts = tuple(ledger.post(report, post_capture) for report in pre_reports)
    current = tuple(ledger.evaluate(goal, post_capture) for goal, _ in ledger._goals[:2])
    # CREATE and readback are separate from the POST predicate capture above.
    created = readback = record = None
    after = persistence = None
    g1_pre = next((row[0] for row in ledger._reports if row[2] is not None
                   and row[2].spec[0] == G1), None)
    supported = tuple(g for g in acquisition.candidates if g.support_count >= 2)
    if supported:
        require(len(supported) == 1, 'supported_group_count')
        request = acquisition.prepare(supported[0].candidate_id)
        require(request is not None, 'proposal_denied')
        r.novelty(path, request, trigger.store)
        if g1_pre is not None:
            ledger.observe_request(g1_pre, post_capture, acquisition)
        result = acquisition.create(test_owner_authorized=True)
        require(result.status.value == 'created' and acquisition.readback.status.value == 'confirmed_persisted',
                'create_readback_failed')
        created, readback, record = result.status.value, acquisition.readback.status.value, result.record_id
        if g1_pre is not None:
            ledger.observe_created(g1_pre, post_capture, acquisition, result)
        persistence = (ledger.observe_readback(g1_pre, post_capture, acquisition)
                       if g1_pre is not None else ledger.terminal() or BLOCKED)
        ordinary = n.native.make_episode(root, path, column=0)
        d = n.DiagnosticOwner(ordinary, experiment=experiment_scope, probes=n.DEFAULT_PROBES)
        with d.observe():
            ordinary.run()
        after = r4_after(d)
    try:
        current_pre = tuple(c.pack(report) for report in pre_reports)
        scalar(current_pre)
        require(saved == current_pre, 'pre_mutation')
    except Exception:
        ledger.fail()
    support = ()
    if type(post_capture) is Capture:
        try:
            _, post_assessment = c.decode(post_capture.source)
            support = tuple(g[3:6] for g in post_assessment.support)
        except Exception:
            ledger.fail()
    return dict(ledger=ledger, pre=pre, preference=pre_reports, post_capture=post_capture,
                post=posts, current=current, support=support,
                physical=session.physical_calls, create=created, readback=readback, record=record,
                after=after, persistence=persistence, immutable=True)


def experiment(root):
    root = n.native.temporary_root(root)
    root.mkdir(parents=True, exist_ok=False)
    pair = n.native.acquire_pair(root / 'training')
    control = n.trajectory(root / 'S0', pair, observed=False)
    with instrument(support_specs()) as owners:
        observed = n.trajectory(root / 'S1', pair, observed=True)
    require(control['valid'] and observed['valid'] and control['semantic'] == observed['semantic'], 'native_parity')
    with instrument() as no_goal:
        empty = n.trajectory(root / 'S2', pair, observed=True)
    require(empty['valid'], 'invalid_no_goal_native_terminal')
    arms = tuple((name, recovery_experiment(root / name, observed['store_bytes'], commands))
                 for name, commands in (('R2', (n.native.RIGHT,)),
                                        ('R3', (n.native.RIGHT, n.native.LEFT, n.native.RIGHT))))
    return dict(parity=True, production_id_resource_parity=True,
                terminal_validity=(control['valid'], observed['valid']),
                no_goal=last_diagnostic(no_goal).status, pre_status=last_diagnostic(owners).status,
                arms=arms, limitations=UNKNOWN)


def summary(result):
    return dict(parity=result['parity'], production_id_resource_parity=result['production_id_resource_parity'],
                terminal_validity=result['terminal_validity'], no_goal=result['no_goal'],
                pre_status=result['pre_status'], limitations=result['limitations'],
                arms=tuple((name, dict(support=arm['support'], physical=arm['physical'],
                    create=arm['create'], readback=arm['readback'], record=arm['record'],
                    after=({'status': arm['after'].status, 'reasons': arm['after'].reasons}
                           if type(arm['after']) is PreferenceReport else arm['after']),
                    pre=tuple(r.status for r in arm['preference']),
                    post=tuple(dict(p)['status'] if type(p) is tuple else p.status for p in arm['post']),
                    persistence=dict(arm['persistence'])['status'] if type(arm['persistence']) is tuple else None,
                    current=tuple((r.status, r.pairs) for r in arm['current']), immutable=arm['immutable']))
                           for name, arm in result['arms']))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='rnd031-experiment-') as directory:
        print(json.dumps(summary(experiment(Path(directory) / 'run')), ensure_ascii=False, indent=2))
