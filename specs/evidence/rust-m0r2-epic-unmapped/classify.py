#!/usr/bin/env python3
"""Classify original unlinked declarations without transferring cross-version behavior."""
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
CORPUS = 'a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3'
HISTORICAL = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
CURRENT = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
SURFACE = 'specs/evidence/rust-m0r1-plugin-surface/'
RECONCILIATION = 'specs/evidence/rust-m0r5-plugin-reconciliation/map.json.gz'
CLI = 'specs/evidence/rust-m0r1-command-reconciliation/catalog1.json'
CLI_FROZEN = 'specs/evidence/rust-m0r5-cli-completeness/projection.json'
PLATFORM = 'specs/evidence/rust-m0r1-platform-support/candidate1.json'
AVAILABILITY = 'specs/evidence/rust-m0r4-platform-availability/projection.json'


@functools.cache
def git(object_name):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', object_name])


@functools.cache
def load(path):
    data = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(data) if path.endswith('.gz') else data)


@functools.cache
def binding(path):
    data = (ROOT / path).read_bytes()
    return {'path': path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def resolve(value, address):
    for token in address.removeprefix('/').split('/') if address else []:
        key = token.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def reference(path, address=''):
    resolve(load(path), address)
    return {**binding(path), 'pointer': address}


def tokens(text):
    return re.findall(r'\w+|[^\w\s]', text)


def required_qualification(path):
    document = load(path)
    if document['status'] != 'accepted':
        raise ValueError('Unaccepted authority: ' + path)
    return reference(path)


def normalized_context(entity):
    parts = entity.get('literal_path', [])
    if 'Context' not in parts:
        return None
    return '.'.join(parts[parts.index('Context') + 1:])


def plugin(feature, historical_entities, proof_index, source_index, current_facets, current_contexts):
    family, path = feature['family'], feature['path']
    historical_path = path.replace('.callback.input.', '.')
    entities = historical_entities.get((family, historical_path), [])
    proofs = [(i, proof) for i, proof in proof_index.get(feature['source']['path'], [])
              if proof['git_blob'] == feature['source']['blob']
              and proof['line_start'] <= feature['source']['line'] <= proof['line_end']]
    declaration_refs = [reference(SURFACE + 'public/expected-inventory.json', '/entities/' + str(i)) for i, _ in entities]
    source_refs = [reference(SURFACE + 'extraction/proofs-private.json', '/proofs/' + str(i)) for i, _ in proofs]
    if feature['source']['path'] in source_index:
        source_refs.append(reference(SURFACE + 'extraction/source-index.json', '/sources/' + str(source_index[feature['source']['path']])))
    callable_declaration = bool(feature['signatures']) or any(entity['kind'] in ['callable', 'editor-member', 'callable-object'] for _, entity in entities)
    status = 'source-only' if callable_declaration else 'non-callable declaration/container'
    why = ('Historical signature or callback contract is source evidence; Original behavioral facets remain unknown.' if callable_declaration else
           'Historical value/container/opaque declaration is not counted as an independently executed callable.')
    if not declaration_refs and not source_refs:
        status = 'scoped blocker'
        why = 'Exact historical source is retained, but no matching 1-017 entity/proof interval was resolved; no name-only inventory coverage is inferred.'
    namespace, current_name = 'context', family + '.' + path
    if '.transform.callback.input.' in path:
        namespace = 'callback-editor'
        current_name = family + '.' + path.replace('.transform.callback.input.', '.')
    key = namespace + ':' + current_name
    related = current_facets.get(key)
    current = {'version': '2.3.2', 'revision': CURRENT, 'status': 'relationship-only', 'historicalRuntimeTransfer': False}
    if related:
        index, facet = related
        current['evidence'] = reference(RECONCILIATION, '/facets/' + str(index))
        current['currentKey'] = key
        current['why'] = 'Exact current identity has its own accepted success/error/effect pointers. This is independent current evidence, not a historical runtime upgrade.'
        signature_entry = current_contexts.get(current_name) if namespace == 'context' else None
        signature_row = signature_entry[1] if signature_entry else None
        equivalent = bool(signature_row and feature['signatures'] and
                          [tokens(x) for x in feature['signatures']] == [tokens(x) for x in signature_row['signatures']])
        current['declarationWordEquivalent'] = equivalent
        current['equivalenceScope'] = 'Full ordered signature word/punctuation tokens only; receiver implementation, dependencies and old runtime behavior are not transferred.'
        if signature_entry:
            current['signatureSource'] = reference('specs/evidence/rust-m0r2-plugin-success/current-public-v232/inventory.json.gz', '/contexts/' + str(signature_entry[0]))
        if equivalent:
            current['signatureTokenSHA256'] = hashlib.sha256(json.dumps([tokens(x) for x in feature['signatures']], separators=(',', ':')).encode()).hexdigest()
        current['independentOutcome'] = 'Accepted current facets at their own exact boundaries; no broader behavior claim.'
    elif callable_declaration and '.return.' not in path:
        current['status'] = 'version-limited/removed'
        current['why'] = 'Historical callable spelling has no exact identity in the complete current facet inventory; removal/reshape is version-limited, not an identified missing current implementation.'
    else:
        current['why'] = 'Historical container or returned-control boundary is not a current top-level method identity; no runtime assertion from family/name resemblance.'
    return {'status': status, 'why': why, 'owner': 'M0.53 historical public-contract owner',
            'historicalInventory': declaration_refs, 'historicalElementSources': source_refs, 'currentAssessment': current}


def cli(feature, catalog, frozen):
    token = feature['path']
    matches = [(i, row) for i, row in enumerate(catalog['command_rows']) if row['path'] and row['path'][-1] == token]
    evidence = []
    cell_index = {row['id']: i for i, row in enumerate(frozen['cells'])}
    for i, row in matches:
        cases = [item for values in row['memberships'].values() for item in values]
        evidence.append({'commandPath': row['path'], 'kind': row['kind'], 'contract': reference(CLI, '/command_rows/' + str(i)),
                         'frozenCellReferences': [reference(CLI_FROZEN, '/cells/' + str(cell_index[item['id']])) for item in cases if item['id'] in cell_index]})
    return {'status': 'relationship-only' if matches else 'scoped blocker',
            'owner': 'M0.30 command/parameter owner',
            'why': 'Original lexer token is related only to exact terminal segments of real command paths. Nested paths and aliases are not promoted to standalone commands; case argv and K/N scope remain authoritative.' if matches else 'No exact real command terminal token is resolved; historical token behavior remains unqualified.',
            'commandRelationships': evidence,
            'currentAssessment': {'status': 'relationship-only', 'historicalRuntimeTransfer': False,
                                  'version': 'Authority-specific historical CLI profiles; no automatic 2.3.2 runtime transfer',
                                  'why': 'Frozen 969-cell card is evidence only for each exact retained command/argv/platform case.'}}


def platform(feature, declared, availability):
    dimensions = json.loads(feature['path'])
    matches = [(i, row) for i, row in enumerate(declared['rows']) if row.get('lane') == 'bun-cli' and row.get('raw_build_dimensions') == dimensions]
    if len(matches) != 1:
        raise ValueError('Ambiguous declared release tuple: ' + feature['id'])
    i, row = matches[0]
    j, available = next((j, item) for j, item in enumerate(availability['rows']) if item['tupleId'] == row['id'])
    active = available['scopeClass'] == 'active-native'
    return {'status': 'source-only' if active else 'deferred platform', 'owner': 'M0.36 approved platform rollout',
            'why': 'Build-target declaration is separate from exact launch/capability observations and their version restrictions.' if active else 'Exact tuple is explicitly deferred outside the approved ARM64-only rollout; this is not an operative Linux ARM64 mandatory gap.',
            'declaredTuple': reference(PLATFORM, '/rows/' + str(i)), 'availability': reference(AVAILABILITY, '/rows/' + str(j)),
            'currentAssessment': {'status': 'source-only' if active else 'deferred platform', 'tupleID': row['id'],
                                  'version': '2.0.16 authority; later 2.3.2 profiles retain separate scopes', 'historicalRuntimeTransfer': False,
                                  'availability': available['availability']}}


def main():
    evidence = json.loads(git(CORPUS + ':rust/baseline.evidence.json'))
    baseline = json.loads(git(CORPUS + ':rust/baseline.behavior.json'))
    linked = {mapping['feature_id'] for claim in evidence['claims'] for mapping in claim.get('mappings', [])}
    features = [(i, row) for i, row in enumerate(baseline['features']) if row['id'] not in linked]
    expected = {'tui': 325, 'effect': 201, 'promise': 201, 'cli': 38, 'package': 41, 'platform': 12}
    if len(features) != 818 or dict(collections.Counter(row['family'] for _, row in features)) != expected:
        raise ValueError('Wrong original unlinked corpus')
    authorities = [required_qualification(path) for path in [
        'specs/rust-m0-64-r01-epic-traceability-qualification.json', 'specs/rust-m0r5-plugin-reconciliation-qualification.json',
        'specs/rust-m0r1-plugin-surface-qualification.json', 'specs/rust-m0r5-cli-completeness-qualification.json',
        'specs/rust-m0r4-platform-availability-qualification.json']]
    historical = load(SURFACE + 'public/expected-inventory.json')
    manifest = load(SURFACE + 'public/manifest.json')
    original_inventory_binding = next(item for item in manifest['artifacts'] if item['name'] == 'expected-inventory.json')
    if binding(SURFACE + 'public/expected-inventory.json')['sha256'] != original_inventory_binding['sha256'] or historical['baseline_commit'] != HISTORICAL:
        raise ValueError('Wrong actual historical public inventory')
    historical_entities = collections.defaultdict(list)
    for i, entity in enumerate(historical['entities']):
        path = normalized_context(entity)
        if path is not None:
            historical_entities[(entity['surface'], path)].append((i, entity))
    proof_index = collections.defaultdict(list)
    for i, proof in enumerate(load(SURFACE + 'extraction/proofs-private.json')['proofs']):
        proof_index[proof['path']].append((i, proof))
    source_index = {row['path']: i for i, row in enumerate(load(SURFACE + 'extraction/source-index.json')['sources'])}
    current_map = load(RECONCILIATION)
    current_facets = {row['key']: (i, row) for i, row in enumerate(current_map['facets'])}
    if current_map['revision'] != CURRENT or current_map['status'] != 'reconciled' or len(current_facets) != 1144:
        raise ValueError('Wrong current public facet inventory')
    current_contexts = {row['id']: (index, row) for index, row in enumerate(load('specs/evidence/rust-m0r2-plugin-success/current-public-v232/inventory.json.gz')['contexts'])}
    cli_catalog, cli_frozen = load(CLI), load(CLI_FROZEN)
    if len(cli_frozen['cells']) != 969:
        raise ValueError('Wrong frozen CLI card')
    declared, availability = load(PLATFORM), load(AVAILABILITY)
    unknowns = collections.defaultdict(list)
    for i, row in enumerate(baseline['unresolved']):
        unknowns[row['feature_id']].append({'facet': row['field'], 'pointer': '/unresolved/' + str(i), 'status': 'historical-unresolved'})
    rows = []
    for index, feature in features:
        source = feature['source']
        source_text = git(source['blob']).decode()
        lines = source_text.splitlines()
        if not 1 <= source['line'] <= len(lines):
            raise ValueError('Wrong historical source line: ' + feature['id'])
        row = {'id': feature['id'], 'kind': feature['kind'], 'family': feature['family'],
               'facet': 'original-unlinked-feature-declaration', 'originalFeaturePointer': '/features/' + str(index),
               'historicalVersion': '2.0.16', 'historicalRevision': HISTORICAL,
               'source': {**source, 'commit': HISTORICAL, 'lineText': lines[source['line'] - 1]},
               'historicalUnknownFacets': unknowns[feature['id']]}
        if feature['family'] in ['tui', 'effect', 'promise']:
            disposition = plugin(feature, historical_entities, proof_index, source_index, current_facets, current_contexts)
        elif feature['family'] == 'cli':
            disposition = cli(feature, cli_catalog, cli_frozen)
        elif feature['family'] == 'platform':
            disposition = platform(feature, declared, availability)
        else:
            disposition = {'status': 'relationship-only', 'owner': 'Package-specific public contract owner',
                           'why': 'Exact historical package manifest exports/scripts are a declaration relationship inventory, not a package-wide behavior case. No exact runtime case is inferred from a package name.',
                           'declaredManifest': json.loads(feature['signatures'][0]),
                           'currentAssessment': {'status': 'relationship-only', 'historicalRuntimeTransfer': False, 'version': 'No cross-version package runtime claim'}}
        rows.append({**row, **disposition})
    if len({row['id'] for row in rows}) != 818:
        raise ValueError('Duplicate classified feature')
    current_gaps = [row for row in current_map['facets'] if not all(name in row['facets'] for name in ['success', 'rejection', 'effects'])]
    if current_gaps:
        raise ValueError('Accepted current map has incomplete mandatory facets')
    return {'contract': 'TR02–04', 'task': 'M0.64.r02', 'story': '1-169', 'status': 'classified-with-historical-limits',
            'authorities': authorities, 'corpus': {'commit': CORPUS, 'behavior': {'path': 'rust/baseline.behavior.json', 'sha256': hashlib.sha256(git(CORPUS + ':rust/baseline.behavior.json')).hexdigest()},
                                               'evidence': {'path': 'rust/baseline.evidence.json', 'sha256': hashlib.sha256(git(CORPUS + ':rust/baseline.evidence.json')).hexdigest()}},
            'historicalPublicInventory': reference(SURFACE + 'public/manifest.json'),
            'acceptedTraceability': reference('specs/evidence/rust-m0r1-epic-traceability/map.json.gz'),
            'rows': rows, 'counts': {'features': len(rows), 'families': expected, 'statuses': dict(collections.Counter(row['status'] for row in rows)),
                                    'currentAssessments': dict(collections.Counter(row['currentAssessment']['status'] for row in rows))},
            'classificationJoinBlockers': [{'id': row['id'], 'owner': row['owner'], 'why': row['why']} for row in rows if row['status'] == 'scoped blocker'],
            'historicalUnknowns': {'featureCount': sum(bool(row['historicalUnknownFacets']) for row in rows),
                                  'facetCount': sum(len(row['historicalUnknownFacets']) for row in rows),
                                  'status': 'Original historical unresolved records preserved; not promoted to passing and not automatically current mandatory obligations.'},
            'currentMandatoryGaps': [],
            'currentGapAudit': {'pluginFacets': reference(RECONCILIATION, '/facets'), 'checkedCurrentIdentities': 1144,
                                'result': 'No specific current mandatory gap is identified by these historical unlinked declarations. Current accepted plugin facets are complete at their own boundaries; CLI tokens, package names and deferred targets do not create new runtime obligations.',
                                'limits': 'This is not universal historical behavior completion or all-platform/package parity. Every historical unresolved facet remains explicit; exact signature-token equality does not transfer old runtime evidence.'},
            'limits': ['No 34-claim supplements implemented by this producer.', 'No name-similarity or blanket family runtime promotion.', 'Historical returned controls and non-callable values remain distinct from current top-level methods.']}


if __name__ == '__main__':
    json.dump(main(), sys.stdout, separators=(',', ':'), sort_keys=True)
    sys.stdout.write('\n')
