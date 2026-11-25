"""Opt-in RND-040 energy criterion; no native need or motor authority.

The threshold is developer-defined, not a discovered physiological target.
Only the accepted one-frame Full sensory representation is supported. Source
binding is trusted serialized composition, not an authenticated NeedReceipt.
"""
from dataclasses import dataclass

from clc.patterns import NFPFrame, NFPWindow, PatternModality, PatternOrigin, PatternTopology


CRITERION = "experimental.body.normalized_energy.lt_0_75.v1"
THRESHOLD = 0.75
PRESSURE_NAME = "experimental_body_energy_deficit_pressure"


@dataclass(frozen=True)
class BodyEnergySignal:
    source: NFPFrame
    deficit: NFPFrame

    def __post_init__(self) -> None:
        source, deficit = self.source, self.deficit
        if not isinstance(source, NFPFrame) or not isinstance(deficit, NFPFrame):
            raise TypeError("actual NFP frames required")
        if (source.origin is not PatternOrigin.EXTERNAL_SENSORY
                or source.modality is not PatternModality.VISUAL
                or source.topology.shape != (1, 3)):
            raise ValueError("accepted Full sensory frame required")
        expected = max(0.0, THRESHOLD - source.values[1])
        if (expected <= 0.0 or deficit.values != (expected,)
                or deficit.origin is not PatternOrigin.INTERNAL_STATE
                or deficit.modality is not PatternModality.INTERNAL
                or deficit.topology.shape != (1,)
                or deficit.active_tick != source.active_tick
                or deficit.provenance_ref != source.frame_id):
            raise ValueError("invalid body criterion signal")


def assess_body_energy(observation: NFPWindow, tick: int) -> BodyEnergySignal | None:
    """Evaluate current PRE only; None means no experimental deficit pressure."""
    if not isinstance(observation, NFPWindow) or len(observation.frames) != 1:
        raise ValueError("one current sensory frame required")
    source = observation.frames[0]
    if (source.active_tick != tick or source.origin is not PatternOrigin.EXTERNAL_SENSORY
            or source.modality is not PatternModality.VISUAL
            or source.topology.shape != (1, 3)):
        raise ValueError("current accepted Full observation required")
    deficit = max(0.0, THRESHOLD - source.values[1])
    if deficit == 0.0:
        return None
    return BodyEnergySignal(source, NFPFrame(
        frame_id=f"{source.frame_id}:body-energy-deficit-v1",
        modality=PatternModality.INTERNAL, origin=PatternOrigin.INTERNAL_STATE,
        topology=PatternTopology((1,)), values=(deficit,), active_tick=tick,
        provenance_ref=source.frame_id,
    ))
