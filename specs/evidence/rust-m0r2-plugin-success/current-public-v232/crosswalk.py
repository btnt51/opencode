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
    file = BASE / relative
    return json.loads(gzip.decompress(file.read_bytes()) if relative.endswith('.gz') else file.read_text())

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
domain_runtime = load('domain-v232/runtime36/result.json')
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
gui_run = load('gui-client-v232/run38.json.gz')
assert gui_run['status'] == 'passed' and gui_run['exitCode'] == 0 and gui_run['rootRemoved'] and not gui_run['pageErrors']
assert gui_run['fixture']['mounted'] and gui_run['fixture']['cleaned'] and not gui_run['fixture']['errors'] and not gui_run['fixture']['escaped']
gui_http = {}
for index, request in enumerate(gui_run['fixture']['requests']):
    sdk = request['tag']
    indexes = [i for i, result in enumerate(gui_run['fixture']['results']) if result['sdkPath'] == sdk]
    assert len(indexes) == 1
    gui_http[sdk] = [receipt('gui-client-v232/run38.json.gz', '/fixture/requests/' + str(index)), receipt('gui-client-v232/run38.json.gz', '/fixture/results/' + str(indexes[0]))]
assert len(gui_http) == 167
browser_run = load('current-gui-browser-v232/run34.json')
assert browser_run['returncode'] == 0 and browser_run['rootRemoved']
browser_text = source('packages/app/component-tests/plugin-host.spec.ts')
browser_log = gzip.decompress((BASE / 'current-gui-browser-v232/run34.log.gz').read_bytes()).decode()
assert '39 passed' in browser_log
stories = list(re.finditer(r'\bstory\(\s*"([^"]+)"', browser_text))
gui_methods = {}
for start_line in [142, 266, 346, 383, 705, 1103, 1181]:
    offset = sum(len(line) for line in browser_text.splitlines(keepends=True)[:start_line - 1])
    index = max(i for i, match in enumerate(stories) if match.start() <= offset + 10)
    story = stories[index]
    segment = browser_text[story.start():stories[index + 1].start() if index + 1 < len(stories) else len(browser_text)]
    title = story[1]
    assert title in browser_log
    for match in re.finditer(r'ctx\.([\w.]+)\(', segment):
        gui_methods.setdefault('gui.' + match[1], []).append(dict(title=title, line=browser_text[:story.start() + match.start()].count('\n') + 1))
    if start_line == 266:
        for match in re.finditer(r'dialogs\.(confirm|alert|select)\(', segment):
            gui_methods.setdefault('gui.dialogs.' + match[1], []).append(dict(title=title, line=browser_text[:story.start() + match.start()].count('\n') + 1))
    if start_line == 383:
        for match in re.finditer(r'createComponent\(ui\.(\w+)', segment):
            gui_methods.setdefault('gui.ui.' + match[1], []).append(dict(title=title, line=browser_text[:story.start() + match.start()].count('\n') + 1))
td_run = load('tui-state-v232/runtime39/result.json')
assert td_run['status'] == 'passed'
td_text = (ROOT / 'rust/e2e/tests/plugin-tui-state-success/plugin/tui.tsx').read_text()
td_methods = set(re.findall(r'ctx\.([\w.]+)\(', td_text))
for domain in ['agent', 'command', 'integration', 'model', 'provider', 'reference', 'skill', 'mcp.server', 'mcp.resource']:
    td_methods.update('data.location.' + domain + '.' + method for method in ['sync', 'list', 'invalidate'])
sc_qualification = load('server-session-v232/qualification.json')
accepted_runs = {}
for name, relative in [('session41', 'server-session-v232/runtime41/result.json'), ('integration43', 'server-integration-v232/runtime43/result.json'), ('controls43', 'tui-controls-v232/runtime43/result.json')]:
    accepted_runs[name] = load(relative)
    assert accepted_runs[name]['status'] == 'passed'
session_source = ROOT / 'rust/e2e/tests/plugin-server-success/session.test.ts'
integration_source = ROOT / 'rust/e2e/tests/plugin-integration-success/integration.test.ts'
controls_source = ROOT / 'rust/e2e/tests/plugin-tui-controls/plugin/tui.tsx'
for key, file in [('session41', session_source), ('integration43', integration_source)]:
    assert hashlib.sha256(file.read_bytes()).hexdigest() == accepted_runs[key]['gates'][0]['stagedTest']['sha256']
integration_methods = set(re.findall(r'(?:ctx|plugin)\.([\w.]+)\(', integration_source.read_text()))
controls_methods = set(re.findall(r'ctx\.([\w.]+)\(', controls_source.read_text()))
gw_run = load('gui-window-v232/run43.json.gz')
assert gw_run['status'] == 'passed' and gw_run['exitCode'] == 0 and gw_run['rootRemoved'] and not gw_run['pageErrors']
assert gw_run['fixture']['mounted'] and gw_run['fixture']['cleaned'] and not gw_run['fixture']['errors']
gw_source = ROOT / 'rust/e2e/tests/plugin-gui-window/suite.ts'
gw_text = gw_source.read_text()
assert hashlib.sha256(gw_source.read_bytes()).hexdigest() == gw_run['inputHashes'][str(gw_source.relative_to(ROOT))]
gw_observations = {item['key']: (index, item) for index, item in enumerate(gw_run['fixture']['observations'])}
gw_methods = {}
checks = list(re.finditer(r'await check\(\s*"([^"]+)"', gw_text))
for index, check in enumerate(checks):
    observation_index, observation = gw_observations[check[1]]
    assert observation['passed'] and observation['expected'] == observation['actual']
    segment = gw_text[check.start():checks[index + 1].start() if index + 1 < len(checks) else len(gw_text)]
    for match in re.finditer(r'ctx\.([\w.]+)\(', segment):
        gw_methods.setdefault('gui.' + match[1], []).append(dict(key=check[1], observationIndex=observation_index, line=gw_text[:check.start() + match.start()].count('\n') + 1, expected=observation['expected']))
stock_witnesses = {}
for facade, prefix in [('effect', 'Effect'), ('promise', 'Promise')]:
    for filename, title, methods in [
        ('permission-assert', 'plugins assert permissions and receive outcomes as tool errors' if facade == 'effect' else 'plugins assert permissions with plain input', ['permission.assert']),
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
reviewed = {}


def record_server_tests(folder, attempt, suite, members, scope):
    file = f'{folder}/runtime{attempt}/result.json'
    run = load(file)
    gate, = run['gates']
    assert run['status'] == gate['status'] == 'passed' and run['baseline'] == REV
    assert gate['inputsUnchanged'] and gate['process']['exitCode'] == 0 and gate['process']['reaped']
    assert hashlib.sha256((ROOT / suite).read_bytes()).hexdigest() == gate['stagedTest']['sha256']
    for facade in ['effect', 'promise']:
        case, = [item['name'] for item in gate['summary']['caseResults']
                 if item['status'] == 'pass' and facade in item['name'].lower().split()]
        for member in members:
            reviewed[f'{facade}.{member}'] = dict(mechanism='N-server-facade', scope=scope,
                sourceTest=dict(file=suite), witnesses=[receipt(file, '/gates/0', title=case)])


record_server_tests('server-forwarding-v232', 46, 'rust/e2e/tests/plugin-server-forwarding/forwarding.test.ts',
    ['generate.text', 'experimental.generate.text', 'experimental.generate.image', 'experimental.generate.decisions',
     'permission.list', 'permission.get', 'permission.reply', 'permission.assert'],
    'Exact plugin input and output at controlled Generate and Permission service boundaries. No provider execution.')
record_server_tests('command-auth-v232', 46, 'rust/e2e/tests/plugin-command-auth/command.test.ts',
    ['integration.transform', 'integration.command.connect', 'integration.command.status', 'integration.command.cancel'],
    'Owned command emits synthetic credential. Verified pending status, completion, credential readback and cancellation.')
record_server_tests('server-registry-v232', 50, 'rust/e2e/tests/plugin-server-registry/registry.test.ts',
    ['agent.get', 'agent.list', 'agent.transform', 'provider.get', 'provider.transform', 'model.default', 'model.transform',
     'vcs.get', 'vcs.base', 'vcs.status', 'vcs.diff', 'vcs.transform', 'vcs.branch.list', 'websearch.query',
     'websearch.transform', 'plugin.list', 'mcp.list', 'mcp.reload', 'mcp.transform', 'session.create', 'session.get', 'session.move'],
    'Isolated registries with seeded agent, provider, default model, VCS/search callbacks. Empty MCP fixture, same-directory session move.')
record_server_tests('server-callbacks-v232', 55, 'rust/e2e/tests/plugin-server-callbacks/callbacks.test.ts',
    ['session.command', 'session.generate', 'experimental.terminal.read', 'session.hook', 'permission.hook', 'tool.hook', 'aisdk.hook'],
    'Recorded command/generate calls use a controlled Session service. Real terminal read returns null for an unowned terminal. Real callbacks run, mutate and dispose.')
bus_file = 'promise-event-v232/runtime55/result.json'
bus_result = load(bus_file)
bus_test = 'rust/e2e/tests/plugin-promise-event/events.test.ts'
assert bus_result['baseline'] == REV and bus_result['status'] == 'passed' and bus_result['selected'] == 1
assert hashlib.sha256((ROOT / bus_test).read_bytes()).hexdigest() == bus_result['fixtureSHA256']
reviewed['promise.event.subscribe'] = dict(mechanism='N-real-Promise-bus', witnesses=[receipt(bus_file, '/title')],
    sourceTest=dict(file=bus_test), scope='First warmup observed on real bus, unrelated RPC filtered, target type/data received, owned iterator cancelled.')
display_file = 'tui-display-v232/runtime55/result.json'
display_run = load(display_file)
display_gate, = display_run['gates']
assert display_run['baseline'] == REV and display_run['status'] == display_gate['status'] == 'passed' and display_gate['inputsUnchanged']
for member, scope in [('ui.tabs.list', 'Empty tabs on home'), ('ui.model.current', 'No selected model'),
                      ('attention.notify', 'Disabled notification result'), ('markdown.registerCodeBlockRenderer', 'Registration, disposal and re-registration after activation')]:
    reviewed['tui.' + member] = dict(mechanism='N-loaded-TUI-display', witnesses=[receipt(display_file, '/gates/0')],
        sourceTest=dict(file='rust/e2e/tests/plugin-tui-display/display.test.ts'), scope=scope)
backed_file = 'tui-backed-v232/runtime64/result.json'
backed_run = load(backed_file)
backed_gate, = backed_run['gates']
assert backed_run['baseline'] == REV and backed_run['status'] == backed_gate['status'] == 'passed' and backed_gate['inputsUnchanged']
for member in ['data.session.family', 'data.session.root', 'data.session.permission.list', 'data.session.pending.sync',
               'data.session.pending.invalidate', 'data.session.form.list', 'data.session.form.sync', 'data.session.form.invalidate',
               'ui.model.variant.list', 'ui.model.variant.set']:
    reviewed['tui.' + member] = dict(mechanism='N-loaded-TUI-data-model', witnesses=[receipt(backed_file, '/gates/0')],
        sourceTest=dict(file='rust/e2e/tests/plugin-tui-backed/backed.test.ts'),
        scope='Loaded plugin verifies root/child family, empty collections, refetch after invalidation, and visible variant selection/clear/rejection.')

data_file = 'tui-remaining-v232/runtime52/result.json'
data_run = load(data_file)
data_gate, = data_run['gates']
assert data_run['baseline'] == REV and data_run['status'] == data_gate['status'] == 'passed' and data_gate['inputsUnchanged']
assert data_run['fixtureObservations']['form-calls-complete'] == {'cancelVoid': True, 'replyVoid': True}
for member in ['location.default', 'location.invalidate', 'location.sync', 'project.permission.invalidate',
               'project.permission.list', 'project.permission.sync', 'session.get', 'session.invalidate', 'session.list',
               'session.sync', 'session.message.invalidate', 'session.message.sync', 'session.permission.invalidate',
               'session.permission.sync', 'shell.invalidate', 'shell.sync', 'session.form.cancel', 'session.form.reply']:
    reviewed['tui.data.' + member] = dict(mechanism='N-loaded-TUI-data', witnesses=[receipt(data_file, '/gates/0')],
        sourceTest=dict(file='rust/e2e/tests/plugin-tui-remaining/data.test.ts'),
        scope='Owned project permission and session readback, isolated per-route refresh counts; forms return void with exact DELETE/query and POST/body.')

stream_file = 'gui-stream-v232/run52.json.gz'
stream_run = load(stream_file)
assert stream_run['revision'] == REV and stream_run['exitCode'] == 0 and stream_run['rootRemoved']
assert stream_run['status'] == 'passed' and not stream_run['pageErrors']
assert stream_run['fixture']['mounted'] and stream_run['fixture']['cleaned'] and not stream_run['fixture']['errors']
for member in ['client.event.subscribe', 'client.experimental.session.log', 'client.rpc']:
    reviewed['gui.' + member] = dict(mechanism='N-mounted-GUI-client', guiExecuted=True,
        witnesses=[receipt(stream_file, '/fixture/observations')], sourceTest=dict(file='rust/e2e/tests/plugin-gui-stream/suite.ts'),
        scope='Connected renderer plugin receives a finite SSE stream/log and calls the returned typed RPC echo; fixture server.')

remaining_gui_file = 'gui-remaining-v232/run49.json.gz'
remaining_gui = load(remaining_gui_file)
assert remaining_gui['revision'] == REV and remaining_gui['exitCode'] == 0 and remaining_gui['rootRemoved']
assert remaining_gui['status'] == 'passed' and not remaining_gui['pageErrors']
assert remaining_gui['fixture']['mountCount'] == remaining_gui['fixture']['cleanupCount'] == 3
gui_suite = 'rust/e2e/tests/plugin-gui-remaining/suite.ts'
gui_suite_digest, = [value for name, value in remaining_gui['inputHashes'].items() if name.endswith('/' + gui_suite)]
assert hashlib.sha256((ROOT / gui_suite).read_bytes()).hexdigest() == gui_suite_digest
gui_cases = {'G01': ['desktop.installed'], 'G02': ['desktop.launch'], 'G03': ['desktop.pick'],
    'G04': ['desktop.reveal'], 'G05': ['desktop.zoom'], 'G07': ['embeds.View'], 'G08': ['keybinds.keys'],
    'G09': ['list', 'add'], 'G10': ['plural'], 'G11': ['storage.remove', 'storage.store'],
    'G12': ['system.openExternal'], 'G13': ['t'], 'G14': ['workspaces.on']}
for group, members in gui_cases.items():
    matches = [(i, obs) for i, obs in enumerate(remaining_gui['fixture']['observations'])
               if obs['key'].partition('.')[0] == group]
    assert matches and all(obs['passed'] and obs['expected'] == obs['actual'] for i, obs in matches)
    for member in members:
        reviewed['gui.' + member] = dict(mechanism='N-mounted-GUI-fixture', guiExecuted=True,
            scope='Mounted renderer; injected platform and storage callbacks, browser fallback, fresh mount and cleanup.',
            sourceTest=dict(file=gui_suite), witnesses=[receipt(remaining_gui_file, f'/fixture/observations/{i}',
                                                                key=obs['key']) for i, obs in matches])

event_file = '../rust-m0r4-plugin-effects/event-delivery-v232/partial-candidate-attempt5.json'
event_run = load(event_file)
assert event_run['baseline'] == REV and event_run['observed']['firstCollected'] == [['rpc.test.ping', {'value': 1}]]
reviewed['effect.event.subscribe'] = dict(mechanism='N-existing-Effect-event', scope=event_run['scopeNote'],
    witnesses=[dict(file=str((BASE / event_file).resolve().relative_to(ROOT)), pointer='/observed')])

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
        row.update(qualification='qualified-at-boundary', mechanism='N-backed', witnesses=[receipt('domain-v232/runtime36/result.json', '/gates/0', title=('Effect' if surface == 'effect' else 'Promise') + ' domain transforms reload and dispose')], sourceTest={'file': str(domain_test.relative_to(ROOT)), 'callLines': domain_witnesses[identity]}, scope='direct facade transform/reload/read with before/after assertions; registration.dispose facet observes reload no longer invoking callback; command name/description and skill seed fields read back')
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
    if surface == 'gui' and member.startswith('client.') and row.get('canonicalSdkPath') in gui_http:
        canonical = row['canonicalSdkPath']
        row.update(qualification='qualified-at-boundary' if row['sdkPath'] == canonical else 'shared-behavior-only', mechanism='K-forwarding', witnesses=gui_http[canonical], guiExecuted=row['sdkPath'] == canonical, reusableSuccess=True, executionAtExactPath=row['sdkPath'] == canonical, scope='actual mounted GUI renderer plugin HTTP fixture request and result; cleaned; no page errors; aliases reuse GUI canonical same function without separate alias invocation')
    if identity in gui_methods:
        row.update(qualification='qualified-at-boundary', mechanism='N-GUI-component-fixture')
        row['witnesses'] = [receipt('current-gui-browser-v232/run34.json', '/returncode')] + [receipt('current-gui-browser-v232/run34.log.gz', None, passingCaseTitle=title) for title in sorted({item['title'] for item in gui_methods[identity]})]
        row['sourceTest'] = dict(file='packages/app/component-tests/plugin-host.spec.ts', cases=gui_methods[identity])
        row['scope'] = 'actual GUI renderer host component story, positive DOM/state assertions; controlled host services; no Electron/platform effect claim'
        row['guiExecuted'] = True
    if surface == 'tui' and member in td_methods:
        row.update(qualification='qualified-at-boundary', mechanism='N-loaded-TUI-state-fixture', witnesses=[receipt('tui-state-v232/runtime39/result.json', '/gates/0')], sourceTest={'file': 'rust/e2e/tests/plugin-tui-state-success/plugin/tui.tsx', 'assertions': 'rust/e2e/tests/plugin-tui-state-success/state.test.ts'}, scope='loaded Plugin.define TUI; finite data/read/invalidation/router/storage assertions and scope; empty and unknown getters qualify exact tested result only')
    if surface in ('effect', 'promise') and member in sc_qualification['methodsPerFacade']:
        row.update(qualification='qualified-at-boundary', mechanism='N-session-and-controlled-callbacks', witnesses=[receipt('server-session-v232/runtime41/result.json', '/gates/0', title=('Effect' if surface == 'effect' else 'Promise') + ' session admission and callback results')], sourceTest={'file': str(session_source.relative_to(ROOT))}, scope='real durable pending inbox; credential-free RPC fixture output and shell-hook dispatch; no model/shell execution or restart; RPC disposal completion only')
    if surface in ('effect', 'promise') and member in integration_methods:
        row.update(qualification='qualified-at-boundary', mechanism='N-integration-fixture', witnesses=[receipt('server-integration-v232/runtime43/result.json', '/gates/0', facade=surface)], sourceTest={'file': str(integration_source.relative_to(ROOT))}, scope='real credential storage, active connection and controlled OAuth/key/external input results; no external provider authentication')
        if member == 'integration.oauth.cancel':
            row['scope'] = 'direct cancel completion only; no cancellation bookkeeping effect asserted'
    if surface == 'tui' and member in controls_methods:
        row.update(qualification='qualified-at-boundary', mechanism='N-loaded-TUI-controls', witnesses=[receipt('tui-controls-v232/runtime43/result.json', '/gates/0')], sourceTest={'file': str(controls_source.relative_to(ROOT)), 'assertions': 'rust/e2e/tests/plugin-tui-controls/controls.test.ts'}, scope='loaded TUI control/result/event assertions; disabled tabs and missing tab/panel actions return false; panel close and alert return undefined; no successful tab/panel creation claim')
    if identity in gw_methods:
        row.update(qualification='qualified-at-boundary', mechanism='N-mounted-GUI-window-fixture', witnesses=[receipt('gui-window-v232/run43.json.gz', '/fixture/observations/' + str(item['observationIndex']), key=item['key']) for item in gw_methods[identity]], sourceTest={'file': str(gw_source.relative_to(ROOT)), 'calls': gw_methods[identity]}, guiExecuted=True, scope='mounted GUI renderer; exact matched default/stand-in/unhandled/browser results only; no missing callback counter or native desktop effect inferred')
        if member in ['system.copy', 'system.save']:
            row['scope'] = 'mounted GUI browser clipboard round-trip / download fixture; no native desktop effect claim'
    if identity in reviewed:
        row.update(reviewed[identity], qualification='qualified-at-boundary', executionAtExactPath=True, reusableSuccess=True)
    row.setdefault('executionAtExactPath', row['qualification'] == 'qualified-at-boundary')
    row.setdefault('reusableSuccess', row['qualification'] != 'unresolved')
    row['pendingDomainSuite'] = 'runtime36 joined; additional direct facade gaps remain' if surface in ('promise', 'effect') else None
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
data['joinedDirectMethodKeys'] = dict(serverSession41=sorted(row['id'] for row in rows if row['id'].split('.')[0] in ('effect', 'promise') and row['id'].split('.', 1)[1] in sc_qualification['methodsPerFacade']), guiWindow43=sorted(gw_methods), serverIntegration43=sorted(row['id'] for row in rows if row['id'].split('.')[0] in ('effect', 'promise') and row['id'].split('.', 1)[1] in integration_methods), tuiControls43=sorted(row['id'] for row in rows if row['id'].startswith('tui.') and row['id'][4:] in controls_methods))
payload = (json.dumps(data, indent=2, sort_keys=True) + '\n').encode()
(HERE / 'success-map.json.gz').write_bytes(gzip.compress(payload, mtime=0))
summary = dict(revision=REV, denominator=794, denominatorScope=data['denominatorScope'], counts=counts, uniqueCounts=dict(collections.Counter(row['qualification'] for row in rows)), stockRuns=stock, unresolvedMethods=data['gaps'], gapGroups=gap_groups, nextActionCounts={key:len(value) for key,value in actions.items()}, sha256=hashlib.sha256(payload).hexdigest(), caveat='Shared GUI SDK factory does not establish GUI execution; fixture forwarding does not establish backend effects; platform groups require actual integration effects, fixture checks can still proceed on current host.')
summary['joinedDirectMethodKeys'] = data['joinedDirectMethodKeys']
summary['caveat'] = 'Each direct witness qualifies the exact returned result, event or recorded fixture callback. Identical aliases may share a canonical witness. Renderer tests use Chromium and controlled platform services. See per-method scopes for system effects.'
(HERE / 'success-summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
print(json.dumps({key: summary[key] for key in ['denominator', 'counts', 'uniqueCounts', 'sha256']}))
