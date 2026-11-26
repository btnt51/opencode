#!/usr/bin/env python3
"""Audit reference parent status without mutating acceptance or budget authorities."""
import collections
import functools
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
PLAN = '_bmad-output/planning-artifacts/rust-migration/stories.json'
EXECUTION = '_bmad-output/implementation-artifacts/epic-1-execution.json'
TABLE = 'specs/rust-migration-tasks.md'
BUDGETS = 'specs/rust-task-attempts.json'


@functools.cache
def data(path):
    return (ROOT / path).read_bytes()


@functools.cache
def load(path):
    return json.loads(data(path))


def digest(value):
    return hashlib.sha256(value).hexdigest()


@functools.cache
def binding(path):
    value = data(path)
    return {'path': path, 'bytes': len(value), 'sha256': digest(value)}


def resolve(document, address):
    for token in address.removeprefix('/').split('/') if address else []:
        token = token.replace('~1', '/').replace('~0', '~')
        document = document[int(token)] if isinstance(document, list) else document[token]
    return document


def escape(value):
    return str(value).replace('~', '~0').replace('/', '~1')


def ref(path, address=''):
    resolve(load(path), address)
    return {**binding(path), 'pointer': address}


def snapshot(path, address, value):
    return {'path': path, 'pointer': address, 'contentSHA256': digest(json.dumps(value, separators=(',', ':'), sort_keys=True).encode()),
            'content': value, 'scope': 'Point-in-time semantic snapshot of mutable routing/status; not an immutable runtime proof.'}


def local_source(source):
    lines = data(source['path']).decode().splitlines()
    if not 1 <= source['line'] <= len(lines):
        raise ValueError('Invalid local source line: ' + repr(source))
    return {**source, 'lineText': lines[source['line'] - 1]}


def limits(document):
    return {key: value for key, value in document.items() if any(part in key.lower() for part in ['scope', 'limit', 'remaining', 'residual', 'whole', 'parent_', 'epic_', 'neworiginal'])}


def parent_number(task):
    match = re.match(r'^(M0\.\d{2})(?:\.|$)', task)
    if not match:
        raise ValueError('Unexpected task identity: ' + task)
    return match[1]


def main():
    plan, execution, ledger = load(PLAN), load(EXECUTION), load(BUDGETS)
    register = {row['id']: (i, row) for i, row in enumerate(plan['parent_register']) if re.fullmatch(r'M0\.\d{2}', row['id']) and 1 <= int(row['id'][3:]) <= 64}
    if len(register) != 64:
        raise ValueError('Original parent register does not contain 64 exact parents')
    current = {}
    in_parent_section = False
    for line_number, text in enumerate(data(TABLE).decode().splitlines(), 1):
        if text.startswith('## M0 '):
            in_parent_section = True
        elif re.match(r'^## M[1-8] ', text):
            in_parent_section = False
        match = re.match(r'^\| (M0\.\d{2}) \|', text)
        cells = text.split('|', 4)
        if not in_parent_section or not match or match[1] not in register or len(cells) != 5:
            continue
        if match[1] in current:
            raise ValueError('Duplicate current table parent: ' + match[1])
        status = cells[2].strip()
        authorities = []
        for label, target in re.findall(r'\[([^]]+)\]\(([^)]+)\)', status):
            filename, _, fragment = target.partition('#')
            path = str(Path(TABLE).parent / filename)
            data(path)
            authorities.append({'label': label, **binding(path), 'anchor': fragment})
        current[match[1]] = {'id': match[1], 'status': status, 'statusAuthorities': authorities, 'title': cells[3].strip(), 'criterion': cells[4].rsplit('|', 1)[0].strip(), 'source': {'path': TABLE, 'line': line_number, 'lineText': text}}
    if set(current) != set(register):
        raise ValueError('Current table parent IDs differ from original register')
    original_stories = {row['id']: (i, row) for i, row in enumerate(plan['stories'])}
    selected = [row for row in execution['stories'] if int(row['id'].split('-')[1]) <= 170]
    if len(selected) != 170 or {row['id'] for row in selected} != {'1-' + str(i).zfill(3) for i in range(1, 171)}:
        raise ValueError('Missing/duplicate accepted reference story')
    accepted_paths = collections.defaultdict(list)
    for path in sorted((ROOT / 'specs').glob('*qualification*.json')):
        relative = str(path.relative_to(ROOT))
        document = load(relative)
        task = document.get('task') or document.get('task_id')
        if task and (document.get('status') == 'accepted' or document.get('accepted') is True):
            accepted_paths[task].append(relative)
    children = []
    tasks = {}
    for story in selected:
        path = story['qualification']
        document = load(path)
        task = document.get('task') or document.get('task_id')
        if story['status'] != 'accepted' or document.get('status') != 'accepted':
            raise ValueError('Unaccepted child story: ' + story['id'])
        if task != story['legacy_task_id'] and not (story['id'] == '1-006' and task == 'M0.32.r03.closeout'):
            raise ValueError('Qualification/task mismatch: ' + story['id'])
        if (document.get('story') or document.get('story_id')) not in [None, story['id']]:
            raise ValueError('Wrong qualification story ID')
        budget_key = task if task in ledger['tasks'] else story['legacy_task_id']
        budget = ledger['tasks'][budget_key]
        if not budget.get('accepted'):
            raise ValueError('Child budget lacks accepted disposition: ' + task)
        index, original = original_stories[story['id']]
        if original['legacy_task_id'] != story['legacy_task_id'] or original['parent'] != parent_number(task):
            raise ValueError('Original planning child identity/parent mismatch')
        children.append({'story': story['id'], 'task': task, 'declaredTask': story['legacy_task_id'], 'parent': original['parent'],
                         'qualification': ref(path), 'acceptance': 'accepted-atomic-reference-only', 'limits': limits(document),
                         'source': local_source(original['source']),
                         'originalPlanning': snapshot(PLAN, '/stories/' + str(index), {key: original[key] for key in ['id', 'legacy_task_id', 'parent', 'acceptance', 'dependency_text']}),
                         'budget': snapshot(BUDGETS, '/tasks/' + escape(budget_key), {key: budget.get(key) for key in ['budget_id', 'state', 'accepted', 'attempts_used', 'active_attempt', 'limit']}),
                         'leaves': []})
        for leaf in story.get('leaves', []):
            leaf_document = load(leaf['qualification'])
            leaf_task = leaf_document.get('task') or leaf_document.get('task_id') or leaf['id']
            if leaf['status'] != 'accepted' or leaf_document.get('status') != 'accepted':
                raise ValueError('Unaccepted declared leaf: ' + leaf['id'])
            leaf_budget = ledger['tasks'].get(leaf_task) or ledger['tasks'].get(leaf['id'])
            if not leaf_budget or not leaf_budget.get('accepted'):
                raise ValueError('Missing/unaccepted declared leaf budget: ' + leaf['id'])
            children[-1]['leaves'].append({'id': leaf['id'], 'task': leaf_task, 'budgetID': leaf_budget['budget_id'], 'qualification': ref(leaf['qualification'])})
        for identity in [task, story['legacy_task_id']]:
            tasks[identity] = children[-1]
    frozen = {}
    for number in range(1, 30):
        parent = 'M0.' + str(number).zfill(2)
        _, original = register[parent]
        links = re.findall(r'\]\(([^)]+)\)', original['acceptance'])
        path = 'specs/' + (links[0].split('#')[0] if links else 'rust-m0r1-debug-startup-status.md' if number == 1 else 'rust-m0r1-cli-profile-matrix.md')
        value = subprocess.check_output(['git', '-C', str(ROOT), 'show', plan['source_revision'] + ':' + path])
        data(path)
        if original['status'] != 'Принято':
            raise ValueError('First-29 original act is not accepted')
        frozen[parent] = {'commit': plan['source_revision'], 'path': path, 'bytes': len(value), 'sha256': digest(value),
                          'scope': 'Frozen accepted parent act at original planning source revision; its exact characterization limits remain operative.'}
    endpoint_aliases = {'M0.32.r01': 'M0.32.r01.config-profile-reconciliation'}

    def endpoint(identity):
        if identity in tasks:
            child = tasks[identity]
            return {'declaredID': identity, 'resolvedID': child['task'], 'story': child['story'], 'acceptance': 'accepted-atomic-reference-only', 'qualification': child['qualification']}
        if identity in register:
            _, original = register[identity]
            return {'declaredID': identity, 'resolvedID': identity, 'acceptance': 'accepted-original-parent-scope' if original['status'] == 'Принято' else 'parent-not-unconditionally-accepted',
                    'currentTableStatus': current[identity]['status'], 'source': current[identity]['source']}
        key = endpoint_aliases.get(identity, identity)
        paths = accepted_paths.get(key, [])
        if not paths:
            raise ValueError('Unresolved declared dependency endpoint: ' + identity)
        return {'declaredID': identity, 'resolvedID': key, 'acceptance': 'accepted-bounded-external-reference',
                'qualifications': [ref(path) for path in paths], 'limits': [limits(load(path)) for path in paths]}

    edges = []
    for child in children:
        i, original = original_stories[child['story']]
        for field in ['depends_on_legacy', 'source_gate_refs']:
            for j, predecessor in enumerate(original.get(field, [])):
                edges.append({'from': child['task'], 'to': endpoint(predecessor), 'kind': field,
                              'declaration': snapshot(PLAN, '/stories/' + str(i) + '/' + field + '/' + str(j), predecessor)})
        document = load(child['qualification']['path'])
        for field in ['prerequisites', 'dependencies', 'dependency']:
            values = document.get(field, [])
            values = values if isinstance(values, list) else [values]
            for j, value in enumerate(values):
                predecessor = value if isinstance(value, str) else value.get('task', value.get('id', '')) if isinstance(value, dict) else ''
                if re.fullmatch(r'M0\.\d{2}(?:\.[\w-]+)*', predecessor):
                    address = '/' + field + ('/' + str(j) if isinstance(document.get(field), list) else '')
                    edges.append({'from': child['task'], 'to': endpoint(predecessor), 'kind': 'accepted-qualification-' + field,
                                  'declaration': ref(child['qualification']['path'], address)})
    parent_edges = []
    dependency_lines = {identity: next(i for i, line in enumerate(data(TABLE).decode().splitlines(), 1) if line.startswith('| ' + identity + ' |')) for identity in ['M0.30', 'M0.37', 'M0.64–65']}
    for target, sources, source_row in [('M0.30', range(2, 30), 'M0.30'), ('M0.37', [30, 31, 32, 33, 34, 35, 36], 'M0.37'), ('M0.64', range(1, 64), 'M0.64–65')]:
        for number in sources:
            predecessor = 'M0.' + str(number).zfill(2)
            parent_edges.append({'from': target, 'to': endpoint(predecessor), 'source': {'path': TABLE, 'line': dependency_lines[source_row]},
                                 'scope': 'Original parent input dependency; incremental evidence links do not certify unconditional completion of the predecessor.'})
    parent_budget = ledger['tasks']['M0.37']
    if parent_budget.get('accepted'):
        raise ValueError('M0.37 parent acceptance changed: inspect its substantive final act before reusing this audit')
    gap = {'parent': 'M0.37', 'kind': 'mandatory-substantive-enumeration-open', 'owner': 'M0.37 parent budget',
           'criterion': register['M0.37'][1]['acceptance'],
           'evidence': [ref('specs/rust-m0r1-capability-identities-qualification.json', '/scope'),
                        ref('specs/rust-m0r3-capability-scenarios-qualification.json', '/observed'),
                        ref('specs/rust-m0r4-capability-reconciliation-qualification.json', '/scope')],
           'why': '4773 stable facets and 4747 historical explicit blockers are preserved. Four accepted atomic cards and M0.64 overlays do not prove substantive enumeration completeness. The separate parent supplement is active.'}
    parent_rows = []
    for identity in sorted(register):
        i, original = register[identity]
        child_rows = [child for child in children if child['parent'] == identity]
        if identity in frozen:
            effective = 'accepted-frozen-parent-characterization-scope'
        elif identity == 'M0.31' and original['status'] == 'Принято':
            effective = 'accepted-original-source-inventory-scope'
        elif identity == 'M0.30':
            effective = 'linux-arm64-cli-scope-qualified-with-overlay'
        elif identity == 'M0.37':
            effective = 'mandatory-parent-enumeration-open'
        elif identity == 'M0.64':
            effective = 'overlays-accepted-separate-enumeration-parent-open'
        elif 'Принято на Linux ARM64' in current[identity]['status']:
            effective = 'accepted-current-table-linux-arm64-scope'
        elif identity == 'M0.56':
            effective = 'accepted-reference-limit-and-verified-repair-scopes'
        else:
            effective = 'accepted-reference-children-unconditional-parent-closure-not-asserted'
        parent_rows.append({'parent': identity, 'title': original['title'], 'originalStatus': original['status'], 'currentTable': current[identity], 'effectiveStatus': effective,
                            'originalRegister': snapshot(PLAN, '/parent_register/' + str(i), original), 'criterion': original['acceptance'],
                            'localSource': local_source(original['source']), 'frozenAct': frozen.get(identity),
                            'acceptedChildren': [child['story'] for child in child_rows], 'childQualifications': [child['qualification'] for child in child_rows],
                            'overlapAndLimits': [child['limits'] for child in child_rows],
                            'completionRule': 'Atomic acceptance is scoped reference evidence, not automatic unconditional parent acceptance. Preserve approved platform restrictions and later Rust parity ownership.'})
    if len(parent_rows) != 64 or len(children) != 170:
        raise ValueError('Parent/child audit denominator mismatch')
    cli = load('specs/rust-m0r5-cli-completeness-qualification.json')
    if cli['observed']['classifiedCells'] != 969 or cli['observed']['retainedAcceptedCells'] != 968 or cli['observed']['scopedPlatformOverlays'] != 1:
        raise ValueError('Wrong scoped CLI overlay counts')
    repaired = 'specs/evidence/rust-m0r4-workerd-limits/candidate-verification.json'
    if load(repaired)['status'] != 'accepted':
        raise ValueError('Workerd repaired candidate is not accepted')
    return {'contract': 'AU01+AU04', 'story': '1-171', 'task': 'M0.65.r01', 'status': 'status-audit-complete-parent-closure-not-claimed',
            'parents': parent_rows, 'children': children, 'declaredDependencyEdges': edges, 'parentDependencyEdges': parent_edges,
            'counts': {'parents': 64, 'frozenAcceptedParentActs': 29, 'acceptedReferenceStories': 170, 'declaredChildEdges': len(edges), 'parentEdges': len(parent_edges),
                       'effectiveStatuses': dict(collections.Counter(row['effectiveStatus'] for row in parent_rows))},
            'M037': {'budget': snapshot(BUDGETS, '/tasks/M0.37', {key: parent_budget.get(key) for key in ['budget_id', 'accepted', 'state', 'limit', 'attempts_used', 'active_attempt']}),
                     'historicalCatalog': ref('specs/evidence/rust-m0r1-capability-identities/projection.json', '/counts'),
                     'historicalDisposition': ref('specs/evidence/rust-m0r3-capability-scenarios/projection.json', '/counts'), 'gap': gap},
            'M064': {'groupTraceability': ref('specs/rust-m0-64-r01-epic-traceability-qualification.json'),
                     'unmappedOverlays': ref('specs/rust-m0-64-r02-unmapped-claims-qualification.json'),
                     'countReconciliation': ref('specs/rust-m0-64-r03-epic-accounting-qualification.json'),
                     'scope': 'Seven groups, 34 claim supplements and 818 original unlinked features accounted for. 348 originals/954 features/4773 historical facets remain distinct; no relation-only promotion or parent-enumeration closure.'},
            'platformScope': {'availability': ref('specs/rust-m0r4-platform-availability-qualification.json'), 'cli969': ref('specs/rust-m0r5-cli-completeness-qualification.json'),
                              'knownRestriction': 'B04 available with product-created PTY ABI limitation; not hidden as passing capability.', 'approvedDeferrals': '19 native macOS/Windows/x64 profiles deferred; W01 managed Workerd separate.',
                              'futureRustParity': 'M2–M8/M6.12/M7 obligations remain separate from Original reference acceptance.'},
            'workerdVersions': {'pinnedOriginal': ref('specs/evidence/rust-m0r4-workerd-limits/baseline2.json'), 'acceptedRepairedCandidate': ref(repaired),
                                'verifiedCliCandidate': ref('specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json'),
                                'scope': 'Unchanged 2.3.2 Original startup failure and accepted repaired candidate success are different observations; neither is rewritten into the other.'},
            'remainingConcreteMandatoryParentGaps': [gap],
            'final173': {'ready': False, 'substantiveMandatoryUnknowns': ['M0.37 enumeration completeness'],
                         'reason': 'Final parent acceptance cannot erase the active substantive enumeration criterion. This status audit reports non-completion honestly.',
                         'otherConcreteMandatoryRuntimeGapsIdentified': [],
                         'limits': 'No blanket claim that all broad product workflows or all parents are unconditionally accepted; scoped atomic cards, known source failures, approved deferrals and future Rust work remain explicit.'}}


if __name__ == '__main__':
    json.dump(main(), sys.stdout, separators=(',', ':'), sort_keys=True)
    sys.stdout.write('\n')
