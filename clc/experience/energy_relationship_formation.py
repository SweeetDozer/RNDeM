"""Derive one exact-context ENERGY relationship from two retained native facts."""
from dataclasses import dataclass

from clc.experience.qualified_energy_projection import (
    ENERGY_COORDINATE, HISTORICAL_QUALIFICATION, RetainedEnergySourcePair, StagedEnergyTarget,
    _distinct_historical_observations, _matches_energy_scope,
)


class EnergyFormationRefused(ValueError):
    """The resolved evidence does not support formation."""


@dataclass(frozen=True)
class EnergyRelationshipProposal:
    target: StagedEnergyTarget
    post_energy: float
    observation_refs: tuple[tuple[str, str], tuple[str, str]]
    source_bindings: tuple[tuple[int, str], tuple[int, str]]
    qualification: str

    def post_payload(self) -> list:
        return [[self.post_energy], [list(ref) for ref in self.observation_refs],
                {"rule": self.qualification, "sources": [list(binding) for binding in self.source_bindings]}]


def form_energy_relationship(
    sources: RetainedEnergySourcePair, left_occurrence: str, right_occurrence: str,
) -> EnergyRelationshipProposal:
    """Resolve the selected occurrences and derive content without a comparison record."""
    if type(sources) is not RetainedEnergySourcePair:
        raise TypeError("independently configured retained sources required")
    if left_occurrence == right_occurrence:
        raise EnergyFormationRefused("insufficient distinct observations")
    left = sources.resolve_observation(sources.left.source_id, left_occurrence)
    right = sources.resolve_observation(sources.right.source_id, right_occurrence)
    if left is None or right is None:
        raise EnergyFormationRefused("retained observation unavailable")
    if not _distinct_historical_observations(left, right):
        raise EnergyFormationRefused("insufficient distinct observations")
    if not _matches_energy_scope(right, left.before, left.action):
        raise EnergyFormationRefused("incompatible exact PRE or action")
    post = left.after.values[ENERGY_COORDINATE]
    if post != right.after.values[ENERGY_COORDINATE]:
        raise EnergyFormationRefused("contradictory observed POST ENERGY")

    # Preserve an original PRE binding in a diagnostic target with no live certificate.
    original = left.historical
    target = StagedEnergyTarget(
        f"historical-diagnostic:{original.session_id}", original.sensor_event_ids[0],
        original.transition.before_sensory_window, original.action_frame_id, left.action,
    )
    return EnergyRelationshipProposal(target, post, (left.reference, right.reference),
                                      sources.bindings, HISTORICAL_QUALIFICATION)
