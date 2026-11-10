"""Root-run preparation of owned, exclusively created frozen public inputs."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path


def load(name):
    spec = importlib.util.spec_from_file_location('auth_prepare_' + name, Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--baseline', required=True)
    args = parser.parse_args()
    destination = Path(args.output)
    baseline = Path(args.baseline)
    if not destination.is_absolute() or str(destination.resolve()) != str(destination) or destination.exists() or not baseline.is_absolute() or not baseline.is_dir():
        parser.error('output must be a new canonical absolute directory; baseline must exist')
    inputs = load('inputs')
    catalog = load('catalog')
    destination.mkdir(mode=0o700)
    fixtures = []
    for identifier in inputs.CASES:
        plan = catalog.build(identifier, inputs.form)
        declared = []
        for sandbox, (data, mode) in inputs.files(identifier, os.environ.get('HOME')).items():
            path = destination / identifier / Path(sandbox).relative_to('/sandbox')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as handle:
                handle.write(data)
            path.chmod(mode)
            declared.append(dict(source_path=str(path), sandbox_path=sandbox, mode=mode, sha256=hashlib.sha256(data).hexdigest()))
        environment = dict(BROWSER='/sandbox/config/owned-browser', XDG_CURRENT_DESKTOP='X-Generic')
        if inputs.configuration(identifier)['environment']:
            environment['OWNED_AUTH_TOKEN'] = 'owned-environment-key'
        fixtures.append(dict(case_id=identifier, provenance='owned_synthetic', files=declared, environment_overlay=environment, observation_paths=catalog.PATHS, initial_accounts=[], aliases=plan.aliases, steps=plan.steps))
    manifest = dict(schema_version=1, task='M0-R1-CLI-AUTH', contract_version='1.5', baseline_commit=inputs.PIN, fixtures=fixtures)
    raw = (json.dumps(manifest, indent=2, ensure_ascii=False) + '\n').encode()
    path = destination / 'manifest.json'
    with path.open('xb') as handle:
        handle.write(raw)
    path.chmod(0o600)
    print(json.dumps(dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), cases=len(fixtures)), indent=2))


if __name__ == '__main__':
    main()
