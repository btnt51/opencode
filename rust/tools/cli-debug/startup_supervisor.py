"""Debug discovery routing over accepted containment, identity and cleanup."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

directory = Path(__file__).resolve().parent
accepted = directory.parent / 'cli-lifecycle'
spec = importlib.util.spec_from_file_location('accepted_debug_supervisor', accepted / 'supervisor.py')
supervisor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervisor)
capture_spec = importlib.util.spec_from_file_location('debug_capture', directory / 'startup_capture.py')
capture = importlib.util.module_from_spec(capture_spec)
capture_spec.loader.exec_module(capture)
request = json.load(sys.stdin)
capture.manifest = request.pop('fixtures')
audit_output = request.pop('audit_output')
original = importlib.util.spec_from_file_location
supervisor.importlib = SimpleNamespace(util=SimpleNamespace(spec_from_file_location=lambda name, path: capture_spec if name == 'lifecycle_capture' else original(name, path), module_from_spec=lambda selected: capture if selected is capture_spec else importlib.util.module_from_spec(selected)))
capture_spec.loader = SimpleNamespace(exec_module=lambda module: None)
request['worker'] = str(accepted / 'build-worker.ts')
report = request['report']
mode = report['mode']
# The accepted supervisor's source-only collection branch is named run.
# Preflight remains its unmodified isolation-only branch.
if mode == 'discover':
    report['mode'] = 'run'
report['builds'] = []
report['artifact_manifest'] = dict(report['fixture_manifest'])
result = supervisor.main(request)
result['mode'] = mode
result.pop('builds', None)
result.pop('artifact_manifest', None)
processes = result.pop('_process_namespaces', {})
paths = result.pop('_path_namespaces', {})
observations = result.pop('_producer_observations', [])
for row in result['cleanup']['processes']:
    row['namespace_id'] = processes.get(str(row['pid']) + ':' + row['start_identity'])
for row in result['cleanup']['owned_paths']:
    row['namespace_id'] = next((namespace for path, namespace in paths.items() if row['path'] == path or row['path'].startswith(path + '/')), None)
known_paths = {row['path'] for row in result['cleanup']['owned_paths']}
for case in result['cases']:
    for item in case.get('generated_physical_paths', []):
        if item['path'] not in known_paths:
            result['cleanup']['owned_paths'].append(dict(**item, removed=not os.path.lexists(item['path']), namespace_id=case['namespace_id']))
            known_paths.add(item['path'])
result['cleanup']['owned_paths'].sort(key=lambda row: row['path'])
if not all(row['removed'] for row in result['cleanup']['owned_paths']):
    result['cleanup']['complete'] = False
    result['failure_code'] = 'cleanup_failed'
    result['status'] = 'incomplete'
try:
    for fixture in capture.manifest['fixtures']:
        for item in fixture['files']:
            source = Path(item['source_path'])
            if source.is_symlink() or not source.is_file() or source.stat().st_mode & 0o7777 != item['mode'] or hashlib.sha256(source.read_bytes()).hexdigest() != item['sha256']:
                raise ValueError('fixture changed')
    reference = result['fixture_manifest']
    if hashlib.sha256(Path(reference['path']).read_bytes()).hexdigest() != reference['sha256']:
        raise ValueError('manifest changed')
    payload = capture.manifest.get('prior_input_manifest') or capture.manifest['redaction_input']
    if hashlib.sha256(Path(payload['path']).read_bytes()).hexdigest() != payload['sha256']:
        raise ValueError('reference input changed')
    for fixture in capture.manifest['fixtures']:
        for item in fixture['files']:
            reference = item.get('source_reference')
            if reference is not None:
                original = Path(reference['source_path'])
                if original.is_symlink() or not original.is_file() or original.stat().st_mode & 0o7777 != reference['mode'] or hashlib.sha256(original.read_bytes()).hexdigest() != reference['sha256']:
                    raise ValueError('prior input changed')
except (OSError, ValueError):
    result['failure_code'] = 'fixture_unverified'
    result['status'] = 'incomplete' if result['cases'] else 'blocked'
reference_input = capture.manifest.get('prior_input_manifest') or capture.manifest['redaction_input']
result['cleanup']['retained_artifacts'].extend([dict(path=result['fixture_manifest']['path'], sha256=result['fixture_manifest']['sha256'], reason='pre-existing frozen discovery manifest'), dict(path=reference_input['path'], sha256=reference_input['sha256'], reason='immutable prior input manifest' if capture.manifest.get('prior_input_manifest') else 'ROOT owned redaction input')] + [dict(path=item['source_path'], sha256=item['sha256'], reason='pre-existing frozen owned input') for fixture in capture.manifest['fixtures'] for item in fixture['files']])
prior_sources = {item['source_reference']['source_path']: item['source_reference'] for fixture in capture.manifest['fixtures'] for item in fixture['files'] if 'source_reference' in item}
result['cleanup']['retained_artifacts'].extend(dict(path=path, sha256=reference['sha256'], reason='immutable original ' + reference['prior_case_id'] + ' input') for path, reference in prior_sources.items())
try:
    with open(audit_output, 'x', encoding='utf8') as handle:
        json.dump(dict(schema_version=1, task=report['task'], qualification='producer_observations_only', cases=observations, cleanup=result['cleanup']), handle, indent=2)
        handle.write('\n')
    result['cleanup']['retained_artifacts'].append(dict(path=audit_output, sha256=hashlib.sha256(Path(audit_output).read_bytes()).hexdigest(), reason='owned producer process-generation audit'))
except OSError:
    result['failure_code'] = 'capture_failed'
    result['status'] = 'incomplete' if result['cases'] else 'blocked'
success = result['status'] == 'complete' and result['failure_code'] is None
if success:
    result['status'] = 'preflight_verified' if mode == 'preflight' else 'captured'
result['qualification'] = 'discovery_only'
print(json.dumps(result, indent=2, ensure_ascii=False))
sys.exit(0 if success else 1)
