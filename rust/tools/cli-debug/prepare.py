"""Exclusive preparation, invoked only by the ROOT-run adapter."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location('debug_catalog', Path(__file__).with_name('catalog.py'))
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)
destination, payload, digest = sys.argv[1:]
raw = Path(payload).read_bytes()
if hashlib.sha256(raw).hexdigest() != digest:
    raise ValueError('redaction input changed')
context = json.load(sys.stdin)
extension = context.get('profile') == 'extension'
boundary = context.get('profile') == 'boundary'
if extension or boundary:
    extension_spec = importlib.util.spec_from_file_location('debug_copy_catalog', Path(__file__).with_name('boundary.py' if boundary else 'extension.py'))
    extension_catalog = importlib.util.module_from_spec(extension_spec)
    extension_spec.loader.exec_module(extension_catalog)
    manifest = extension_catalog.prepare(Path(destination), payload, digest, context['home'])
    manifest['prior_discovery'] = context['prior_discovery']
else:
    manifest = catalog.prepare(Path(destination), raw, context['home'])
manifest['identity'] = context['identity']
manifest['home'] = context['home']
if not (extension or boundary):
    manifest['redaction_input'] = dict(path=payload, sha256=digest)
data = (json.dumps(manifest, indent=2) + '\n').encode()
path = Path(destination) / 'manifest.json'
with path.open('xb') as handle:
    handle.write(data)
path.chmod(0o600)
report = dict(schema_version=1, task=manifest['task'], contract_version=manifest['contract_version'], mode='prepare', status='prepared', failure_code=None, identity=context['identity'], isolation=None, fixture_manifest=dict(path=str(path), sha256=hashlib.sha256(data).hexdigest()), cases=[], probes=3 if boundary else 5 if extension else 7, subcases=len(manifest['fixtures']), cleanup=dict(processes=[], owned_paths=[], retained_artifacts=[dict(path=str(path), sha256=hashlib.sha256(data).hexdigest(), reason='frozen input manifest')] + [dict(path=file['source_path'], sha256=file['sha256'], reason='frozen owned input') for fixture in manifest['fixtures'] for file in fixture['files']], complete=True))
if extension or boundary:
    report.update(discovery_profile=context['profile'], prior_discovery=manifest['prior_discovery'], prior_input_manifest=manifest['prior_input_manifest'])
print(json.dumps(report, indent=2))
