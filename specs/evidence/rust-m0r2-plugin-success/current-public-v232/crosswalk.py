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

def load(relative):
    return json.loads((BASE / relative).read_text())

def source(relative):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', REV + ':' + relative], text=True)

def receipt(relative, pointer, **extra):
    return dict(file=str((BASE / relative).relative_to(ROOT)), pointer=pointer, **extra)

inventory = json.loads(gzip.decompress((HERE / 'inventory.json.gz').read_bytes()))
assert inventory['revision'] == REV
cases = load('http-complete-v232/public-cases.json')['cases']
runtime = load('http-complete-v232/runtime31/result.json')
assert runtime['status'] == 'passed' and runtime['baseline'] == REV
http = {}
for card in cases:
    sdk = card['sdkPath']
    indexes = [i for i, request in enumerate(runtime['requests']) if request['id'] == sdk]
    assert len(indexes) == 1 and sdk in runtime['results']
    http[sdk] = [receipt('http-complete-v232/runtime31/result.json', '/requests/' + str(indexes[0])), receipt('http-complete-v232/runtime31/result.json', '/results/' + sdk)]

# The generated aliases are direct assignments of the same function, not route guesses.
generated = source('packages/client/src/promise/generated/client.ts')
aliases = {}
for match in re.finditer(r'@deprecated Use `client\.([^`]+)`[^\n]*\*/\s*\n\s*(\w+): client\.([\w.]+)', generated):
    target = match[3]
    if match[1] == target:
        old = target.removeprefix('experimental.')
        aliases[old] = {'canonical': target, 'source': {'file': 'packages/client/src/promise/generated/client.ts', 'line': generated[:match.start()].count('\n') + 1}, 'retainedTest': {'file': 'packages/client/test/promise.test.ts', 'line': 92}}

gui_chain = [
    {'file': 'packages/app/src/runtime/plugin/host.tsx', 'line': 810},
    {'file': 'packages/app/src/runtime/plugin/plugins.tsx', 'line': 47},
    {'file': 'packages/app/src/runtime/server/client.tsx', 'line': 239},
    {'file': 'packages/app/src/runtime/server/api.ts', 'line': 25},
    {'file': 'packages/client/src/promise/client.ts', 'line': 10},
]
for anchor in gui_chain:
    assert len(source(anchor['file']).splitlines()) >= anchor['line']

storage_runtime = load('storage-worktree-v232/runtime26/result.json')
sse_runtime = load('sdk-tui-success-v232/loaded-run24/result.json')
assert storage_runtime['status'] == sse_runtime['status'] == 'passed'
stock_core = load('current-stock-v232/core-run.json')
domain_runtime = load('domain-v232/runtime34/result.json')
assert domain_runtime['status'] == 'passed'
domain_test = ROOT / 'rust/e2e/tests/plugin-domain-success/domain.test.ts'
domain_text = domain_test.read_text()
domain_witnesses = {}
facade = 'effect'
for line, content in enumerate(domain_text.splitlines(), 1):
    if 'it.live("Promise domain' in content:
        facade = 'promise'
    for match in re.finditer(r'ctx\.([\w.]+)\(', content):
        member = match[1]
        if member.split('.')[-1] in ['transform', 'reload', 'list', 'status', 'providers']:
            domain_witnesses.setdefault(facade + '.' + member, []).append(line)
data_index = load('tui-data-v232/method-index.json')
data_witnesses = {'tui.data.' + row['dataMethod']: (i, row) for i, row in enumerate(data_index['rows'])}
stock_witnesses = {}
for facade, prefix in [('effect', 'Effect'), ('promise', 'Promise')]:
    for filename, title, methods in [
        ('session-list', 'plugins list sessions with the same pages as Core' if facade == 'effect' else 'plugins list sessions and follow cursors', ['session.list']),
        ('session-compact', 'plugins can admit session compaction', ['session.compact']),
        ('session-instructions', 'plugins can put, list, and remove session instruction entries seen by the next model request', ['session.instructions.entry.put', 'session.instructions.entry.list', 'session.instructions.entry.remove']),
        ('session-remove', 'plugins can remove sessions and their children', ['session.remove', 'session.get']),
    ]:
        full_title = prefix + ' ' + title
        indexes = [i for i, result in enumerate(stock_core['testResults']) if result == ['pass', full_title]]
        assert len(indexes) == 1
        testfile = 'packages/core/test/plugin/' + filename + '.test.ts'
        text = source(testfile)
        line = next(i + 1 for i, content in enumerate(text.splitlines()) if full_title in content)
        for method in methods:
            stock_witnesses[facade + '.' + method] = dict(sourceTest={'file': testfile, 'line': line}, receipt=receipt('current-stock-v232/core-run.json', '/testResults/' + str(indexes[0])), assertionScope='positive real host context operation; negative cases in same test do not add method credit')
rows = []
for method in inventory['contexts']:
    identity = method['id']
    surface, member = identity.split('.', 1)
    row = dict(id=identity, source=method['origin'], qualification='unresolved', mechanism=None, witnesses=[], stockPositiveWitnesses=[], gaps=[])
    if surface in ('tui', 'gui') and member.startswith('client.'):
        sdk = member.removeprefix('client.')
        canonical = aliases.get(sdk, {}).get('canonical', sdk)
        row['sdkPath'] = sdk
        row['canonicalSdkPath'] = canonical
        if sdk in aliases:
            row['alias'] = aliases[sdk]
        if canonical in http:
            row.update(qualification='qualified-at-boundary' if surface == 'tui' and sdk == canonical else 'shared-behavior-only', mechanism='K-forwarding', witnesses=http[canonical], scope='loaded TUI plugin; fixture wire request and SDK result; backend effects unqualified')
        if canonical == 'experimental.session.log':
            row.update(qualification='qualified-at-boundary' if surface == 'tui' and sdk == canonical else 'shared-behavior-only', mechanism='K-streaming', witnesses=[receipt('sdk-tui-success-v232/loaded-run24/result.json', '/gates/0', title='a loaded file plugin streams session log events and calls typed RPC')], scope='loaded TUI; finite SSE fixture after seq 5; both seq 6 events rendered; deprecated log alias is the same function')
        if sdk == 'rpc':
            row.update(qualification='qualified-at-boundary' if surface == 'tui' else 'shared-behavior-only', mechanism='K-typed-RPC', witnesses=[receipt('sdk-tui-success-v232/loaded-run24/result.json', '/gates/0')], scope='loaded TUI typed RPC factory and returned echo method; fixture response echo:owned')
        if surface == 'gui':
            row['sharedFactorySourceChain'] = gui_chain
            row['guiExecuted'] = False
    if surface in ('promise', 'effect') and member in ['storage.get', 'storage.set', 'storage.scan', 'storage.remove', 'worktree.transform', 'worktree.reload', 'worktree.create', 'worktree.list', 'worktree.refresh', 'worktree.remove']:
        row.update(qualification='qualified-at-boundary', mechanism='N-backed', witnesses=[receipt('storage-worktree-v232/runtime26/result.json', '/gates/0', facade=surface, title=('Promise' if surface == 'promise' else 'Effect') + ' plugin storage and local worktree operations have real readbacks')], scope='constructed real Effect host / Promise adapter contexts; in-memory SQLite namespace and pagination; real local filesystem worktrees; no loaded entrypoint or restart claim')
        row['sourceTest'] = dict(file='rust/e2e/tests/plugin-storage-worktree/state.test.ts', binding='storage-worktree-v232/binding26.json', scope='A26 bound staged source; A25 compressed archive is superseded')
    if identity in stock_witnesses:
        row.update(qualification='qualified-at-boundary', mechanism='N-backed', stockPositiveWitnesses=[stock_witnesses[identity]], scope='unchanged stock test directly invokes real host context / Promise adapter with positive assertions')
    if identity in domain_witnesses:
        row.update(qualification='qualified-at-boundary', mechanism='N-backed', witnesses=[receipt('domain-v232/runtime34/result.json', '/gates/0', title=('Effect' if surface == 'effect' else 'Promise') + ' domain transforms reload and dispose')], sourceTest={'file': str(domain_test.relative_to(ROOT)), 'callLines': domain_witnesses[identity]}, scope='direct facade transform/reload/read with before/after assertions; registration.dispose facet observes reload no longer invoking callback')
        row['facets'] = ['registration disposal'] if member.endswith('.transform') else []
        if member.startswith('experimental.artifact.'):
            row['scope'] = 'plugin facade transform/reload directly invoked; prompts readback is Artifact.Service.prompts outside plugin Context'
    if identity in data_witnesses and row['qualification'] == 'unresolved':
        index, witness = data_witnesses[identity]
        row.update(qualification='shared-behavior-only', mechanism='N-backing-data', witnesses=[receipt('tui-data-v232/method-index.json', '/rows/' + str(index)), receipt('tui-data-v232/runtime26/result.json', '/gates/3')], scope='same backing data exposed as host.data; passing unchanged direct data tests; loaded plugin call and unexercised alias execution unqualified')
    if identity in ['tui.ui.model.variant.list', 'tui.ui.model.variant.set']:
        row.update(qualification='shared-behavior-only', mechanism='N-backing-model', witnesses=[receipt('tui-data-v232/runtime26/result.json', '/gates/0')], sourceTest={'file': 'packages/tui/test/plugin-model.test.tsx', 'line': 20}, scope='positive selected variant list/set/current assertions; current is backing accessor facet outside direct method denominator; no loaded plugin invocation claim')
        row['facets'] = ['variant.current readback']
    if identity == 'gui.dialogs.open':
        app_run = load('current-stock-v232/app-run.json')
        title = 'closing a shown dialog ends it once, whatever closes it afterwards'
        index = next(i for i, result in enumerate(app_run['testResults']) if result == ['pass', title])
        row.update(qualification='shared-behavior-only', mechanism='N-backing-dialog-machine', witnesses=[receipt('current-stock-v232/app-run.json', '/testResults/' + str(index))], sourceTest={'file': 'packages/app/src/runtime/plugin/dialog-machine.test.ts', 'line': 26}, sourceChain=[{'file': 'packages/app/src/runtime/plugin/host.tsx', 'line': 354}, {'file': 'packages/app/src/runtime/plugin/host.tsx', 'line': 378}], scope='positive shared dialog transition/ended-once facet; GUI Context invocation and mounted presentation not executed')
    row['pendingDomainSuite'] = 'runtime34 joined; additional direct facade gaps remain' if surface in ('promise', 'effect') else None
    if row['qualification'] == 'unresolved':
        row['gaps'].append('no exact accepted public method success witness joined')
    rows.append(row)

assert len(rows) == 794 and len({row['id'] for row in rows}) == 794
counts = {surface: dict(collections.Counter(row['qualification'] for row in rows if row['id'].startswith(surface + '.'))) for surface in ['promise', 'effect', 'tui', 'gui']}
stock = {}
for name in ['core', 'plugin', 'app', 'desktop', 'tui']:
    run = BASE / 'current-stock-v232' / (name + '-run.json')
    if run.exists():
        data = json.loads(run.read_text())
        stock[name] = dict(receipt=str(run.relative_to(ROOT)), counts=data.get('counts'), status='partially-joined' if name in ('core', 'app') else 'available-unjoined', credit=len(stock_witnesses) if name == 'core' else 1 if name == 'app' else 0, reason='only explicit positive source:test:receipt witnesses count; aggregate passes and LCOV do not')
    else:
        stock[name] = dict(status='pending', credit=0)
platform = {'gui.' + name for name in ['attention.notify', 'desktop.installed', 'desktop.launch', 'desktop.pick', 'desktop.reveal', 'desktop.zoom', 'links.exists', 'links.open', 'screen.current', 'system.copy', 'system.openExternal', 'system.save']}
gaps = [row['id'] for row in rows if row['qualification'] == 'unresolved']
gap_groups = {}
for identity in gaps:
    owner = '.'.join(identity.split('.')[:2])
    gap_groups.setdefault(owner, []).append(identity)
actions = dict(realPlatformEffectQualification=sorted(platform.intersection(gaps)), currentHostFixturesOrServiceActions=sorted(set(gaps) - platform))
data = dict(revision=REV, requirement='FC02', version='1.2', denominatorScope=['Promise Context', 'Effect Context', 'TUI Context', 'GUI renderer Context'], rows=rows, counts=counts, stockRuns=stock, outsideDenominator=['GUI main/host roots', 'unrelated declaration callbacks', 'typed RpcClient returned methods'], additionalAcceptedEvidence=[dict(receipt=receipt('sdk-tui-success-v232/loaded-run24/result.json', '/gates/0'), behavior='typed RPC echo:owned', scope='returned typed RPC client, not direct Context method rpc.call')], gaps=gaps, gapGroups=gap_groups, nextActions=actions)
payload = (json.dumps(data, indent=2, sort_keys=True) + '\n').encode()
(HERE / 'success-map.json.gz').write_bytes(gzip.compress(payload, mtime=0))
summary = dict(revision=REV, denominator=794, denominatorScope=data['denominatorScope'], counts=counts, uniqueCounts=dict(collections.Counter(row['qualification'] for row in rows)), stockRuns=stock, unresolvedMethods=data['gaps'], gapGroups=gap_groups, nextActionCounts={key:len(value) for key,value in actions.items()}, sha256=hashlib.sha256(payload).hexdigest(), caveat='Shared GUI SDK factory does not establish GUI execution; fixture forwarding does not establish backend effects; platform groups require actual integration effects, fixture checks can still proceed on current host.')
(HERE / 'success-summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
print(json.dumps({key: summary[key] for key in ['denominator', 'counts', 'uniqueCounts', 'sha256']}))
