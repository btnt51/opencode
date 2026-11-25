#!/usr/bin/env python3
"""Compile LR01–06 from immutable accepted observations; no runtime execution."""
import functools
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
B = 'specs/evidence/rust-m0r2-legacy-plugin-behavior/'
F = 'specs/evidence/rust-m0r3-legacy-flows/'
CAT = 'specs/evidence/rust-m0r3-legacy-plugin/catalog.json'
OLD = B + 'coverage-reconciliation/legacy-disposition.json'
NEW = B + 'remaining-six/qualification-candidate.json'
RUN21 = B + 'remaining-six/runtime-attempt21/result.json'
BASELINE = 'e51fc3232e41bfaa73e7d324f0d40112337b04a0'
references = {}


@functools.cache
def read(path):
    raw = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(raw) if path.endswith('.gz') else raw)


def ref(path, pointer=''):
    raw = (ROOT / path).read_bytes()
    key = path + '#' + pointer
    references[key] = dict(path=path, pointer=pointer, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    if pointer:
        value = read(path)
        for token in pointer.lstrip('/').split('/'):
            token = token.replace('~1', '/').replace('~0', '~')
            value = value[int(token)] if isinstance(value, list) else value[token]
    return key


def verify_refs(value):
    if isinstance(value, list):
        for item in value:
            verify_refs(item)
    if isinstance(value, dict):
        if 'sha256' in value and isinstance(value.get('path'), str) and (ROOT / value['path']).is_file():
            key = ref(value['path'], value.get('pointer', ''))
            assert references[key]['sha256'] == value['sha256'], value['path']
        for item in value.values():
            verify_refs(item)


acts = ['specs/rust-m0r2-legacy-plugin-behavior-qualification.json', 'specs/rust-m0r3-legacy-flows-qualification.json']
for path in acts:
    act = read(path)
    assert act['status'] == 'accepted' and act['baseline'] == BASELINE
    verify_refs(act)
    ref(path)
old = read(OLD)
new = read(NEW)
catalog = read(CAT)
verify_refs(new)
verify_refs(old['references'])
assert old['counts']['scopedObserved'] == 29
assert len(new['additionalLeafWitnesses']) == 6
assert catalog['sourcePin'] == BASELINE

witnesses = {}


def witness(name, statement, refs, limits):
    witnesses[name] = dict(kind='N', exactAssertion=statement, refs=refs, limits=limits)
    return name


loader = read(B + 'loader-order-candidate-attempt11.json')
loader_ids = []
for n, case in enumerate(loader['cases']):
    loader_ids.append(witness(case['id'], loader['unchangedFixtureAssertions'][case['id']],
        [ref(B + 'loader-order-candidate-attempt11.json', '/unchangedFixtureAssertions/' + case['id']),
         ref(B + 'runtime-attempt11/result.json', f'/cases/{n}')],
        'Local file loader only; next-plugin marker ok establishes continuation. Pure-mode failed marker read does not prove every reason for file absence.'))
order6 = witness('A6-awaited-order',
    'Eight hooks each await A:start,A:end,B:start,B:end with fixed inputs; B sees A output mutation; 16 callback starts/ends.',
    [ref(B + 'candidate-attempt6.json', '/leaves'), ref(B + 'runtime-attempt6/result.json', '/observations/trace'),
     ref(B + 'runtime-attempt6/result.json', '/observations/outputs')],
    'Actual loaded dispatcher, synthetic hook inputs; natural command/tool/model/compaction integration is not established.')
dispose8 = witness('A8-server-dispose-filter',
    'Two initializations/four publications; config/event/dispose callbacks each once; asynchronous dispose completion precedes repeated disposal and later global publication filtering checks.',
    [ref(B + 'candidate-attempt8.json', '/observedCounts'), ref(B + 'candidate-attempt8.json', '/publications'),
     ref(B + 'runtime-attempt8/result.json', '/observations/trace'),
     ref(B + 'runtime-attempt8/result.json', '/observations/afterFirstDispose'),
     ref(B + 'runtime-attempt8/result.json', '/observations/afterRepeatedDispose')],
    'Exact one-directory/one-event-type fixture; no universal delivery count, general teardown deadline, or unrelated process behavior.')
pty15 = witness('A15-PTY', read(B + 'shell-env-checkpoint-attempt15.json')['observed'],
    [ref(B + 'runtime-attempt15/result.json', '/checks/ptyResult'), ref(B + 'runtime-attempt15/result.json', '/checks/ptyCleanup'),
     ref(B + 'runtime-attempt15/result.json', '/checks/globalDispose'), ref(B + 'runtime-attempt15/result.json', '/cleanup')],
    'Selected actual local PTY marker, exit0 and owned-resource cleanup only.')
new_by_id = {}
for n, leaf in enumerate(new['additionalLeafWitnesses']):
    key = witness('A21-' + leaf['id'], leaf['observed'],
        [ref(NEW, f'/additionalLeafWitnesses/{n}'), ref(RUN21, leaf['resultPointer']),
         ref(NEW, '/source'), ref(NEW, '/binding')],
        'Independent fixture assertions on loaded plugins/registered adapters; no auth exchange or natural permission/model/compaction invocation claimed.')
    new_by_id[leaf['id']] = key
recovery21 = witness('A21-controlled-error-recovery-detail',
    dict(dispatch='Each permission/small-model/autocontinue controlled failure contains controlled callback failure, records only A:start, skips B; disabling failure restores A:start,A:end,B:start,B:end.',
         outputs=dict(permission=['ask','deny','deny','allow'], smallModel='{} throughout; both callbacks receive same synthetic provider', autocontinue=[True,False,False,True]),
         provider='models returns exact input models identity, no auth; failure cause contains controlled provider models failure; calls fail flags false,true,false and recovery returns same models.',
         target='Exact local target returned; controlled target failure is propagated; recovered target equals initial target.',
         remove='Returns undefined before and after controlled remove failure; marker calls exactly info, info with failRemove=true, info.'),
    [ref(NEW, '/source'), ref(NEW, '/additionalLeafWitnesses'), ref(RUN21, '/summary/caseResults')],
    'Assertion statements are bound to the independent fixture digest and its three exact passed cases, not to arbitrary callbacks.')
cleanup21 = witness('A21-runner-cleanup', 'Three selected cases pass; child naturally exits and is reaped; parent removes owned root.',
    [ref(RUN21, '/process'), ref(B + 'remaining-six/runtime-attempt21/launch-exit.json')],
    'Runner ownership/cleanup receipt; no plugin dispose assertion inferred from process exit.')

flow = read(F + 'candidate-attempt1.json')
flow_binding_path = F + 'selected-runtime-binding-attempt1.json'
flow_binding = read(flow_binding_path)
def flow_source(suffix):
    index = next(i for i, item in enumerate(flow_binding['pinnedSources']) if item['path'].endswith(suffix))
    return ref(flow_binding_path, f'/pinnedSources/{index}')
selected = F + 'selected/runtime-attempt1/result.json'
sdk = witness('LF-SDK', dict(success='session.list data is array; path.get/config.get data defined; errors undefined.',
    missing='session.get ses_no_such returns result.error defined matching {name:NotFoundError}; no throw-mode claim.'),
    [*[ref(selected, f'/cases/{i}') for i in range(4)], flow_source('/test/server/sdk-v1-smoke.test.ts')],
    'In-process app.fetch transport at http://test, not separate server SDK constructor coverage.')
tui = witness('LF-TUI-dispose', 'onDispose marker contains custom and aborted:true; second dispose leaves marker byte-for-byte unchanged.',
    [ref(selected, '/cases/5'), ref(F + 'candidate-attempt1.json', '/observed/selectedCases/5'), flow_source('/test/cli/tui/plugin-lifecycle.test.ts')],
    'Loaded TUI runtime with fixture API/mock runtime configuration; no visual interaction or unselected lifecycle tests inferred.')
shell = witness('LF-shell-nothrow', flow['observed']['shell'],
    [ref(F + 'shell/runtime-attempt1/result.json', '/observations'), ref(F + 'shell/runtime-attempt1/result.json', '/validated')],
    'Actual loaded plugin host shell tag: interpolation and cwd; .nothrow exit7 with empty stdout/stderr only.')
auth = witness('LF-auth-registration', 'User plugin overrides built-in github-copilot auth registration.',
    [ref(selected, '/cases/4'), ref(B + 'auth-registration-candidate-attempt12.json', '/observed')],
    'Registration only; no real credential/OAuth exchange.')

rows = []
for n, leaf in enumerate(catalog['leaves']):
    previous = next(row for row in old['leaves'] if row['id'] == leaf['id'])
    observations = list(previous['observed'])
    if leaf['id'] in new_by_id:
        observations.append(dict(witness=new_by_id[leaf['id']]))
    assert observations, leaf['id']
    facets = {}
    for facet in ('errors', 'order', 'dispose'):
        facets[facet] = dict(status='K-only', refs=[ref(CAT, f'/leaves/{n}')],
            reason='Declaration/selected behavior scope only; no independent general '+facet+' runtime claim or invented absence. Lifecycle is reconciled separately where applicable.')
    if leaf['id'] == 'legacy-plugin:entry:PluginModule.server':
        for facet in ('errors','order'):
            facets[facet] = dict(status='N', witnesses=loader_ids, reason='Exact local loader failures/order only.')
    if any(item.get('candidateRef','').startswith(B + 'candidate-attempt6.json') for item in observations):
        facets['order'] = dict(status='N', witnesses=[order6], reason='Fixed A/B asynchronous dispatcher ordering.')
    if leaf['id'] in new_by_id:
        facets['errors'] = dict(status='N', witnesses=[new_by_id[leaf['id']], recovery21], reason='One controlled failure and recovery for this exact operation.')
        facets['order'] = dict(status='N', witnesses=[new_by_id[leaf['id']], recovery21], reason='Exact callback trace/recovery sequence, not general registration ordering.')
    if leaf['id'] in ('legacy-plugin:hook:config','legacy-plugin:hook:event','legacy-plugin:hook:dispose'):
        facets['dispose'] = dict(status='N', witnesses=[dispose8], reason='Exact loaded lifecycle/filtering/repeat-dispose witness.')
    if leaf['id'] == 'legacy-plugin:hook:shell.env':
        facets['dispose'] = dict(status='N', witnesses=[pty15], reason='PTY/resource cleanup only, not a shell.env disposal callback.')
    if leaf['category'] == 'option':
        facets['dispose'] = dict(status='not-applicable', refs=[ref(CAT,f'/leaves/{n}')], reason='Option value has no independent dispose callback; loaded plugin/server lifecycle remains separate.')
    rows.append(dict(id=leaf['id'], category=leaf['category'], contractRef=ref(CAT,f'/leaves/{n}'), origin=leaf['origin'],
        observations=observations, facets=facets, boundedTo='Exact retained fixtures; facade/declaration relationships do not transfer operational credit.'))
assert len(rows) == len({row['id'] for row in rows}) == 35
assert set(new_by_id) == set(old['remainingIds'])

frozen = 'specs/evidence/rust-m0r3-plugin-rejections/coverage-reconciliation/unchanged-corpus-at-8039748d.json.gz'
corpus = read(frozen)
fixture_binding = read(B + 'runtime-binding-attempt17.json')
packages = []
for n, fixture in enumerate(fixture_binding['pluginFixtures']):
    package = next(p for p in corpus['plugins'] if p['name'] == fixture['packageName'])
    assert package['sha256'] == fixture['archive']['sha256'] and package['bytes'] == fixture['archive']['bytes']
    packages.append(dict(name=package['name'], version=package['version'], sha256=package['sha256'], bytes=package['bytes'], command=fixture['command'],
        immutableIdentityRef=ref(frozen, '/plugins/' + str(corpus['plugins'].index(package))),
        runtimeBindingRef=ref(B + 'runtime-binding-attempt17.json',f'/pluginFixtures/{n}'),
        observationRef=ref(B + 'runtime-attempt17/result.json','/command_check'),
        credit='Real unchanged package command registration/discovery only; no command execution, native job, arbitrary hook or model behavior.'))
source_assertions = dict(
    SDK=dict(sourceIdentityRef=flow_source('/test/server/sdk-v1-smoke.test.ts'), lines=[52,53,55], assertions=['const result = await sdk.session.get({ path: { id: \"ses_no_such\" } as never })', 'expect(result.error).toBeDefined()', 'expect(result.error).toMatchObject({ name: \"NotFoundError\" })']),
    TUI=dict(sourceIdentityRef=flow_source('/test/cli/tui/plugin-lifecycle.test.ts'), assertions=['expect(marker).toContain(\"custom\")', 'expect(marker).toContain(\"aborted:true\")', 'expect(after).toBe(marker)']),
    controlledSix=dict(sourceIdentityRef=ref(NEW,'/source'), authority='Exact independent callbacks.test.ts assertions bound by source digest and three passed runtime cases.'))
lanes = dict(auth=dict(witnesses=[auth], disposition='registration-only'), shell=dict(witnesses=[shell], disposition='host-shell interpolation/cwd/nothrow'),
             SDK=dict(witnesses=[sdk], disposition='in-process tuple transport'), TUI=dict(witnesses=[tui], disposition='aborted callback and repeat disposal'))
result = dict(schemaVersion=1, task='M0.54.r04', story='1-106', requirements=['LR01','LR02','LR03','LR04','LR05','LR06'], baseline=BASELINE,
    acceptedActs=[ref(p) for p in acts], profileRef=ref(B+'historical-lock-authoritative-profile.json'),
    historicalLockBoundary='Successful historical-lock undici7.26.0 alias on Bun1.3.14; manifest-aligned undici8.3.0 startup is not qualified.',
    inventoryRef=ref(CAT), previous29Ref=ref(OLD), additionalSixRef=ref(NEW), counts=dict(previousScoped=29, additionalScoped=6, reconciled=35, distinctIds=35, lanes=4),
    leaves=rows, lanes=lanes, witnesses=witnesses, sourceAssertions=source_assertions, corpus=dict(packages=packages, direnv=dict(disposition='V2-only; not applicable to Legacy corpus', identityRef=ref(frozen,'/plugins/2'))),
    unresolvedRequiredJoins=[], boundaries=['No broad alias/facade credit.', 'No real auth exchange, natural integration, or actual ToolContext.metadata returned-effect execution claim.',
        'K-only cells explicitly retain source-only disposition; they do not assert runtime absence or whole-method qualification.',
        'Legacy corpus package identities use the frozen revision8039748d snapshot, not live tracker status.'],
    references=references, wholeStoryAccepted=False, epicComplete=False, newOriginalExecutions=0)
(OUT/'reconciliation.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result['counts']))
