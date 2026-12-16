"""RND-067 bounded AKBSM witness using admitted synthetic external observations."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from Memory.AKBSM.AKBSM_CRUD import AKBSMCRUD
from clc.action.decision_selector import DecisionSelector
from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionCoordinator
from clc.context.causal_transition import RecentCausalTransition, validate_external_sensory_window
from clc.context.context_memory import ContextMemory
from clc.context.context_memory_manager import ContextMemoryManager
from clc.context.context_ops_pool import ContextOpsPool
from clc.context.short_memory import ShortMemory
from clc.core.ids import IdGenerator
from clc.core.pattern_registry import PatternRegistry
from clc.experience.evidence import ExperienceEvidenceFactory
from clc.experience.expsm_native_create import NFPExpSMCreationRequestValidator
from clc.experience.expsm_representation import SerializedNFPActionV1
from clc.experience.qualified_energy_projection import (
    CONTEXT_ROLES, ENERGY_COORDINATE, POST_NODE_TYPE, RELATION_TYPE, SOURCE_NODE_TYPE, TASK,
    EnergyObservation, StagedEnergyTarget, _project_expected_energy, project_expected_energy,
)
from clc.expsm.expsm_activation_module import ExpSMActivationModule
from clc.expsm.nfp_operational_retrieval import NFPExpSMRetriever, NFPExpSMRetrievalConfig
from clc.patterns import NFPWindow, PatternOrigin
from clc.runtime.native_bounded_delivery import NativeDeliverySession
from clc.runtime.native_heart_session import NativeHeartComponents
from clc.storage_models.akbsm_adapter import AKBSMAdapter
from clc.system.mode_action_guard import ModeActionGuard
from clc.system.system_state import SystemState
from clc.transduction import VisualFieldSnapshot, VisualFieldTransducer


SOURCE_ID = 67
POLICY_REF = "rnd-067/synthetic-external-energy-v1"
PRE_VALUES = (.25, .5, .125)
ACTION = SerializedNFPActionV1("action", (2,), (1., 0.))


def observe(frame_id, tick, snapshot_id, values):
    snapshot = VisualFieldSnapshot((1, 3), values, tick, snapshot_id)
    return VisualFieldTransducer().transduce(snapshot, frame_id=frame_id)


class InertSensor:
    current_tick = 20

    def snapshot(self):
        return VisualFieldSnapshot((1, 3), PRE_VALUES, self.current_tick, 80)

    def apply_actuator_signal(self, signal):
        raise AssertionError("fixture cannot execute an action")

    def advance_idle(self, *, expected_tick):
        raise AssertionError("fixture cannot advance time")


class ResearchQualification:
    """Fixture's admission and qualification policy for one synthetic input stream."""

    def __init__(self, target):
        self.target = target
        self.resolved = {}
        self.admitted_refs = set()
        self.qualified_edges = {}

    def admit(self, item):
        before, after = item.before, item.after
        if (item.source_id != SOURCE_ID or item.action != ACTION
                or before.values != PRE_VALUES or after.active_tick != before.active_tick + 1
                or before.origin is not PatternOrigin.EXTERNAL_SENSORY
                or after.origin is not PatternOrigin.EXTERNAL_SENSORY
                or before.topology.shape != (1, 3) or after.topology.shape != (1, 3)
                or before.provenance_ref is None or after.provenance_ref is None
                or after.frame_id in self.resolved):
            raise ValueError("invalid synthetic observation")
        self.resolved[after.frame_id] = item
        self.admitted_refs.add(item.reference)

    def resolve_observation(self, source_id, observation_id):
        if source_id == SOURCE_ID:
            return self.resolved.get(observation_id)
        return None

    def qualify(self, target, relation, observations):
        left, right = observations
        if (left.before.frame_id == right.before.frame_id
                or left.before.provenance_ref == right.before.provenance_ref
                or left.after.provenance_ref == right.after.provenance_ref):
            return None
        binding = (relation.source_pattern_id, relation.recovered_post.provenance_ref,
                   relation.observation_refs)
        refs = tuple(item.reference for item in observations)
        if (target == self.target and relation.source_id == SOURCE_ID
                and relation.retained_status == 1 and refs == relation.observation_refs
                and set(refs) <= self.admitted_refs
                and self.qualified_edges.get(relation.edge_id) == binding):
            return POLICY_REF
        return None


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="rnd067-graph-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        registry = PatternRegistry(self.root / "manifest.json")
        ids = IdGenerator()
        manager = ContextMemoryManager(ContextMemory(ids, registry), ContextOpsPool())
        unused_store = self.root / "unused-expsm.json"
        components = NativeHeartComponents(
            InertSensor(), manager, NFPExpSMRetriever(unused_store), NFPExpSMRetrievalConfig(1.),
            ExpSMActivationModule(ids, registry, unused_store), DecisionSelector(ids),
            NFPRememberedActionExecutionCoordinator(ids, ModeActionGuard(registry)),
            ShortMemory(2, 4), SystemState(mode="active"),
        )
        self.stage = NativeDeliverySession(
            components, max_ticks=2, initial_tick=20, fulfillment_staging=True,
        )
        pre = self.stage.stage_fulfillment_observation()
        event, = (item.event for item in self.stage.delivery.journal if item.stage == "native_admitted")
        # The research descriptor specifies the same native action in both cases.
        # This fixture has no live TrustedEpistemicPreparation or acquisition owner.
        self.target = StagedEnergyTarget(
            self.stage.staged_request_provenance(), event.delivery_event_id, pre, "candidate-2", ACTION,
        )

    def graph(self, name, scope=None):
        scope = self.target if scope is None else scope
        root = self.root / name
        store = AKBSMCRUD(root / "DB", root / "AKBSM_ne.json")
        store.create_nfp(scope.source_payload(), SOURCE_NODE_TYPE, scope.source_pattern_id)
        return store, ResearchQualification(self.target)

    def retain(self, store, policy, energy, *, edge_id="relationship", offset=0, status=1):
        """Retain a correspondence derived from two admitted synthetic observation pairs."""
        observations = []
        for index in range(offset, offset + 2):
            before = observe(f"sample-{index}-pre", 2 * index, 2 * index, PRE_VALUES)
            after = observe(f"sample-{index}-post", 2 * index + 1, 2 * index + 1,
                            (PRE_VALUES[0], energy, PRE_VALUES[2]))
            observation = EnergyObservation(SOURCE_ID, before, ACTION, after)
            policy.admit(observation)
            observations.append(observation)
        value, = {item.after.values[ENERGY_COORDINATE] for item in observations}
        refs = tuple(item.reference for item in observations)
        post_id = store.create_nfp([[value], [list(ref) for ref in refs]],
                                   POST_NODE_TYPE, f"{edge_id}-post")
        source_id, = (node for node in store.list_nfp_ids() if node.startswith("energy-"))
        store.create_edge(source_id, RELATION_TYPE, post_id, edge_id, source=SOURCE_ID, status=status)
        policy.qualified_edges[edge_id] = (source_id, post_id, refs)
        return post_id, refs

    def project(self, store, policy):
        root = store.edge_file.parent

        def files():
            return {p.relative_to(root): sha256(p.read_bytes()).hexdigest()
                    for p in root.rglob("*") if p.is_file()}

        before = files()
        result = (project_expected_energy(store, self.target) if policy is None else
                  _project_expected_energy(store, self.target, policy.resolve_observation, policy.qualify))
        self.assertEqual(files(), before)
        self.assertIs(self.stage.components.context_manager.current_external_sensory_window, self.target.pre)
        self.assertIsNone(self.stage.components.context_manager.pending_causal_transition)
        self.assertIsNone(self.stage._staged_request)
        self.assertIsNone(self.stage.fulfillment_owner)
        self.assertEqual((self.stage.heart.tick, self.stage.components.world.current_tick), (20, 20))
        self.assertEqual(self.stage.records, [])
        self.assertFalse(self.stage.components.retriever.store_path.exists())
        return result

    def assert_unavailable(self, store, policy):
        result = self.project(store, policy)
        self.assertEqual(result.disposition, "unavailable")
        self.assertIsNone(result.expected_delta)
        self.assertEqual(result.alternatives, ())

    def test_matched_recovery_changes_signed_consequence(self):
        for energy, expected in ((.625, .125), (.375, -.125)):
            with self.subTest(expected=expected):
                store, policy = self.graph(f"case-{energy}")
                post_id, refs = self.retain(store, policy, energy)
                result = self.project(store, policy)
                item, = result.alternatives
                self.assertEqual(result.disposition, "unique")
                self.assertEqual(result.target, self.target)
                self.assertEqual((result.task, result.coordinate, result.units),
                                 (TASK, 1, "normalized_energy"))
                self.assertEqual((result.required_context_roles, result.interpretation),
                                 (CONTEXT_ROLES, RELATION_TYPE))
                self.assertEqual((result.pre_energy, result.expected_delta), (.5, expected))
                self.assertEqual(item.expected_post_energy, energy)
                self.assertEqual(item.provenance, "inferred")
                self.assertEqual(item.qualification_ref, POLICY_REF)
                relation = item.relation
                self.assertEqual(relation.edge_id, "relationship")
                self.assertEqual(relation.source_pattern_id, self.target.source_pattern_id)
                self.assertEqual((relation.source_id, relation.retained_status), (SOURCE_ID, 1))
                self.assertEqual(relation.observation_refs, refs)
                self.assertEqual(relation.recovered_post.provenance_ref, post_id)
                self.assertEqual(relation.recovered_post.active_tick, self.target.pre.end_tick)
                self.assertIs(relation.recovered_post.origin, PatternOrigin.INTERNAL_REACTIVATION)
                print(json.dumps(dict(pre=result.pre_energy, post=item.expected_post_energy,
                                      delta=result.expected_delta, task=result.task,
                                      action_id=result.target.action_id,
                                      source=relation.source_pattern_id, edge=relation.edge_id,
                                      post_ref=post_id, observations=refs, policy=item.qualification_ref)))

    def test_n1_unresolvable_original_observation(self):
        store, policy = self.graph("missing-observation")
        _, refs = self.retain(store, policy, .625)
        del policy.resolved[refs[0][0]]
        self.assert_unavailable(store, policy)

    def test_n2_original_identity_and_content_must_agree(self):
        store, policy = self.graph("changed-observation")
        _, refs = self.retain(store, policy, .625)
        original = policy.resolved[refs[0][0]]
        changed = replace(original.after, values=(.30, .625, .125))
        policy.resolved[refs[0][0]] = replace(original, after=changed)
        self.assert_unavailable(store, policy)

    def test_n3_action_values_and_descriptor_identity_must_match(self):
        for wrong in (
            replace(self.target, action=SerializedNFPActionV1("action", (2,), (0., 0.))),
            replace(self.target, action_id="candidate-3"),
        ):
            with self.subTest(wrong=wrong.action_id):
                store, policy = self.graph("action-" + wrong.source_pattern_id, wrong)
                self.retain(store, policy, .625)
                self.assertTrue(AKBSMAdapter(store.edge_file).get_related_patterns(wrong.source_pattern_id))
                # Even a foreign source record presented at the expected address fails the payload check.
                store.create_nfp(wrong.source_payload(), SOURCE_NODE_TYPE, self.target.source_pattern_id)
                store.update_edge("relationship", **{"from": self.target.source_pattern_id})
                self.assert_unavailable(store, policy)

    def test_n4_equal_content_at_a_different_stage_is_inapplicable(self):
        frame = self.target.pre.frames[0]
        for field, foreign in (("stage_ref", "different-stage"), ("event_ref", "different-event"),
                               ("pre", replace(self.target.pre, window_id="different-window")),
                               ("pre", replace(self.target.pre, frames=(
                                   replace(frame, frame_id="different-frame"),))),
                               ("pre", replace(self.target.pre, frames=(
                                   replace(frame, values=(.30, .5, .125)),)))):
            with self.subTest(field=field, foreign=foreign):
                wrong = replace(self.target, **{field: foreign})
                store, policy = self.graph("context-" + wrong.source_pattern_id, wrong)
                self.retain(store, policy, .625)
                store.create_nfp(wrong.source_payload(), SOURCE_NODE_TYPE, self.target.source_pattern_id)
                store.update_edge("relationship", **{"from": self.target.source_pattern_id})
                self.assert_unavailable(store, policy)

    def test_n5_missing_context_role_is_not_imputed(self):
        store, policy = self.graph("missing-role")
        self.retain(store, policy, .625)
        scope = store.read_nfp_payload(self.target.source_pattern_id)
        scope[-2].remove("size")
        store.update_nfp(self.target.source_pattern_id, nfp=scope)
        self.assert_unavailable(store, policy)

    def test_n6_inactive_relation_is_visible_but_unusable(self):
        store, policy = self.graph("inactive")
        self.retain(store, policy, .625, status=0)
        related, = AKBSMAdapter(store.edge_file).get_related_patterns(self.target.source_pattern_id)
        self.assertEqual(related.source_edge_id, "relationship")
        status = store.read_edge(related.source_edge_id)["status"]
        self.assertEqual(status, 0)
        self.assert_unavailable(store, policy)
        print(f"inactive edge {related.source_edge_id} visible in raw adapter; retained status={status}")

    def test_n7_qualification_is_required(self):
        store, policy = self.graph("unqualified")
        self.retain(store, policy, .625)
        self.assert_unavailable(store, None)
        policy.qualified_edges.clear()
        self.assert_unavailable(store, policy)

    def test_n8_pattern_and_relationship_roles_are_required(self):
        store, policy = self.graph("unsupported")
        post_id, _ = self.retain(store, policy, .625)
        store.update_nfp(post_id, nfp_type="arbitrary_scalar")
        self.assert_unavailable(store, policy)
        store.update_nfp(post_id, nfp_type=POST_NODE_TYPE)
        store.update_edge("relationship", type="generic-correlation")
        self.assert_unavailable(store, policy)

    def test_n9_inference_does_not_enter_observation_or_experience_interfaces(self):
        store, policy = self.graph("type-boundary")
        self.retain(store, policy, .625)
        item, = self.project(store, policy).alternatives
        reactivated_window = NFPWindow("internal-recall", (item.relation.recovered_post,))
        with self.assertRaisesRegex(ValueError, "VISUAL"):
            validate_external_sensory_window(reactivated_window)
        with self.assertRaisesRegex(TypeError, "requires RecentCausalTransition"):
            ExperienceEvidenceFactory.build(item)
        self.assertNotIsInstance(item, RecentCausalTransition)
        status, reason = NFPExpSMCreationRequestValidator.validate(item)
        self.assertEqual((status.value, reason), ("unsupported_representation", "unsupported_record_kind"))
        with self.assertRaisesRegex(TypeError, "owned native preparation required"):
            StagedEnergyTarget.from_preparation(item, None, None, action_id=self.target.action_id)

    def test_n10_conflicting_alternatives_remain_distinct(self):
        store, policy = self.graph("conflict")
        _, upper = self.retain(store, policy, .625, edge_id="rise")
        _, lower = self.retain(store, policy, .375, edge_id="fall", offset=2)
        result = self.project(store, policy)
        self.assertEqual(result.disposition, "unresolved_conflict")
        self.assertIsNone(result.expected_delta)
        self.assertEqual({item.relation.edge_id: (item.expected_delta, item.relation.observation_refs)
                          for item in result.alternatives},
                         {"rise": (.125, upper), "fall": (-.125, lower)})
        self.assertTrue(all(item.provenance == "inferred" and item.qualification_ref == POLICY_REF
                            for item in result.alternatives))
        print(json.dumps(dict(
            conflict=result.disposition, combined_delta=result.expected_delta,
            alternatives=[dict(edge=item.relation.edge_id, delta=item.expected_delta,
                               observations=item.relation.observation_refs)
                          for item in result.alternatives],
        )))

    def test_wrong_recovered_value_and_invalid_numeric_content_fail_closed(self):
        store, policy = self.graph("bad-numeric")
        post_id, refs = self.retain(store, policy, .625)
        for value in (.375, float("nan"), float("inf"), 1.5, True, "0.625"):
            with self.subTest(value=value):
                store.update_nfp(post_id, nfp=[[value], [list(ref) for ref in refs]])
                self.assert_unavailable(store, policy)


if __name__ == "__main__":
    unittest.main(verbosity=2)
