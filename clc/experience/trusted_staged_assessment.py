"""Owned, one-shot 049 assessment and non-authorizing staged registration.

Trust is exclusive serialized ownership of these Python objects and the
projector's native dependencies. It is not a hostile-process security boundary.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

from clc.actuation.epistemic_fulfillment import EpistemicRequest
from clc.experience.trusted_epistemic_projection import TrustedEpistemicPreparation
from clc.runtime.native_bounded_delivery import NativeDeliverySession

_ASSESSOR_SHA256 = '40fc6d24df537e22fb128a8ce3d786e227d5463028ef40fb5721aa61d89e949d'
_ASSESSOR = Path(__file__).resolve().parents[3] / 'RND_Artifacts/RND-049/B/assessor.py'


class TrustedStagedAssessment:
    """Single assessment; no arbitrary packet, result, request or assessor input.

    Call `assess_and_register` once. A successful no-request result is retained
    but does not register anything. No grants, lease, motor or persistent writes.
    """
    def __init__(self, preparation, session, field, *, predicate):
        if type(preparation) is not TrustedEpistemicPreparation or type(session) is not NativeDeliverySession:
            raise TypeError('owned native preparation and staged session required')
        if predicate not in ('P0', 'P1'):
            raise ValueError('unsupported task')
        self._preparation = preparation
        self._session = session
        self._field = field
        self._predicate = predicate
        self._used = False
        self._request = None
        self._packet_json = None
        self._output_json = None
        self._window = None
        self._event = None
        self._tick = None
        self._request_scope = None

    def __copy__(self):
        raise TypeError('assessment owner is noncopyable')

    def __deepcopy__(self, memo):
        raise TypeError('assessment owner is noncopyable')

    @property
    def result(self):
        """An independent copy of the actual assessor result, or None."""
        return None if self._output_json is None else json.loads(self._output_json)

    @property
    def input_packet(self):
        """Independent copy of the outcome-filtered assessor input."""
        return None if self._packet_json is None else json.loads(self._packet_json)

    @property
    def request(self):
        return self._request

    def assess_and_register(self):
        if self._used:
            raise ValueError('assessment already attempted')
        self._used = True
        s = self._session
        if s._staged_request is not None:
            raise ValueError('stage already has a request')
        self._window, self._event, self._tick = s._staged_observation, s._staged_event, s.heart.tick
        packet = self._preparation.project(s, self._field, predicate=self._predicate)
        packet_json = json.dumps(packet, sort_keys=True, separators=(',', ':'), allow_nan=False)
        source = _ASSESSOR.read_bytes()
        if hashlib.sha256(source).hexdigest() != _ASSESSOR_SHA256:
            raise ValueError('accepted assessor source differs')
        process = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', source.decode('utf-8')],
                                 input=packet_json, text=True, capture_output=True, check=True, timeout=10)
        if len(process.stdout.encode('utf-8')) > 131072:
            raise ValueError('assessor result exceeds bound')
        result = json.loads(process.stdout)
        if not isinstance(result, dict) or result.get('status') not in ('A','B','C','D','E') or 'request' not in result:
            raise ValueError('invalid assessor result')
        self._packet_json, self._output_json = packet_json, process.stdout
        output_request = result['request']
        if output_request is None:
            return None
        if result['status'] != 'B' or not isinstance(output_request, dict):
            raise ValueError('invalid assessor request')
        actions = [a for a in packet['actions'] if a['identity'] == output_request.get('competing_identity')]
        if (len(actions) != 1 or output_request.get('action') != actions[0]['action']
                or output_request.get('topology') != actions[0]['topology']
                or output_request.get('task_reference') != packet['task']
                or output_request.get('regulation') != packet['regulation']
                or output_request.get('observable_context') != packet['context']
                or output_request.get('missing_coordinate') != 1
                or output_request.get('native_authority') is not False):
            raise ValueError('assessor request scope mismatch')
        request = EpistemicRequest(str(uuid4()), s.staged_request_provenance(),
            f"{packet['task']['criterion']}:{self._predicate}", output_request['competing_identity'],
            tuple(packet['context']['values']), tuple(output_request['action']), time.monotonic() + 30.)
        self._request = request
        self._request_scope = (request.request_id, request.provenance, request.task_id, request.gap_id,
                               request.context_values, request.action, request.expires_at)
        try:
            s._register_trusted_staged_request(self, request)
        except BaseException:
            self._request = None
            raise
        return request

    def _valid_for(self, session, request, *, registering, active=False):
        if (session is not self._session or request is not self._request or request is None
                or self._packet_json is None or self._output_json is None
                or (not active and session._staged_observation is not self._window)
                or session._staged_event is not self._event
                or session.heart.tick != self._tick or time.monotonic() >= request.expires_at
                or (request.request_id, request.provenance, request.task_id, request.gap_id,
                    request.context_values, request.action, request.expires_at) != self._request_scope
                or session.components.context_manager.pending_causal_transition is not None
                or session._unresolved
                or (registering and session._staged_request is not None)
                or (not registering and session._staged_request is not request)):
            return False
        try:
            packet = self._preparation._project(session, self._field, predicate=self._predicate,
                                                active_window=self._window if active else None)
            return (json.dumps(packet, sort_keys=True, separators=(',', ':'), allow_nan=False) == self._packet_json
                    and request.context_values == tuple(packet['context']['values'])
                    and request.action == tuple(json.loads(self._output_json)['request']['action']))
        except (ValueError, TypeError, KeyError, OSError, AttributeError, StopIteration):
            return False
