"""Read-only projection of one recovered ENERGY coordinate for staged P0.

The owner supplies a stable read view of one AKBSM store, the exact staged
target and a qualification provider under serialized composition. A target is
a description of a stage; only the existing preparation can validate a live
certificate. Results carry evidence for review and issue no permissions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import re
from typing import Literal, Protocol, TYPE_CHECKING

from Memory.AKBSM.AKBSM_CRUD import AKBSMCRUD, AKBSMError
from clc.experience.expsm_representation import (
    SerializedNFPActionV1, SerializedNFPContextV1, canonical_json,
)
from clc.homeostasis.experimental_body_energy import CRITERION
from clc.patterns import NFPFrame, NFPWindow, PatternModality, PatternOrigin, PatternTopology
from clc.patterns.reactivation import NFPReactivation
from clc.storage_models.akbsm_adapter import AKBSMAdapter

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

    @property
    def reference(self) -> tuple[str, str]:
        content = canonical_json(asdict(self))
        return self.after.frame_id, sha256(content.encode()).hexdigest()


@dataclass(frozen=True)
class RecoveredEnergyRelation:
    edge_id: str
    source_pattern_id: str
    source_id: int
    retained_status: int
    recovered_post: NFPFrame
    observation_refs: tuple[tuple[str, str], ...]


class EnergySourceQualification(Protocol):
    """Resolve original evidence, then apply a supplied policy to the verified binding."""

    def resolve_observation(self, source_id: int, observation_id: str) -> EnergyObservation | None:
        """Return original content from the approved source, or None if unavailable."""
        ...

    def qualify(
        self, target: StagedEnergyTarget, relation: RecoveredEnergyRelation,
        observations: tuple[EnergyObservation, ...],
    ) -> str | None:
        """Return the policy's qualification reference, or None to withhold."""
        ...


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
    *, qualification: EnergySourceQualification | None = None,
) -> EnergyProjection:
    """Recover all direct alternatives for one canonical source under the supplied policy."""
    if qualification is None:
        return EnergyProjection(target, ())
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
        if relation is None:
            continue
        observations = _verify_lineage(qualification, target, relation)
        if observations is None:
            continue
        approval = qualification.qualify(target, relation, observations)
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
        values, refs = row["nfp"]
        if (row["type"] != POST_NODE_TYPE or type(values) is not list or len(values) != 1
                or type(values[0]) not in (int, float)
                or type(refs) is not list or len(refs) != 2
                or any(type(ref) is not list or len(ref) != 2 or type(ref[0]) is not str
                       or not ref[0] or type(ref[1]) is not str
                       or not re.fullmatch(r"[0-9a-f]{64}", ref[1]) for ref in refs)
                or refs[0][0] == refs[1][0]):
            return None
        frame = NFPFrame(post_id, PatternModality.INTERNAL, PatternOrigin.INTERNAL_STATE,
                         PatternTopology((1,)), tuple(values), target.pre.end_tick)
        recovered = NFPReactivation.reactivate_frame(
            frame, new_frame_id=f"energy-reactivation:{edge_id}:{post_id}", active_tick=target.pre.end_tick,
        )
        return RecoveredEnergyRelation(edge_id, source, source_id, status, recovered,
                                       tuple(tuple(ref) for ref in refs))
    except (AKBSMError, OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def _verify_lineage(
    provider: EnergySourceQualification, target: StagedEnergyTarget, relation: RecoveredEnergyRelation,
) -> tuple[EnergyObservation, ...] | None:
    observations = []
    for observation_id, digest in relation.observation_refs:
        item = provider.resolve_observation(relation.source_id, observation_id)
        if (type(item) is not EnergyObservation or type(item.source_id) is not int
                or item.source_id != relation.source_id or type(item.action) is not SerializedNFPActionV1
                or item.action != target.action or not _full_observation(item.before)
                or not _full_observation(item.after) or item.reference != (observation_id, digest)
                or item.after.active_tick != item.before.active_tick + 1
                or item.before.values != target.pre.frames[0].values
                or item.after.values[ENERGY_COORDINATE] != relation.recovered_post.values[0]):
            return None
        observations.append(item)
    left, right = observations
    if (left.before.frame_id == right.before.frame_id
            or left.before.provenance_ref == right.before.provenance_ref
            or left.after.provenance_ref == right.after.provenance_ref):
        return None
    return tuple(observations)
