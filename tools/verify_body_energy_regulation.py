"""Behavioral boundary tests for the opt-in body pressure path."""
from pathlib import Path
import tempfile
import unittest
from dataclasses import replace

from clc.context.context_memory import ContextMemory
from clc.context.context_memory_manager import ContextMemoryManager
from clc.context.context_ops_pool import ContextOpsPool
from clc.core.ids import IdGenerator
from clc.core.pattern_registry import PatternRegistry
from clc.field.active_context_field import ActiveContextField
from clc.field.field_updater import FieldUpdater
from clc.homeostasis.experimental_body_energy import assess_body_energy, BodyEnergySignal, PRESSURE_NAME
from clc.homeostasis.homeostasis_module import HomeostasisModule
from clc.neuromodulation.tone_state import ToneState
from clc.patterns import NFPFrame, NFPWindow, PatternModality, PatternOrigin, PatternTopology


def observation(energy, tick=1):
    return NFPWindow(f"window:{tick}", (NFPFrame(
        f"sensory:{tick}", PatternModality.VISUAL, PatternOrigin.EXTERNAL_SENSORY,
        PatternTopology((1, 3)), (0.4, energy, 0.0), tick,
    ),))


class BodyEnergyRegulationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.registry = PatternRegistry(Path(self.tmp.name) / "manifest.json")
        self.ids = IdGenerator()
        self.module = HomeostasisModule(self.ids, self.registry)
        self.memory = ContextMemory(self.ids, self.registry)
        self.manager = ContextMemoryManager(self.memory, ContextOpsPool())
        self.field = ActiveContextField()
        self.updater = FieldUpdater(self.registry)

    def commit(self, ops):
        self.manager.ops_pool.extend(ops)
        self.manager.apply_pending()
        self.updater.update_from_memory(1, self.memory, self.field)

    def test_strict_boundary_and_deficit(self):
        for energy in (0.75, 0.8, 1.0):
            self.assertIsNone(assess_body_energy(observation(energy), 1))
        signal = assess_body_energy(observation(0.5), 1)
        self.assertEqual(signal.deficit.values, (0.25,))
        self.assertEqual(signal.deficit.provenance_ref, signal.source.frame_id)

    def test_disabled_preserves_manifest_and_native_state(self):
        path = self.registry.manifest_path
        before = path.read_bytes()
        signal = assess_body_energy(observation(0.5), 1)
        self.assertEqual(self.module.run_body_energy(1, signal), [])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.field.debug_snapshot(), [])
        self.assertEqual(self.memory.get_current_tone(), ToneState())

    def test_native_consumption_commit_projection_and_expiry(self):
        signal = assess_body_energy(observation(0.2), 1)
        ops = self.module.run_body_energy(1, signal, enabled=True)
        self.assertEqual(ops[0].payload["activation"], 0.55)
        self.assertFalse(self.memory.events)
        self.commit(ops)
        patterns = self.field.get_patterns_above(0.0)
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0].pattern_id, self.registry.id(PRESSURE_NAME))
        self.assertEqual(patterns[0].activation, 0.55)
        self.assertEqual(patterns[0].source_event_ids, (ops[0].op_id,))
        self.assertEqual(self.memory.get_current_tone(), ToneState())
        self.field.decay_all(2)
        self.assertEqual(self.field.debug_snapshot(), [])

    def test_rejects_stale_duplicate_and_reverse_consumption(self):
        signal = assess_body_energy(observation(0.4, 2), 2)
        with self.assertRaises(ValueError):
            self.module.run_body_energy(3, signal, enabled=True)
        self.module.run_body_energy(2, signal, enabled=True)
        for tick in (2, 1):
            with self.assertRaises(ValueError):
                self.module.run_body_energy(tick, assess_body_energy(observation(0.4, tick), tick), enabled=True)

    def test_rejects_internal_or_wrong_shape_or_old_observation(self):
        window = observation(0.4)
        for frame in (replace(window.frames[0], origin=PatternOrigin.INTERNAL_STATE),
                      replace(window.frames[0], topology=PatternTopology((3,)))):
            with self.assertRaises(ValueError):
                assess_body_energy(NFPWindow("bad", (frame,)), 1)
        with self.assertRaises(ValueError):
            assess_body_energy(window, 2)

    def test_rejects_forged_deficit_or_source_link(self):
        signal = assess_body_energy(observation(0.4), 1)
        for bad in (replace(signal.deficit, values=(0.9,)),
                    replace(signal.deficit, provenance_ref="foreign")):
            with self.assertRaises(ValueError):
                BodyEnergySignal(signal.source, bad)

    def test_inactive_criterion_no_output(self):
        self.assertEqual(self.module.run_body_energy(1, None, enabled=True), [])
        self.assertNotIn(PRESSURE_NAME, self.registry._name_to_id)

    def test_existing_fatigue_integrity_pressure_is_preserved(self):
        self.memory.tone_state = ToneState(fatigue=0.7, integrity=0.8)
        original = self.module.run(1, self.memory, self.memory.tone_state, self.field)
        tone = original[0].payload["tone_state"]
        self.assertEqual(original[0].payload["tone_delta"]["tension"], 0.05)
        body = self.module.run_body_energy(1, assess_body_energy(observation(0.2), 1), enabled=True)
        self.commit(original + body)
        self.assertEqual(self.memory.get_current_tone(), tone)
        names = {self.registry.name(p.pattern_id) for p in self.field.get_patterns_above(0.0)}
        self.assertTrue({"homeostasis_reduce_load_pressure", "homeostasis_preserve_integrity_pressure", PRESSURE_NAME} <= names)


if __name__ == "__main__":
    unittest.main()
