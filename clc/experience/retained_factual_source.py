"""Finite local custody for selected native factual handoff observations.

Only a trusted composing owner configures the writer and the sealed read view.
The dedicated temporary root is under that owner's exclusive control. Its
seal must reach readers independently of any relationship or graph content.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from tempfile import NamedTemporaryFile, gettempdir
from threading import Lock
from typing import Literal
from weakref import ref

from clc.actuation.remembered_action_execution import NFPRememberedActionExecutionStatus
from clc.context.causal_transition import RecentCausalTransition
from clc.experience.bounded_native_acquisition import (
    AcquisitionEnvelope, BoundedNativeAcquisition, BoundedNativeFactualHandoff,
    ExecutionProvenance, ExploratoryAcquisitionProvenance, HistoricalFactualReadout,
    _bounded_identity, _digest,
)
from clc.experience.evidence import ExperienceEvidenceFactory
from clc.patterns import NFPFrame, NFPWindow, PatternModality, PatternOrigin, PatternTopology
from clc.runtime.native_bounded_delivery import DeliveryEvent, Port
from clc.transduction import VisualFieldSnapshot


_FILENAME = "native-facts-v1.json"
_MAX_CAPACITY = 64
_MAX_RECORD_BYTES = 1024 * 1024
_MAX_FILE_BYTES = _MAX_CAPACITY * (_MAX_RECORD_BYTES + 256) + 256
_SCOPE = HistoricalFactualReadout.scope
_REPO = Path(__file__).resolve().parents[2]


def _isolated_root(path: Path, *, writing: bool = False) -> Path:
    root = Path(path).resolve()
    temporary = Path(gettempdir()).resolve()
    if (root == temporary or not root.is_relative_to(temporary) or root.is_relative_to(_REPO)
            or (writing and not root.is_dir())):
        raise ValueError("dedicated temporary retained-source directory required")
    return root


def _encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _frame(data: dict) -> NFPFrame:
    return NFPFrame(**(data | {
        "modality": PatternModality(data["modality"]),
        "origin": PatternOrigin(data["origin"]),
        "topology": PatternTopology(data["topology"]["shape"]),
    }))


def _window(data: dict) -> NFPWindow:
    return NFPWindow(**(data | {"frames": tuple(_frame(frame) for frame in data["frames"])}))


def _event(data: dict) -> DeliveryEvent:
    return DeliveryEvent(**(data | {
        "port": Port(data["port"]),
        "payload": VisualFieldSnapshot(**data["payload"]),
        "native_refs": tuple(data["native_refs"]),
    }))


def _envelope(data: dict) -> AcquisitionEnvelope:
    t = data["transition"]
    transition = RecentCausalTransition(**(t | {
        "before_sensory_window": _window(t["before_sensory_window"]),
        "after_sensory_window": _window(t["after_sensory_window"]),
        "action_frame": _frame(t["action_frame"]),
    }))
    execution = data["execution"]
    owner = data["exploratory_provenance"]
    return AcquisitionEnvelope(**(data | {
        "transition": transition,
        "evidence": ExperienceEvidenceFactory.build(transition),
        "execution": ExecutionProvenance(**(execution | {
            "status": NFPRememberedActionExecutionStatus(execution["status"]),
        })),
        "sensor_event_ids": tuple(data["sensor_event_ids"]),
        "sensor_events": tuple(_event(event) for event in data["sensor_events"]),
        "exploratory_provenance": None if owner is None else ExploratoryAcquisitionProvenance(**owner),
    }))


def _observation(identity: str, record: list) -> tuple[AcquisitionEnvelope, int]:
    tick, data = record
    envelope = _envelope(data)
    transition = envelope.transition
    if (type(tick) is not int or not 0 <= transition.observation_tick <= tick < 2**64
            or not identity or identity != envelope.execution_occurrence_id
            or identity != transition.execution_occurrence_id
            or len(envelope.sensor_events) != 2
            or envelope.evidence_digest != _digest(transition)
            or envelope.evidence_id != envelope.evidence.evidence_id
            or _encode(asdict(envelope)) != _encode(data)):
        raise ValueError("invalid original observation")
    return envelope, tick


def _read_file(root: Path) -> bytes:
    fd = os.open(root / _FILENAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("retained source must be a regular file")
        raw = stream.read(_MAX_FILE_BYTES + 1)
    if len(raw) > _MAX_FILE_BYTES:
        raise ValueError("retained source exceeds size limit")
    return raw


@dataclass(frozen=True)
class RetainedFactualResult:
    status: Literal["resolved", "unavailable", "invalid"]
    envelope: AcquisitionEnvelope | None = None
    read_tick: int | None = None


@dataclass(frozen=True)
class RetainedFactualSource:
    """Read-only sealed source configuration with no live owner dependency."""

    isolated_root: Path
    seal: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "isolated_root", _isolated_root(self.isolated_root))
        if type(self.seal) is not str or not re.fullmatch(r"[0-9a-f]{64}", self.seal):
            raise ValueError("independently supplied retained-source seal required")

    def read(self, occurrence_id: str) -> RetainedFactualResult:
        if type(occurrence_id) is not str or not occurrence_id:
            return RetainedFactualResult("unavailable")
        try:
            raw = _read_file(self.isolated_root)
            if sha256(raw).hexdigest() != self.seal:
                return RetainedFactualResult("invalid")
            version, capacity, records = json.loads(raw)
            if (type(version) is not int or version != 1
                    or type(capacity) is not int or not 1 <= capacity <= _MAX_CAPACITY
                    or type(records) is not dict or len(records) > capacity
                    or _encode([version, capacity, records]) != raw):
                return RetainedFactualResult("invalid")
            if occurrence_id in records:
                envelope, tick = _observation(occurrence_id, records[occurrence_id])
                return RetainedFactualResult("resolved", envelope, tick)
        except OSError:
            return RetainedFactualResult("unavailable")
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
            return RetainedFactualResult("invalid")
        return RetainedFactualResult("unavailable")


class BoundedFactualRetentionWriter:
    """Single custodian for one new isolated file.

    Historical import binds exact readout objects and selected occurrence IDs.
    Current transfer instead binds the exact live handoff, acquisition owner
    and selected IDs. Neither policy grants acquisition or execution authority.
    Sealing ends writes and returns independent read-only source configuration.
    """

    def __init__(
        self, isolated_root: Path, *, capacity: int,
        authorized: tuple[tuple[HistoricalFactualReadout, frozenset[str]], ...] = (),
        current_selection: tuple[
            BoundedNativeFactualHandoff, BoundedNativeAcquisition, frozenset[str],
        ] | None = None,
    ) -> None:
        if type(capacity) is not int or not 1 <= capacity <= _MAX_CAPACITY:
            raise ValueError("finite retained-source capacity required")
        if (type(authorized) is not tuple or len(authorized) > _MAX_CAPACITY
                or any(type(readout) is not HistoricalFactualReadout or readout.scope != _SCOPE
                       or type(ids) is not frozenset or len(ids) > _MAX_CAPACITY
                       or any(type(key) is not str or not 0 < len(key) <= 256 for key in ids)
                       for readout, ids in authorized)):
            raise ValueError("explicit historical readout and occurrence selections required")
        self._current = None
        if current_selection is not None:
            handoff, owner, ids = current_selection
            if (authorized or type(handoff) is not BoundedNativeFactualHandoff
                    or type(owner) is not BoundedNativeAcquisition
                    or type(ids) is not frozenset or not 1 <= len(ids) <= capacity
                    or not all(_bounded_identity(key) for key in ids)):
                raise ValueError("explicit bounded current selection required, without historical imports")
            self._current = (ref(handoff), ref(owner), ids)
        self._root = _isolated_root(isolated_root, writing=True)
        self._path = self._root / _FILENAME
        self._capacity = capacity
        self._authorized = authorized
        self._records: dict[str, list] = {}
        self._raw = _encode([1, capacity, self._records])
        self._lock = Lock()
        self._sealed = False
        fd = os.open(self._path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(self._raw)
            stream.flush()
            os.fsync(stream.fileno())
        self._sync_directory()

    def _sync_directory(self) -> None:
        fd = os.open(self._root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def retain(self, readout: HistoricalFactualReadout, occurrence_id: str) -> str:
        with self._lock:
            if self._sealed:
                return "retention_sealed"
            if (type(occurrence_id) is not str
                    or not any(readout is approved and occurrence_id in ids
                               for approved, ids in self._authorized)):
                return "unauthorized"
            try:
                if _read_file(self._root) != self._raw:
                    return "invalid"
                rows = tuple(row for row in readout.observations if row.execution_occurrence_id == occurrence_id)
                if len(rows) != 1 or type(rows[0]) is not AcquisitionEnvelope:
                    return "invalid"
            except OSError:
                return "unavailable"
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
                return "invalid"
            return self._retain_observation(rows[0], readout.current_tick, occurrence_id)

    def retain_current(
        self, handoff: BoundedNativeFactualHandoff, owner: BoundedNativeAcquisition,
        transition: RecentCausalTransition,
    ) -> str:
        """Transfer through the live boundary in the session's serialized caller."""
        with self._lock:
            if self._sealed:
                return "retention_sealed"
            if (self._current is None or type(transition) is not RecentCausalTransition
                    or not _bounded_identity(transition.execution_occurrence_id)):
                return "unauthorized"
            handoff_ref, owner_ref, selected = self._current
            occurrence = transition.execution_occurrence_id
            if (occurrence not in selected or handoff is None or handoff_ref() is not handoff
                    or owner is None or owner_ref() is not owner):
                return "unauthorized"
            original = handoff._current_observation(owner, transition)
            if isinstance(original, str):
                return original
            try:
                if _read_file(self._root) != self._raw:
                    return "invalid"
            except OSError:
                return "unavailable"
            row, tick = original
            return self._retain_observation(row, tick, occurrence)

    def _retain_observation(self, row: AcquisitionEnvelope, tick: int, occurrence_id: str) -> str:
        try:
            record = _encode([tick, asdict(row)])
            if len(record) > _MAX_RECORD_BYTES:
                return "invalid"
            decoded = json.loads(record)
            _observation(occurrence_id, decoded)
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
            return "invalid"
        previous = self._records.get(occurrence_id)
        if previous is not None:
            if _encode(previous[1]) != _encode(decoded[1]):
                return "occurrence_conflict"
            self._sync_directory()
            return "duplicate"
        if len(self._records) == self._capacity:
            return "capacity_exhausted"
        records = self._records | {occurrence_id: decoded}
        raw = _encode([1, self._capacity, records])
        stream = NamedTemporaryFile(dir=self._root, delete=False)
        pending = Path(stream.name)
        try:
            with stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(pending, self._path)
            self._records, self._raw = records, raw
            self._sync_directory()
        finally:
            pending.unlink(missing_ok=True)
        return "retained"

    def seal(self) -> RetainedFactualSource:
        with self._lock:
            if _read_file(self._root) != self._raw:
                raise ValueError("retained evidence changed before sealing")
            self._sync_directory()
            self._sealed = True
            self._authorized = ()
            self._current = None
            return RetainedFactualSource(self._root, sha256(self._raw).hexdigest())
