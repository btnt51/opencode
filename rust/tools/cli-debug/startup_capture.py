"""Startup-only readiness adapter over the accepted capture transport."""
import base64
import importlib.util
import json
from pathlib import Path
import time

spec = importlib.util.spec_from_file_location('startup_accepted_capture', Path(__file__).with_name('capture.py'))
accepted = importlib.util.module_from_spec(spec)
spec.loader.exec_module(accepted)
manifest = None


class Scenario(accepted.Scenario):
    def request(self, step, index):
        if step.get('readiness_boundary') and 'action_id' not in step:
            for attempt in range(1, 26):
                capture = super().request(dict(step, id=step['id'] + '-attempt-' + str(attempt).zfill(2), action_id=step['id'], startup_attempt=attempt), index)
                result = capture['result']
                try:
                    body = json.loads(base64.b64decode(result['body_base64']))
                    valid = isinstance(body, dict) and isinstance(body.get('version'), str) and type(body.get('pid')) is int and body['pid'] > 0 and isinstance(body.get('urls'), list) and all(isinstance(url, str) for url in body['urls']) and isinstance(body.get('paths'), dict) and isinstance(body['paths'].get('tmp'), str)
                except (ValueError, TypeError):
                    valid = False
                if result.get('timed_out') or result.get('output_limited') or not valid or result['status'] not in [200, 503]:
                    raise accepted.transport.Failure('readiness_failed')
                capture['location_headers'] = []
                if result['status'] == 200:
                    return capture
                if attempt < 25:
                    time.sleep(.2)
            raise accepted.transport.Failure('readiness_exhausted')
        capture = super().request(step, index)
        if step['path'].startswith('/api/integration?') and capture['result']['status'] not in [200, 503]:
            raise accepted.transport.Failure('activation_boundary_failed')
        if step['path'].startswith('/api/integration?') and capture['result']['status'] == 200:
            try:
                json.loads(base64.b64decode(capture['result']['body_base64']))
            except (ValueError, TypeError):
                raise accepted.transport.Failure('activation_boundary_failed')
        if step['path'].startswith('/api/plugin?'):
            result = capture['result']
            if result['status'] != 200:
                raise accepted.transport.Failure('activation_boundary_failed')
            inventory = json.loads(base64.b64decode(result['body_base64']))['data']
            states = {item['id']: item.get('state', {}).get('status') for item in inventory}
            if 'failed' in states.values() or not all(states.get(key) == 'active' for key in ['opencode.agent', 'opencode.config.agent', 'opencode.config.reference', 'opencode.config.compatibility', 'opencode.config.worktree']):
                raise accepted.transport.Failure('activation_boundary_failed')
        return capture

    def activation_boundary(self, step, index, action):
        super().activation_boundary(step, index, action)
        if not self.case['activation_boundary']['succeeded']:
            raise accepted.transport.Failure('activation_boundary_failed')


def run(*args):
    accepted.manifest = manifest
    accepted.Scenario = Scenario
    return accepted.run(*args)
