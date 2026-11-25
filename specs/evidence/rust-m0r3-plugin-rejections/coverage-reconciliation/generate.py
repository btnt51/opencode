#!/usr/bin/env python3
"""Regenerate the shared r03/r04 coverage reconciliation; never runs Original.

Run from any directory: python3 <path>/generate.py. References use RFC6901
pointers into hash-bound files. Facet scope witnesses never close broad facets.
"""
import collections
import gzip
import functools
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
PUBLIC = 'specs/evidence/rust-m0r1-plugin-surface/public/'
R03 = 'specs/evidence/rust-m0r3-plugin-rejections/'
R04 = 'specs/evidence/rust-m0r4-plugin-effects/'
CHECKPOINTS = [
    R03 + 'partial-checkpoint-attempt1.json',
    R03 + 'command-transform/partial-checkpoint-attempt2.json',
    R03 + 'tool-interruption-partial-checkpoint-attempt3.json',
    R03 + 'rpc-errors-partial-checkpoint-attempt4.json',
    R03 + 'effect-rollback/partial-checkpoint-attempt5.json',
    R03 + 'failure-persistence-v232/partial-checkpoint-attempt7.json',
    R03 + 'replacement-instructions-v232/partial-checkpoint-attempt8.json',
    R04 + 'partial-checkpoint-attempt1.json',
    R04 + 'command-lifecycle/partial-checkpoint-attempt2.json',
    R04 + 'tool-callbacks/partial-checkpoint-attempt3.json',
    R04 + 'failure-cleanup/partial-checkpoint-attempt4.json',
    R04 + 'event-delivery-v232/partial-checkpoint-attempt5.json',
    R04 + 'session-operations-v232/partial-checkpoint-attempt6.json',
]
references = {}


@functools.cache
def read(path):
    data = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(data) if path.endswith('.gz') else data)


@functools.cache
def file_binding(path):
    data = (ROOT / path).read_bytes()
    return dict(path=path, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))


def ref(path, pointer=''):
    key = path + '#' + pointer
    references[key] = dict(file_binding(path), pointer=pointer)
    # Resolve every JSON pointer, so an exact case cannot silently drift away.
    if pointer:
        value = read(path)
        for part in pointer.lstrip('/').split('/'):
            part = part.replace('~1', '/').replace('~0', '~')
            value = value[int(part)] if isinstance(value, list) else value[part]
    return key


def retain_refs(value):
    if isinstance(value, dict):
        if isinstance(value.get('path'), str) and 'sha256' in value:
            path = ROOT / value['path']
            if path.is_file():
                key = ref(value['path'], value.get('pointer', ''))
                references[key]['recordedSHA256'] = value['sha256']
                references[key]['recordedDigestMatches'] = references[key]['sha256'] == value['sha256']
        for child in value.values():
            retain_refs(child)
    if isinstance(value, list):
        for child in value:
            retain_refs(child)


inventory = read(PUBLIC + 'expected-inventory.json')
entities = inventory['entities']
assert len(entities) == 5151
assert sum(e['kind'] == 'callable' for e in entities) == 2069
assert len({e['id'] for e in entities}) == 5151
catalog = []
attachments = collections.defaultdict(list)
checkpoints = []
for checkpoint_path in CHECKPOINTS:
    checkpoint = read(checkpoint_path)
    checkpoint_ref = ref(checkpoint_path)
    candidate_path = checkpoint['candidate']['path']
    candidate = read(candidate_path)
    candidate_ref = ref(candidate_path)
    assert references[candidate_ref]['sha256'] == checkpoint['candidate']['sha256']
    retain_refs(candidate)
    modern = 'v232/' in candidate_path
    version = '2.3.2' if modern else '2.0.16'
    baseline = candidate.get('baseline', inventory['baseline_commit'])
    checkpoints.append(dict(task=checkpoint['task'], attempt=checkpoint['attempt'],
                            checkpointRef=checkpoint_ref, candidateRef=candidate_ref,
                            version=version, baseline=baseline))
    units = [(f'/cases/{i}', case) for i, case in enumerate(candidate.get('cases', []))]
    units += [(f'/observations/{i}', case) for i, case in enumerate(candidate.get('observations', []))]
    if not units:
        units = [('', candidate)]
    for pointer, case in units:
        case_ref = ref(candidate_path, pointer)
        ids = case.get('entityIds', []) + ([case['entityId']] if 'entityId' in case else [])
        ids += [item['id'] for item in case.get('inventory', [])] if isinstance(case.get('inventory'), list) else []
        scoped = candidate.get('scopedInvocationOutcome') if not pointer else None
        if scoped:
            ids = [scoped['id']]
        # CT cases have shared context/editor bindings; this records participation,
        # never an invocation rejection contract for the editor/registration API.
        if candidate_path == R03 + 'command-transform/candidate-attempt2.json':
            ids = [item['id'] for item in candidate['entityBindings']]
        statement = case.get('asserted', case.get('observed', case.get('assertions', case.get('effect', case.get('name', case.get('outcome', candidate.get('observed', [])))))))
        if scoped:
            statement = scoped['outcome']
        if 'response' in case:
            statement = dict(request=case.get('request'), status=case.get('status'), response=case['response'], boundary=case.get('facet', 'selected RPC response'))
        if candidate_path == R03 + 'command-transform/candidate-attempt2.json':
            statement = candidate['confirmedAssertions'][case['id']]
        runtime_refs = []
        assertion_refs = []
        if candidate_path == R03 + 'command-transform/candidate-attempt2.json':
            assertion_refs.append(ref(candidate_path, '/confirmedAssertions/' + case['id']))
            runtime_refs.append(ref(R03 + 'command-transform/runtime-attempt2/result.json', pointer))
        if 'response' in case:
            assertion_refs.append(ref(candidate_path, pointer + '/response'))
        projection_pointer = case.get('projectionPointer', case.get('runPointer'))
        if projection_pointer and 'projection' in candidate:
            runtime_refs.append(ref(candidate['projection']['path'], projection_pointer))
        for key in ('ref', 'source', 'observationRef', 'caseRef'):
            if isinstance(case.get(key), dict) and 'path' in case[key]:
                runtime_refs.append(ref(case[key]['path'], case[key].get('pointer', '')))
        if scoped:
            runtime_refs.append(ref(scoped['caseRef']['path'], scoped['caseRef'].get('pointer', '')))
        item = dict(id=case_ref, version=version, baseline=baseline,
                    runtimeRefs=runtime_refs, assertionRefs=assertion_refs,
                    checkpointRef=checkpoint_ref, caseRef=case_ref,
                    inventoryIds=sorted(set(ids)), scopedStatement=statement,
                    status='N-qualified',
                    bindingRole='participating registration/editor/hook or invocation only as explicitly stated by the case',
                    coverageBoundary='Selected case only; no wholesale method, facade, ordering or absence claim.',
                    oldInventoryCoverageCredit=not modern,
                    scopeNote=candidate.get('scopeNote', candidate.get('limits', candidate.get('scope', ''))))
        catalog.append(item)
        for entity_id in item['inventoryIds']:
            assert entity_id in {e['id'] for e in entities}
            if not modern:
                attachments[entity_id].append(case_ref)

rows = []
for index, entity in enumerate(entities):
    contract = ref(PUBLIC + 'expected-inventory.json', f'/entities/{index}')
    declarative = entity['kind'] in ('namespace', 'type', 'type-reexport', 'schema-reexport')
    facets = []
    for name in ('rejection', 'ordering', 'sideEffect'):
        facets.append(dict(name=name, applicability='not-applicable' if declarative else 'required',
                           status='not-applicable' if declarative else 'N-required',
                           contractRefs=[contract], observationRefs=attachments.get(entity['id'], []),
                           reason=('Declaration identity itself is not executable; callable/member children remain separate.' if declarative else
                                   'Full facet not established. Linked selected-case witnesses establish only their explicit scope; unknown behavior is not proven absence.'),
                           **({} if declarative else {'blockerId': 'per-operation-evidence'})))
    rows.append(dict(inventoryId=entity['id'], kind=entity['kind'], surface=entity['surface'],
                     baseline=inventory['baseline_commit'], operationId=entity['id'], aliasProofRefs=[], facets=facets))

corpus_path = R03 + 'coverage-reconciliation/unchanged-corpus-at-8039748d.json.gz'
corpus = read(corpus_path)
corpus_ref = ref(corpus_path)
blockers = [dict(id='per-operation-evidence', reason='Conservatively unresolved disposition cells need contract/evidence assessment, applicability decisions or reusable witnesses; these are not a count of mandatory runtime executions.'),
            dict(id='version-transfer', reason='2.3.2 fork observations are separate; no transfer or equivalence proof to the frozen 2.0.16 inventory.'),
            dict(id='unchanged-Direnv', corpusRef=corpus_ref, reason='Known @madsoftwaredev/opencode-direnv 0.1.2 archive identity. Local shell qualified on upstream 2.3.1 and fork-source 2.3.2 only; this does not close frozen 2.0.16 or every facet.'),
            dict(id='unchanged-AFT', corpusRef=corpus_ref, reason='Known @cortexkit/aft-opencode 0.66.0 archive identity. Frozen 2.0.16 declared peer mismatch; dependency snapshot/native artifact and modern/legacy runtime coverage remain pending as recorded in corpus.'),
            dict(id='unchanged-Magic', corpusRef=corpus_ref, reason='Known @cortexkit/opencode-magic-context 0.49.68 archive identity, selected interpretation of metacontext. Modern and legacy runtime coverage remain pending; latest 2.3.2 setup-failure evidence is recorded in corpus.'),
            dict(id='legacy-runtime', reason='Legacy loader/runtime coverage remains separate; declaration evidence cannot establish runtime effects, cleanup or compatibility.')]
counts = collections.Counter(f['status'] for row in rows for f in row['facets'])
result = dict(schemaVersion=1, tasks=['M0.53.r03', 'M0.53.r04'],
              inventoryRef=ref(PUBLIC + 'expected-inventory.json'), rows=rows,
              declarationRelationships=[dict(group=g, relationship='declaration-only; no operational equivalence credit') for g in inventory['logical_groups']],
              acceptedCheckpoints=checkpoints, observations=catalog, blockers=blockers,
              unchangedCorpus=dict(reference=corpus_ref, inputRevision='8039748d', statusBoundary='Historical corpus at git revision 8039748d; subsequent status changes are outside this retained input.', uncompressedSHA256=hashlib.sha256(gzip.decompress((ROOT / corpus_path).read_bytes())).hexdigest(), identities=corpus['plugins'], nextV2Reference=corpus['nextV2Reference'], previousV2References=corpus['previousV2References']),
              outstandingFacets=[dict(inventoryId=row['inventoryId'], facet=f['name'], status=f['status'], blockerId=f['blockerId']) for row in rows for f in row['facets'] if f['status'] in ('N-required', 'blocked')],
              references=references, wholeStoryAccepted=False, epicComplete=False, newOriginalExecutions=0)
payload = json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode() + b'\n'
(OUT / 'coverage-table.json.gz').write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))
overview = dict(schemaVersion=1, tasks=result['tasks'], inventory=dict(entities=len(rows), callables=2069, version=inventory['package_version'], baseline=inventory['baseline_commit']),
                sourceDigests={path: references[path + '#']['sha256'] for path in CHECKPOINTS + [PUBLIC + 'expected-inventory.json', corpus_path]},
                tableSHA256=hashlib.sha256((OUT / 'coverage-table.json.gz').read_bytes()).hexdigest(),
                generatorSHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), facetCounts=dict(counts),
                acceptedCheckpointCount=len(checkpoints), selectedCaseCount=len(catalog),
                rowsWithScopedObservations=len(attachments), operationalAliasMerges=0,
                declarationOnlyLogicalGroups=len(inventory['logical_groups']), blockers=blockers,
                boundaries=['All facade IDs preserved individually; no unproven operational merges.',
                            'N-qualified witnesses in observations are exact selected scopes; broad row facets remain open.',
                            'Nonexecuting declaration identities have no runtime facet; their members are independent rows.',
                            '2.3.2 observations are catalogued separately and never credited to 2.0.16.',
                            'Adjacent registration/registry boundaries do not prove registered invocation behavior.',
                            'Outstanding facets enumerate conservatively unresolved disposition cells, not mandatory runtime runs; contract review, applicability decisions and reusable evidence may resolve cells.'],
                wholeStoryAccepted=False, epicComplete=False, newOriginalExecutions=0)
(OUT / 'overview.json').write_text(json.dumps(overview, indent=2, sort_keys=True) + '\n')
print(json.dumps({k: overview[k] for k in ('facetCounts', 'acceptedCheckpointCount', 'selectedCaseCount', 'rowsWithScopedObservations')}))
