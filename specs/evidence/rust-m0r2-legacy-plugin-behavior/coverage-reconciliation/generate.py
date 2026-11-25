#!/usr/bin/env python3
"""Regenerate CR01–06 evidence disposition without executing Original or tests."""
import collections
import functools
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
BASE = 'specs/evidence/rust-m0r2-legacy-plugin-behavior/'
CATALOG = 'specs/evidence/rust-m0r3-legacy-plugin/catalog.json'
references = {}


@functools.cache
def read(path):
    return json.loads((ROOT / path).read_bytes())


def ref(path, pointer=''):
    raw = (ROOT / path).read_bytes()
    key = path + '#' + pointer
    references[key] = dict(path=path, pointer=pointer, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    if pointer:
        obj = read(path)
        for part in pointer.lstrip('/').split('/'):
            part = part.replace('~1', '/').replace('~0', '~')
            obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return key


def bind_refs(obj):
    if isinstance(obj, dict):
        if 'sha256' in obj and isinstance(obj.get('path'), str) and (ROOT / obj['path']).is_file():
            key = ref(obj['path'], obj.get('pointer', ''))
            assert references[key]['sha256'] == obj['sha256'], obj['path']
        for value in obj.values():
            bind_refs(value)
    if isinstance(obj, list):
        for value in obj:
            bind_refs(value)


catalog = read(CATALOG)
assert len(catalog['leaves']) == len({x['id'] for x in catalog['leaves']}) == 35
observations = collections.defaultdict(list)
packets = []
checkpoint_names = ['partial-checkpoint-attempt2.json', 'partial-checkpoint-attempt3.json',
                    'partial-checkpoint-attempt4.json', 'partial-checkpoint-attempt6.json',
                    'partial-checkpoint-attempt8.json', 'loader-order-partial-checkpoint-attempt11.json',
                    'auth-registration-partial-checkpoint-attempt12.json',
                    'shell-env-checkpoint-attempt15.json', 'unchanged-corpus-checkpoint-attempt17.json']
for name in checkpoint_names:
    checkpoint = read(BASE + name)
    bind_refs(checkpoint)
    packets.append(ref(BASE + name))


def add(ids, attempt, candidate, pointer, statement, runtime_pointer, role, assertion_pointer=None, remaining=None):
    candidate_path = BASE + candidate
    data = read(candidate_path)
    bind_refs(data)
    runtime_path = BASE + f'runtime-attempt{attempt}/result.json'
    item = dict(candidateRef=ref(candidate_path, pointer), assertionRef=ref(candidate_path, assertion_pointer or pointer),
                runtimeRef=ref(runtime_path, runtime_pointer), statement=statement, role=role,
                baseline=catalog['sourcePin'], profile='historical-lock-authoritative-undici7.26.0; Bun 1.3.14',
                bindingRef=ref(BASE + f'runtime-binding-attempt{attempt}.json'),
                remaining=remaining or 'Only the selected fixture scope; other errors, ordering, side effects and natural integration remain unresolved where applicable.')
    for leaf_id in ids:
        observations[leaf_id].append(item)


def hook(name):
    return 'legacy-plugin:hook:' + name


def tool(name):
    return 'legacy-plugin:tool:' + name


def entry(name):
    return 'legacy-plugin:entry:' + name


c2 = 'candidate-attempt2.json'
d2 = read(BASE + c2)
add([hook('tool'), tool('tool'), tool('tool.schema'), tool('ToolDefinition.execute')], 2, c2, '/observed/cases/0',
    'Selected loaded custom tool schema/JSON Schema validation fixture passed; this is not arbitrary hook invocation.', '/cases/0', 'loaded custom tool/schema and execution fixture', '/expectedAssertions')
add([hook('tool'), tool('ToolDefinition.execute')], 2, c2, '/observed/cases/1',
    'Structured custom tool result retained image/png attachment and output here is an image.', '/cases/1', 'loaded custom tool execution/result', '/expectedAssertions')
for i in [2, 3]:
    add([hook('experimental.chat.system.transform')], 2, c2, f'/observed/cases/{i}',
        d2['observed']['cases'][i]['name'] + '; fixed sync/async system fixture only.', f'/cases/{i}', 'host dispatch of loaded hook', '/expectedAssertions')
add(['legacy-plugin:option:PluginOptions', 'legacy-plugin:option:Config.plugin', entry('Plugin'), entry('PluginModule.server')],
    2, c2, '/observed/cases/4', 'Tuple plugin options source=tuple and enabled=true forwarded into loaded server plugin.', '/cases/4', 'loaded function/server/options', '/expectedAssertions/tupleOptions')

c3 = 'candidate-attempt3.json'
for i, case in enumerate(read(BASE + c3)['cases']):
    for case_id in case['cases']:
        runtime = read(BASE + 'runtime-attempt3/result.json')['cases']
        n = next(n for n, value in enumerate(runtime) if value['id'] == case_id)
        add([x['id'] for x in case['exactLeaves']], 3, c3, f'/cases/{i}', case['observed'], f'/cases/{n}',
            'loaded workspace register/configure/create' if i == 0 else 'built-in hook direct selected fixture')

add([tool('ToolContext.metadata'), tool('ToolContext.ask')], 4, 'candidate-attempt4.json', '/cases/0',
    read(BASE + 'candidate-attempt4.json')['cases'][0]['observe'], '/observations', 'actual loaded custom tool bridge callbacks',
    remaining='Metadata callbacks called three times but their returned effects executed zero times; actual metadata effects and product permission-engine integration remain unobserved. Ask allow/deny/allow-again is a controlled callback bridge.')

for n, leaf in enumerate(read(BASE + 'candidate-attempt6.json')['leaves']):
    add([hook(leaf['id'])], 6, 'candidate-attempt6.json', f'/leaves/{n}', leaf['scope'], leaf['output']['pointer'],
        'actual dispatcher with synthetic input/output; loaded A then B',
        remaining='Natural command/tool/model/compaction integration remains unresolved; the observed scope is awaited A→B dispatch with B seeing A mutation.')
for n, leaf in enumerate(read(BASE + 'candidate-attempt8.json')['leaves']):
    add([leaf['id']], 8, 'candidate-attempt8.json', f'/leaves/{n}',
        'Real loaded file plugin config once, directory-scoped event once, asynchronous dispose once; repeated disposal and later publication checks retain their packet scope.',
        leaf['callback']['pointer'], 'natural loaded file-plugin lifecycle')

c11 = 'loader-order-candidate-attempt11.json'
for n, case in enumerate(read(BASE + c11)['cases']):
    add([entry('PluginModule.server')], 11, c11, f'/cases/{n}', read(BASE + c11)['unchangedFixtureAssertions'][case['id']],
        f'/cases/{n}', 'loaded server module loader/order/failure continuation', '/unchangedFixtureAssertions/' + case['id'])

c12 = 'auth-registration-candidate-attempt12.json'
d12 = read(BASE + c12)
bind_refs(d12)
observations[hook('auth')].append(dict(candidateRef=ref(BASE + c12, '/observed'), assertionRef=ref(BASE + c12, '/observed/scope'),
    runtimeRef=ref(d12['observed']['caseRef']['path'], d12['observed']['caseRef']['pointer']),
    statement='User plugin overrides built-in github-copilot auth registration; no real credential or OAuth exchange.', role='registration only',
    baseline=catalog['sourcePin'], profile='historical-lock-authoritative', remaining='OAuth exchange, credential use, invocation failures and remaining auth behavior unobserved.'))
add([hook('shell.env')], 15, 'shell-env-checkpoint-attempt15.json', '/observed',
    read(BASE + 'shell-env-checkpoint-attempt15.json')['observed'], '/checks/ptyResult', 'natural HTTP/PTY actual hook marker',
    remaining='Exact selected local PTY marker and cleanup only; other shell environments, failure variants and hook ordering remain unresolved.')

source_path = BASE + 'coverage-reconciliation/source-discovery.json'
source_ref = ref(source_path)
notes = {
    hook('provider'): 'Provider container declared; no accepted packet observes its registration/invocation. Existing provider-model tests concern built-in model conversion and do not establish arbitrary Hooks.provider dispatch.',
    hook('permission.ask'): 'No exact quoted permission.ask occurrence in scanned historical host/core production .ts source. Declaration and controlled ToolContext.ask bridge do not establish a natural permission.ask hook integration; dynamic/custom calls are not excluded.',
    hook('experimental.provider.small_model'): 'Provider.getSmallModel source triggers this hook. Candidate tests getSmallModel returns appropriate small model; getSmallModel respects config small_model override; getSmallModel ignores invalid config small_model. No retained matching execution packet.',
    hook('experimental.compaction.autocontinue'): 'Compaction source triggers this hook. Existing test allows plugins to disable synthetic continue prompt uses autocontinue(false) backed by Layer.mock(Plugin.Service); source-only service fixture, not a loaded hook observation.',
    entry('WorkspaceAdapter.remove'): 'plugin can install a workspace adapter defines async remove() {} but does not call it. Workspace adapter runtime delegates remove; no retained remove execution witness.',
    entry('WorkspaceAdapter.target'): 'plugin can install a workspace adapter defines target(input) but does not call it. Workspace adapter runtime delegates target; no retained target execution witness.',
}
rows = []
for n, leaf in enumerate(catalog['leaves']):
    items = observations.get(leaf['id'], [])
    rows.append(dict(id=leaf['id'], publicPath=leaf['publicPath'], category=leaf['category'],
        sourcePointer=leaf['origin'], contractRef=ref(CATALOG, f'/leaves/{n}'),
        observationRefs=[item['runtimeRef'] for item in items], observed=items,
        remaining=[item['remaining'] for item in items] if items else ['No scoped observation; establish applicable success/error/ordering/side-effect behavior or justified applicability disposition.'],
        status='scoped-observed' if items else 'no-scoped-observation',
        sourceOnlyNote=notes.get(leaf['id']), sourceDiscoveryRef=source_ref if leaf['id'] in notes else None))
assert set(observations).issubset({leaf['id'] for leaf in catalog['leaves']})
corpus_checkpoint = BASE + 'unchanged-corpus-checkpoint-attempt17.json'
result = dict(schemaVersion=1, requirements=['CR01','CR02','CR03','CR04','CR05','CR06'], baseline=catalog['sourcePin'],
    inventoryRef=ref(CATALOG), profileRef=ref(BASE + 'historical-lock-authoritative-profile.json'),
    acceptedPacketRefs=packets, leaves=rows,
    remainingIds=[row['id'] for row in rows if not row['observed']],
    counts=dict(leaves=len(rows), scopedObserved=sum(bool(row['observed']) for row in rows), noScopedObservation=sum(not row['observed'] for row in rows), allLeavesStillHaveScopeLimits=len(rows)),
    unchangedCorpus=dict(checkpointRef=ref(corpus_checkpoint), runtimeRef=ref(BASE + 'runtime-attempt17/result.json', '/command_check'),
        observed=read(BASE + 'runtime-attempt17/result.json')['command_check'],
        boundary='Unchanged AFT and Magic command registration/discovery only. No command execution, arbitrary hook dispatch, native AFT job, model request, or further Magic behavior credit.'),
    remainingMandatoryFacts=['Six no-scoped-observation leaves need applicable behavior evidence or justified disposition; source test names are not executed observations.',
        'Synthetic dispatcher fixtures do not establish natural command/tool/model/compaction integration for the eight mapped hooks.',
        'ToolContext.metadata returned effects did not execute; controlled ask callbacks do not establish the product permission engine.',
        'Auth override is registration only; real auth exchanges and invocation failures are not observed.',
        'Error, ordering and side-effect coverage is limited to explicitly retained selected assertions, not whole-leaf acceptance.',
        'Manifest-aligned undici8.3.0 initialization remains distinct from the successful historical-lock-authoritative profile.',
        'Unchanged AFT/Magic evidence stops at command discovery; required further integrations need separate matching evidence.'],
    references=references, wholeStoryAccepted=False, epicComplete=False, newOriginalExecutions=0)
(OUT / 'legacy-disposition.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result['counts']))
