"""Bounded 049 projection from exclusively owned native preparation.

This is an experiment-owned, synchronous process contract, not authentication
against hostile Python or mutation of private objects. It issues no authority.
"""
from __future__ import annotations

import copy
from dataclasses import asdict
import json
import time
import weakref

from clc.experience.bounded_native_acquisition import BoundedNativeAcquisition, _digest
from clc.experience.evidence import ExperienceEvidenceFactory, ExperienceEvidenceComparison
from clc.experience.expsm_native_create import reconcile_expsm_readback_failure
from clc.core.markers import OperationMarker
from clc.expsm.nfp_feedback_target import NFPFeedbackTargetCore
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetrievalQuery, NFPExpSMRetrievalStatus
from clc.field.active_context_field import ActiveContextField
from clc.homeostasis.experimental_body_energy import CRITERION, PRESSURE_NAME, assess_body_energy
from clc.runtime.native_bounded_delivery import NativeDeliverySession
from clc.runtime.heart import HeartState


class ProjectionError(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise ProjectionError(message)


class TrustedEpistemicPreparation:
    """One source snapshot, externally chosen withheld action, no motor authority.

    The owner must retain the genuine session, each acquisition owner and its
    writer, without mutation or concurrent access. Certificates are not
    transferable and are not represented by caller-provided IDs or flags.
    """
    def __init__(self, source_session, owners, source_window, withheld_action):
        _require(type(source_session) is NativeDeliverySession, 'source session required')
        _require(type(owners) is tuple and 2 <= len(owners) <= 5 and
                 all(type(o) is BoundedNativeAcquisition for o in owners) and
                 len({id(o) for o in owners}) == len(owners), 'bounded acquisition owners required')
        _require(type(withheld_action) is tuple, 'withholding action required')
        c = source_session.components
        _require(c.retrieval_config.context_similarity_threshold == 1., 'exact retrieval required')
        _require(len(source_window.frames) == 1 and source_window.topology.shape == (1, 3), 'Full context required')
        _require(any(source_window is e.transition.before_sensory_window for o in owners for e in o.envelopes),
                 'source window is not retained evidence')
        result = c.retriever.retrieve(NFPExpSMRetrievalQuery(source_window), c.retrieval_config)
        _require(result.status is NFPExpSMRetrievalStatus.OK, 'source retrieval failed')
        captured = []
        def capture(items):
            captured.extend(items)
            return items
        c.activation.activate_native(result.candidates, experimental_pre_budget_transform=capture)
        _require(len(captured) == len(owners) and 2 <= len(captured) <= 5, 'unsupported candidate universe')
        _require(len({tuple(a.action.values) for a in captured}) == len(captured), 'duplicate actions')
        _require(sum(tuple(a.action.values) == withheld_action for a in captured) == 1, 'one withheld action required')
        self._session = source_session
        self._owners = owners
        self._context = tuple(source_window.frames[0].values)
        self._topology = tuple(source_window.topology.shape)
        self._rows = []
        self._source_rows = []
        for index, active in enumerate(captured):
            matches = [o for o in owners if o.readback is not None and o.readback.record is not None
                       and o.readback.record.record_id == active.source_experience_id]
            _require(len(matches) == 1, 'activation has no unique owner')
            owner = matches[0]
            record = owner.readback.record
            _require(active.target_core == NFPFeedbackTargetCore.from_record(record), 'activation lineage mismatch')
            self._verify_owner(owner, active, source_session)
            hidden = tuple(active.action.values) == withheld_action
            identity = f'candidate-{index + 1}'
            descriptor = dict(identity=identity, action=list(active.action.values), topology=list(active.action.topology),
                              eligible=True, baseline=active.activation, baseline_certified=True)
            evidence = None
            if not hidden:
                support = [e for e in owner.envelopes if e.evidence_id in owner.proposal.supporting_evidence_ids]
                evidence = dict(id=owner.proposal.representative_evidence_id,
                    evidence_ids=list(owner.proposal.supporting_evidence_ids),
                    occurrences=[e.execution_occurrence_id for e in support], context=list(self._context),
                    identity=identity, action=list(active.action.values), topology=list(active.action.topology),
                    authorized=True, support=len(support), energy_delta=active.effect.delta_values[1])
            self._rows.append((descriptor, evidence))
            self._source_rows.append((owner, active, hidden))
        self._rows = tuple(self._rows)
        self._source_rows = tuple(self._source_rows)
        # Bounded live certificate, not an importable historical readout. The
        # preparation session does not acquire target pulses when its shared
        # world later advances. Preserve its already verified source identities.
        self._source_tick = source_session.heart.tick
        self._source_world = weakref.ref(c.world)
        self._source_records = tuple(source_session.records)
        self._source_journal = tuple(j for j in source_session.delivery.journal if j.stage == 'native_admitted')
        self._source_transitions = c.short_memory.snapshot()
        self._source_retention = (c.short_memory.max_entries, c.short_memory.max_age_ticks)
        self._source_envelopes = tuple(o.envelopes for o in owners)
        # Independent immutable values, captured only after full native binding.
        # Aliased identities above remain necessary, but are not content proof.
        self._source_content_json = self._source_content()

    def _source_content(self):
        s = self._session
        return json.dumps(dict(
            scope=(s.session_id, s.delivery.VISUAL_SOURCE, s.delivery.VISUAL_STREAM),
            records=[dict(tick=r.tick, observation=asdict(r.observation) if r.observation else None,
                          recent=asdict(r.recent) if r.recent else None,
                          execution=asdict(r.execution) if r.execution else None,
                          advancement=r.advancement) for r in s.records],
            journal=[asdict(j) for j in s.delivery.journal if j.stage == 'native_admitted'],
            transitions=[asdict(t) for t in s.components.short_memory.snapshot()],
            owners=[dict(scope=(o._session_id, o._source_id),
                         limits=asdict(o.limits), deadline=o._deadline,
                         envelopes=[asdict(e) for e in o.envelopes],
                         candidates=[asdict(c) for c in o.candidates],
                         proposal=asdict(o.proposal)) for o in self._owners],
            rows=self._rows), sort_keys=True, separators=(',', ':'), allow_nan=False)

    @staticmethod
    def _verify_owner(owner, active, session, *, retained_source=False):
        _require(owner._session_ref() is session and owner._writer_ref() is not None, 'source owner unavailable')
        _require(time.monotonic() < owner._deadline and owner.stop_diagnostic is None, 'source expired')
        _require(owner.create_result is not None and owner.create_result.status.value == 'created' and
                 owner.readback is not None and owner.readback.status.value == 'confirmed_persisted' and
                 owner.readback.record == owner.create_result.record, 'unconfirmed readback')
        record, proposal = owner.readback.record, owner.proposal
        writer = owner._writer_ref()
        owner._check_paths(writer)
        fresh = reconcile_expsm_readback_failure(writer.transaction.store_path, record.record_id, owner.request)
        _require(fresh.status.value == 'confirmed_persisted' and fresh.record == record,
                 'persisted source record changed')
        _require(proposal is not None and proposal.support_count == 2 and
                 record.creation_metadata.source_support_count == 2 and
                 record.creation_metadata.source_proposal_id == proposal.proposal_id and
                 len(set(proposal.supporting_evidence_ids)) == 2, 'unsupported certification')
        candidates = [c for c in owner.candidates if c.candidate_id == proposal.candidate_id]
        _require(len(candidates) == 1 and candidates[0].support_count == 2 and
                 candidates[0].supporting_evidence_ids == proposal.supporting_evidence_ids and
                 candidates[0].representative_evidence.evidence_id == proposal.representative_evidence_id,
                 'proposal does not match native grouping')
        _require(active.target_core == NFPFeedbackTargetCore.from_record(record), 'record lineage mismatch')
        support = [e for e in owner.envelopes if e.evidence_id in proposal.supporting_evidence_ids]
        _require(len(support) == 2 and len({e.execution_occurrence_id for e in support}) == 2 and
                 {e.evidence_id for e in support} == set(proposal.supporting_evidence_ids), 'lineage missing')
        _require(proposal.representative_evidence_id in proposal.supporting_evidence_ids, 'representative missing')
        for e in support:
            t = e.transition
            bound = (owner._source_binding(t, session, require_world_sync=False)
                     if retained_source else owner._binding(t, session))
            execution = next((r.execution for r in session.records if r.tick == t.action_tick), None)
            _require(not isinstance(bound, str) and tuple(bound) == e.sensor_events and
                     execution is not None and not isinstance(owner._exploratory_binding(execution, t, session), str) and
                     _digest(t) == e.evidence_digest and ExperienceEvidenceFactory.build(t) == e.evidence,
                     'source transition invalid or stale')
            _require(tuple(t.before_sensory_window.frames[0].values) == tuple(record.context.frames[0]) and
                     tuple(t.action_frame.values) == tuple(record.action.values) and
                     tuple(e.evidence.observed_effect.delta_values) == tuple(record.effect.delta_values),
                     'support disagrees with record')
        cmp = ExperienceEvidenceComparison.compare(support[0].evidence, support[1].evidence)
        _require(all((cmp.context_comparable, cmp.action_comparable, cmp.effect_comparable)) and
                 (cmp.context_similarity, cmp.action_similarity, cmp.effect_similarity) == (1., 1., 1.),
                 'support mismatch')

    def project(self, staged_session, field, *, predicate):
        return self._project(staged_session, field, predicate=predicate, active_window=None)

    def _retained_source_unchanged(self, current_tick):
        try:
            return self._retained_identities_unchanged(current_tick) and self._source_content() == self._source_content_json
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError, OverflowError):
            return False

    def _retained_identities_unchanged(self, current_tick):
        def same(left, right):
            return len(left) == len(right) and all(a is b for a, b in zip(left, right))
        s = self._session
        return (s.heart.tick == self._source_tick
                and s.components.world is self._source_world()
                and self._source_retention == (s.components.short_memory.max_entries, s.components.short_memory.max_age_ticks)
                and all(0 <= current_tick - t.observation_tick <= self._source_retention[1]
                        for t in self._source_transitions)
                and same(s.records, self._source_records)
                and same(tuple(j for j in s.delivery.journal if j.stage == 'native_admitted'), self._source_journal)
                and same(s.components.short_memory.snapshot(), self._source_transitions)
                and all(same(o.envelopes, saved) for o, saved in zip(self._owners, self._source_envelopes)))

    def _project(self, staged_session, field, *, predicate, active_window):
        _require(type(staged_session) is NativeDeliverySession and type(field) is ActiveContextField,
                 'owned stage and native field required')
        _require(predicate in ('P0', 'P1'), 'unsupported task')
        s = staged_session
        w, event = (s._staged_observation if active_window is None else active_window), s._staged_event
        phase_ok = (s._fulfillment_staging and s.heart.state is HeartState.PAUSED) if active_window is None else (
            not s._fulfillment_staging and s.heart.state is HeartState.RUNNING and s.fulfillment_owner is not None
            and (s._staged_observation is None or s._staged_observation is active_window))
        _require(phase_ok and w is not None and event is not None and
                 s.components.context_manager.current_external_sensory_window is w and
                 w.end_tick == s.heart.tick == s.components.world.current_tick and
                 event.admission_tick == s.heart.tick and event.session_id == s.session_id and
                 any(x.event is event and x.stage == 'native_admitted' and x.detail == w.window_id
                     for x in s.delivery.journal), 'staged observation unavailable')
        _require(tuple(w.frames[0].values) == self._context and tuple(w.topology.shape) == self._topology,
                 'certificate context mismatch')
        _require(self._session.components.world is self._source_world(), 'original preparation world changed')
        _require(self._retained_source_unchanged(s.heart.tick if s.components.world is self._source_world()
                                                 else self._session.heart.tick),
                 'original preparation lineage changed or expired')
        retained_source = (s._continuation_acquisition is not None
                           and s.components.world is self._source_world()
                           and s._continuation_acquisition() is not None
                           and s._continuation_acquisition()._session_ref() is s)
        for owner, active, _ in self._source_rows:
            self._verify_owner(owner, active, self._session, retained_source=retained_source)
        c = s.components
        _require(c.retrieval_config.context_similarity_threshold == 1., 'exact retrieval required')
        retrieved = c.retriever.retrieve(NFPExpSMRetrievalQuery(w), c.retrieval_config)
        visible = [active for _, active, hidden in self._source_rows if not hidden]
        _require(retrieved.status is NFPExpSMRetrievalStatus.OK and len(retrieved.candidates) == len(visible) and
                 {x.target_core for x in retrieved.candidates} == {x.target_core for x in visible},
                 'withholding store mismatch')
        for candidate in retrieved.candidates:
            original = next(x for x in visible if x.target_core == candidate.target_core)
            _require((candidate.context_similarity, candidate.hits, candidate.misses,
                      candidate.confidence, candidate.repeatability) ==
                     (original.context_similarity, original.hits, original.misses,
                      original.confidence, original.repeatability), 'visible baseline changed')
        signal = assess_body_energy(w, s.heart.tick)
        _require(signal is not None, 'body deficit unavailable')
        reg = c.context_manager.memory.pattern_registry
        patterns = [p for p in field.get_patterns_above(0) if reg.name(p.pattern_id) == PRESSURE_NAME]
        _require(len(patterns) == 1, 'body pressure unavailable')
        p = patterns[0]
        events = [e for e in c.context_manager.memory.events if e.op_id in p.source_event_ids]
        _require(len(events) == 1 and p.source_event_ids == (events[0].op_id,), 'pressure event lineage')
        e = events[0]; payload = e.payload
        expected = round(max(.35, min(.8, signal.deficit.values[0])), 3)
        _require(e.tick == s.heart.tick and e.source_module == 'homeostasis_module' and
                 e.marker is OperationMarker.NEUROMODULATION_UPDATE and
                 payload.get('experimental_body_criterion') == CRITERION and
                 payload.get('source_frame_id') == w.frames[0].frame_id and
                 payload.get('body_signal_frame_id') == signal.deficit.frame_id and
                 payload.get('body_deficit') == signal.deficit.values[0] and
                 p.pattern_id in payload.get('homeostasis_patterns', ()) and
                 payload.get('ttl') == 1 and payload.get('activation') == expected == p.activation and
                 p.created_at_tick == s.heart.tick and p.expires_at_tick == s.heart.tick + 1,
                 'pressure binding mismatch')
        evidence = copy.deepcopy([e for _, e in self._rows if e is not None])
        # Only a bounded same-session continuation can expose new fulfillment
        # facts. One observation remains support1; the unchanged assessor decides
        # whether it is sufficient. Hidden preparation outcomes stay withheld.
        if s._continuation_acquisition is not None:
            acquisition = s._continuation_acquisition()
            _require(acquisition is not None and acquisition._session_ref() is s
                     and acquisition._live() and acquisition.state == 'admitting',
                     'continuation acquisition unavailable')
            fulfillment_ids = {p.occurrence_id for p in s._completed_fulfillment}
            if s.fulfillment_provenance is not None:
                fulfillment_ids.add(s.fulfillment_provenance.occurrence_id)
            for candidate in acquisition.candidates:
                support = [e for e in acquisition.envelopes if e.evidence_id in candidate.supporting_evidence_ids]
                _require(len(support) == candidate.support_count and
                         all(e.execution_occurrence_id in fulfillment_ids for e in support),
                         'non-fulfillment continuation support')
                for envelope in support:
                    t = envelope.transition
                    execution = next((r.execution for r in s.records if r.tick == t.action_tick), None)
                    _require(not isinstance(acquisition._binding(t, s), str) and execution is not None
                             and not isinstance(acquisition._exploratory_binding(execution, t, s), str)
                             and _digest(t) == envelope.evidence_digest
                             and ExperienceEvidenceFactory.build(t) == envelope.evidence,
                             'continuation source no longer valid')
                representative = candidate.representative_evidence
                if tuple(representative.context_window.frames[0].values) != tuple(w.frames[0].values):
                    continue
                actions = [a for a, _ in self._rows if tuple(a['action']) == representative.action_frame.values
                           and tuple(a['topology']) == representative.action_frame.topology.shape]
                _require(len(actions) == 1, 'continuation action outside certificate')
                evidence.append(dict(id=representative.evidence_id,
                    evidence_ids=list(candidate.supporting_evidence_ids),
                    occurrences=[e.execution_occurrence_id for e in support], context=list(self._context),
                    identity=actions[0]['identity'], action=actions[0]['action'], topology=actions[0]['topology'],
                    authorized=True, support=len(support), energy_delta=representative.observed_effect.delta_values[1]))
        return dict(context=dict(values=list(self._context), topology=list(self._topology), frame=w.frames[0].frame_id),
            regulation=dict(criterion=CRITERION, pressure=p.activation, committed_event=e.op_id, source_frame=w.frames[0].frame_id,
                            score_domain='041-clipped-attainment-v1'),
            task=dict(criterion=CRITERION, coordinate=1, threshold=.75, rule='041-attainment', predicate=predicate,
                      scope='relative one-step energy preservation on declared bounded candidates'),
            resources=dict(observation_slots=1, assessment_slots=1),
            actions=copy.deepcopy([a for a, _ in self._rows]),
            evidence=evidence)
