"""Three verified-copy inputs for the v0.4 activation-boundary discovery."""
import hashlib
import json
from pathlib import Path

PIN = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
PRIOR_SHA = '5aaeaaeb0f5e148c2647c5b180d4f4b8d298e14fb883fea3079b28fb20a3bcd3'
CASES = [('V01', 'E01'), ('V02', 'E04'), ('V03', 'E05')]


def prepare(destination, prior_path, prior_sha, home):
    source = Path(prior_path)
    if prior_sha != PRIOR_SHA or not source.is_absolute() or source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != prior_sha:
        raise ValueError('prior manifest unverified')
    prior = json.loads(source.read_bytes())
    if prior['task'] != 'M0-R1-CLI-DEBUG-DISCOVERY' or prior['contract_version'] != '0.3' or prior['baseline_commit'] != PIN or prior['home'] != home:
        raise ValueError('prior identity mismatch')
    destination.mkdir(mode=0o700)
    fixtures = []
    for identifier, original_id in CASES:
        original = next(item for item in prior['fixtures'] if item['case_id'] == original_id)
        environment = dict(original['environment_overlay'])
        launch = dict(original['server_launch_environment'])
        if identifier == 'V01':
            environment['OPENCODE_CONFIG'] = '/sandbox/cwd/relative/explicit.json'
            launch['OPENCODE_CONFIG'] = '/sandbox/cwd/relative/explicit.json'
        declared = []
        for item in original['files']:
            path = Path(item['source_path'])
            if path != source.parent / original_id / Path(item['sandbox_path']).relative_to('/sandbox') or path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o7777 != item['mode']:
                raise ValueError('prior file unverified')
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != item['sha256']:
                raise ValueError('prior file changed')
            target = destination / identifier / Path(item['sandbox_path']).relative_to('/sandbox')
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as handle:
                handle.write(data)
            target.chmod(item['mode'])
            declared.append(dict(source_path=str(target), sandbox_path=item['sandbox_path'], mode=item['mode'], sha256=item['sha256'], meaning='immutable copied ' + original_id + ' input', source_reference=dict(source_path=item['source_path'], sha256=item['sha256'], mode=item['mode'], prior_case_id=original_id, manifest_path=prior_path, manifest_sha256=prior_sha)))
        steps = []
        for kind, values in [('server_launch', dict(argv=['serve', '--service'])), ('http', dict(path='/api/integration?location%5Bdirectory%5D=%2Fsandbox%2Fcwd', activation_boundary=True, startup_attempts=5, retry_delay_ms=200, timeout_ms=10000)), ('http', dict(path='/api/plugin?location%5Bdirectory%5D=%2Fsandbox%2Fcwd')), ('http', dict(path='/api/config?location%5Bdirectory%5D=%2Fsandbox%2Fcwd')), ('http', dict(path='/api/agent?location%5Bdirectory%5D=%2Fsandbox%2Fcwd')), ('cli', dict(argv=['debug', 'config'])), ('cli', dict(argv=['debug', 'agents'])), ('http', dict(path='/api/config?location%5Bdirectory%5D=%2Fsandbox%2Fcwd')), ('http', dict(path='/api/agent?location%5Bdirectory%5D=%2Fsandbox%2Fcwd'))]:
            step = dict(id=identifier + '-' + str(len(steps) + 1).zfill(3), kind=kind, **values)
            if kind == 'http':
                step.update(method='GET', body=None, target='managed')
            if kind == 'cli':
                step.update(stream_mode='pipe', environment_overlay={}, pty=None)
            steps.append(step)
        fixtures.append(dict(case_id=identifier, probe_id=identifier, subcase_id='default', provenance='owned_synthetic', files=declared, environment_overlay=environment, server_launch_environment=launch, observation_paths=original['observation_paths'], aliases=[], steps=steps, prior_environment_reference=dict(manifest_path=prior_path, manifest_sha256=prior_sha, case_id=original_id, environment_overlay=original['environment_overlay'], server_launch_environment=original['server_launch_environment'])))
    return dict(schema_version=1, task='M0-R1-CLI-DEBUG-DISCOVERY', contract_version='0.4', discovery_profile='boundary', baseline_commit=PIN, fixtures=fixtures, prior_input_manifest=dict(path=prior_path, sha256=prior_sha, case_ids=[item[1] for item in CASES]))
