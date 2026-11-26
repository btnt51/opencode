#!/usr/bin/env python3
"""Emit scoped epic traceability; do not promote historical blockers or source facts."""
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
CORPUS_COMMIT = 'a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3'
TRACKER = '_bmad-output/implementation-artifacts/epic-1-execution.json'
RANGES = [(1, 37), (38, 43), (44, 48), (49, 52), (53, 56), (57, 60), (61, 63)]


@functools.cache
def raw(path):
    return (ROOT / path).read_bytes()


@functools.cache
def load(path):
    data = raw(path)
    return json.loads(gzip.decompress(data) if path.endswith('.gz') else data)


def digest(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


@functools.cache
def bound(path):
    return {'path': path, **digest(raw(path))}


def pointer(document, address):
    for token in address.removeprefix('/').split('/') if address else []:
        key = token.replace('~1', '/').replace('~0', '~')
        document = document[int(key)] if isinstance(document, list) else document[key]
    return document


def escape(key):
    return str(key).replace('~', '~0').replace('/', '~1')


def ref(path, address=''):
    pointer(load(path), address)
    return {**bound(path), 'pointer': address}


def original(path):
    data = subprocess.check_output(['git', '-C', str(ROOT), 'show', CORPUS_COMMIT + ':' + path])
    return json.loads(data), {'commit': CORPUS_COMMIT, 'path': path, **digest(data)}


def group(task):
    match = re.match(r'^M0\.(\d+)\.', task)
    if not match:
        raise ValueError('Invalid original task: ' + task)
    chapter = int(match[1])
    return next('M0-R' + str(index + 1) for index, (start, end) in enumerate(RANGES) if start <= chapter <= end)


def scoped_kind(document):
    zero_runs = any(document.get(key) == 0 for key in ['newOriginalExecutions', 'new_Original_runs', 'new_original_runs', 'new_original_invocations'])
    explicit_source = document.get('runtime_executed') is False or document.get('executed_original') is False
    if zero_runs or explicit_source:
        return 'K/source-or-retained-evidence', 'No new runtime behavior inferred; any reused N evidence retains its original scope.'
    if document.get('runtime_executed') is True or document.get('executed_original') is True:
        return 'actual-runtime-with-source-binding', 'Explicit runtime execution flag; exact qualifier limits still apply.'
    return 'mixed-or-unspecified-retained-scope', 'Qualification records are retained as stated; absence of an explicit runtime flag does not create a runtime observation.'


def artifact_candidates(value, address=''):
    if isinstance(value, list):
        return [item for index, child in enumerate(value) for item in artifact_candidates(child, address + '/' + str(index))]
    if not isinstance(value, dict):
        return []
    result = []
    path = value.get('path') or value.get('file')
    if isinstance(path, str) and path.startswith(('specs/', 'rust/')):
        result.append((address, path, value))
    for key, child in value.items():
        result.extend(artifact_candidates(child, address + '/' + escape(key)))
    return result


def selected_artifacts(path, document):
    selected = []
    seen = set()
    for address, filename, declaration in artifact_candidates(document):
        if len(selected) >= 4:
            break
        filename, _, fragment = filename.partition('#')
        if filename in seen or not filename.endswith(('.json', '.json.gz')):
            continue
        seen.add(filename)
        if not (ROOT / filename).is_file():
            selected.append({'declaration': ref(path, address), 'path': filename, 'availability': 'not-local-retained-reference', 'runtimeCreditAdded': False})
            continue
        actual = bound(filename)
        if declaration.get('sha256') and actual['sha256'] != declaration['sha256']:
            raise ValueError('Selected artifact hash mismatch: ' + filename)
        if 'bytes' in declaration and actual['bytes'] != declaration['bytes']:
            raise ValueError('Selected artifact length mismatch: ' + filename)
        address_in_artifact = fragment or declaration.get('pointer') or ''
        selected.append({'declaration': ref(path, address), 'artifact': ref(filename, address_in_artifact)})
        if len(selected) == 4:
            break
    return selected


# Exact clauses inspected for stories whose qualifications contain no direct
# observable field. These are selected contracts/results, never acceptance flags.
CONCRETE_CLAUSES = {
    '1-006': ('rust-m0r3-closeout/candidate1.json', '/families', 'Provider-family authentication lifecycle and retained ownership'),
    '1-007': ('rust-m0r4-removal/candidate1.json', '/facts', 'Stored credential removal and active-account replacement contract'),
    '1-008': ('rust-m0r5-alibaba-qwen/candidate1.json', '/claims', 'Alibaba native package, normalized model fields and costs contract'),
    '1-009': ('rust-m0r6-alibaba-chat/candidate1.json', '/cases', 'Alibaba chat descriptor inputs and expected route results'),
    '1-010': ('rust-m0r7-provider-inventory/candidate1.json', '/domains', 'Provider namespace phase bindings and caller-owned authentication'),
    '1-011': ('rust-m0r3-protocol-inventory/publication1.json', '/protocols', 'Declared protocol conversion and parser wiring'),
    '1-012': ('rust-m0r1-media-route-inventory/candidate1.json', '/routes', 'Declared media route request paths and runtime handoffs'),
    '1-013': ('rust-m0r1-legacy-source-pin/source-pin1.json', '/entrypoints', 'Pinned legacy CLI and distribution entrypoint declarations'),
    '1-014': ('rust-m0r1-platform-support/candidate1.json', '/rows', 'Declared platform tuple toolchain and release target contract'),
    '1-017': ('rust-m0r1-plugin-surface/public/expected-signature-bindings.json', '/bindings/0', 'Portable RPC definition argument optionality and event payload signature'),
    '1-023': (None, '/evidence', 'OpenAI stream EOF source contract and actual cancellation callbacks'),
    '1-025': (None, '/evidence', 'Streaming media source projections and MS07 cancellation cleanup result'),
    '1-026': (None, '/evidence', 'Queued media cancel contracts and persisted FAL resume token result'),
    '1-027': ('rust-m0r2-legacy-api/catalog.json', '/operations', 'Legacy HTTP operation request and result schema contracts'),
    '1-028': ('rust-m0r3-legacy-plugin/catalog.json', '/leaves', 'Legacy plugin hook and entrypoint signature contracts'),
    '1-029': ('rust-m0r4-legacy-import-auth/catalog.json', '/contracts', 'Legacy import classification and authentication contract'),
    '1-030': ('rust-m0r5-legacy-entrypoints/catalog.json', '/leaves', 'Legacy shell and tool entrypoint leaf contracts'),
    '1-032': ('rust-m0r3-platform-capabilities/candidate-B04-tui-attempt20.json', '/rows', 'Platform capability actual observations and explicit restrictions'),
    '1-035': ('rust-m0r2-fixture-order/runtime-attempt3/eo-modern-ordered-log.evidence/result.json', '/phases', 'Ordered durable Session rename events before and after exclusive cursor on restart'),
    '1-036': ('rust-m0r3-fixture-state/catalog.json', '/cases', 'Fixture schema lineage and exact Original readback or rejection outcomes'),
    '1-037': ('rust-m0r2-plugin-success/current-public-v232/success-map.json.gz', '/rows/0', 'Effect agent.get scoped registry readback and exact runtime witness'),
    '1-039': ('rust-m0r3-plugin-rejections/native-controls-v232/run23.json.gz', '/observations/nativeContent', 'Visible native child content and nonempty JPEG capture result'),
    '1-040': ('rust-m0r7-protocol-reconciliation/catalog.json', '/cells', 'Protocol facet evidence dispositions and explicit residual contracts'),
    '1-041': ('rust-m0r5-media-reconciliation/catalog.json', '/routes', 'Per-route media facet contracts and bounded behavior evidence'),
    '1-042': ('rust-m0r6-legacy-reconciliation/catalog.json', '/primary', 'Legacy operation and plugin primary contract dispositions'),
    '1-044': ('rust-m0r4-http-reconciliation/catalog.json', '/operations', 'HTTP source identifier, media and annotation contract reconciliation'),
    '1-045': ('ABS:rust/target/qualification/m0r4-fixture-reconciliation/candidate.json', '/cases', 'Exact fixture source-state and Original outcome reconciliation'),
    '1-046': ('rust-m0r5-plugin-reconciliation/map.json.gz', '/comparisons', 'Exact namespaced source and accepted facet identity comparisons'),
    '1-048': (None, '/observed_scope', 'Durable snapshot sequences 3,4 and exclusive after=3 sequence4 with synced4'),
    '1-049': ('rust-m0r1-ws-handshake/runtime-attempt1/result.json', '/cases', 'Authenticated attachment results on ordinary and persistent PTY routes'),
    '1-050': ('rust-m0r1-form-recipient/runtime-attempt3/result.json', '/fixtures', 'Fixed and generated form creation and pending recipient visibility'),
    '1-052': ('rust-m0r5-acp-consumer/candidate.json', '/cases', 'ACP lifecycle request responses, process reaping and client closure bounds'),
    '1-053': ('rust-m0r1-source-transfer/copy-case-verification.json', '/cases', 'Exact source-copy case exports and expected rejection receipts'),
    '1-054': ('rust-m0r1-wal-backup/runtime-attempt2/result.json', '/observations', 'Committed WAL write and Online Backup readback result'),
    '1-055': ('rust-m0r1-rollback-seed/candidate.json', '/operations', 'Confirmed Session create/update public write receipts and readbacks'),
    '1-056': ('rust-m0r1-legacy-plugin-pin/catalog.json', '/pluginLeaves', 'Pinned legacy plugin signature contract and lifecycle handoff'),
    '1-067': ('rust-m0r2-sse-live/capture-attempt3/result.json', '/durable', 'Durable SSE replay/live frames and synchronized barrier readback'),
    '1-068': ('rust-m0r2-sse-live/capture-attempt3/result.json', '/volatile', 'Volatile SSE entity-body framing and Unicode event readback'),
    '1-069': ('rust-m0r2-rpc-success/runtime-attempt2/result.json', '/calls', 'Configured Promise RPC echo and hold successful results'),
    '1-075': ('rust-m0r3-corrupt-schema/candidate.json', '/observed', 'Corrupt SQLite header and schema refusal diagnostics and cleanup'),
    '1-077': ('rust-m0r2-confirmed-writes/manifest.json', '/expectedFinalReadback', 'Frozen confirmed-write final Session readback contract'),
    '1-078': ('rust-m0r2-legacy-plugin-behavior/remaining-six/qualification-candidate.json', '/additionalLeafWitnesses', 'Loaded legacy provider callbacks and ordered permission mutations'),
    '1-099': ('rust-m0r3-rpc-errors/candidate.json', '/cases', 'RPC unavailable, invalid input/output and declared error HTTP results'),
    '1-103': ('rust-m0r4-schema-refusals/candidate.json', '/databaseCases', 'Exact database refusal exit and diagnostic results'),
    '1-114': ('rust-m0r5-transport-reconnect/candidate.json', '/websocket', 'Client-close and same-resource PTY reattachment outcomes'),
    '1-137': ('rust-m0r8-admission-reconciliation/manifest.json', '/relations', 'Advisory wake, first delivery mode and move-compaction barrier contracts'),
    '1-139': ('rust-m0r1-instruction-assembly/projection.json', '/producers', 'Instruction producer excerpts and exact assembled prompt positions'),
    '1-142': (None, '/selectedAssertionOutcome', 'Two logical steps, three physical requests and recovered retry allowance result'),
}


def concrete_scenarios(path, document, kind):
    story = document.get('story') or document.get('story_id')
    if story not in CONCRETE_CLAUSES:
        raise ValueError('No inspected concrete scenario for ' + str(story))
    relative, address, label = CONCRETE_CLAUSES[story]
    artifact = path if relative is None else relative[4:] if relative.startswith('ABS:') else 'specs/evidence/' + relative
    value = pointer(load(artifact), address)
    # Collections consist of named clauses/results. A single structured contract
    # (for example one generic signature) stays one scenario instead of turning
    # its metadata fields into invented independent behaviors.
    entries = list(enumerate(value)) if isinstance(value, list) else list(value.items()) if story in ['1-010', '1-023', '1-025', '1-026', '1-035', '1-045', '1-137'] else [(None, value)]
    result = []
    for key, clause in entries:
        exact = address if key is None else address + '/' + escape(key)
        identity = next((str(clause[name]) for name in ['id', 'case', 'name', 'operationId', 'capability', 'schemaID', 'key', 'comparison'] if isinstance(clause, dict) and name in clause), str(key) if key is not None else '')
        if isinstance(clause, dict) and 'tupleId' in clause and 'capability' in clause:
            identity = clause['tupleId'] + '/' + clause['capability']
        clause_kind = 'K/source-contract' if isinstance(clause, dict) and clause.get('kind') == 'K' else kind
        result.append({'name': label + (': ' + identity if identity else ''), 'kind': clause_kind,
                       'observation': clause, 'evidence': ref(artifact, exact), 'qualification': ref(path),
                       'scope': 'Selected exact clause/result only; source contracts remain source and retained observations retain their original limits.'})
    if not result:
        raise ValueError('Inspected clause collection is empty: ' + story)
    return result


def scenarios(path, document, subject, kind):
    result = []
    fields = ['claim', 'case', 'case_ids', 'observed', 'observations', 'observedPhases', 'cases', 'operation', 'runtime', 'public_observation', 'accepted_runtime', 'outcome', 'facets']
    for field in fields:
        if field not in document:
            continue
        value = document[field]
        entries = list(value.items()) if isinstance(value, dict) else list(enumerate(value)) if isinstance(value, list) else [(field, value)]
        for name, observation in entries:
            address = '/' + field + ('/' + escape(name) if isinstance(value, (dict, list)) else '')
            result.append({'name': subject + ' / ' + field + ':' + str(name), 'kind': kind, 'observation': observation, 'evidence': ref(path, address)})
    if not result:
        return concrete_scenarios(path, document, kind)
    return result


def main():
    stories = load(TRACKER)['stories']
    prior = [row for row in stories if re.fullmatch(r'1-\d{3}', row['id']) and int(row['id'][2:]) <= 167]
    expected_ids = {'1-' + str(index).zfill(3) for index in range(1, 168)}
    if len(prior) != 167 or {row['id'] for row in prior} != expected_ids:
        raise ValueError('Missing or duplicate prior story')
    rows = []
    for story in prior:
        path = story['qualification']
        document = load(path)
        task = document.get('task') or document.get('task_id')
        qualifier_story = document.get('story') or document.get('story_id')
        task_match = task == story['legacy_task_id'] or (story['id'] == '1-006' and task == story['legacy_task_id'] + '.closeout')
        if story['status'] != 'accepted' or document.get('status') != 'accepted' or not task_match or qualifier_story not in [None, story['id']]:
            raise ValueError('Wrong/unaccepted story qualification: ' + story['id'])
        if group(task) != group(story['legacy_task_id']):
            raise ValueError('Qualification in wrong group: ' + story['id'])
        kind, explanation = scoped_kind(document)
        limits = {key: value for key, value in document.items() if any(word in key.lower() for word in ['scope', 'limit', 'residual', 'remaining', 'parent_', 'whole', 'epic', 'applicability'])}
        rows.append({'story': story['id'], 'task': task, 'originalTask': story['legacy_task_id'], 'group': group(task),
                     'subject': story['title'], 'qualification': ref(path),
                     'versionBinding': {key: document[key] for key in ['baseline', 'baseline_commit', 'source_pin', 'documentation_pin', 'package', 'version'] if key in document},
                     'scopeKind': kind, 'scopeExplanation': explanation,
                     'scenarios': scenarios(path, document, story['title'], kind), 'selectedArtifacts': selected_artifacts(path, document), 'limits': limits})
    # Large clauses remain fully available at the exact bound pointer. Repeating
    # nested catalogs in every summary adds size without adding evidence.
    for row in rows:
        for scenario in row['scenarios']:
            value = scenario.get('observation')
            if len(json.dumps(value, separators=(',', ':')).encode()) > 2048:
                del scenario['observation']
                scenario['fullValueAtEvidencePointer'] = True
    if any(scenario['evidence']['pointer'] in ['/scope', '/status'] for row in rows for scenario in row['scenarios']):
        raise ValueError('Generic status/scope fallback is forbidden')
    evidence, evidence_binding = original('rust/baseline.evidence.json')
    behavior, behavior_binding = original('rust/baseline.behavior.json')
    claims, features = evidence['claims'], behavior['features']
    mapped = [row for row in claims if row.get('mappings')]
    linked = {item['feature_id'] for row in mapped for item in row['mappings']}
    if (len(claims), len(mapped), len(claims) - len(mapped), len(features), len(linked), len(features) - len(linked)) != (348, 314, 34, 954, 136, 818):
        raise ValueError('Original baseline corpus counts mismatch')
    if len({row['id'] for row in claims}) != 348 or len({row['id'] for row in features}) != 954 or not linked <= {row['id'] for row in features}:
        raise ValueError('Original corpus duplicate/wrong feature linkage')
    catalog_path = 'specs/evidence/rust-m0r1-capability-identities/projection.json'
    ledger_path = 'specs/evidence/rust-m0r3-capability-scenarios/projection.json'
    catalog, ledger = load(catalog_path), load(ledger_path)
    if len(catalog['records']) != 4773 or len(ledger['records']) != 4773 or collections.Counter(row['disposition'] for row in ledger['records']) != {'explicit-blocker': 4747, 'bounded-public-scenario': 26}:
        raise ValueError('Historical catalog/ledger disposition mismatch')
    if {row['id'] for row in catalog['records']} != {row['id'] for row in ledger['records']}:
        raise ValueError('Historical catalog and ledger IDs differ')
    catalog_positions = {row['id']: index for index, row in enumerate(catalog['records'])}
    cli_path = 'specs/evidence/rust-m0r5-cli-completeness/projection.json'
    cli = load(cli_path)
    if cli['task'] != 'M0.30.r05' or len(cli['cells']) != 969:
        raise ValueError('Wrong pre-story CLI matrix card')
    parent_path = 'specs/rust-m0-closure-ledger.md'
    parent_raw = subprocess.check_output(['git', '-C', str(ROOT), 'show', CORPUS_COMMIT + ':' + parent_path])
    return {'contract': 'TR1', 'story': '1-168', 'task': 'M0.64.r01', 'status': 'group-traceability-reconciled',
            'routing': {'source': TRACKER, 'scope': 'Mutable routing only; no tracker byte hash is treated as immutable evidence.'},
            'groups': {name: [row['story'] for row in rows if row['group'] == name] for name in ['M0-R' + str(index) for index in range(1, 8)]},
            'stories': rows, 'priorStoryCount': 167, 'genericFallbacks': 0,
            'preStory': {'cliQualification': ref('specs/rust-m0r5-cli-completeness-qualification.json'),
                         'cliCard': ref(cli_path), 'cells': [{'id': row['id'], 'evidence': ref(cli_path, '/cells/' + str(index))} for index, row in enumerate(cli['cells'])],
                         'archivedInputs': ref(cli_path, '/artifacts'), 'earlierAuthorities': ref(cli_path, '/authorities'),
                         'parentActs': {'commit': CORPUS_COMMIT, 'path': parent_path, **digest(parent_raw)},
                         'scope': 'Frozen CLI/package/archive/parent acts retain exact original applicability; no whole-platform or package runtime upgrade.'},
            'originalCorpus': {'evidence': evidence_binding, 'behavior': behavior_binding,
                               'claims': [{'id': row['id'], 'pointer': '/claims/' + str(index), 'mapped': bool(row.get('mappings'))} for index, row in enumerate(claims)],
                               'features': [{'id': row['id'], 'pointer': '/features/' + str(index), 'kind': row['kind'], 'family': row['family']} for index, row in enumerate(features)],
                               'counts': {'claims': 348, 'mappedClaims': 314, 'unmappedClaims': 34, 'features': 954, 'linkedFeatures': 136, 'unlinkedFeatures': 818},
                               'scope': 'Exact checked-in originals at corpus commit; detailed 34/818 overlays are gated story 169.'},
            'historicalCatalog': {'catalog': ref(catalog_path), 'ledger': ref(ledger_path),
                                  'rows': [{'id': row['id'], 'catalog': ref(catalog_path, '/records/' + str(catalog_positions[row['id']])),
                                            'ledger': ref(ledger_path, '/records/' + str(index)), 'disposition': row['disposition']} for index, row in enumerate(ledger['records'])],
                                  'explicitHistoricalBlockers': 4747, 'automaticUpgrades': False},
            'limits': ['Group-level accepted capability/scenario/evidence traceability only.', 'K/source and retained-reference counters are not new runtime behavior.', 'Historical version/platform/provider scope is never broadened by this join.']}


if __name__ == '__main__':
    json.dump(main(), sys.stdout, separators=(',', ':'), sort_keys=True)
    sys.stdout.write('\n')
