"""Auth adapter over immutable accepted lifecycle containment and cleanup."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

directory = Path(__file__).resolve().parent
accepted = directory.parent / 'cli-lifecycle'
spec = importlib.util.spec_from_file_location('accepted_auth_supervisor', accepted / 'supervisor.py')
supervisor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervisor)
capture_spec = importlib.util.spec_from_file_location('auth_capture', directory / 'capture.py')
capture = importlib.util.module_from_spec(capture_spec)
capture_spec.loader.exec_module(capture)
request = json.load(sys.stdin)
capture.manifest = request.pop('fixtures')
audit_output = request.pop('audit_output', None)
original = importlib.util.spec_from_file_location
supervisor.importlib = SimpleNamespace(util=SimpleNamespace(spec_from_file_location=lambda name, path: capture_spec if name == 'lifecycle_capture' else original(name, path), module_from_spec=lambda selected: capture if selected is capture_spec else importlib.util.module_from_spec(selected)))
capture_spec.loader = SimpleNamespace(exec_module=lambda module: None)
request['worker'] = str(accepted / 'build-worker.ts')
report = request['report']
report['builds'] = []
report['artifact_manifest'] = dict(report['fixture_manifest'])
validation_spec = importlib.util.spec_from_file_location('auth_validation', directory / 'validation.py')
validation = importlib.util.module_from_spec(validation_spec)
validation_spec.loader.exec_module(validation)
try:
    validation.validate(capture.manifest)
    result = supervisor.main(request)
except (KeyError, TypeError, ValueError):
    report['failure_code'] = 'fixture_unverified'
    result = report
result.pop('builds', None)
result.pop('artifact_manifest', None)
processes = result.pop('_process_namespaces', {})
paths = result.pop('_path_namespaces', {})
observations = result.pop('_producer_observations', [])
for row in result['cleanup']['processes']:
    row['namespace_id'] = processes.get(str(row['pid']) + ':' + row['start_identity'])
for row in result['cleanup']['owned_paths']:
    row['namespace_id'] = next((namespace for path, namespace in paths.items() if row['path'] == path or row['path'].startswith(path + '/')), None)
try:
    for fixture in capture.manifest['fixtures']:
        for item in fixture['files']:
            source = Path(item['source_path'])
            if source.is_symlink() or not source.is_file() or source.stat().st_mode & 0o7777 != item['mode'] or hashlib.sha256(source.read_bytes()).hexdigest() != item['sha256']:
                raise ValueError('fixture changed')
    reference = result['fixture_manifest']
    if hashlib.sha256(Path(reference['path']).read_bytes()).hexdigest() != reference['sha256']:
        raise ValueError('manifest changed')
except (OSError, ValueError):
    result['failure_code'] = 'fixture_unverified'
    result['status'] = 'blocked'
if audit_output is not None:
    try:
        with open(audit_output, 'x', encoding='utf8') as handle:
            json.dump(dict(schema_version=1, task='M0-R1-CLI-AUTH', qualification='producer_observations_only', cases=observations, cleanup=result['cleanup']), handle, indent=2)
            handle.write('\n')
        result['cleanup']['retained_artifacts'].append(dict(path=audit_output, sha256=hashlib.sha256(Path(audit_output).read_bytes()).hexdigest(), reason='owned producer process-generation audit'))
    except OSError:
        result['failure_code'] = 'capture_failed'
        result['status'] = 'blocked'
success = result['status'] == 'complete' and result['failure_code'] is None
result['status'] = 'captured' if success else 'blocked'
print(json.dumps(result, indent=2, ensure_ascii=False))
sys.exit(0 if success else 1)
