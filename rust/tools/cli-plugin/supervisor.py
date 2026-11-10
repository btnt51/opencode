"""Reuse accepted containment, controls and generation cleanup without mutation."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

directory = Path(__file__).resolve().parent
accepted = directory.parent / 'cli-lifecycle'
spec = importlib.util.spec_from_file_location('accepted_plugin_supervisor', accepted / 'supervisor.py')
supervisor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervisor)
capture_spec = importlib.util.spec_from_file_location('plugin_capture', directory / 'capture.py')
capture = importlib.util.module_from_spec(capture_spec)
capture_spec.loader.exec_module(capture)
request = json.load(sys.stdin)
capture.manifest = request.pop('fixtures')
audit_output = request.pop('audit_output', None)
original = importlib.util.spec_from_file_location


def selected_spec(name, path):
    return capture_spec if name == 'lifecycle_capture' else original(name, path)


def selected_module(specification):
    return capture if specification is capture_spec else importlib.util.module_from_spec(specification)


# Scope redirection to the imported supervisor's lookup object. The original
# modules, files and global importlib loader remain unchanged.
supervisor.importlib = SimpleNamespace(util=SimpleNamespace(spec_from_file_location=selected_spec, module_from_spec=selected_module))
# exec_module would ordinarily execute the adapter a second time and clear its
# frozen manifest. This no-op loader returns the already loaded capture module.
capture_spec.loader = SimpleNamespace(exec_module=lambda module: None)
report = request['report']
report['builds'] = []
report['artifact_manifest'] = dict(report['fixture_manifest'])
request['worker'] = str(accepted / 'build-worker.ts')
result = supervisor.main(request)
result.pop('builds', None)
result.pop('artifact_manifest', None)
processes = result.pop('_process_namespaces', {})
paths = result.pop('_path_namespaces', {})
observations = result.pop('_producer_observations', [])
for row in result['cleanup']['processes']:
    row['namespace_id'] = processes.get(str(row['pid']) + ':' + row['start_identity'])
for row in result['cleanup']['owned_paths']:
    row['namespace_id'] = next((namespace for path, namespace in paths.items() if row['path'] == path or row['path'].startswith(path + '/')), None)
if audit_output is not None:
    try:
        with open(audit_output, 'x', encoding='utf8') as handle:
            json.dump(dict(schema_version=1, task='M0-R1-CLI-PLUGIN', qualification='producer_observations_only', cases=observations, cleanup=result['cleanup']), handle, indent=2, ensure_ascii=False)
            handle.write('\n')
    except OSError:
        result['failure_code'] = 'capture_failed'
        result['status'] = 'incomplete' if result['cases'] else 'blocked'
print(json.dumps(result, indent=2, ensure_ascii=False))
sys.exit(0 if result['status'] == 'complete' else 1)
