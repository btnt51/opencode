"""Pre-decision AU04 closure audit of the immutable selected reference scope.

Only git inputs at INPUT are authoritative. A retained local binary is optional:
its verification is reported separately, so permanent evidence replay is portable.
"""
from collections import Counter
from functools import cache
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
INPUT = 'b90e2cc729'
EXECUTION = '_bmad-output/implementation-artifacts/epic-1-execution.json'
CATALOG = '_bmad-output/planning-artifacts/rust-migration/stories.json'
BUDGETS = 'specs/rust-task-attempts.json'
MANDATORY = 'specs/rust-m0-65-r03-mandatory-boundaries-qualification.json'
REPLAY = 'specs/rust-m0-65-r02-reference-reproducibility-qualification.json'
AUDIT = 'specs/rust-m0-65-r01-parent-status-qualification.json'
ENUMERATION = 'specs/rust-m0-37-versioned-enumeration-qualification.json'
OLD = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
CURRENT = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(value).hexdigest()


@cache
def raw(path, revision=INPUT):
    return subprocess.check_output(['git', 'show', revision + ':' + path], cwd=ROOT)


@cache
def document(path, revision=INPUT):
    value = raw(path, revision)
    return json.loads(gzip.decompress(value) if path.endswith('.gz') else value)


def resolve(value, pointer):
    for token in pointer.lstrip('/').split('/') if pointer else []:
        token = token.replace('~1', '/').replace('~0', '~')
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def ref(path, pointer='', revision=INPUT):
    value = raw(path, revision)
    if path.endswith(('.json', '.json.gz')):
        resolve(document(path, revision), pointer)
    return {'path': path, 'revision': revision, 'bytes': len(value), 'sha256': digest(value), 'pointer': pointer}


def bound(item):
    revision = item.get('revision', item.get('commit', INPUT))
    value = raw(item['path'], revision)
    require(digest(value) == item['sha256'], 'bound digest: ' + item['path'])
    require('bytes' not in item or len(value) == item['bytes'], 'bound size: ' + item['path'])
    if item['path'].endswith(('.json', '.json.gz')):
        return resolve(document(item['path'], revision), item.get('pointer', ''))
    return None


def unique(rows, key):
    result = {row[key]: row for row in rows}
    require(len(result) == len(rows), 'duplicate ' + key)
    return result


def main():
    execution, catalog, budgets = document(EXECUTION), document(CATALOG), document(BUDGETS)['tasks']
    roster = unique(execution['stories'], 'id')
    planned = unique([row for row in catalog['stories'] if row['id'].startswith('1-')], 'id')
    ids = {'1-' + str(i).zfill(3) for i in range(1, 175)}
    require(set(roster) == set(planned) == ids, '174 exact catalog/story identities')
    require(all(roster['1-' + str(i).zfill(3)]['status'] == 'accepted' for i in range(1, 174)), '173 preceding accepted acts')
    require(roster['1-174']['status'] == 'in_progress' and roster['1-174']['qualification'] is None,
            'frozen pre-decision state, no circular final act')
    audit_act, replay_act, mandatory_act, enumeration = [document(path) for path in [AUDIT, REPLAY, MANDATORY, ENUMERATION]]
    for path, card in [(AUDIT, audit_act), (REPLAY, replay_act), (MANDATORY, mandatory_act), (ENUMERATION, enumeration)]:
        require(card['status'] == 'accepted', 'accepted authority: ' + path)
    mandatory = bound(mandatory_act['evidence']['unknowns'])
    replay = bound(replay_act['evidence']['replay'])
    audit = bound(audit_act['evidence']['auditAtInputCommit'])
    require(mandatory['remainingMandatoryUnknowns'] == mandatory_act['remainingMandatoryUnknowns'] == [], 'no selected mandatory unknowns')
    require(mandatory['catalog']['features'] == 954 and mandatory['catalog']['facets'] == 4773, 'catalog closure denominators')
    stories = []
    by_task = {}
    for i in range(1, 174):
        uid = '1-' + str(i).zfill(3)
        row, original = roster[uid], planned[uid]
        require(row['legacy_task_id'] == original['legacy_task_id'], 'story/task mapping: ' + uid)
        path = row['qualification']
        card = document(path)
        require(card['status'] == 'accepted', 'qualification acceptance: ' + uid)
        if 'story' in card:
            require(card['story'] == uid, 'qualification story identity: ' + uid)
        # The original planning row explicitly has unknown budget history; resolve
        # the accepted closeout, never invent a zero counter for its old alias.
        budget_id = 'M0.32.r03.closeout' if uid == '1-006' else row['legacy_task_id']
        budget = budgets[budget_id]
        require(budget['accepted'] is True and budget['state'] == 'accepted' and budget['active_attempt'] is None,
                'accepted settled budget: ' + uid)
        require(budget['attempts_used'] > 0 and budget['attempts_used'] <= budget['limit'], 'real attempt accounting: ' + uid)
        require(any(attempt['status'] == 'accepted' for attempt in budget['attempts']), 'accepted budget history: ' + uid)
        entry = {'story': uid, 'task': row['legacy_task_id'], 'parent': original['parent'],
                 'qualification': ref(path), 'qualificationStatus': card['status'],
                 'version': card.get('baseline', card.get('revision', card.get('platform'))),
                 'budgetID': budget_id, 'budget': ref(BUDGETS, '/tasks/' + budget_id),
                 'accounting': {k: budget[k] for k in ['attempts_used', 'limit', 'accepted', 'state', 'active_attempt']},
                 'planningBudget': original['budget'], 'scope': original['scope'],
                 'limits': card.get('limits', card.get('scope')), 'acceptedAtomicIsUnconditionalParent': False}
        stories.append(entry)
        by_task[row['legacy_task_id']] = entry
    endpoints = {}
    for edge in audit['declaredDependencyEdges']:
        endpoint = edge['to']
        endpoints[endpoint['declaredID']] = endpoint
    edges = []
    for uid in sorted(planned):
        original = planned[uid]
        for field in ['depends_on_legacy', 'source_gate_refs']:
            for j, target in enumerate(original.get(field, [])):
                if target in by_task:
                    endpoint = {'id': target, 'story': by_task[target]['story'], 'acceptance': 'accepted-atomic-reference-only',
                                'qualification': by_task[target]['qualification']}
                else:
                    require(target in endpoints, 'unresolved dependency endpoint: ' + target)
                    endpoint = endpoints[target]
                    require(endpoint['acceptance'].startswith('accepted'), 'external dependency acceptance: ' + target)
                    for item in endpoint.get('qualifications', []):
                        bound(item)
                edges.append({'from': uid, 'fromTask': original['legacy_task_id'], 'kind': field,
                              'declaredEndpoint': target, 'endpoint': endpoint,
                              'declaration': ref(CATALOG, '/stories/' + str(catalog['stories'].index(original)) + '/' + field + '/' + str(j))})
    parents = unique(mandatory['parents'], 'parent')
    require(set(parents) == {'M0.' + str(i).zfill(2) for i in range(1, 65)}, '64 scoped parent dispositions')
    original_parents = unique(catalog['parent_register'], 'id')
    group_parents = {}
    heading = None
    table = raw('specs/rust-migration-tasks.md').decode()
    table_rows = {}
    for line_number, line in enumerate(table.splitlines(), 1):
        match = re.match(r'### (M0-R[1-8]):', line)
        if match:
            heading = match[1]
        cells = [cell.strip() for cell in line.split('|')]
        if len(cells) >= 6 and re.fullmatch(r'M0\.\d\d', cells[1]):
            table_rows[cells[1]] = {'status': cells[2], 'line': line_number, 'lineText': line}
            if heading:
                group_parents[cells[1]] = heading
    require(set(group_parents[parent] for parent in parents) == {'M0-R' + str(i) for i in range(1, 9)}, 'all reference groups R1-R8')
    parent_rows = []
    original_audit_parents = unique(audit['parents'], 'parent')
    disposition_ids = {
        'accepted-frozen-parent-characterization-scope': list(range(1, 30)),
        'linux-arm64-cli-scope-qualified-with-overlay': [30],
        'accepted-original-source-inventory-scope': [31],
        'accepted-reference-children-unconditional-parent-closure-not-asserted':
            [32, 33, 34, 35, 36, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 54, 57, 58, 60, 61, 62, 63],
        'accepted-versioned-reference-enumeration': [37],
        'accepted-current-table-linux-arm64-scope': [53, 55, 59],
        'accepted-reference-limit-and-verified-repair-scopes': [56],
        'accepted-reference-overlay-with-enumeration': [64],
    }
    exact_dispositions = {'M0.' + str(number).zfill(2): disposition
                          for disposition, numbers in disposition_ids.items() for number in numbers}
    require(set(exact_dispositions) == set(parents), 'exact eight disposition classes cover all64 parents')
    for parent, row in sorted(parents.items()):
        original = original_audit_parents[parent]
        require(row['scopedDisposition'] == exact_dispositions[parent], 'ID-bound published parent disposition: ' + parent)
        require(parent in original_parents and parent in table_rows and row['scope'] == original['completionRule'], 'parent scope/source: ' + parent)
        require(row['retainedLimits'] == original['overlapAndLimits'], 'retained parent limitations: ' + parent)
        require(table_rows[parent]['status'] == row['liveTable']['status'], 'accepted overlay table status: ' + parent)
        support = []
        if row['frozenAct']:
            bound(row['frozenAct'])
            support.append(row['frozenAct'])
        for item in original['childQualifications']:
            qualification = bound(item)
            require(qualification['status'] == 'accepted', 'supporting parent child act: ' + parent)
            support.append(item)
        require(row['acceptedChildren'] == original['acceptedChildren'], 'parent child identities: ' + parent)
        if parent == 'M0.30':
            cli = bound(audit['platformScope']['cli969'])
            require(cli['status'] == 'accepted' and cli['observed']['classifiedCells'] == 969
                    and cli['observed']['retainedAcceptedCells'] == 968 and cli['observed']['scopedPlatformOverlays'] == 1,
                    'bounded CLI969 overlay')
            require(bound(audit['platformScope']['availability'])['status'] == 'accepted', 'approved platform scope')
            support.extend([audit['platformScope']['cli969'], audit['platformScope']['availability']])
        if parent == 'M0.31':
            path = 'specs/rust-m0r1-provider-media-capabilities-qualification.json'
            require(document(path)['status'] == 'accepted', 'source/provider-media inventory authority')
            support.append(ref(path))
        if parent in ['M0.37', 'M0.64']:
            require(row['overlay'] == ENUMERATION and enumeration['status'] == 'accepted', 'separate accepted versioned enumeration')
            support.append(ref(ENUMERATION))
        require(support, 'concrete parent evidence: ' + parent)
        parent_rows.append({'parent': parent, 'group': group_parents[parent], 'originalRegister': original_parents[parent],
                            'currentTable': table_rows[parent], 'acceptedDisposition': row['scopedDisposition'],
                            'scope': row['scope'], 'retainedLimits': row['retainedLimits'], 'overlay': row['overlay'], 'supportingActs': support,
                            'evidence': ref(mandatory_act['evidence']['unknowns']['path'], '/parents/' + str(mandatory['parents'].index(row)))})
    parent_edges = []
    for i, edge in enumerate(audit['parentDependencyEdges']):
        require(edge['from'] in parents and edge['to']['declaredID'] in parents, 'parent dependency endpoints')
        endpoint = parents[edge['to']['declaredID']]
        require(endpoint['scopedDisposition'] == exact_dispositions[edge['to']['declaredID']]
                and endpoint['scope'] == original_audit_parents[edge['to']['declaredID']]['completionRule'],
                'current selected parent dependency disposition')
        parent_edges.append({'from': edge['from'], 'to': edge['to']['declaredID'],
                             'historicalAcceptance': edge['to']['acceptance'],
                             'historicalEvidence': ref(audit_act['evidence']['auditAtInputCommit']['path'], '/parentDependencyEdges/' + str(i)),
                             'selectedReferenceDisposition': endpoint['scopedDisposition'],
                             'selectedScope': endpoint['scope'], 'overlay': endpoint['overlay'],
                             'currentEvidence': ref(mandatory_act['evidence']['unknowns']['path'], '/parents/' + str(mandatory['parents'].index(endpoint))),
                             'unconditionalParentAcceptanceInferred': False})
    numeric = replay['numeric']
    require(numeric['total'] == numeric['passed'] == len(numeric['metrics']) == 23 and all(numeric['guards'].values()), '23 Original numeric gates and controls')
    require(numeric['rustCandidateMeasured'] is False, 'Original numeric results do not certify Rust performance')
    for metric in numeric['metrics']:
        require(metric['unit'] and math.isfinite(metric['actual']) and math.isfinite(metric['threshold']), 'finite/unit-bearing gate')
        require(metric['comparison'] in ['<=', '>='], 'gate comparator')
        passed = metric['actual'] <= metric['threshold'] if metric['comparison'] == '<=' else metric['actual'] >= metric['threshold']
        require(passed is True and metric['passed'] is True, 'gate recomputation: ' + metric['metric'])
        bound(metric['source'])
    release_base = 'specs/evidence/rust-epic1-v232-reference/'
    manifest_path = release_base + 'fork-linux-arm64-verified.json'
    manifest = document(manifest_path)
    session_path = release_base + 'fork-linux-arm64-session.json'
    conversation_path = release_base + 'fork-linux-arm64-conversation.json'
    session, conversation = document(session_path), document(conversation_path)
    binary = manifest['binary']
    require(manifest['release'] == session['release'] == conversation['version'] == '2.3.2', 'release versions')
    require(manifest['sourceRevision'] == session['product'] == conversation['productSource'], 'repaired release source identity')
    require(manifest['originalForkRevision'] == CURRENT, 'Original/repaired fork separation')
    require(binary['sha256'] == session['binarySha256'] == conversation['binarySHA256'], 'smokes bind exact release artifact')
    require(manifest['build']['exitCode'] == 0 and manifest['build']['includesWebUI'] is True, 'release build and web inclusion')
    require(all(value['exitCode'] == 0 for value in manifest['cliSmoke'].values()), 'maintained CLI smokes')
    require(all(manifest['serverSmoke'][key] == 200 for key in ['infoHTTP', 'htmlHTTP', 'assetHTTP']), 'maintained web smokes')
    require(session['sameSessionIDAndTitle'] is True and session['readAfterServerRestartStatus'] == 200 and session['reapedServers'] == 2, 'session persistence smoke')
    require(conversation['exactAssistantReplyPersisted'] is True and conversation['restartedTranscriptHTTP'] == 200 and conversation['ownedProductProcessesReaped'] == 2, 'conversation persistence smoke')
    require(session['temporaryProfileRemoved'] is conversation['temporaryProfileRemoved'] is manifest['serverSmoke']['temporaryProfileRemoved'] is True, 'release smoke cleanup')
    binary_status = {'manifest': binary, 'availabilityRequiredForPermanentReplay': False,
                     'status': 'not-locally-retained; maintained byte-bound smoke receipts verified'}
    local = ROOT / binary['path']
    if local.is_file():
        checksum = hashlib.sha256()
        with local.open('rb') as stream:
            header = stream.read(20)
            checksum.update(header)
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                checksum.update(chunk)
        require(local.stat().st_size == binary['bytes'] and checksum.hexdigest() == binary['sha256'], 'retained binary exact bytes')
        require(header[:6] == b'\x7fELF\x02\x01' and int.from_bytes(header[18:20], 'little') == 183, 'ELF64 little-endian AArch64 artifact')
        binary_status['status'] = 'actual-local-bytes-verified'
        binary_status['format'] = 'ELF64 little-endian AArch64'
    workerd_path = 'specs/evidence/rust-m0r4-workerd-limits/candidate-verification.json'
    require(document(workerd_path)['status'] == 'accepted', 'repaired Workerd qualification')
    result = {'schemaVersion': 1, 'story': '1-174', 'task': 'M0.65.r04', 'requirements': ['AU04'],
              'inputCommit': subprocess.check_output(['git', 'rev-parse', INPUT], cwd=ROOT).decode().strip(),
              'status': 'selected-reference-closure-checks-passed', 'preDecision': True,
              'inputs': [ref(path) for path in [EXECUTION, CATALOG, BUDGETS, AUDIT, REPLAY, MANDATORY, ENUMERATION]],
              'counts': {'catalogStories': 174, 'precedingAcceptedActs': len(stories), 'parents': len(parents),
                         'referenceGroups': 8, 'declaredStoryDependencyEdges': len(edges),
                         'acceptedParentDependencyEdges': len(audit['parentDependencyEdges']), 'originalNumericGates': 23,
                         'remainingMandatoryUnknowns': 0},
              'stories': stories, 'dependencies': edges, 'parents': parent_rows,
              'parentDependencies': parent_edges,
              'parentDependencyAuthority': ref(audit_act['evidence']['auditAtInputCommit']['path'], '/parentDependencyEdges'),
              'groups': dict(sorted(Counter(row['group'] for row in parent_rows).items())),
              'numeric': {'authority': ref(replay_act['evidence']['replay']['path'], '/numeric'), 'gates': numeric['metrics'],
                          'guards': numeric['guards'], 'owner': 'Original reference measurements; future Rust parity/performance acceptance separate'},
              'remainingMandatoryUnknowns': [], 'release': {'manifest': ref(manifest_path), 'sessionSmoke': ref(session_path),
                                                          'conversationSmoke': ref(conversation_path), 'binary': binary_status,
                                                          'repairedWorkerd': ref(workerd_path)},
              'scope': {'selected': 'Linux ARM64 versioned Original/reference scope, M0.01–64 scoped parent dispositions and all eight reference groups.',
                        'historicalOriginal': {'version': '2.0.16', 'revision': OLD},
                        'currentOriginal': {'version': '2.3.2', 'revision': CURRENT},
                        'repairedReleaseSource': manifest['sourceRevision'],
                        'rustImplementationAccepted': False,
                        'limits': mandatory['limits'], 'outsideSelectedReferenceScope': mandatory['outsideSelectedReferenceScope']},
              'independence': 'No read of live execution tracker, active task budget, or 1-174 final act. Frozen pre-decision inputs stay identical after acceptance.'}
    print(json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=False))


if __name__ == '__main__':
    main()
