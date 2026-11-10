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
manifest = catalog.prepare(Path(destination), raw, context['home'])
manifest['identity'] = context['identity']
manifest['home'] = context['home']
manifest['redaction_input'] = dict(path=payload, sha256=digest)
data = (json.dumps(manifest, indent=2) + '\n').encode()
path = Path(destination) / 'manifest.json'
with path.open('xb') as handle:
    handle.write(data)
path.chmod(0o600)
print(json.dumps(dict(schema_version=1, task=manifest['task'], contract_version='0.2', mode='prepare', status='prepared', failure_code=None, identity=context['identity'], isolation=None, fixture_manifest=dict(path=str(path), sha256=hashlib.sha256(data).hexdigest()), cases=[], probes=7, subcases=len(manifest['fixtures']), cleanup=dict(processes=[], owned_paths=[], retained_artifacts=[dict(path=str(path), sha256=hashlib.sha256(data).hexdigest(), reason='frozen input manifest')] + [dict(path=file['source_path'], sha256=file['sha256'], reason='frozen owned input') for fixture in manifest['fixtures'] for file in fixture['files']], complete=True)), indent=2))
