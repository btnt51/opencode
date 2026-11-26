import collections
import gzip
import hashlib
import json
import pathlib
import re
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[3]
REV = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
METHODS = {
    'agent': 'list get default update remove',
    'provider': 'list get add update remove models.set models.update models.remove',
    'model': 'list get update remove default.get default.set provider.list provider.get',
    'command': 'add',
    'integration': 'list get update remove method.list method.update method.remove',
    'mcp': 'list get set update remove',
    'reference': 'add remove list get',
    'skill': 'list get add update remove',
    'tool': 'list get namespace add update remove',
    'vcs': 'add default.get default.set',
    'websearch': 'add default.get default.set',
    'experimental.artifact': 'add remove default.get default.set',
    'worktree': 'add',
}
assert sum(len(value.split()) for value in METHODS.values()) == 60

def pinned(file):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', REV + ':' + file], text=True)

def load(file):
    return json.loads((BASE / file).read_text())

proofs = collections.defaultdict(list)
boundaries = []
def joined_run(relative, file, selected):
    run = load(relative)
    assert run['status'] == 'passed' and run['baseline'] == REV
    assert run['gates'][0]['process']['exitCode'] == 0 and run['gates'][0]['process']['reaped'] and not run['gates'][0]['process']['timedOut']
    text = (ROOT / file).read_text()
    if hashlib.sha256(text.encode()).hexdigest() != run['gates'][0]['stagedTest']['sha256']:
        boundaries.append(dict(file=file, receipt=relative, reason='current test bytes differ from bound staged source; no join'))
        return
    # Only explicit editor calls in the owning transform callback are candidates.
    transforms = list(re.finditer(r'(?:ctx|context|plugin|host)\.([\w.]+)\.transform\(\(?editor\)?\s*=>', text))
    promise_start = text.find('it.live("Promise')
    if promise_start < 0:
        promise_start = text.find('async setup(ctx)')
    for index, transform in enumerate(transforms):
        domain = transform[1]
        if domain not in selected:
            continue
        segment = text[transform.end():transforms[index + 1].start() if index + 1 < len(transforms) else len(text)]
        facade = 'promise' if promise_start >= 0 and transform.start() > promise_start else 'effect'
        for call in re.finditer(r'editor\.([\w.]+)\(', segment):
            method = call[1]
            if method not in selected[domain]:
                continue
            proofs[facade + '.' + domain + '.' + method].append(dict(receipt='specs/evidence/rust-m0r2-plugin-success/' + relative, pointer='/gates/0', caseTitle=next((title for title in run['gates'][0]['titles'] if title.lower().startswith(facade)), None), source=dict(file=file, line=text[:transform.end() + call.start()].count('\n') + 1, assertionLines=[text[:transform.end() + assertion.start()].count('\n') + 1 for assertion in re.finditer(r'\bexpect\(', segment)]), scope=selected[domain][method]))

dc = {domain: {method: 'positive callback assertion; missing get returns undefined / list is array; no nonempty registry claim' for method in ['list', 'get']} for domain in ['agent', 'provider', 'model', 'integration', 'reference', 'skill', 'tool']}
dc['command'] = {'add': 'command seed name/description read back through list, reload, then removal after disposal'}
dc['skill']['add'] = 'skill seed fields read back through list and reload, then absence after disposal'
joined_run('domain-v232/runtime36/result.json', 'rust/e2e/tests/plugin-domain-success/domain.test.ts', dc)
joined_run('server-registry-v232/runtime50/result.json', 'rust/e2e/tests/plugin-server-registry/registry.test.ts', {
    'agent': {'update': 'fixture agent title mutation read back through agent.get'},
    'provider': {'add': 'fixture provider and model registered; provider.get readback'},
    'model': {'default.set': 'fixture default provider/model readback'},
    'vcs': {'add': 'credential-free VCS callbacks invoked and exact results read back', 'default.set': 'fixture VCS implementation selected; get/base/branch/status/diff readbacks'},
    'websearch': {'add': 'fixture query invoked with exact input and result'},
})
joined_run('server-integration-v232/runtime43/result.json', 'rust/e2e/tests/plugin-integration-success/integration.test.ts', {'integration': {'method.update': 'controlled OAuth/key/external methods registered, credential and connection result assertions'}})
joined_run('storage-worktree-v232/runtime26/result.json', 'rust/e2e/tests/plugin-storage-worktree/state.test.ts', {'worktree': {'add': 'local filesystem strategy create/list/refresh/remove marker readbacks'}})
catalog_scopes = {
    'agent': 'reviewer primary/default selection and description read back; removed entry absent; disposal restores original catalog',
    'provider': 'provider seed and three model definitions; set/update/remove exact model fields, provider name update/removal, catalog restoration after disposal',
    'model': 'seeded provider/model get/list, default selection readback, immutable provider inputs, public model name mutation and model removal; catalog restoration after disposal',
    'integration': 'integration name and key-method list/update exact readback; affirmative method object before guarded removal; integration removal and original catalog restoration',
    'reference': 'owned local source exact editor get/list and public path readback, removal and original catalog restoration',
    'skill': 'owned skill fields/list and description update readback, removal and original catalog restoration',
}
joined_run('editor-catalog-v232/runtime65/result.json', 'rust/e2e/tests/plugin-editor-catalog/catalog.test.ts', {domain: {method: scope for method in METHODS[domain].split()} for domain, scope in catalog_scopes.items()})
joined_run('editor-selection-v232/runtime65/result.json', 'rust/e2e/tests/plugin-editor-selection/selection.test.ts', {
    'tool': {method: 'namespaced tool id/description/list readbacks; description update; removal and reappearance after removal-registration disposal; no tool execution claim' for method in METHODS['tool'].split()},
    'vcs': {method: 'default selection exact get plus public VCS branch result; fixture implementation, no real repository mutation claim' for method in METHODS['vcs'].split()},
    'websearch': {method: 'disabled false/default provider id exact editor readback and changed provider inventory; no remote query' for method in METHODS['websearch'].split()},
    'experimental.artifact': {method: 'default provider id/undefined readback; seed addition/removal observed via Artifact.Service.prompts outside plugin Context; no artifact renderer/create operation' for method in METHODS['experimental.artifact'].split()},
})
joined_run('editor-mcp-v232/runtime63/result.json', 'rust/e2e/tests/plugin-editor-mcp/mcp.test.ts', {'mcp': {method: 'production MCP layer, disabled local /bin/false entry; exact config list/get, codemode update, removal, disabled/absent public list and restoration after registration disposal; pool connection is a throwing guard, never a remote endpoint' for method in METHODS['mcp'].split()}})

# These postconditions distinguish each operation from a no-op. Keep their
# exact assertion lines alongside the bound runtime65 source identities.
distinguishing = {
    'provider.models.set': dict(file='rust/e2e/tests/plugin-editor-catalog/catalog.test.ts', receipt='editor-catalog-v232/runtime65/result.json', needles=['expect(editor.get(providerID)?.models.get(modelBID)).toBeUndefined()', 'expect(editor.get(providerID)?.models.get(modelBID)).toMatchObject({ id: modelBID })'], postcondition='model B is absent in the one-model seed and present after models.set replaces the catalog'),
    'integration.method.remove': dict(file='rust/e2e/tests/plugin-editor-catalog/catalog.test.ts', receipt='editor-catalog-v232/runtime65/result.json', needles=['expect(editor.method.list(providerID)).toContainEqual(expect.objectContaining({ type: "key", label: "ED key updated" }))', 'expect(editor.method.list(providerID)).not.toContainEqual(expect.objectContaining({ type: "key", label: "ED key updated" }))', 'expect(editor.get(providerID)).toMatchObject({ id: providerID, name: "ED Integration" })'], postcondition='updated key method is present before removal, absent afterwards, while its parent integration still exists before parent removal'),
    'tool.namespace': dict(file='rust/e2e/tests/plugin-editor-selection/selection.test.ts', receipt='editor-selection-v232/runtime65/result.json', needles=['expect(toolSnapshot.codeModeCatalog).toBeDefined()', 'expect(toolSnapshot.codeModeCatalog.tools).toContainEqual(', 'expect.objectContaining({ type: "namespace", name: "ed", description: "ED tools" })'], postcondition='actual Tool.Service snapshot codeModeCatalog contains namespace entry with exact name and description, independently of the tool id'),
}
for method, detail in distinguishing.items():
    text = (ROOT / detail['file']).read_text()
    promise_start = text.find('it.live("Promise')
    if promise_start < 0:
        promise_start = text.find('async setup(ctx)')
    for facade in ['effect', 'promise']:
        selected = [witness for witness in proofs[facade + '.' + method] if witness['receipt'].endswith(detail['receipt'])]
        assert selected, (facade, method)
        for witness in selected:
            lines = []
            for needle in detail['needles']:
                candidates = [index + 1 for index, line in enumerate(text.splitlines()) if needle in line and ((sum(len(item) for item in text.splitlines(keepends=True)[:index]) > promise_start) == (facade == 'promise'))]
                before = method == 'provider.models.set' and 'toBeUndefined' in needle or method == 'integration.method.remove' and ')).toContainEqual(' in needle
                matched = [line for line in candidates if line < witness['source']['line']] if before else [line for line in candidates if line > witness['source']['line']]
                assert matched, (facade, method, needle)
                lines.append(max(matched) if before else min(matched))
            witness['distinguishingPostcondition'] = dict(description=detail['postcondition'], assertionLines=lines)

core = load('current-stock-v232/core-run.json')
# Existing explicit production-host mutation test; do not infer from coverage.
stock_file = 'packages/core/test/plugin/models-dev.test.ts'
stock_text = pinned(stock_file)
title = 'shares definitions between Locations while provider and model edits own their copies'
matches = [(index, case) for index, case in enumerate(core['testResults']) if case[0] == 'pass' and title in case[1]]
if matches:
    title_start = stock_text.find('"' + title)
    segment = stock_text[title_start:]
    end = segment.find('\n  it.', 10)
    segment = segment[:end] if end >= 0 else segment
    # Only these explicit host editor updates have independent positive owned-record assertions.
    for domain in ['provider', 'model']:
        match = re.search(r'first\.host\.' + domain + r'\s*\.transform\(\(editor\) => \{\s*editor\.update\(', segment)
        if match:
            proofs['effect.' + domain + '.update'].append(dict(receipt='specs/evidence/rust-m0r2-plugin-success/current-stock-v232/core-run.json', pointer='/testResults/' + str(matches[0][0]), caseTitle=matches[0][1][1], source=dict(file=stock_file, line=stock_text[:title_start + match.start()].count('\n') + 1), scope='real Effect plugin host transforms mutate owned provider/model records; shared source snapshot remains pristine'))

adapter_file = 'packages/plugin/src/promise/adapter.ts'
adapter = pinned(adapter_file)
wrapper_start = adapter.index('const transform =')
wrapper = dict(file=adapter_file, line=adapter[:wrapper_start].count('\n') + 1, contract='generic transform forwards the exact editor object to Promise callback; registration wrapper changes effect execution/disposal, not editor object')
rows = []
for facade in ['effect', 'promise']:
    for domain, methods in METHODS.items():
        file = 'packages/plugin/src/' + facade + '/' + ('artifact' if domain == 'experimental.artifact' else domain) + '.ts'
        text = pinned(file)
        for method in methods.split():
            identity = facade + '.' + domain + '.' + method
            leaf = method.split('.')[-1]
            parent = re.search(r'readonly ' + re.escape(method.split('.')[0]) + r':\s*\{', text) if '.' in method else None
            offset = parent.end() if parent else 0
            declaration = re.search(r'^\s*' + re.escape(leaf) + r'(?:<[^\n]+>)?\(', text[offset:], re.M)
            assert declaration, identity
            direct = proofs[identity]
            sibling = proofs[('effect' if facade == 'promise' else 'promise') + '.' + domain + '.' + method]
            row = dict(id=identity, logicalMethod=domain + '.' + method, sourceContract=dict(file=file, line=text[:offset + declaration.start()].count('\n') + 1, evidence='K-source-contract', pureDeterministicSuccess=False), status='direct-runtime-success' if direct else 'shared-editor-implementation' if sibling else 'unjoined', executionAtExactFacade=bool(direct), witnesses=direct, siblingWitnesses=sibling if not direct else [], aliasSource=wrapper if domain in ['agent', 'model', 'provider', 'mcp', 'reference', 'skill'] else None)
            if row['status'] == 'shared-editor-implementation' and row['aliasSource'] is None:
                row.update(status='unjoined', siblingWitnesses=[], gap='domain has a custom adapter; no identity reuse credited without specific proof')
            if row['status'] == 'unjoined':
                row['gap'] = 'public editor contract is source-confirmed; no matched affirmative runtime witness joined'
                row['closureCondition'] = 'invoke in actual transform callback; seed owned data; assert exact list/get/default result against seeded state' if leaf in ['get', 'list'] else 'invoke in actual transform callback; assert selected default/namespace through consumer readback and disposal' if leaf in ['default', 'namespace'] or method.startswith('default.') else 'invoke in actual transform callback; assert exact added/updated/removed owned entry after reload, preserve sibling entry, and check disposal restores prior projection'
            rows.append(row)
assert len(rows) == len({row['id'] for row in rows}) == 120
returned = [dict(group='domain registrations', methods=['Promise dispose()', 'Effect dispose effect value'], evidence='domain-v232/runtime36/result.json#/gates/0', scope='callback reload stops after disposal; Effect disposal is an effect value, not an additional callable method'), dict(group='RPC registration', methods=['dispose', 'events.emit'], evidence='server-session-v232/runtime41/result.json#/gates/0', scope='dispose completion only; events.emit not joined by this receipt'), dict(group='worktree strategy callbacks', methods=['create', 'list', 'remove'], evidence='storage-worktree-v232/runtime26/result.json#/gates/0', scope='host-invoked callbacks with local filesystem markers; separate from editor.add')]
returned.extend([
    dict(group='catalog registration restoration', methods=['Promise dispose()', 'Effect dispose effect value'], evidence='editor-catalog-v232/runtime65/result.json#/gates/0', scope='agent/provider/model/skill/reference/integration public catalog equality restored and provider rebuild counter increases after disposal'),
    dict(group='tool removal registration restoration', methods=['Promise dispose()', 'Effect dispose effect value'], evidence='editor-selection-v232/runtime65/result.json#/gates/0', scope='removed owned tool reappears when removal registration is disposed'),
    dict(group='MCP registration restoration', methods=['Promise dispose()', 'Effect dispose effect value'], evidence='editor-mcp-v232/runtime63/result.json#/gates/0', scope='disabled server disappears after remove, reappears after removal disposal and disappears after seed disposal'),
])
mcp = dict(config={'type': 'local', 'command': ['/bin/false'], 'disabled': True}, receipt='editor-mcp-v232/runtime63/result.json#/gates/0', service='production Mcp.layer with real PluginHost; McpPool.connection throwing guard excludes external connection', operations=['set(name, config)', 'get(name) exact config', 'list() contains entry', 'update(name, cfg => cfg.codemode = false)', 'public listing reaches disabled state', 'remove(name)', 'public listing absence and restoration after registration disposal'], noRemote=True, note='Direct paired editor callbacks are established by runtime63. SC50 empty stub remains excluded; no enabled connection, spawned server, tool RPC or remote transport behavior is claimed.')
data = dict(requirement='ED01', revision=REV, logicalCount=60, facadeCount=120, rows=rows, returnedControls=returned, unresolvedBoundaries=boundaries, mcpPositiveFixtureShape=mcp, excludedReceiptScopes=[dict(receipt='server-forwarding-v232/runtime46/result.json', reason='forwarded public API successes do not invoke editor methods; no editor credit'), dict(receipt='command-auth-v232/runtime46/result.json', reason='command/auth context behavior is not editor control execution; no blanket editor credit')])
payload = (json.dumps(data, indent=2, sort_keys=True) + '\n').encode()
(HERE / 'map.json.gz').write_bytes(gzip.compress(payload, mtime=0))
summary = dict(requirement='ED01', revision=REV, logicalCount=60, facadeCount=120, counts=dict(collections.Counter(row['status'] for row in rows)), byFacade={facade:dict(collections.Counter(row['status'] for row in rows if row['id'].startswith(facade + '.'))) for facade in ['effect', 'promise']}, residuals=[row['id'] for row in rows if row['status'] == 'unjoined'], boundaries=boundaries, sha256=hashlib.sha256(payload).hexdigest(), caveat='No API-name/coverage inference. K declarations establish contracts, not runtime success. Shared implementations retain exact-facade execution=false. Returned controls are facets outside the 120 editor method denominator.')
(HERE / 'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
print(json.dumps(summary))
