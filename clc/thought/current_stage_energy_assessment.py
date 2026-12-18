"""Opt-in ENERGY assessment for one owned, paused NativeDeliverySession.

The owner supplies stable read views under the native serialized composition
contract. Nothing here produces a selection packet, request, or action.
"""

from dataclasses import dataclass, field
from hashlib import sha256
from typing import Literal

from clc.actuation.motor import ACTION_MOTOR_TOPOLOGY
from clc.actuation.synthetic_exploration import OwnedBodyExplorationBinding
from clc.core.markers import OperationMarker
from clc.core.operations import ContextOperation
from clc.experience.expsm_representation import (
    SerializedNFPActionV1, SerializedNFPContextV1, canonical_json,
)
from clc.experience.qualified_energy_projection import ENERGY_COORDINATE, StagedEnergyTarget
from clc.expsm.nfp_operational_retrieval import (
    NFPExpSMRetrievalQuery, NFPExpSMRetrievalStatus,
)
from clc.field.active_context_field import ActiveContextField
from clc.field.active_pattern import ActivePattern
from clc.field.field_updater import FieldUpdater
from clc.homeostasis.experimental_body_energy import (
    CRITERION, PRESSURE_NAME, BodyEnergySignal, assess_body_energy,
)
from clc.homeostasis.homeostasis_module import HomeostasisModule
from clc.runtime.heart import HeartState
from clc.runtime.native_bounded_delivery import DeliveryEvent, NativeDeliverySession, Port
from clc.thought.qualified_energy_assessment import (
    DiagnosticCandidate, EnergyAlternativeAssessment, EnergyObservationDescriptor, InformationRequirement,
    RelationshipInput, SyntheticEnergySource, assess_qualified_energy_alternatives,
)
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer


@dataclass(frozen=True)
class CurrentEnergyRegulation:
    status: Literal["active", "inactive", "unavailable"]
    signal: BodyEnergySignal | None
    event: ContextOperation | None = None
    pattern: ActivePattern | None = None

    @property
    def pressure(self) -> float | None:
        return self.pattern.activation if self.pattern is not None else None


@dataclass(frozen=True)
class ConsideredActionSource:
    """Owner-declared body-interface semantics, not a remembered or available action."""

    identity: str
    stage_ref: str
    delivery_event_id: str
    action: SerializedNFPActionV1
    sensory_shape: tuple[int, int]
    declared_commands: tuple[tuple[float, float], ...]
    source_kind: Literal["owned_body_description"] = field(default="owned_body_description", init=False)
    native_authority: Literal[False] = field(default=False, init=False)


@dataclass(frozen=True)
class CurrentStageEnergyResult:
    delivery: DeliveryEvent
    regulation: CurrentEnergyRegulation
    candidate_sources: tuple[tuple[str, str], ...]
    assessment: EnergyAlternativeAssessment
    native_authority: Literal[False] = field(default=False, init=False)
    considered_source: ConsideredActionSource | None = None


@dataclass(frozen=True)
class MaterialEnergyRequest:
    """Registration-only request, with scope derived from its advisory source."""

    request_id: str
    expires_at: float
    source: CurrentStageEnergyResult
    cause: Literal["material_conflict"] = field(default="material_conflict", init=False)

    @property
    def provenance(self) -> str:
        return self.source.assessment.target.stage_ref

    @property
    def task_id(self) -> str:
        return self.source.assessment.task_id

    @property
    def context_values(self) -> tuple[float, ...]:
        return self.source.assessment.target.pre.frames[0].values

    @property
    def requirement(self) -> InformationRequirement:
        return self.source.assessment.information_requirement


class CurrentStageEnergyAssessment:
    """Prepare considered candidates and assess scoped, qualified graph read views."""

    def __init__(
        self, session: NativeDeliverySession, *, task_id: str, criterion: str,
        considered_action: SerializedNFPActionV1 | None = None,
        body_port: OwnedBodyExplorationBinding | None = None,
    ):
        if type(session) is not NativeDeliverySession:
            raise TypeError("owned native delivery session required")
        if type(task_id) is not str or not task_id.strip() or criterion != CRITERION:
            raise ValueError("declare a task and the supported ENERGY criterion")
        self._session = session
        self._task_id = task_id
        self._criterion = criterion
        self._window, self._delivery = self._stage_inputs()
        self._require_current_stage()

        self._signal = assess_body_energy(self._window, self._window.end_tick)
        self._produced = None
        self._field = ActiveContextField()
        self._query = NFPExpSMRetrievalQuery(self._window)
        self._retrieval = self._retrieve()
        context = SerializedNFPContextV1.from_window(self._window)
        if (considered_action is None) != (body_port is None):
            raise ValueError("considered action and owned body description must be supplied together")
        allowed = (NFPExpSMRetrievalStatus.OK,)
        if considered_action is not None:
            allowed += (NFPExpSMRetrievalStatus.NO_COMPARABLE_RECORDS,)
        if self._retrieval.status not in allowed or any(
            row.target_core is None or row.target_core.context != context
            for row in self._retrieval.candidates
        ):
            raise ValueError("current exact-context native candidate cohort unavailable")
        self._body_port = body_port
        self._considered_source = None
        if considered_action is not None:
            self._considered_source = self._describe_considered_action(considered_action)

        # Capture native eligibility and order before RND-072 applies its own
        # score-only ENERGY comparison and top-three budget.
        eligible = []

        def capture(items):
            eligible.extend(items)
            return items

        self._activation().activate_native(
            self._retrieval.candidates, experimental_pre_budget_transform=capture,
        )
        self._eligible = tuple(eligible)
        if ((not self._eligible and self._considered_source is None)
                or len({row.action for row in self._eligible}) != len(self._eligible)):
            raise ValueError("advisory comparison requires distinct native action descriptors")

    @property
    def considered_source(self) -> ConsideredActionSource | None:
        """The stage-local, non-authorizing semantic source, if admitted."""
        if self._considered_source is not None:
            self._require_current_inputs()
        return self._considered_source

    def _describe_considered_action(self, action: SerializedNFPActionV1) -> ConsideredActionSource:
        s, port = self._session, self._body_port
        self._require_current_stage()
        if (s._inside_pulse or s._in_flight or s._unresolved or s.time_adapter.blocked
                or s.delivery._closed or s.fulfillment_owner is not None
                or not s.advisory_exploration_eligible()):
            raise ValueError("settled advisory-only stage required for independent consideration")
        if (type(action) is not SerializedNFPActionV1 or action.topology != ACTION_MOTOR_TOPOLOGY.shape
                or type(port) is not OwnedBodyExplorationBinding
                or not port.supports(s.components.world, (action.values,))
                or not port.accepts_context(self._window)):
            raise ValueError("action must match the current owned body description")
        # Reuse the established declaration's structural checks even for a
        # directly constructed binding. No policy, intent or actuator is invoked.
        if port != OwnedBodyExplorationBinding.bind(
            s.components.world, sensory_shape=port.sensory_shape, legal_commands=port.legal_commands,
        ):
            raise ValueError("invalid owned body description")
        if any(row.action == action for row in self._retrieval.candidates):
            raise ValueError("action has applicable retrieved experience; use its distinct retrieval path")
        stage = self._stage_ref()
        event = self._delivery.delivery_event_id
        payload = [stage, event, action.to_json_data(), port.sensory_shape, port.legal_commands]
        identity = "considered-body:" + sha256(canonical_json(payload).encode()).hexdigest()
        return ConsideredActionSource(identity, stage, event, action, port.sensory_shape, port.legal_commands)

    def _require_current_inputs(self) -> None:
        self._require_current_stage()
        if self._retrieve() != self._retrieval:
            raise ValueError("native retrieval changed since advisory preparation")
        source = self._considered_source
        if source is not None and self._describe_considered_action(source.action) != source:
            raise ValueError("owned body description changed since advisory preparation")

    def _stage_inputs(self):
        return self._session._staged_observation, self._session._staged_event

    def _stage_ref(self) -> str:
        return self._session.staged_request_provenance()

    def _regulatory_manager(self):
        return self._session.components.context_manager

    def _activation(self):
        return self._session.components.activation

    def _require_current_stage(self) -> None:
        s, window, event = self._session, self._window, self._delivery
        manager = s.components.context_manager
        tick = s.heart.tick
        if (not s._fulfillment_staging or s.heart.state is not HeartState.PAUSED
                or window is None or event is None or len(window.frames) != 1
                or s._staged_observation is not window or s._staged_event is not event
                or manager.current_external_sensory_window is not window
                or manager.pending_causal_transition is not None
                or window.end_tick != tick or s.components.world.current_tick != tick
                or event.admission_tick != tick or event.session_id != s.session_id
                or event.port is not Port.SENSORY or event.source_id != s.delivery.VISUAL_SOURCE
                or event.stream_id != s.delivery.VISUAL_STREAM
                or type(event.payload) is not VisualFieldSnapshot or event.payload.active_tick != tick
                or event.source_sequence != event.payload.snapshot_id
                or event.native_refs != (window.frames[0].provenance_ref,)
                or VisualFieldTransducer().transduce(event.payload, frame_id=window.frames[0].frame_id)
                != window.frames[0]
                or not any(trace.event is event and trace.stage == "native_admitted"
                           and trace.detail == window.window_id for trace in s.delivery.journal)):
            raise ValueError("current native staged observation unavailable")

    def _retrieve(self):
        components = self._session.components
        return components.retriever.retrieve(self._query, components.retrieval_config)

    def target_for(self, action_id: str) -> StagedEnergyTarget:
        self._require_current_inputs()
        source = self._considered_source
        if source is not None and source.identity == action_id:
            return StagedEnergyTarget(
                source.stage_ref, source.delivery_event_id, self._window, source.identity, source.action,
            )
        candidate = next((row for row in self._eligible if row.retrieval_candidate_id == action_id), None)
        if candidate is None:
            raise ValueError("native candidate unavailable at this stage")
        return StagedEnergyTarget(
            self._stage_ref(), self._delivery.delivery_event_id,
            self._window, candidate.retrieval_candidate_id, candidate.action,
        )

    def commit_regulation(self) -> CurrentEnergyRegulation:
        """Run the established body producer, commit, and field projection once."""
        self._require_current_stage()
        if self._considered_source is not None:
            self._require_current_inputs()
        if self._signal is None or self._produced is not None:
            return self._regulation()
        manager = self._regulatory_manager()
        if len(manager.ops_pool):
            raise ValueError("advisory regulatory commit requires an empty context operation pool")
        memory = manager.memory
        tick = self._window.end_tick
        if any(event.tick == tick and event.marker is OperationMarker.NEUROMODULATION_UPDATE
               and event.payload.get("experimental_body_criterion") == self._criterion
               and event.payload.get("source_frame_id") == self._signal.source.frame_id
               for event in memory.events):
            raise ValueError("current stage already has a body ENERGY commit")
        homeostasis = HomeostasisModule(memory.id_gen, memory.pattern_registry)
        updater = FieldUpdater(memory.pattern_registry)
        updater.update_from_memory(tick, memory, self._field)
        self._field.decay_all(tick)
        self._produced, = homeostasis.run_body_energy(tick, self._signal, enabled=True)
        manager.ops_pool.push(self._produced)
        manager.apply_pending()
        updater.update_from_memory(tick, memory, self._field)
        return self._regulation()

    def _regulation(self) -> CurrentEnergyRegulation:
        signal, produced = self._signal, self._produced
        if signal is None:
            return CurrentEnergyRegulation("inactive", None)
        unavailable = CurrentEnergyRegulation("unavailable", signal)
        if produced is None:
            return unavailable
        memory = self._regulatory_manager().memory
        committed = [event for event in memory.events if event.op_id == produced.op_id]
        if len(committed) != 1:
            return unavailable
        event = committed[0]
        tick = self._window.end_tick
        payload = event.payload
        if (event.tick != tick or event.marker is not OperationMarker.NEUROMODULATION_UPDATE
                or event.source_module != produced.source_module
                or dict(payload) != {**produced.payload, "_event_tick": tick}
                or payload.get("experimental_body_criterion") != self._criterion
                or payload.get("source_frame_id") != signal.source.frame_id
                or payload.get("body_signal_frame_id") != signal.deficit.frame_id
                or payload.get("body_deficit") != signal.deficit.values[0]):
            return unavailable
        patterns = [
            pattern for pattern in self._field.get_patterns_above(0)
            if memory.pattern_registry.name(pattern.pattern_id) == PRESSURE_NAME
        ]
        if len(patterns) != 1:
            return unavailable
        pattern = patterns[0]
        if (pattern.source_event_ids != (event.op_id,) or pattern.kind != "homeostasis"
                or payload.get("homeostasis_patterns") != (pattern.pattern_id,)
                or payload.get("ttl") != 1 or pattern.ttl != 1
                or pattern.created_at_tick != tick or pattern.updated_at_tick != tick
                or pattern.expires_at_tick != tick + 1
                or pattern.activation != payload.get("activation")):
            return unavailable
        return CurrentEnergyRegulation("active", signal, event, pattern)

    def assess(
        self, target: StagedEnergyTarget, relationships: tuple[RelationshipInput, ...], *,
        alternative_class_complete: bool = False,
        observations: tuple[EnergyObservationDescriptor, ...] = (),
        fixture_qualification: SyntheticEnergySource | None = None,
    ) -> CurrentStageEnergyResult:
        if (type(target) is not StagedEnergyTarget or target.pre is not self._window
                or target != self.target_for(target.action_id)):
            raise ValueError("assessment target must match the native stage, PRE and candidate")
        if type(relationships) is not tuple or any(
            type(binding) is not RelationshipInput or binding.target != target
            for binding in relationships
        ):
            raise ValueError("relationship must bind the exact current assessment target")
        if any(type(binding.source) is SyntheticEnergySource and binding.source is not fixture_qualification
               for binding in relationships):
            raise ValueError("synthetic evidence requires an explicit fixture qualification port")

        regulation = self._regulation()
        pre_energy = self._window.frames[0].values[ENERGY_COORDINATE]
        candidates = tuple(
            DiagnosticCandidate(
                row.retrieval_candidate_id, row.action, row.activation,
                None if row.retrieval_candidate_id == target.action_id
                else pre_energy + row.effect.delta_values[ENERGY_COORDINATE],
            )
            for row in self._eligible
        )
        source = self._considered_source
        if source is not None:
            # No matching ExpSM record: baseline and own-action consequence
            # are unknown. RND-072 may still project the exact qualified POST.
            candidates += (DiagnosticCandidate(source.identity, source.action, None),)
        result = assess_qualified_energy_alternatives(
            task_id=self._task_id, criterion=self._criterion, target=target, pressure=regulation.pressure,
            candidates=candidates, relationships=relationships,
            alternative_class_complete=alternative_class_complete, observations=observations,
        )
        self._require_current_inputs()
        if self._regulation() != regulation:
            raise ValueError("native assessment inputs changed during projection")
        sources = tuple((row.retrieval_candidate_id, row.source_experience_id) for row in self._eligible)
        return CurrentStageEnergyResult(self._delivery, regulation, sources, result, considered_source=source)
