"""Read-only projection of one recovered ENERGY coordinate for staged P0.

The owner supplies a stable read view of one AKBSM store, the exact staged
target and native historical factual readouts under serialized composition.
A target describes a stage. The existing preparation validates live
certificates. Results carry evidence for review and issue no permissions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import re
from typing import Callable, Literal, TYPE_CHECKING

from Memory.AKBSM.AKBSM_CRUD import AKBSMCRUD, AKBSMError
from clc.actuation.motor import ActionTransducer
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionStatus
from clc.context.causal_transition import RecentCausalTransition
from clc.experience.bounded_native_acquisition import (
    AcquisitionEnvelope, ExecutionProvenance, ExploratoryAcquisitionProvenance,
    HistoricalFactualReadout, _digest,
)
from clc.experience.evidence import ExperienceEvidenceFactory
from clc.experience.retained_factual_source import RetainedFactualSource
from clc.experience.expsm_representation import (
    SerializedNFPActionV1, SerializedNFPContextV1, canonical_json,
)
from clc.homeostasis.experimental_body_energy import CRITERION
from clc.patterns import NFPFrame, NFPWindow, PatternModality, PatternOrigin, PatternTopology
from clc.patterns.reactivation import NFPReactivation
from clc.runtime.native_bounded_delivery import BoundedNativeDelivery, DeliveryEvent, Port
from clc.storage_models.akbsm_adapter import AKBSMAdapter
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer

if TYPE_CHECKING:
    from clc.experience.trusted_epistemic_projection import TrustedEpistemicPreparation
    from clc.field.active_context_field import ActiveContextField
    from clc.runtime.native_bounded_delivery import NativeDeliverySession


TASK = f"{CRITERION}:P0"
CONTEXT_ROLES = ("light", "normalized_energy", "size")
ENERGY_COORDINATE = 1
RELATION_TYPE = "expected_next_normalized_energy_v1"
SOURCE_NODE_TYPE = "staged_p0_action_context_v1"
POST_NODE_TYPE = "next_normalized_energy_v1"
HISTORICAL_QUALIFICATION = "historical_full_exact_matching_post_energy_v1"


def _full_observation(frame: NFPFrame) -> bool:
    return (
        type(frame) is NFPFrame
        and frame.modality is PatternModality.VISUAL
        and frame.origin is PatternOrigin.EXTERNAL_SENSORY
        and frame.topology.shape == (1, 3)
        and bool(frame.provenance_ref)
    )


@dataclass(frozen=True)
class StagedEnergyTarget:
    """Non-authorizing view of one P0 target, including the original PRE window."""

    stage_ref: str
    event_ref: str
    pre: NFPWindow
    action_id: str
    action: SerializedNFPActionV1

    def __post_init__(self) -> None:
        if not all(type(ref) is str and ref.strip()
                   for ref in (self.stage_ref, self.event_ref, self.action_id)):
            raise ValueError("stage, event and action identities required")
        if type(self.pre) is not NFPWindow or len(self.pre.frames) != 1 or not _full_observation(self.pre.frames[0]):
            raise ValueError("one Full PRE with original snapshot provenance required")
        if type(self.action) is not SerializedNFPActionV1:
            raise TypeError("native serialized action required")

    @classmethod
    def from_preparation(
        cls, preparation: TrustedEpistemicPreparation, session: NativeDeliverySession,
        field: ActiveContextField, *, action_id: str,
    ) -> StagedEnergyTarget:
        """Revalidate the existing live certificate and take its P0 action and PRE."""
        from clc.experience.trusted_epistemic_projection import TrustedEpistemicPreparation

        if type(preparation) is not TrustedEpistemicPreparation:
            raise TypeError("owned native preparation required")
        packet = preparation.project(session, field, predicate="P0")
        actions = [item for item in packet["actions"] if item["identity"] == action_id]
        if len(actions) != 1 or not actions[0]["eligible"] or not actions[0]["baseline_certified"]:
            raise ValueError("eligible certified action required")
        descriptor = actions[0]
        action = SerializedNFPActionV1(
            PatternModality.ACTION.value, descriptor["topology"], descriptor["action"],
        )
        return cls(session.staged_request_provenance(), session._staged_event.delivery_event_id,
                   session._staged_observation, action_id, action)

    def source_payload(self) -> list[object]:
        """Prescribed source node content for this exact stage and action."""
        frame = self.pre.frames[0]
        return [TASK, self.stage_ref, self.event_ref, self.pre.window_id, frame.frame_id,
                frame.active_tick, frame.provenance_ref, self.action_id, self.action.to_json_data(),
                list(CONTEXT_ROLES), SerializedNFPContextV1.from_window(self.pre).to_json_data()]

    @property
    def source_pattern_id(self) -> str:
        # One canonical source node per exact binding, so callers cannot select
        # a subset of applicable alternatives by choosing a different root.
        return "energy-" + sha256(canonical_json(self.source_payload()).encode()).hexdigest()


@dataclass(frozen=True)
class EnergyObservation:
    """Resolved original observation pair with its externally recorded action."""

    source_id: int
    before: NFPFrame
    action: SerializedNFPActionV1
    after: NFPFrame
    historical: AcquisitionEnvelope | None = None

    @property
    def reference(self) -> tuple[str, str]:
        content = asdict(self)
        if self.historical is None:
            # Preserve the original RND-067 technical witness's reference format.
            del content["historical"]
            identity = self.after.frame_id
        else:
            identity = self.historical.execution_occurrence_id
        return identity, sha256(canonical_json(content).encode()).hexdigest()


@dataclass(frozen=True)
class RecoveredEnergyRelation:
    edge_id: str
    source_pattern_id: str
    source_id: int
    retained_status: int
    recovered_post: NFPFrame
    observation_refs: tuple[tuple[str, str], ...]
    source_bindings: tuple[tuple[int, str], ...] = ()


@dataclass(frozen=True)
class HistoricalEnergySource:
    """Read from a separately configured sealed source or native factual readouts.

    The composing owner binds the graph's numeric source to this read view
    independently of the edge. Native session, sensor and historical owner
    identities come from the envelopes. A readout is an as-of snapshot, with
    no live ownership or admission capability and no archive-loading API.
    """

    source_id: int
    readouts: tuple[HistoricalFactualReadout, ...] = ()
    retained: RetainedFactualSource | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        if type(self.source_id) is not int or self.source_id < 1:
            raise ValueError("positive graph source identity required")
        if type(self.readouts) is not tuple or any(type(row) is not HistoricalFactualReadout
                                                   for row in self.readouts):
            raise TypeError("native historical factual readouts required")
        if self.retained is not None:
            if type(self.retained) is not RetainedFactualSource:
                raise TypeError("sealed retained factual source required")
            if self.readouts:
                raise ValueError("select one historical source configuration")

    def resolve_observation(self, source_id: int, observation_id: str) -> EnergyObservation | None:
        """Look up the original occurrence, withholding ambiguous or invalid records."""
        if type(source_id) is not int or source_id != self.source_id:
            return None
        readouts = self.readouts
        if self.retained is not None:
            result = self.retained.read(observation_id)
            if result.status != "resolved":
                return None
            readouts = (HistoricalFactualReadout((result.envelope,), result.read_tick),)
        resolved = None
        for readout in readouts:
            if (readout.scope != "HISTORICAL_FACTS_ONLY_NO_OPERATIONAL_AUTHORITY"
                    or type(readout.current_tick) is not int or type(readout.observations) is not tuple):
                return None
            for row in readout.observations:
                if type(row) is not AcquisitionEnvelope:
                    return None
                if row.execution_occurrence_id != observation_id:
                    continue
                try:
                    item = self._resolve_envelope(row, readout.current_tick)
                    if item is None or (resolved is not None and item.reference != resolved.reference):
                        return None
                except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
                    return None
                resolved = item
        return resolved

    def _resolve_envelope(self, row: AcquisitionEnvelope, read_tick: int) -> EnergyObservation | None:
        t, x = row.transition, row.execution
        if (type(t) is not RecentCausalTransition or not row.session_id
                or not t.execution_occurrence_id or row.source_id != BoundedNativeDelivery.VISUAL_SOURCE
                or (row.execution_occurrence_id, row.transition_id, row.action_tick, row.observation_tick)
                != (t.execution_occurrence_id, t.transition_id, t.action_tick, t.observation_tick)
                or not 0 <= t.action_tick < t.observation_tick <= read_tick
                or t.observation_tick != t.action_tick + 1
                or (row.before_window_id, row.action_frame_id, row.after_window_id)
                != (t.before_sensory_window.window_id, t.action_frame.frame_id, t.after_sensory_window.window_id)
                or row.evidence_digest != _digest(t) or row.evidence != ExperienceEvidenceFactory.build(t)
                or row.evidence_id != row.evidence.evidence_id):
            return None
        if (type(x) is not ExecutionProvenance
                or x.status is not NFPRememberedActionExecutionStatus.ACTION_EXECUTED_OBSERVATION_PENDING
                or (x.execution_occurrence_id, x.action_frame_id, x.action_tick, x.pending_transition_id)
                != (row.execution_occurrence_id, row.action_frame_id, row.action_tick, row.transition_id)
                or ActionTransducer().transduce(t.action_frame).source_frame_ref != x.signal_source_frame_ref):
            return None
        owner = row.exploratory_provenance
        if owner is None:
            if not x.source_experience_id:
                return None
        elif (type(owner) is not ExploratoryAcquisitionProvenance or x.source_experience_id is not None
              or (owner.session_id, owner.source_id, owner.transition_id, owner.execution_occurrence_id)
              != (row.session_id, row.source_id, row.transition_id, row.execution_occurrence_id)):
            return None

        before, = t.before_sensory_window.frames
        after, = t.after_sensory_window.frames
        pre_event, post_event = row.sensor_events
        if (not self._matches_delivery(row, pre_event, before)
                or not self._matches_delivery(row, post_event, after)
                or row.sensor_event_ids != (pre_event.delivery_event_id, post_event.delivery_event_id)
                or pre_event.delivery_event_id == post_event.delivery_event_id
                or not (pre_event.port is Port.SENSORY or pre_event.port is Port.CONSEQUENCE)
                or post_event.port is not Port.CONSEQUENCE
                or post_event.execution_occurrence_id != row.execution_occurrence_id
                or pre_event.admission_order >= post_event.admission_order
                or pre_event.source_sequence == post_event.source_sequence
                or before.active_tick != t.action_tick or after.active_tick != t.observation_tick):
            return None
        return EnergyObservation(self.source_id, before, SerializedNFPActionV1.from_frame(t.action_frame),
                                 after, row)

    @staticmethod
    def _matches_delivery(row: AcquisitionEnvelope, event: DeliveryEvent, frame: NFPFrame) -> bool:
        return (
            _full_observation(frame) and type(event) is DeliveryEvent
            and type(event.payload) is VisualFieldSnapshot
            and event.session_id == row.session_id and event.source_id == row.source_id
            and event.stream_id == BoundedNativeDelivery.VISUAL_STREAM
            and bool(event.delivery_event_id) and event.native_refs == (frame.provenance_ref,)
            and event.admission_tick == event.payload.active_tick == frame.active_tick
            and event.source_sequence == event.payload.snapshot_id
            and event.source_timestamp is None
            and VisualFieldTransducer().transduce(event.payload, frame_id=frame.frame_id) == frame
        )


@dataclass(frozen=True)
class RetainedEnergySourcePair:
    """One bounded composition of two independently configured sealed read views."""

    left: HistoricalEnergySource
    right: HistoricalEnergySource

    def __post_init__(self) -> None:
        if any(type(view) is not HistoricalEnergySource or view.retained is None
               for view in (self.left, self.right)):
            raise TypeError("two sealed historical read views required")
        if (self.left.source_id == self.right.source_id
                or self.left.retained.isolated_root == self.right.retained.isolated_root
                or self.left.retained.seal == self.right.retained.seal):
            raise ValueError("distinct retained custody required")

    @property
    def bindings(self) -> tuple[tuple[int, str], tuple[int, str]]:
        return ((self.left.source_id, self.left.retained.seal),
                (self.right.source_id, self.right.retained.seal))

    def resolve_observation(self, source_id: int, observation_id: str) -> EnergyObservation | None:
        view = self.left if source_id == self.left.source_id else self.right
        return view.resolve_observation(source_id, observation_id)


@dataclass(frozen=True)
class ExpectedEnergyConsequence:
    relation: RecoveredEnergyRelation
    qualification_ref: str
    expected_delta: float
    provenance: Literal["inferred"] = field(default="inferred", init=False)

    @property
    def expected_post_energy(self) -> float:
        return self.relation.recovered_post.values[0]


@dataclass(frozen=True)
class EnergyProjection:
    """Inferred assessment data. Assessment admission remains with its owner."""

    target: StagedEnergyTarget
    alternatives: tuple[ExpectedEnergyConsequence, ...]
    task: str = field(default=TASK, init=False)
    coordinate: Literal[1] = field(default=ENERGY_COORDINATE, init=False)
    units: Literal["normalized_energy"] = field(default="normalized_energy", init=False)
    interpretation: str = field(default=RELATION_TYPE, init=False)
    required_context_roles: tuple[str, ...] = field(default=CONTEXT_ROLES, init=False)

    @property
    def pre_energy(self) -> float:
        return self.target.pre.frames[0].values[self.coordinate]

    @property
    def disposition(self) -> Literal["unavailable", "unique", "unresolved_conflict"]:
        values = {item.expected_post_energy for item in self.alternatives}
        if not values:
            return "unavailable"
        return "unique" if len(values) == 1 else "unresolved_conflict"

    @property
    def expected_delta(self) -> float | None:
        if self.disposition == "unique":
            return self.alternatives[0].expected_delta
        return None


def project_expected_energy(
    store: AKBSMCRUD, target: StagedEnergyTarget,
    *, source: HistoricalEnergySource | RetainedEnergySourcePair | None = None,
) -> EnergyProjection:
    """Recover and qualify alternatives from the independent native read view."""
    if type(source) is RetainedEnergySourcePair:
        return _project_expected_energy(store, target, source.resolve_observation, _qualify_historical,
                                        source_bindings=source.bindings)
    if type(source) is HistoricalEnergySource:
        return _project_expected_energy(store, target, source.resolve_observation, _qualify_historical)
    return EnergyProjection(target, ())


def _project_expected_energy(
    store: AKBSMCRUD, target: StagedEnergyTarget,
    resolve: Callable[[int, str], EnergyObservation | None],
    qualify: Callable[[StagedEnergyTarget, RecoveredEnergyRelation, tuple[EnergyObservation, ...]], str | None],
    *, source_bindings: tuple[tuple[int, str], ...] = (),
) -> EnergyProjection:
    """Shared RND-067 recovery and projection, including the original technical witness."""
    source = target.source_pattern_id
    try:
        expected_source = {"type": SOURCE_NODE_TYPE, "nfp": target.source_payload()}
        if canonical_json(store.read_nfp(source)) != canonical_json(expected_source):
            return EnergyProjection(target, ())
        adapter = AKBSMAdapter(store.edge_file)
        if adapter.warnings:
            return EnergyProjection(target, ())
        retained = store.find_edges(from_id=source, edge_type=RELATION_TYPE)
        related = [item for item in adapter.get_related_patterns(source) if item.relation_type == RELATION_TYPE]
        if (len(related) != len(retained)
                or {item.source_edge_id for item in related} != retained.keys()
                or any(item.pattern_id != retained[item.source_edge_id].get("to") for item in related)):
            return EnergyProjection(target, ())
    except (AKBSMError, OSError, ValueError, TypeError, AttributeError, KeyError):
        return EnergyProjection(target, ())

    pre_energy = target.pre.frames[0].values[ENERGY_COORDINATE]
    alternatives = []
    for edge_id, edge in retained.items():
        relation = _recover_post(store, target, source, edge_id, edge)
        if relation is None or relation.source_bindings != source_bindings:
            continue
        observations = _verify_lineage(resolve, relation)
        if observations is None:
            continue
        if not _matches_energy_rule(target, relation, observations):
            continue
        approval = qualify(target, relation, observations)
        if type(approval) is str and approval.strip():
            delta = relation.recovered_post.values[0] - pre_energy
            alternatives.append(ExpectedEnergyConsequence(relation, approval, delta))
    return EnergyProjection(target, tuple(alternatives))


def _recover_post(
    store: AKBSMCRUD, target: StagedEnergyTarget, source: str,
    edge_id: str, edge: dict[str, object],
) -> RecoveredEnergyRelation | None:
    status, source_id, post_id = edge.get("status"), edge.get("source"), edge.get("to")
    if (type(status) is not int or status != 1 or type(source_id) is not int or source_id < 1
            or type(post_id) is not str or not re.fullmatch(r"[A-Za-z0-9_-]+", post_id)):
        return None
    try:
        row = store.read_nfp(post_id)
        payload = row["nfp"]
        if type(payload) is not list:
            return None
        values, refs = payload[:2]
        bindings = ()
        if len(payload) == 3:
            qualification = payload[2]
            if (type(qualification) is not dict or set(qualification) != {"rule", "sources"}
                    or qualification["rule"] != HISTORICAL_QUALIFICATION):
                return None
            raw_bindings = qualification["sources"]
            if (type(raw_bindings) is not list or len(raw_bindings) != 2
                    or any(type(binding) is not list or len(binding) != 2
                           or type(binding[0]) is not int or binding[0] < 1
                           or type(binding[1]) is not str or not re.fullmatch(r"[0-9a-f]{64}", binding[1])
                           for binding in raw_bindings)
                    or raw_bindings[0][0] != source_id):
                return None
            bindings = tuple(tuple(binding) for binding in raw_bindings)
        elif len(payload) != 2:
            return None
        if (row["type"] != POST_NODE_TYPE or type(values) is not list or len(values) != 1
                or type(values[0]) not in (int, float)
                or type(refs) is not list
                or any(type(ref) is not list or len(ref) != 2 or type(ref[0]) is not str
                       or not ref[0] or type(ref[1]) is not str
                       or not re.fullmatch(r"[0-9a-f]{64}", ref[1]) for ref in refs)
                or len({tuple(ref) for ref in refs}) != 2
                or len({ref[0] for ref in refs}) != 2
                or (bindings and len(refs) != 2)):
            return None
        frame = NFPFrame(post_id, PatternModality.INTERNAL, PatternOrigin.INTERNAL_STATE,
                         PatternTopology((1,)), tuple(values), target.pre.end_tick)
        recovered = NFPReactivation.reactivate_frame(
            frame, new_frame_id=f"energy-reactivation:{edge_id}:{post_id}", active_tick=target.pre.end_tick,
        )
        return RecoveredEnergyRelation(edge_id, source, source_id, status, recovered,
                                       tuple(tuple(ref) for ref in refs), bindings)
    except (AKBSMError, OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def _verify_lineage(
    resolve: Callable[[int, str], EnergyObservation | None], relation: RecoveredEnergyRelation,
) -> tuple[EnergyObservation, ...] | None:
    observations = []
    refs = tuple(dict.fromkeys(relation.observation_refs))
    source_ids = tuple(binding[0] for binding in relation.source_bindings) or (relation.source_id,) * len(refs)
    for source_id, (observation_id, digest) in zip(source_ids, refs):
        item = resolve(source_id, observation_id)
        if (type(item) is not EnergyObservation or type(item.source_id) is not int
                or item.source_id != source_id or type(item.action) is not SerializedNFPActionV1
                or not _full_observation(item.before)
                or not _full_observation(item.after) or item.reference != (observation_id, digest)
                or item.after.active_tick != item.before.active_tick + 1):
            return None
        observations.append(item)
    return tuple(observations)


def _matches_energy_rule(
    target: StagedEnergyTarget, relation: RecoveredEnergyRelation, observations: tuple[EnergyObservation, ...],
) -> bool:
    """Two exact Full PRE/action matches must each observe the recovered POST ENERGY."""
    return all(_matches_energy_scope(item, target.pre.frames[0], target.action)
               and item.after.values[ENERGY_COORDINATE] == relation.recovered_post.values[0]
               for item in observations)


def _matches_energy_scope(item: EnergyObservation, pre: NFPFrame, action: SerializedNFPActionV1) -> bool:
    return item.before.values == pre.values and item.action == action


def _qualify_historical(
    target: StagedEnergyTarget, relation: RecoveredEnergyRelation, observations: tuple[EnergyObservation, ...],
) -> str | None:
    # Native snapshot numbers are local to a session. Renewed frame IDs do
    # not change either the scope of a snapshot or the original occurrence.
    return HISTORICAL_QUALIFICATION if _distinct_historical_observations(*observations) else None


def _distinct_historical_observations(first: EnergyObservation, second: EnergyObservation) -> bool:
    left, right = first.historical, second.historical
    if left is None or right is None:
        return False
    if left.execution_occurrence_id == right.execution_occurrence_id:
        return False
    for a, b in zip(left.sensor_events, right.sensor_events):
        if (a.delivery_event_id == b.delivery_event_id or
                (a.session_id, a.source_id, a.stream_id, a.source_sequence) ==
                (b.session_id, b.source_id, b.stream_id, b.source_sequence)):
            return False
    return True
