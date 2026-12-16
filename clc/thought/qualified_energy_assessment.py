"""One exact-PRE ENERGY comparison. All candidate decisions are diagnostic."""

from dataclasses import dataclass, field
from math import isfinite
from typing import Callable, Literal

from Memory.AKBSM.AKBSM_CRUD import AKBSMCRUD, AKBSMError
from clc.experience.expsm_representation import SerializedNFPActionV1
from clc.experience.qualified_energy_projection import (
    ENERGY_COORDINATE, RELATION_TYPE, EnergyObservation, EnergyProjection,
    ExpectedEnergyConsequence, HistoricalEnergySource, RecoveredEnergyRelation,
    RetainedEnergySourcePair, StagedEnergyTarget, _project_expected_energy, project_expected_energy,
)
from clc.expsm.expsm_activation_module import MAX_ACTIVATIONS_PER_TICK, MIN_MATCH_SCORE
from clc.homeostasis.experimental_body_energy import CRITERION, THRESHOLD

SELECTION_THRESHOLD = 0.35


@dataclass(frozen=True)
class DiagnosticCandidate:
    identity: str
    action: SerializedNFPActionV1
    baseline: float | None
    fixed_post_energy: float | None = None


@dataclass(frozen=True)
class SyntheticEnergySource:
    """Trusted fixture composition of the RND-067 observation and qualification ports."""

    resolve: Callable[[int, str], EnergyObservation | None]
    qualify: Callable[[StagedEnergyTarget, RecoveredEnergyRelation, tuple[EnergyObservation, ...]], str | None]


@dataclass(frozen=True)
class RelationshipInput:
    identity: str
    target: StagedEnergyTarget
    store: AKBSMCRUD
    source: HistoricalEnergySource | RetainedEnergySourcePair | SyntheticEnergySource | None


@dataclass(frozen=True)
class EvidenceAssessment:
    input_id: str
    domain: Literal["historical", "synthetic", "unbound"]
    applicable: bool
    projection: EnergyProjection
    unqualified_edges: tuple[str, ...]
    graph_unavailable: bool


@dataclass(frozen=True)
class CandidateAssessment:
    candidate: DiagnosticCandidate
    post_energy: float | None
    eligible: bool | None
    attainment: float | None
    score: float | None


@dataclass(frozen=True)
class AlternativeAssessment:
    signed_delta: float
    expected_post_energy: float
    alternatives: tuple[tuple[str, ExpectedEnergyConsequence], ...]
    candidates: tuple[CandidateAssessment, ...]
    stable_ranking: tuple[str, ...]
    weak_ranking: tuple[tuple[str, ...], ...]
    top_candidates: tuple[str, ...]
    selected: str | None
    selection: Literal["selected", "no_selection", "insufficient_basis"]


@dataclass(frozen=True)
class EnergyObservationDescriptor:
    """Same exact PRE and action at T+1. Read ENERGY or test ENERGY >= cutoff."""

    identity: str
    cutoff: float | None = None


@dataclass(frozen=True)
class ObservationPrediction:
    descriptor: EnergyObservationDescriptor
    readings: tuple[tuple[float, float, float | bool], ...]  # (POST ENERGY, signed delta, reading)
    separates_task_outcomes: bool | None
    availability: Literal["UNKNOWN"] = field(default="UNKNOWN", init=False)
    execution_eligibility: Literal["UNKNOWN"] = field(default="UNKNOWN", init=False)


@dataclass(frozen=True)
class InformationRequirement:
    task_id: str
    criterion: str
    target: StagedEnergyTarget
    coordinate: int
    outcomes: tuple[AlternativeAssessment, ...]
    missing_distinction: str
    observation: ObservationPrediction
    native_authority: Literal[False] = field(default=False, init=False)


@dataclass(frozen=True)
class EnergyAlternativeAssessment:
    task_id: str
    criterion: str
    target: StagedEnergyTarget
    pressure: float | None
    candidates: tuple[DiagnosticCandidate, ...]
    evidence: tuple[EvidenceAssessment, ...]
    knowledge: Literal["missing", "unqualified", "single", "equivalent", "conflicting"]
    task_assessment: Literal["insufficient_basis", "invariant", "material_uncertainty"]
    evaluated_winner_invariant: bool | None
    alternative_class_complete: bool
    limitations: tuple[str, ...]
    outcomes: tuple[AlternativeAssessment, ...]
    information_requirement: InformationRequirement | None
    observations: tuple[ObservationPrediction, ...]
    native_authority: Literal[False] = field(default=False, init=False)


def _in_range(value: float | None, maximum: float = 1.0) -> bool:
    return type(value) in (int, float) and 0.0 <= value <= maximum and isfinite(value)


def _inspect_relationship(binding: RelationshipInput, target: StagedEnergyTarget) -> EvidenceAssessment:
    source = binding.source
    if type(source) is SyntheticEnergySource:
        projection = _project_expected_energy(binding.store, binding.target, source.resolve, source.qualify)
        domain = "synthetic"
    else:
        projection = project_expected_energy(binding.store, binding.target, source=source)
        domain = "unbound" if source is None else "historical"
    try:
        edges = binding.store.find_edges(from_id=binding.target.source_pattern_id, edge_type=RELATION_TYPE)
        unqualified = tuple(sorted(edges.keys() - {item.relation.edge_id for item in projection.alternatives}))
        unavailable = False
    except (AKBSMError, OSError, ValueError, TypeError, AttributeError, KeyError):
        unqualified = ()
        unavailable = True
    applicable = binding.target.source_payload() == target.source_payload()
    return EvidenceAssessment(binding.identity, domain, applicable, projection, unqualified, unavailable)


def _score_alternative(
    candidates: tuple[DiagnosticCandidate, ...], target: StagedEnergyTarget, pressure: float | None,
    alternatives: list[tuple[str, ExpectedEnergyConsequence]], bounds_available: bool,
) -> AlternativeAssessment:
    first = alternatives[0][1]
    rows = []
    for candidate in candidates:
        post = first.expected_post_energy if candidate.identity == target.action_id else candidate.fixed_post_energy
        baseline = candidate.baseline
        eligible = baseline >= MIN_MATCH_SCORE if _in_range(baseline) else None
        attainment = score = None
        if bounds_available and eligible:
            attainment = max(0.0, min(1.0, 1.0 - max(0.0, THRESHOLD - post) / THRESHOLD))
            score = baseline + (pressure * attainment) * (1.0 - baseline)
        rows.append(CandidateAssessment(candidate, post, eligible, attainment, score))

    ranked = sorted((row for row in rows if row.score is not None), key=lambda row: row.score, reverse=True)
    weak = []
    previous = None
    for row in ranked:
        if row.score != previous:
            weak.append([])
        weak[-1].append(row.candidate.identity)
        previous = row.score
    stable = tuple(row.candidate.identity for row in ranked)
    top = stable[:MAX_ACTIVATIONS_PER_TICK]
    selected = None
    selection = "insufficient_basis"
    if len(ranked) >= 2:
        selected = top[0] if ranked[0].score >= SELECTION_THRESHOLD else None
        selection = "selected" if selected is not None else "no_selection"
    return AlternativeAssessment(first.expected_delta, first.expected_post_energy, tuple(alternatives),
                                 tuple(rows), stable, tuple(tuple(group) for group in weak), top, selected, selection)


def _predict(
    descriptor: EnergyObservationDescriptor, outcomes: tuple[AlternativeAssessment, ...],
) -> ObservationPrediction:
    readings = []
    winners_by_reading = {}
    for outcome in outcomes:
        post = outcome.expected_post_energy
        reading = post if descriptor.cutoff is None else post >= descriptor.cutoff
        readings.append((post, outcome.signed_delta, reading))
        winners_by_reading.setdefault(reading, set()).add(outcome.selected)
    separates = None
    if outcomes and outcomes[0].selection != "insufficient_basis":
        separates = (len({outcome.selected for outcome in outcomes}) > 1
                     and all(len(winners) == 1 for winners in winners_by_reading.values()))
    return ObservationPrediction(descriptor, tuple(readings), separates)


def assess_qualified_energy_alternatives(
    *, task_id: str, criterion: str, target: StagedEnergyTarget, pressure: float | None,
    candidates: tuple[DiagnosticCandidate, ...], relationships: tuple[RelationshipInput, ...],
    alternative_class_complete: bool = False, observations: tuple[EnergyObservationDescriptor, ...] = (),
) -> EnergyAlternativeAssessment:
    """Project scoped relationships and compare the selected identity for each ENERGY alternative.

    The composing diagnostic caller owns the exact target, the fixed numerical
    inputs and the declared coverage of its alternative class. Historical
    evidence must pass production projection. Synthetic evidence uses the
    RND-067 witness ports and remains marked synthetic in the result.
    """
    if type(task_id) is not str or not task_id.strip() or criterion != CRITERION:
        raise ValueError("declare a task and the supported ENERGY criterion")
    if type(target) is not StagedEnergyTarget or type(alternative_class_complete) is not bool:
        raise TypeError("an exact diagnostic target and explicit coverage are required")
    if any(type(items) is not tuple for items in (candidates, relationships, observations)):
        raise TypeError("diagnostic candidate, relationship and observation inputs must be finite tuples")
    if (any(type(item) is not DiagnosticCandidate or type(item.identity) is not str
            or not item.identity.strip() or type(item.action) is not SerializedNFPActionV1
            for item in candidates)
            or len({item.identity for item in candidates}) != len(candidates)
            or len({item.action for item in candidates}) != len(candidates)):
        raise ValueError("distinct diagnostic candidate identities and serialized actions required")
    subject = next((item for item in candidates if item.identity == target.action_id), None)
    if subject is None or subject.action != target.action or subject.fixed_post_energy is not None:
        raise ValueError("one exact uncertain candidate with no fixed endpoint required")
    if (any(type(item) is not RelationshipInput or type(item.target) is not StagedEnergyTarget
            or type(item.store) is not AKBSMCRUD or type(item.identity) is not str or not item.identity.strip()
            or type(item.source) not in (HistoricalEnergySource, RetainedEnergySourcePair, SyntheticEnergySource, type(None))
            for item in relationships)
            or len({item.identity for item in relationships}) != len(relationships)):
        raise ValueError("distinct, scoped relationship read views required")
    if any(type(item) is not EnergyObservationDescriptor or type(item.identity) is not str or not item.identity.strip()
           or (item.cutoff is not None and not _in_range(item.cutoff)) for item in observations):
        raise ValueError("observation requires a name and an optional normalized ENERGY cutoff")

    evidence = tuple(_inspect_relationship(binding, target) for binding in relationships)
    applicable = tuple(item for item in evidence if item.applicable)
    groups = {}
    seen = set()
    for item in applicable:
        for alternative in item.projection.alternatives:
            # The binding ID identifies the read view, not an additional occurrence.
            identity = (item.domain, alternative)
            if identity not in seen:
                seen.add(identity)
                groups.setdefault(alternative.expected_post_energy, []).append((item.input_id, alternative))

    # Different independent source views can qualify edges in the same graph.
    # An edge rejected by one view remains usable if another view qualifies it.
    qualified_edges = set()
    unresolved_edges = set()
    for binding, item in zip(relationships, evidence):
        if item.applicable:
            graph = (binding.store.db_dir.resolve(), binding.store.edge_file.resolve())
            qualified_edges.update((graph, alt.relation.edge_id) for alt in item.projection.alternatives)
            unresolved_edges.update((graph, edge) for edge in item.unqualified_edges)
    unqualified = bool(unresolved_edges - qualified_edges)
    unavailable = any(item.graph_unavailable for item in applicable)
    if not groups:
        knowledge = "unqualified" if unqualified else "missing"
    elif len(groups) > 1:
        knowledge = "conflicting"
    else:
        knowledge = "equivalent" if len(next(iter(groups.values()))) > 1 else "single"

    complete = alternative_class_complete and bool(groups) and not unqualified and not unavailable
    limitations = []
    if not complete:
        limitations.append("alternative_class_incomplete")
    if not groups:
        limitations.append("no_applicable_qualified_consequence")
    if unavailable:
        limitations.append("retained_graph_unavailable")
    if unqualified:
        limitations.append("unqualified_applicable_relationships")
    bounds_available = (_in_range(pressure, 0.8) and _in_range(target.pre.frames[0].values[ENERGY_COORDINATE])
                        and all(_in_range(item.baseline) for item in candidates)
                        and all(_in_range(item.fixed_post_energy) for item in candidates
                                if item.identity != target.action_id and item.baseline >= MIN_MATCH_SCORE)
                        and all(_in_range(post) for post in groups))
    if not bounds_available:
        limitations.append("essential_score_bounds_unavailable")
    if sum(_in_range(item.baseline) and item.baseline >= MIN_MATCH_SCORE for item in candidates) < 2:
        limitations.append("fewer_than_two_known_eligible_candidates")

    outcomes = tuple(_score_alternative(candidates, target, pressure, group, bounds_available)
                     for group in groups.values())
    predictions = tuple(_predict(descriptor, outcomes) for descriptor in observations)
    invariant = None
    if outcomes and outcomes[0].selection != "insufficient_basis":
        invariant = len({item.selected for item in outcomes}) == 1
    task = "insufficient_basis"
    requirement = None
    if invariant is False:
        task = "material_uncertainty"
        requirement = InformationRequirement(
            task_id, criterion, target, ENERGY_COORDINATE, outcomes,
            "Distinguish the applicable T+1 signed ENERGY alternatives that select different candidates.",
            _predict(EnergyObservationDescriptor("exact_t_plus_1_energy"), outcomes),
        )
    elif complete and invariant:
        task = "invariant"
    return EnergyAlternativeAssessment(task_id, criterion, target, pressure, candidates, evidence, knowledge, task,
                                       invariant, complete, tuple(limitations), outcomes, requirement, predictions)
