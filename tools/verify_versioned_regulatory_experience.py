"""Permanent bounded G representation regressions; all fixtures under /tmp."""
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
import ast
import copy
import gc
import hashlib
import json
import sys
import tempfile
import unittest
import weakref
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenarios import regulatory_experience_ingress as c
from scenarios import versioned_regulatory_experience as v


class Poison:
    calls = 0
    def hook(self, *args):
        type(self).calls += 1
        raise AssertionError('user hook')
    __repr__ = __str__ = __format__ = __hash__ = __eq__ = __bool__ = hook


class RepresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='rnd034g-tests-', dir='/tmp')
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.cases = [c.trajectory(Path(cls.tmp.name) / str(n), preserve=preserve)
                     for n, preserve in enumerate((False, True, False))]
        cls.candidates = []
        cls.records = []
        cls.raw = []
        for case in cls.cases:
            result = case[-1]
            assert result.status == 'CANDIDATE_FORMED'
            candidate = case[3].readback(result.candidate_id)
            cls.candidates.append(candidate)
            out = v.RepresentationCodec().project(candidate)
            assert out.status == 'CONTENT_VALID_UNBOUND', out.reason
            cls.records.append(out.record)
            cls.raw.append(out.data)

    def payload(self, n=0):
        return json.loads(self.raw[n])

    def evidence(self, payload):
        return dict(payload['candidate']['source_payload'])

    def change_source(self, p, name, value):
        for pair in p['candidate']['source_payload']:
            if pair[0] == name:
                pair[1] = value
                return
        raise AssertionError(name)

    def decode(self, p):
        return v.RepresentationCodec().decode(json.dumps(p, allow_nan=True).encode())

    def rejected(self, p, reason=None):
        out = self.decode(p)
        self.assertEqual(out.status, 'REJECTED')
        self.assertIsNone(out.record)
        self.assertIsNone(out.data)
        if reason:
            self.assertEqual(out.reason, reason)

    def changed_or_rejected(self, p):
        out = self.decode(p)
        self.assertEqual(out.authority, 'none')
        if out.record:
            self.assertEqual(out.record.source_binding, 'NOT_REBOUND')
            self.assertFalse(v.equivalent(self.records[0], out.record))
        else:
            self.assertEqual(out.status, 'REJECTED')

    def test_P1_relief(self):
        original = self.candidates[0]
        out = v.RepresentationCodec().decode(self.raw[0])
        self.assertEqual(out.status, 'CONTENT_VALID_UNBOUND')
        self.assertTrue(v.equivalent(self.records[0], out.record))
        self.assertEqual(out.record.candidate, dict(zip(v.CANDIDATE_FIELDS, c._payload(original))))
        self.assertEqual((original.pre, original.post, original.classification), (.64, .56, 'RELIEF'))
        self.assertEqual(out.record.evidence['origin'], c.source.g.COMPOSITION)

    def test_P2_neutral(self):
        out = v.RepresentationCodec().decode(self.raw[1])
        self.assertTrue(v.equivalent(self.records[1], out.record))
        self.assertEqual((self.candidates[1].pre, self.candidates[1].post), (.64, .64))
        self.assertEqual(out.record.candidate['classification'], 'NO_RELIEF')
        self.assertEqual(out.record.evidence['origin'], c.source.g.CONTROLLED)
        self.assertNotEqual(out.record.evidence['action_pre'], out.record.evidence['post'])

    def test_P3_unknown(self):
        # C does not admit incomplete receipts. Use its genuine optional UNKNOWNs.
        out = v.RepresentationCodec().decode(self.raw[0])
        for key in ('independently_validated_occurrences', 'causal_attribution', 'uncertainty', 'unsupported_dimensions'):
            self.assertEqual(out.record.candidate[key], self.records[0].candidate[key])
        self.assertEqual(out.record.candidate['independently_validated_occurrences'], 'UNKNOWN')
        self.assertEqual(out.record.evidence['missing'], ())

    def test_P4_unbound(self):
        out = v.RepresentationCodec().decode(self.raw[0])
        self.assertEqual((out.record.source_binding, out.record.authority, out.authority), ('NOT_REBOUND', 'none', 'none'))
        self.assertFalse(hasattr(out.record, 'permit'))

    def test_N01_missing_version(self):
        p = self.payload(); del p['version']; self.rejected(p, 'SCHEMA_MISMATCH')

    def test_N02_future_version(self):
        p = self.payload(); p['version'] = 2; self.rejected(p, 'UNSUPPORTED_VERSION')

    def test_N03_discriminator(self):
        p = self.payload(); p['schema'] = 'nfp_native'; self.rejected(p, 'SCHEMA_MISMATCH')

    def test_N04_missing_criterion(self):
        p = self.payload(); p['candidate']['source_payload'] = [x for x in p['candidate']['source_payload'] if x[0] != 'criterion']; self.rejected(p)

    def test_N05_missing_pre(self):
        p = self.payload(); self.change_source(p, 'action_pre', []); self.rejected(p)

    def test_N06_missing_post(self):
        p = self.payload(); self.change_source(p, 'post', []); self.rejected(p)

    def test_N07_horizon(self):
        p = self.payload(); self.change_source(p, 'horizon', 'POST_AT_DECLARED_HORIZON:999'); self.rejected(p)

    def test_N08_unknown_field(self):
        p = self.payload(); p['candidate']['critical_extension'] = 'secret'; self.rejected(p)

    def test_N09_foreign_matching_ids(self):
        # Metadata is not a credential. Foreign-looking metadata may be coherent,
        # but can never restore a live owner relation or authority.
        p = self.payload(); p['candidate']['issuer'] = 'foreign'; p['candidate']['admission_binding'][2] = 'foreign'
        out = self.decode(p); self.assertEqual(out.status, 'CONTENT_VALID_UNBOUND')
        self.assertFalse(v.equivalent(self.records[0], out.record))
        self.assertEqual(out.record.source_binding, 'NOT_REBOUND')

    def test_N10_origin_promotion(self):
        p = self.payload(1); self.change_source(p, 'origin', 'GENUINE_NATIVE_OBSERVATION'); self.rejected(p)

    def test_N11_serialized_trusted(self):
        p = self.payload(); p['trusted'] = True; self.rejected(p)

    def test_N12_forged_issuer(self):
        p = self.payload(); p['candidate']['issuer'] = 'forged'; self.rejected(p)

    def test_N13_checksum_not_authority(self):
        out = v.RepresentationCodec().decode(self.raw[0])
        self.assertEqual(out.record.candidate['evidence_digest'], self.candidates[0].evidence_digest)
        self.assertEqual(out.record.source_binding, 'NOT_REBOUND')

    def test_N14_distinct_occurrences(self):
        self.assertEqual((self.candidates[0].pre, self.candidates[0].post), (self.candidates[2].pre, self.candidates[2].post))
        self.assertNotEqual(self.records[0].candidate['occurrence'], self.records[2].candidate['occurrence'])
        self.assertFalse(v.equivalent(self.records[0], self.records[2]))
        self.assertEqual(self.records[2].candidate['observed_occurrences'], 1)

    def test_N15_duplicate_references(self):
        p = self.payload(); s = self.evidence(p); self.change_source(p, 'effects', s['effects'] * 2); self.rejected(p)
        self.assertEqual(self.records[0].candidate['observed_occurrences'], 1)
        case = c.trajectory(Path(self.tmp.name) / 'duplicate-outcomes', duplicate_outcomes=True)
        # This helper appends outcomes at tick36 after its declared tick34.
        # Respect C's rejection rather than forging a fresh complete receipt.
        self.assertEqual(case[-1].status, 'INCOMPLETE_OBSERVATION')
        self.assertIn('DECLARED_HORIZON_INCOMPLETE', case[-1].reasons)
        self.assertEqual(v.RepresentationCodec().project(case[-2]).status, 'REJECTED')

    def test_N16_replay_no_support(self):
        a = v.RepresentationCodec().decode(self.raw[0]); b = v.RepresentationCodec().decode(self.raw[0])
        self.assertTrue(v.equivalent(a.record, b.record))
        self.assertEqual((a.record.candidate['observed_occurrences'], b.record.candidate['observed_occurrences']), (1, 1))
        self.assertEqual(a.record.candidate['occurrence'], b.record.candidate['occurrence'])

    def test_N17_stability_criterion(self):
        p = self.payload(); self.change_source(p, 'criterion', 'homeostasis:stability:branch'); self.rejected(p)

    def test_N18_swap_pre_post(self):
        p = self.payload(); s = self.evidence(p); self.change_source(p, 'action_pre', s['post']); self.change_source(p, 'post', s['action_pre']); self.rejected(p)

    def test_N19_predicted_post(self):
        p = self.payload(); post = self.evidence(p)['post']; post[0][1] = .1; self.change_source(p, 'post', post); self.rejected(p)

    def test_N20_neutral_relief(self):
        p = self.payload(1); p['candidate']['classification'] = 'RELIEF'; self.rejected(p)

    def test_N21_causal_proven(self):
        p = self.payload(); p['candidate']['causal_attribution'] = 'PROVEN'; self.rejected(p)

    def test_N22_removed_confounders(self):
        p = self.payload(); self.assertTrue(self.evidence(p)['confounders']); self.change_source(p, 'confounders', []); self.rejected(p)

    def test_N23_invented_context(self):
        p = self.payload(); self.change_source(p, 'context', [['invented', 0]]); self.rejected(p)

    def test_N24_missing_occurrence(self):
        p = self.payload(); p['candidate']['occurrence'] = []; self.rejected(p)

    def test_N25_malformed(self):
        for raw in (b'{', b'null', b'[]', b'\xff', b'{"version":1,"version":1}', self.raw[0].decode('utf-8').encode('utf-16')):
            with self.subTest(raw=raw):
                self.assertEqual(v.RepresentationCodec().decode(raw).status, 'REJECTED')

    def test_N26_numbers(self):
        for n in (True, '0.6', float('nan'), float('inf'), -float('inf'), 10**100, -1):
            with self.subTest(number=type(n).__name__):
                p = self.payload(); self.change_source(p, 'threshold', n); self.rejected(p)

    def test_N27_oversize(self):
        with patch.object(v.json, 'loads', side_effect=AssertionError('normalization entered')) as load:
            out = v.RepresentationCodec().decode(b' ' * (v.MAX_BYTES + 1))
            self.assertEqual(out.reason, 'BYTE_LIMIT'); self.assertFalse(load.called)

    def test_N28_nesting_count(self):
        for raw in (b'[' * 40 + b'0' + b']' * 40, b'[' + b'0,' * 30001 + b'0]'):
            with patch.object(v.json, 'loads', side_effect=AssertionError('normalization entered')) as load:
                out = v.RepresentationCodec().decode(raw)
                self.assertEqual(out.reason, 'TREE_LIMIT'); self.assertFalse(load.called)

    def test_N29_no_alias(self):
        result = v.RepresentationCodec().project(self.candidates[0])
        d = result.record.candidate; d['identity'] = 'mutated'
        s = result.record.evidence; s['post'] = ()
        self.assertTrue(v.equivalent(result.record, self.records[0]))
        self.assertNotEqual(result.record.candidate['identity'], 'mutated')
        self.assertEqual(v.RepresentationCodec().encode(result.record).data, self.raw[0])

    def test_N30_caller_mutation(self):
        decoded = v.RepresentationCodec().decode(self.raw[0]).record
        with self.assertRaises((FrozenInstanceError, AttributeError)):
            decoded.candidate_values = ()
        object.__setattr__(decoded, 'candidate_values', ())
        self.assertEqual(v.RepresentationCodec().encode(decoded).status, 'REJECTED')
        self.assertFalse(v.equivalent(decoded, self.records[0]))

    def test_N31_arbitrary_object(self):
        Poison.calls = 0
        for method in ('project', 'encode', 'decode'):
            out = getattr(v.RepresentationCodec(), method)(Poison())
            self.assertEqual(out.status, 'REJECTED')
        candidate = copy.copy(self.candidates[0]); object.__setattr__(candidate, 'issuer', Poison())
        self.assertEqual(v.RepresentationCodec().project(candidate).status, 'REJECTED')
        self.assertEqual(Poison.calls, 0)

    def test_N32_numeric_loss(self):
        p = self.payload(); p['candidate']['raw_delta'] = round(p['candidate']['raw_delta'], 1); self.rejected(p)
        for number in (0.0, -0.0, .6400000000000001):
            raw = v._canonical({'value': number})
            self.assertEqual(v._canonical(json.loads(raw)), raw)
        self.assertNotEqual(v._canonical(0.0), v._canonical(-0.0))

    def test_N33_determinism(self):
        for _ in range(3):
            decoded = v.RepresentationCodec().decode(self.raw[0])
            self.assertEqual(v.RepresentationCodec().encode(decoded.record).data, self.raw[0])

    def test_N34_terminal(self):
        owner = v.RepresentationCodec(); first = owner.decode(b'{')
        second = owner.decode(self.raw[0])
        self.assertEqual((first.status, second.status), ('REJECTED', 'TERMINAL_BLOCKED'))
        self.assertEqual(first.reason, second.reason)
        self.assertIsNone(second.record)
        self.assertEqual(set(vars(owner)), {'_calls', '_bytes', '_nodes', '_born', '_failure', '_identities'})

    def test_N35_no_authorization(self):
        from clc.experience.expsm_native_create import NFPExpSMCreationRequestValidator, ExpSMCreateStatus
        decoded = v.RepresentationCodec().decode(self.raw[0]).record
        status, _ = NFPExpSMCreationRequestValidator.validate(decoded)
        self.assertEqual(status, ExpSMCreateStatus.UNSUPPORTED_REPRESENTATION)
        self.assertEqual(decoded.authority, 'none')

    def test_version_types_and_older(self):
        for version in (True, None, '1', 1.0, [], {}, 0, -1):
            with self.subTest(type=type(version).__name__):
                p = self.payload(); p['version'] = version; self.rejected(p)

    def test_every_field_survives(self):
        out = v.RepresentationCodec().decode(self.raw[0]).record
        for key, value in self.records[0].candidate.items():
            with self.subTest(field=key):
                self.assertEqual(out.candidate[key], value)
        for key, value in self.records[0].evidence.items():
            with self.subTest(source=key):
                self.assertEqual(out.evidence[key], value)

    def test_legacy_boundaries(self):
        from clc.expsm.expsm_mechanism_search import _has_core
        from clc.experience.expsm_representation import ExpSMRecordAdapter, MalformedRecord, LegacyOperationalRecord
        raw = self.payload()
        self.assertFalse(_has_core(raw))
        self.assertIsInstance(ExpSMRecordAdapter.parse('9', raw), MalformedRecord)
        legacy = {'if': ['i'], 'then': ['a'], 'result': ['e'], 'recommendation': ['r'],
                  'hits': 0, 'misses': 0, 'confidence': .5, 'repeatability': .5}
        self.assertIsInstance(ExpSMRecordAdapter.parse('9', legacy), LegacyOperationalRecord)
        self.assertTrue(_has_core(legacy))

    def test_no_write_imports_and_calls(self):
        path = Path(v.__file__)
        tree = ast.parse(path.read_text())
        imports = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        self.assertEqual(imports, ['dataclasses', 'scenarios'])
        forbidden = {'open', 'write_text', 'write_bytes', 'run', 'create', 'mutation', 'select', 'propose'}
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                name = n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id if isinstance(n.func, ast.Name) else ''
                self.assertNotIn(name, forbidden)

    def test_gc_and_fault(self):
        class InjectedError(Exception):
            pass
        exception = InjectedError('never retained')
        ref = weakref.ref(exception)
        codec = v.RepresentationCodec()
        with patch.object(v, '_canonical', side_effect=exception):
            out = codec.encode(self.records[0])
        self.assertEqual(out.status, 'REJECTED')
        del exception; gc.collect(); self.assertIsNone(ref())
        self.assertIsNone(out.record)
        self.assertEqual(codec.decode(self.raw[0]).status, 'TERMINAL_BLOCKED')

    def test_owner_limits(self):
        owner = v.RepresentationCodec()
        for _ in range(v.MAX_CALLS):
            self.assertEqual(owner.decode(self.raw[0]).status, 'CONTENT_VALID_UNBOUND')
        self.assertEqual(owner.decode(self.raw[0]).reason, 'OWNER_LIMIT')
        expired = v.RepresentationCodec(); expired._born -= v.LIFETIME + 1
        self.assertEqual(expired.decode(self.raw[0]).reason, 'OWNER_LIMIT')

    def test_codec_no_runtime_entries(self):
        from contextlib import ExitStack
        from clc.consolidation.memory_draft_writer import MemoryDraftWriter
        from clc.consolidation.draft_commit_gate import DraftCommitGate
        from clc.consolidation.expsm_commit_writer import ExpSMCommitWriter
        from clc.experience.expsm_native_create import NFPExpSMCreateWriter
        targets = [(MemoryDraftWriter, 'run'), (DraftCommitGate, 'run'),
                   (ExpSMCommitWriter, 'run'), (NFPExpSMCreateWriter, 'create'),
                   (c.source.ActionProposer, 'propose'), (c.source.DecisionSelector, 'select'),
                   (c.source.InternalActionExecutor, 'run')]
        with ExitStack() as stack:
            traps = [stack.enter_context(patch.object(obj, name, side_effect=AssertionError('forbidden entry')))
                     for obj, name in targets]
            stack.enter_context(patch('builtins.open', side_effect=AssertionError('disk IO')))
            stack.enter_context(patch.object(Path, 'open', side_effect=AssertionError('disk IO')))
            codec = v.RepresentationCodec()
            projected = codec.project(self.candidates[0])
            encoded = codec.encode(projected.record)
            decoded = codec.decode(encoded.data)
            self.assertEqual(decoded.status, 'CONTENT_VALID_UNBOUND')
            self.assertTrue(v.equivalent(projected.record, decoded.record))
            self.assertFalse(any(t.called for t in traps))

    def test_candidate_not_retained(self):
        candidate = copy.copy(self.candidates[0])
        ref = weakref.ref(candidate)
        codec = v.RepresentationCodec()
        out = codec.project(candidate)
        del candidate; gc.collect()
        self.assertIsNone(ref())
        self.assertEqual(out.status, 'CONTENT_VALID_UNBOUND')

    def test_candidate_budget(self):
        owner = v.RepresentationCodec()
        for n in range(v.MAX_CANDIDATES + 1):
            p = self.payload()
            p['candidate']['identity'] = 'detached-fixture-' + str(n)
            out = owner.decode(json.dumps(p).encode())
            if n < v.MAX_CANDIDATES:
                self.assertEqual(out.status, 'CONTENT_VALID_UNBOUND')
            else:
                self.assertEqual(out.reason, 'CANDIDATE_LIMIT')
                self.assertIsNone(out.record)

    def test_cumulative_budgets(self):
        for field, value, reason in (('_bytes', v.MAX_TOTAL_BYTES, 'BYTE_LIMIT'),
                                     ('_nodes', v.MAX_TOTAL_NODES, 'TREE_LIMIT')):
            owner = v.RepresentationCodec()
            setattr(owner, field, value)
            out = owner.decode(self.raw[0])
            self.assertEqual(out.reason, reason)
            self.assertIsNone(out.record)
            self.assertEqual(owner.decode(self.raw[0]).status, 'TERMINAL_BLOCKED')

    def test_duplicate_keys_and_text_limit(self):
        out = v.RepresentationCodec().decode(b'{"schema":1,"schema":2}')
        self.assertEqual(out.reason, 'DUPLICATE_KEY')
        p = self.payload(); p['candidate']['issuer'] = 'x' * (v.MAX_TEXT + 1)
        self.rejected(p, 'TEXT_LIMIT')

    def test_import_has_no_writes(self):
        # Fresh process: deny every ordinary file-write entry during import.
        import os
        import subprocess
        program = """
import builtins, pathlib, os, sys
original = builtins.open
pathopen = pathlib.Path.open
def guarded(file, mode='r', *args, **kwargs):
    if any(x in mode for x in 'wax+'):
        raise AssertionError('import write')
    return original(file, mode, *args, **kwargs)
def guarded_path(self, mode='r', *args, **kwargs):
    if any(x in mode for x in 'wax+'):
        raise AssertionError('import write')
    return pathopen(self, mode, *args, **kwargs)
builtins.open = guarded
pathlib.Path.open = guarded_path
def blocked(*args, **kwargs):
    raise AssertionError('import mutation')
os.open = blocked
os.mkdir = blocked
os.rename = os.replace = os.remove = os.unlink = blocked
from scenarios import versioned_regulatory_experience
assert versioned_regulatory_experience.SCHEMA == 'RND034_REGULATORY_OBSERVATION'
"""
        result = subprocess.run([sys.executable, '-B', '-c', program],
                                cwd=Path(v.__file__).resolve().parents[1],
                                env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_input_mutable_tree_rejected(self):
        values = list(self.records[0].candidate_values)
        values[0] = {'mutable': []}
        forged = v.RegulatoryExperienceRecordV1(tuple(values))
        self.assertEqual(v.RepresentationCodec().encode(forged).status, 'REJECTED')

class CorrectionTests(unittest.TestCase):
    """I: independent budget/hook boundaries, no expansion of source authority."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='rnd034i-tests-', dir='/tmp')
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.candidates = []
        cls.records = []
        cls.raw = []
        for n, preserve in enumerate((False, True)):
            case = c.trajectory(Path(cls.tmp.name) / str(n), preserve=preserve)
            assert case[-1].status == 'CANDIDATE_FORMED'
            candidate = case[3].readback(case[-1].candidate_id)
            result = v.RepresentationCodec().project(candidate)
            assert result.status == 'CONTENT_VALID_UNBOUND'
            cls.candidates.append(candidate)
            cls.records.append(result.record)
            cls.raw.append(result.data)

    payload = RepresentationTests.payload
    evidence = RepresentationTests.evidence
    change_source = RepresentationTests.change_source
    decode = RepresentationTests.decode
    rejected = RepresentationTests.rejected

    def materialize(self, p):
        s = self.evidence(p)
        raw = json.dumps(tuple(s[k] for k in c.source._RF), ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).encode('utf-8')
        digest = hashlib.sha256(raw).hexdigest()
        p['candidate']['evidence_digest'] = digest
        p['candidate']['admission_binding'][5] = digest
        return c.RegulatoryActionExperienceCandidate(
            *(v._freeze(p['candidate'][k]) for k in v.CANDIDATE_FIELDS))

    def padded(self, count, n=0):
        p = self.payload(n)
        self.change_source(p, 'context', [[.1] * count])
        return self.materialize(p)

    def roundtrip(self, candidate):
        a = v.RepresentationCodec().project(candidate)
        self.assertEqual(a.status, 'CONTENT_VALID_UNBOUND', a.reason)
        b = v.RepresentationCodec().encode(a.record)
        self.assertEqual(b.status, 'CONTENT_VALID_UNBOUND', b.reason)
        d = v.RepresentationCodec().decode(b.data)
        self.assertEqual(d.status, 'CONTENT_VALID_UNBOUND', d.reason)
        self.assertEqual(b.data, d.data)
        self.assertTrue(v.equivalent(a.record, d.record))
        self.assertEqual((d.record.source_binding, d.authority), ('NOT_REBOUND', 'none'))
        return d

    def hostile(self, mode='raise'):
        counts = {'eq': 0, 'instance': 0, 'subclass': 0, 'object': 0}
        class Meta(type):
            def __eq__(cls, other):
                counts['eq'] += 1
                if mode == 'raise':
                    raise RuntimeError('forbidden metaclass equality')
                return True
            def __instancecheck__(cls, obj):
                counts['instance'] += 1
                raise RuntimeError('forbidden instance check')
            def __subclasscheck__(cls, sub):
                counts['subclass'] += 1
                raise RuntimeError('forbidden subclass check')
        class Bad(metaclass=Meta):
            def hook(self, *args):
                counts['object'] += 1
                raise RuntimeError('forbidden object hook')
            __str__ = __repr__ = __format__ = __hash__ = __eq__ = __bool__ = hook
        candidate = replace(self.candidates[0], issuer=Bad())
        values = tuple(getattr(candidate, k) for k in v.CANDIDATE_FIELDS)
        return candidate, v.RegulatoryExperienceRecordV1(values), counts

    def no_hooks(self, mode='raise'):
        candidate, bad, counts = self.hostile(mode)
        result = v.RepresentationCodec().project(candidate)
        self.assertEqual((result.status, result.reason), ('REJECTED', 'INVALID_TYPE'))
        self.assertFalse(v.equivalent(bad, self.records[0]))
        self.assertTrue(all(n == 0 for n in counts.values()), counts)
        return counts

    def test_B01_original_H_budget(self):
        out = self.roundtrip(self.padded(2753))
        self.assertLess(len(out.data), v.MAX_BYTES)

    def test_B02_small(self):
        self.roundtrip(self.candidates[0])

    def test_B03_below_raw_byte_limit(self):
        data = self.raw[0] + b' ' * (v.MAX_BYTES - 1 - len(self.raw[0]))
        self.assertEqual(len(data), v.MAX_BYTES - 1)
        out = v.RepresentationCodec().decode(data)
        self.assertEqual(out.status, 'CONTENT_VALID_UNBOUND')
        self.assertEqual(out.data, self.raw[0])

    def test_B04_above_raw_byte_limit(self):
        data = self.raw[0] + b' ' * (v.MAX_BYTES + 1 - len(self.raw[0]))
        with patch.object(v.json, 'loads', side_effect=AssertionError('parser called')) as load:
            out = v.RepresentationCodec().decode(data)
            self.assertEqual(out.reason, 'BYTE_LIMIT')
            self.assertIsNone(out.record)
            self.assertFalse(load.called)

    def test_B05_envelope_overhead(self):
        owner = v.RepresentationCodec()
        result = owner.encode(self.records[0])
        envelope = json.loads(result.data)
        self.assertEqual(owner._nodes, v._scan(envelope))
        self.assertGreater(owner._nodes, v._scan(self.records[0].candidate_values))
        # A full envelope must count wrapper keys/delimiters, not just its value.
        payload = ['x' * 1000] * 130
        remaining = v.MAX_BYTES - 2 - len(v._canonical(payload))
        payload.append('x' * (remaining - 3))
        self.assertLessEqual(len(v._canonical(payload)), v.MAX_BYTES)
        v._scan(payload)
        with self.assertRaises(v.Invalid):
            v._scan({'candidate': payload})

    def test_B06_utf8_bytes(self):
        p = self.payload()
        p['candidate']['identity'] += 'é😀'
        out = self.roundtrip(self.materialize(p))
        self.assertGreater(len(out.data), len(out.data.decode('utf-8')))
        v._scan(['x' * 1024] * 64)
        with self.assertRaises(v.Invalid):
            v._scan(['é' * 1024] * 64)

    def test_B07_node_boundary(self):
        self.assertEqual(v._scan((0,) * (v.MAX_NODES - 1)), v.MAX_NODES)
        with self.assertRaises(v.Invalid):
            v._scan((0,) * v.MAX_NODES)

    def test_B08_depth_boundary(self):
        tree = 0
        for _ in range(v.MAX_DEPTH):
            tree = (tree,)
        v._scan(tree)
        with self.assertRaises(v.Invalid):
            v._scan((tree,))

    def test_B09_source_references(self):
        p = self.payload()
        effects = self.evidence(p)['effects']
        self.change_source(p, 'effects', effects * 8)
        self.roundtrip(self.materialize(p))
        self.change_source(p, 'effects', effects * 9)
        out = v.RepresentationCodec().project(self.materialize(p))
        self.assertEqual(out.reason, 'REFERENCE_LIMIT')

    def test_B10_repeated_canonical(self):
        raw = self.raw[0]
        for _ in range(3):
            out = v.RepresentationCodec().decode(raw)
            self.assertEqual(v.RepresentationCodec().encode(out.record).data, raw)

    def test_B11_no_partial_success(self):
        out = v.RepresentationCodec().project(self.padded(4000))
        self.assertEqual(out.status, 'REJECTED')
        self.assertIsNone(out.record)
        self.assertIsNone(out.data)
        with patch.object(v, '_canonical', return_value=b'x' * (v.MAX_BYTES + 1)):
            out = v.RepresentationCodec().encode(self.records[0])
            self.assertEqual(out.reason, 'BYTE_LIMIT')
            self.assertIsNone(out.record)

    def test_B12_boundary_domain(self):
        for n in (0, 1, 2000, 2749, 2750, 2751, 2752, 2753, 2760, 2768, 2800):
            with self.subTest(context_scalars=n):
                out = v.RepresentationCodec().project(self.padded(n))
                if out.status == 'CONTENT_VALID_UNBOUND':
                    self.assertEqual(v.RepresentationCodec().decode(out.data).status,
                                     'CONTENT_VALID_UNBOUND')
                    self.assertEqual(v.RepresentationCodec().encode(out.record).data, out.data)
                else:
                    self.assertEqual(out.status, 'REJECTED')
                    self.assertIsNone(out.record)

    def test_T01_original_H_metaclass(self):
        self.no_hooks()

    def test_T02_equality_counter(self):
        self.assertEqual(self.no_hooks()['eq'], 0)

    def test_T03_instance_subclass_counters(self):
        counts = self.no_hooks()
        self.assertEqual((counts['instance'], counts['subclass']), (0, 0))

    def test_T04_misleading_equality(self):
        self.no_hooks('true')

    def test_T05_raising_equality(self):
        self.no_hooks('raise')

    def test_T06_repr(self):
        self.assertEqual(self.no_hooks()['object'], 0)

    def test_T07_hash_equality(self):
        self.assertEqual(self.no_hooks('true')['object'], 0)

    def test_T08_builtins(self):
        v._scan([None, True, False, 0, .5, 'x', (), [], {}])
        self.roundtrip(self.candidates[0])
        p = self.payload(); self.change_source(p, 'threshold', True)
        self.rejected(p)

    def test_T09_subclasses(self):
        for builtin, value in ((str, 'x'), (int, 1), (float, .5), (list, []),
                               (tuple, ()), (dict, {})):
            subclass = type('UntrustedSubclass', (builtin,), {})
            with self.assertRaises(v.Invalid):
                v._scan(subclass(value))

    def test_T10_bounded_diagnostic(self):
        self.no_hooks()

    def test_T11_not_equivalent(self):
        _, bad, counts = self.hostile()
        self.assertIs(v.equivalent(bad, self.records[0]), False)
        self.assertTrue(all(n == 0 for n in counts.values()))

    def test_T12_repeated_comparison_stateless(self):
        owner = v.RepresentationCodec()
        state = dict(vars(owner))
        _, bad, counts = self.hostile()
        for _ in range(4):
            self.assertFalse(v.equivalent(bad, self.records[0]))
        self.assertEqual(vars(owner), state)
        self.assertTrue(all(n == 0 for n in counts.values()))

    def test_X01_large_and_metaclass(self):
        candidate, _, counts = self.hostile()
        large = replace(self.padded(2753), issuer=candidate.issuer)
        self.assertEqual(v.RepresentationCodec().project(large).status, 'REJECTED')
        self.assertTrue(all(n == 0 for n in counts.values()))

    def test_X02_overflow_and_malicious(self):
        candidate, _, counts = self.hostile()
        values = ((0,) * v.MAX_NODES, candidate.issuer)
        result = v.RepresentationCodec().encode(v.RegulatoryExperienceRecordV1(values))
        self.assertEqual(result.status, 'REJECTED')
        self.assertTrue(all(n == 0 for n in counts.values()))

    def test_X03_relief_near_ceiling(self):
        out = self.roundtrip(self.padded(2753))
        self.assertEqual(out.record.candidate['classification'], 'RELIEF')
        self.assertEqual(dict(out.record.evidence['action_pre'])['fatigue'], .64)
        self.assertEqual(dict(out.record.evidence['post'])['fatigue'], .56)

    def test_X04_neutral_near_ceiling(self):
        # Neutral source carries a larger native witness. Respect its unchanged
        # source scalar ceiling instead of assuming P1's remaining byte budget.
        low, high = 0, 4000
        while low < high:
            middle = (low + high + 1) // 2
            result = v.RepresentationCodec().project(self.padded(middle, 1))
            if result.status == 'CONTENT_VALID_UNBOUND':
                low = middle
            else:
                high = middle - 1
        self.assertGreater(low, 2000)
        out = self.roundtrip(self.padded(low, 1))
        self.assertEqual(out.record.candidate['classification'], 'NO_RELIEF')
        self.assertEqual(out.record.evidence['origin'], c.source.g.CONTROLLED)
        self.assertEqual(dict(out.record.evidence['post'])['fatigue'], .64)

    def test_X05_foreign_identity_unbound(self):
        p = self.payload(); self.change_source(p, 'owner', 'foreign')
        p['candidate']['occurrence'][2] = 'foreign'
        p['candidate']['admission_binding'][4][2] = 'foreign'
        self.roundtrip(self.materialize(p))

    def test_X06_controlled_forged_authority(self):
        p = self.payload(1); p['candidate']['trusted_native'] = True
        self.rejected(p)

    def test_X07_checksum_unsupported_version(self):
        p = self.payload(); p['version'] = 2
        self.rejected(p, 'UNSUPPORTED_VERSION')

    def test_X08_unknown_cause_repeated(self):
        raw = self.raw[0]
        for _ in range(3):
            out = v.RepresentationCodec().decode(raw)
            self.assertEqual(out.record.candidate['causal_attribution'], 'CAUSAL_ATTRIBUTION_UNKNOWN')
            raw = v.RepresentationCodec().encode(out.record).data

    def test_X09_mutable_source_after_projection(self):
        p = self.payload()
        original = self.materialize(p)
        projected = v.RepresentationCodec().project(original)
        p['candidate']['identity'] = 'later'
        self.change_source(p, 'post', [])
        self.assertEqual(projected.data, self.raw[0])
        self.assertEqual(v.RepresentationCodec().encode(projected.record).data, self.raw[0])

    def test_X10_decoder_failure(self):
        owner = v.RepresentationCodec()
        first = owner.decode(b'{' + b'x' * v.MAX_BYTES)
        second = owner.decode(self.raw[0])
        self.assertEqual((first.status, second.status), ('REJECTED', 'TERMINAL_BLOCKED'))
        self.assertEqual(first.reason, second.reason)
        self.assertIsNone(second.record)
        self.assertEqual(second.authority, 'none')


if __name__ == '__main__':
    unittest.main()
