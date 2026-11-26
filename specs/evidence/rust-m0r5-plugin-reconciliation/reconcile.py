#!/usr/bin/env python3
"""Reconcile accepted plugin facets without running the product or rewriting inputs."""
import collections
import functools
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
REV = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
SUCCESS = 'specs/evidence/rust-m0r2-plugin-success/'
REJECTION = 'specs/evidence/rust-m0r3-plugin-rejections/current-public-v232/map.json.gz'
EFFECT = 'specs/evidence/rust-m0r4-plugin-effects/current-public-v232/map.json.gz'


@functools.cache
def read(path):
    raw = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(raw) if path.endswith('.gz') else raw)


@functools.cache
def binding(path):
    raw = (ROOT / path).read_bytes()
    return {'path': path, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def resolve(document, address):
    for token in address.removeprefix('/').split('/') if address else []:
        token = token.replace('~1', '/').replace('~0', '~')
        document = document[int(token)] if isinstance(document, list) else document[token]
    return document


def reference(path, address):
    if '#' in path:
        path, fragment = path.split('#', 1)
        if address and fragment and address != fragment:
            raise ValueError('Conflicting direct reference fragments')
        address = address or fragment
    resolve(read(path), address)
    return {'file': path, 'pointer': address}


def verified_bindings(value):
    if isinstance(value, list):
        return [item for child in value for item in verified_bindings(child)]
    if not isinstance(value, dict):
        return []
    result = []
    if isinstance(value.get('path'), str) and value['path'].startswith('specs/') and 'sha256' in value:
        actual = binding(value['path'])
        if actual['sha256'] != value['sha256'] or ('bytes' in value and actual['bytes'] != value['bytes']):
            raise ValueError('Accepted binding mismatch: ' + value['path'])
        result.append(actual)
    return result + [item for child in value.values() for item in verified_bindings(child)]


def index(rows, key):
    names = [key(row) for row in rows]
    duplicates = sorted(name for name, count in collections.Counter(names).items() if count > 1)
    if duplicates:
        raise ValueError('Duplicate identities: ' + repr(duplicates))
    return dict(zip(names, rows))


def compare(expected, actual, label):
    missing, extra = sorted(set(expected) - set(actual)), sorted(set(actual) - set(expected))
    if missing or extra:
        raise ValueError(json.dumps({'comparison': label, 'missing': missing, 'extra': extra}))
    return {'comparison': label, 'missing': [], 'extra': [], 'duplicates': [], 'count': len(expected)}


def source_editors():
    methods = []
    sources = []
    domains = 'agent provider model command integration mcp reference skill tool vcs websearch artifact worktree'.split()
    for domain in domains:
        path = f'packages/plugin/src/effect/{domain}.ts'
        text = subprocess.check_output(['git', '-C', str(ROOT), 'show', REV + ':' + path], text=True)
        match = re.search(r'^export interface \w+Editor \{\n(.*?)^\}', text, re.M | re.S)
        if not match:
            raise ValueError('Pinned editor declaration unavailable: ' + path)
        groups = []
        for line in match[1].splitlines():
            nested = re.match(r'^( +)readonly (\w+): \{', line)
            method = re.match(r'^( +)(\w+)(?:<.*>)?\(', line)
            if nested:
                groups = [(indent, name) for indent, name in groups if indent < len(nested[1])]
                groups.append((len(nested[1]), nested[2]))
            if method:
                prefix = [name for indent, name in groups if indent < len(method[1])]
                logical = '.'.join([('experimental.artifact' if domain == 'artifact' else domain), *prefix, method[2]])
                methods.extend(surface + '.' + logical for surface in ['effect', 'promise'])
        sources.append({'file': path, 'revision': REV, 'sha256': hashlib.sha256(text.encode()).hexdigest()})
    return index([{'id': name} for name in methods], lambda row: row['id']), sources


def main():
    inputs = []
    qualifications = []
    for suffix in ['m0r2-plugin-success', 'm0r3-plugin-rejections', 'm0r4-plugin-effects']:
        path = f'specs/rust-{suffix}-qualification.json'
        document = read(path)
        if document['status'] != 'accepted' or document['baseline']['forkRevision'] != REV or document['baseline']['release'] != '2.3.2':
            raise ValueError('Incompatible accepted baseline: ' + path)
        inputs.append(binding(path))
        inputs.extend(verified_bindings(document['evidence']))
        qualifications.append(reference(path, ''))
    inventory_path = SUCCESS + 'current-public-v232/inventory.json.gz'
    success_path = SUCCESS + 'current-public-v232/success-map.json.gz'
    editor_path = SUCCESS + 'editor-public-v232/map.json.gz'
    main_path = SUCCESS + 'desktop-main-v232/method-map.json.gz'
    exports_path = SUCCESS + 'current-public-v232/export-dispositions.json'
    inventory, success, editor, main_map, exports, rejected, effects = [read(path) for path in
        [inventory_path, success_path, editor_path, main_path, exports_path, REJECTION, EFFECT]]
    for path in [inventory_path, success_path, editor_path, exports_path, REJECTION, EFFECT]:
        if read(path)['revision'] != REV:
            raise ValueError('Inventory/facet revision mismatch: ' + path)
    if main_map['revision'] != REV:
        raise ValueError('Main inventory revision mismatch')
    native_main = read(SUCCESS + 'desktop-main-v232/run71.json.gz')
    if native_main['baseline'] != REV:
        raise ValueError('Main native receipt revision mismatch')
    if effects['status'] != 'effect-crosswalk-complete' or effects['residuals'] or rejected['mandatoryOutstanding']:
        raise ValueError('Accepted facets have outstanding required dispositions')
    expected = {}
    for namespace, rows in [('context', inventory['contexts']), ('callback-editor', editor['rows'])]:
        expected.update({namespace + ':' + key: value for key, value in index(rows, lambda row: row['id']).items()})
    expected.update({'main:' + name: value for name, value in main_map['methods'].items()})
    helpers = {(item['source'], item['method']) for item in exports['consumerMethodSummary']['methods']}
    helper_exports = {}
    for i, row in enumerate(exports['rows']):
        if not isinstance(row.get('methods'), list):
            continue
        for j, method in enumerate(row['methods']):
            if not isinstance(method, dict):
                continue
            identity = (row['canonical']['file'], method['method'])
            if identity in helpers:
                helper_exports.setdefault(identity, []).append((row, reference(exports_path, f'/rows/{i}/methods/{j}')))
    compare(helpers, helper_exports, 'canonical consumer helpers')
    actual_effects = index(effects['rows'], lambda row: row['denominator'] + ':' + row['id'])
    helper_effects = {}
    for row in effects['rows']:
        if row['denominator'] != 'consumer-helper':
            continue
        matches = [identity for identity, members in helper_exports.items()
                   if any(row['id'] == member['id'] + '.' + identity[1] for member, _ in members)]
        if len(matches) != 1:
            raise ValueError('Unresolved effect helper identity: ' + row['id'])
        helper_effects[matches[0]] = row
        expected['consumer-helper:' + row['id']] = helper_exports[matches[0]]
    checks = [compare(expected, actual_effects, 'all source/success identities vs effects')]
    for row in success['rows']:
        if not row.get('qualification'):
            raise ValueError('Missing success disposition: ' + row['id'])
    for row in editor['rows']:
        if not row.get('status'):
            raise ValueError('Missing editor success disposition: ' + row['id'])
    for name, row in main_map['methods'].items():
        if not row.get('kind'):
            raise ValueError('Missing Main success disposition: ' + name)
    source_editor_ids, source_editor_bindings = source_editors()
    checks.append(compare(source_editor_ids, index(editor['rows'], lambda row: row['id']), 'independent pinned editor declarations'))
    checks.append(compare(helpers, helper_effects, 'canonical helper identities vs effects'))
    workspace_aliases = index(inventory['aliases'], lambda row: row['id'])
    export_rows = index(exports['rows'], lambda row: row['id'])
    checks.append(compare(workspace_aliases, export_rows, 'independent extracted export aliases vs dispositions'))
    success_index = index(success['rows'], lambda row: 'context:' + row['id'])
    checks.append(compare({'context:' + row['id'] for row in inventory['contexts']}, success_index, 'source context IDs vs success'))
    rejected_index = index(rejected['rows'], lambda row: ('callback-editor:' + row['id'][7:] if row['id'].startswith('editor.') else 'main:' + row['id'] if row['id'].startswith('main.') else 'context:' + row['id']))
    non_helpers = {key: value for key, value in expected.items() if not key.startswith('consumer-helper:')}
    main_raw = 'main:main.client.rpc.call'
    checks.append(compare(set(non_helpers) - {main_raw}, rejected_index, 'normalized accepted rejection IDs'))
    facets = []
    for key in sorted(expected):
        namespace, name = key.split(':', 1)
        effect_i = next(i for i, row in enumerate(effects['rows']) if row['denominator'] + ':' + row['id'] == key)
        links = {'effects': reference(EFFECT, f'/rows/{effect_i}')}
        if namespace == 'context':
            links['source'] = reference(inventory_path, '/contexts/' + str(next(i for i, row in enumerate(inventory['contexts']) if row['id'] == name)))
            links['success'] = reference(success_path, '/rows/' + str(next(i for i, row in enumerate(success['rows']) if row['id'] == name)))
        if namespace == 'callback-editor':
            links['success'] = reference(editor_path, '/rows/' + str(next(i for i, row in enumerate(editor['rows']) if row['id'] == name)))
        if namespace == 'main':
            links['success'] = reference(main_path, '/methods/' + name)
        if namespace == 'consumer-helper':
            identity = next(identity for identity, row in helper_effects.items() if row['id'] == name)
            links['success'] = [link for _, link in helper_exports[identity]]
            links['rejection'] = reference(REJECTION, '/helpers')
        elif key in rejected_index:
            rejection_id = 'editor.' + name if namespace == 'callback-editor' else name
            links['rejection'] = reference(REJECTION, '/rows/' + str(next(i for i, row in enumerate(rejected['rows']) if row['id'] == rejection_id)))
            if not rejected_index[key]['rejectionStatus'] or not rejected_index[key]['orderingStatus']:
                raise ValueError('Missing rejection/ordering disposition: ' + key)
        elif key == main_raw:
            links['rejection'] = reference(REJECTION, '/compoundSupplementRows/' + str(next(i for i, row in enumerate(rejected['compoundSupplementRows']) if row['id'] == name)))
        if not actual_effects[key]['effectDisposition']:
            raise ValueError('Missing effect disposition: ' + key)
        facets.append({'key': key, 'facets': links})
    compound_ids = {'tui.client.rpc.call', 'gui.client.rpc.call', 'main.client.rpc.call'}
    checks.append(compare(compound_ids, index(rejected['compoundSupplementRows'], lambda row: row['id']), 'raw RPC compound properties'))
    checks.append(compare(compound_ids, index(effects['compoundSupplementRows'], lambda row: row['id']), 'effect raw RPC compound properties'))
    workspace_only = [row['id'] for row in exports['rows'] if row['disposition'] == 'workspace-only-not-shipped']
    if len(export_rows) != 633 or len(workspace_only) != 54 or len(export_rows) - len(workspace_only) != 579 or len(helpers) != 19:
        raise ValueError('Export/helper denominator mismatch')
    historical_path = 'specs/evidence/rust-m0r1-plugin-surface/public/expected-inventory.json'
    historical = read(historical_path)
    return {'contract': 'vREC1', 'requirements': ['REC01', 'REC02', 'REC03'], 'story': '1-046', 'task': 'M0.53.r05',
            'revision': REV, 'release': '2.3.2', 'status': 'reconciled', 'qualifications': qualifications,
            'inputs': sorted({item['path']: item for item in inputs}.values(), key=lambda item: item['path']),
            'independentPinnedEditorSources': source_editor_bindings, 'comparisons': checks,
            'mainRevisionProvenance': {
                'revision': REV,
                'basis': 'Main map revision and native receipt baseline explicitly equal the pinned revision; accepted 1-037 qualification also binds both artifact hashes.',
                'qualification': reference('specs/rust-m0r2-plugin-success-qualification.json', '/baseline'),
                'mapBinding': reference('specs/rust-m0r2-plugin-success-qualification.json', '/evidence/desktopMainMethods'),
                'nativeBinding': reference('specs/rust-m0r2-plugin-success-qualification.json', '/evidence/nativeExecution')},
            'counts': dict(collections.Counter(key.split(':', 1)[0] for key in expected)), 'facets': facets,
            'compoundProperties': [{'id': name, 'alreadyInMain': name.startswith('main.'),
                                    'scope': 'Main exact raw request observed; GUI/TUI shared SDK transport/source only, no direct per-host raw invocation credit.',
                                    'effects': reference(EFFECT, '/compoundSupplementRows/' + str(next(i for i, row in enumerate(effects['compoundSupplementRows']) if row['id'] == name)))} for name in sorted(compound_ids)],
            'exports': {'workspaceIdentities': 633, 'publicIdentities': 579, 'workspaceOnly': workspace_only,
                        'dispositions': dict(collections.Counter(row['disposition'] for row in exports['rows'])),
                        'canonicalHelpers': 19, 'callableDeclarationRows': len(inventory['rows']), 'references': len(inventory['references']),
                        'aliases': len(inventory['aliases']), 'boundaryOccurrences': len(inventory['boundaries']),
                        'scope': 'Declarations/references/types/aliases are separate source denominators, not extra public method runtime cases.'},
            'optionalBoundaries': rejected['optionalKBoundaries'],
            'historical': {'inventory': binding(historical_path), 'revision': historical['baseline_commit'], 'counts': historical['counts'],
                           'scope': '1-017 historical source baseline; kept separate from current 2.3.2 runtime/source denominators, not compared as current IDs.'},
            'missing': [], 'extra': [], 'duplicates': [],
            'limits': ['Facet pointers retain accepted observation scopes; joins do not create additional runtime observations.',
                       'Controlled HTTP, real services, native Linux desktop, aliases and source-only optional boundaries remain distinct.']}


if __name__ == '__main__':
    json.dump(main(), sys.stdout, separators=(',', ':'), sort_keys=True)
    sys.stdout.write('\n')
