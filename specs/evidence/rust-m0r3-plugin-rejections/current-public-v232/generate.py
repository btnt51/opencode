import collections
import functools
import gzip
import hashlib
import json
import pathlib
import re
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REJECT = HERE.parent
SUCCESS = ROOT / 'specs/evidence/rust-m0r2-plugin-success'
REV = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
OLD = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'

def load(file):
    file = pathlib.Path(file)
    return json.loads(gzip.decompress(file.read_bytes()) if file.suffix == '.gz' else file.read_text())

@functools.lru_cache(maxsize=None)
def source(file, revision=REV):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', revision + ':' + file], text=True)

def anchor(file, text):
    content = source(file)
    offset = content.find(text)
    assert offset >= 0, (file, text)
    return dict(file=file, line=content[:offset].count('\n') + 1, revision=REV)

def ref(file, pointer, scope):
    return dict(file=str(file.relative_to(ROOT)), pointer=pointer, scope=scope)

inventory = load(SUCCESS / 'current-public-v232/inventory.json.gz')
success = load(SUCCESS / 'current-public-v232/success-map.json.gz')
editors = load(SUCCESS / 'editor-public-v232/map.json.gz')
assert inventory['revision'] == success['revision'] == editors['revision'] == REV
assert len(inventory['contexts']) == len(success['rows']) == 794 and len(editors['rows']) == 120
normal = {row['id']: row for row in success['rows']}
cumulative_stocks = []
for package in ['core','plugin','app','desktop']:
    file = SUCCESS / ('current-stock-v232/' + package + '-run.json')
    run = load(file)
    assert run['baseline'] == REV and run['exitCode'] == 0 and run['rootAbsent']
    for entry in run['sources']:
        assert hashlib.sha256(source(entry['path']).encode()).hexdigest() == entry['sha256'], entry['path']
    cumulative_stocks.append(dict(file=str(file.relative_to(ROOT)),passedCases=run['counts']['pass'],scope='exact selected case witnesses only; aggregate counts and LCOV do not establish method rejection coverage',sourceHashes=run['sources']))
http_file = REJECT / 'http-errors-167/run16.json.gz'
http = load(http_file)
cards_file = REJECT / 'http-errors-167/cards.json'
cards = load(cards_file)['cases']
success_cards = {card['sdkPath']:card for card in load(SUCCESS/'http-complete-v232/public-cases.json')['cases']}
assert http['status'] == 'passed' and http['revision'] == REV and not http['failed'] and http['planned'] == 501
assert hashlib.sha256(cards_file.read_bytes()).hexdigest() == http['hashes'][str(cards_file.relative_to(ROOT))]
http_indexes = {name:index for index,name in enumerate(http['passed'])}
assert len(cards) == 167 and len(http_indexes) == 501
for card in cards:
    assert all(card['sdkPath'] + ' ' + kind in http_indexes for kind in ['unauthorized', 'unexpected', 'transport'])
malformed_file = REJECT / 'http-errors-167/malformed17.json.gz'
malformed = load(malformed_file)
assert malformed['status'] == 'passed' and malformed['revision'] == REV and malformed['exitCode'] == 0 and malformed['rootRemoved'] and len(malformed['passed']) == 2 and not malformed['failed']
malformed_source = ROOT / 'rust/e2e/tests/plugin-http-errors/malformed.test.ts'
assert hashlib.sha256(malformed_source.read_bytes()).hexdigest() == malformed['hashes'][str(malformed_source.relative_to(ROOT))]
body_file = REJECT / 'http-errors-167/body18.json.gz'
body = load(body_file)
assert body['status'] == 'passed' and body['revision'] == REV and body['exitCode'] == 0 and body['rootRemoved'] and len(body['passed']) == 4 and not body['failed']
body_source = ROOT / 'rust/e2e/tests/plugin-http-errors/body.test.ts'
assert hashlib.sha256(body_source.read_bytes()).hexdigest() == body['hashes'][str(body_source.relative_to(ROOT))]
hook_file18 = REJECT / 'hook-order-v232/runtime18/result.json'
hook18 = load(hook_file18)
assert hook18['status'] == 'passed' and hook18['baseline'] == REV and hook18['gates'][0]['process']['exitCode'] == 0
hook_source18 = ROOT / 'rust/e2e/tests/plugin-hook-order/order.test.ts'
assert hashlib.sha256(hook_source18.read_bytes()).hexdigest() == hook18['gates'][0]['stagedTest']['sha256']
service_file = REJECT / 'service-errors-v232/projection.json'
service18 = load(service_file)
assert service18['baseline'] == REV
for observation in service18['boundObservations']:
    assert observation['passed'] and observation['exitCode'] == 0 and observation['ownedRootAbsent']
    assert hashlib.sha256(source(observation['test']['path']).encode()).hexdigest() == observation['test']['sha256']
case_evidence = {}
verified_stocks = []
for name, expected in [('client',11), ('registry',4), ('rpc-core',5), ('rpc-server',2), ('parallel-hooks',1)]:
    file = REJECT / ('stock-v232/' + name + '-17.json.gz')
    run = load(file)
    assert run['status'] == 'passed' and run['revision'] == REV and run['exitCode'] == 0 and run['rootRemoved'] and len(run['passed']) == expected
    texts = {}
    for path, digest in run['hashes'].items():
        texts[path] = source(path)
        assert hashlib.sha256(texts[path].encode()).hexdigest() == digest, path
    for index,title in enumerate(run['passed']):
        leaf = title.split(' > ')[-1]
        candidates = [(path,text.find('"' + leaf + '"')) for path,text in texts.items() if '"' + leaf + '"' in text]
        case_evidence[name + ':' + str(index)] = dict(receipt=ref(file, '/passed/' + str(index), title), source=[dict(file=path,line=texts[path][:offset].count('\n') + 1,revision=REV) for path,offset in candidates] if candidates else [dict(file=path,revision=REV,caseTitleGenerated=True,assertionLines=[line+1 for line,content in enumerate(text.splitlines()) if 'expect(' in content]) for path,text in texts.items()], selectedTitle=title)
    verified_stocks.append(dict(file=str(file.relative_to(ROOT)), cases=expected, sourceHashes=run['hashes']))

client_file = 'packages/client/src/promise/generated/client.ts'
state_file = 'packages/core/src/state.ts'
hook_file = 'packages/core/src/plugin/hooks.ts'
state = source(state_file)
old_state = source(state_file, OLD)
state_marker = 'export function create<State, Editor>'
assert state[state.index(state_marker):] == old_state[old_state.index(state_marker):]
assert source(hook_file) == source(hook_file, OLD)
mechanisms = {
    'http-declared-unexpected-transport': dict(status='matching-current-N-and-shared-K', sources=[anchor(client_file,'const execute ='),anchor(client_file,'const responseError =')], evidence=[ref(http_file,'/passed','501 exact method/error observations; controlled Promise SDK fetch only, never backend denial or loaded-plugin execution')], applies='same request/responseError implementation; aliases retain same-function source links'),
    'json-response-decode': dict(status='partly-matched-current-N', sources=[anchor(client_file,'async function json(response')], evidence=[case_evidence['client:2'],ref(malformed_file,'/passed/0','malformed application/json success200 -> MalformedResponse'),ref(malformed_file,'/passed/1','malformed application/json declared401 -> MalformedResponse')], covered='unsupported content-type and malformed JSON at success/error boundaries observed; empty JSON and response.text rejection are distinct source-only branches', missing=['HE-JSON-01']),
    'response-body-cancel': dict(status='mandatory-control-observation-missing', sources=[anchor(client_file,'const responseError ='),anchor(client_file,'async function json(response')], evidence=[ref(http_file,'/passed','unexpected status observed; body cancellation counter not asserted')], missing=['HE-CANCEL-01']),
    'sse-protocol-and-listener-cancel': dict(status='matching-current-N-and-shared-K', sources=[anchor(client_file,'const sse =')], evidence=[case_evidence['client:' + str(index)] for index in [3,4,5,6,8,9,10]], applies='Promise malformed SSE, oversize, listener/pre-abort cleanup; Effect protocol decoder and typed session-log not-found remain separately observed'),
    'typed-rpc-failures': dict(status='matching-current-N-and-shared-K', sources=[anchor('packages/core/src/rpc.ts','export')], evidence=[case_evidence['rpc-core:' + str(index)] for index in range(5)] + [case_evidence['rpc-server:' + str(index)] for index in range(2)], applies='actual handler/schema defects become typed rpc.internal and HTTP500 without exposing private defects; no registration rejection inferred'),
    'state-replay-and-observer-failure': dict(status='matching-current-N-and-shared-K', sources=[anchor(state_file,state_marker)], evidence=[case_evidence['registry:' + str(index)] for index in range(4)], historicalTransfer=dict(file='specs/evidence/rust-m0r3-plugin-rejections/effect-rollback/projection.json',revision=OLD,currentCreateBodyIdentical=True,scope='historical evidence retained separately; current17 independently observes partial-edit rollback, dispose-once and observer error boundaries'), applies='State-backed transforms/editor callback mutations share replay/atomic candidate and notification engine; domain-specific validation is not invented'),
    'hook-failure-order-and-disposal': dict(status='partly-observed-ordering-residual', sources=[anchor(hook_file,'const trigger:'),anchor(hook_file,'const register:')], evidence=[case_evidence['parallel-hooks:0'],ref(SUCCESS/'server-callbacks-v232/runtime55/result.json','/gates/0','paired mutations and disposal; parallel17 retains each failure and only healthy executor runs')], currentSourceIdenticalToHistorical=True, missing=['HE-HOOK-ORDER-01']),
    'replacement-failure-persistence': dict(status='matching-current-N', sources=[anchor('packages/core/src/plugin/host.ts','export')], evidence=[ref(REJECT/'replacement-instructions-v232/projection.json','/boundObservations/0','failed replacement command absent, command.transform attribution and revision2 cleanup'),ref(REJECT/'replacement-instructions-v232/projection.json','/boundObservations/1','disabled pending-failure generation is not restored'),ref(REJECT/'failure-persistence-v232/projection.json','/boundObservations/0','pending/reported failure retained through unrelated reorder/removal; own changed revision recovers')]),
    'local-outcome-and-lifetime': dict(status='source-applicability-and-matched-local-N', sources=[anchor('packages/app/src/runtime/plugin/host.tsx','const factories ='),anchor('packages/tui/src/plugin/api.tsx','export')], evidence=[ref(SUCCESS/'current-stock-v232/app-run.json','/testResults/100','failed IPC subscribe is not retried until provider reappears'),ref(SUCCESS/'current-stock-v232/app-run.json','/testResults/101','malformed codec payload reaches no reader and other listeners survive'),ref(SUCCESS/'current-stock-v232/app-run.json','/testResults/102','late subscribe result after disposal changes nothing')], applies='local fallback/false/undefined/pending are normal specified outcomes where witnessed; no assertion that arbitrary defects cannot throw'),
    'storage-write-order-and-invalid-draft': dict(status='matching-current-N-and-shared-K', sources=[anchor('packages/plugin/src/gui/core.ts','export interface Persisted')], evidence=[ref(SUCCESS/'current-stock-v232/desktop-run.json','/testResults/68','returned replacement rejected; database/open-store state remains expected'),ref(SUCCESS/'current-stock-v232/desktop-run.json','/testResults/69','set/update retain call order and synchronous database readback'),ref(SUCCESS/'helper-public-v232/primitives61.json.gz','/tests','window persistence queued writes/invalid drafts and routing ownership')], applies='Main synchronous persistence and renderer queued persistence keep distinct scopes; no arbitrary disk-full requirement'),
    'cleanup-finalizer-isolation': dict(status='matching-current-N-and-shared-K', sources=[anchor('packages/plugin/src/gui/scope.ts','export const Scope')], evidence=[ref(SUCCESS/'current-stock-v232/plugin-run.json','/testResults/16','signal abort, reverse finalizers and failure isolation'),ref(SUCCESS/'current-stock-v232/plugin-run.json','/testResults/17','late finalizer and repeated close'),ref(SUCCESS/'current-stock-v232/plugin-run.json','/testResults/19','deadline logs hung cleanup and continues')], applies='same main-host lifetime mechanism, not a new plugin consumer export; no cross-platform process shutdown parity'),
    'typed-service-boundary': dict(status='deterministic-source-with-related-N', sources=[anchor('packages/core/src/plugin/host.ts','export'),anchor('packages/plugin/src/promise/adapter.ts','export function fromPromise')], evidence=[ref(SUCCESS/'current-stock-v232/core-run.json','/testResults/61','Effect permission denial/correction and typed tool errors'),ref(REJECT/'replacement-instructions-v232/projection.json','/boundObservations/2','paired instruction invalid-session/invalid-key rejection and next-request ordering')], applies='typed host service delegation and Promise adapter propagate the declared channel; representative cases do not become per-method backend denial observations'),
}

scenarios = [
    dict(id='HE-JSON-01', priority=1, owner='SDK boundary tester', status='mandatory-missing-current-N', cases=['application/json 200 empty body -> MalformedResponse', 'response.text rejects -> Transport with retained cause'], alreadyObserved='malformed text at200 and401 in malformed17; unsupported media type in client17', scope='one representative ordinary JSON operation using shared decoder; no per-operation/status Cartesian product', sources=mechanisms['json-response-decode']['sources']),
    dict(id='HE-CANCEL-01', priority=2, owner='SDK control tester', status='mandatory-missing-control-observation', cases=['unexpected status cancels owned response body', 'unsupported JSON content type cancels owned response body'], scope='explicit cancel counter/completion; error-reason tests and runner cleanup alone do not assert this effect', sources=mechanisms['response-body-cancel']['sources']),
    dict(id='HE-HOOK-ORDER-01', priority=3, owner='Core callback tester', status='mandatory-missing-ordered-chain-observation', cases=['same execute.before hook chain A -> failing B -> C: observe A/B order, C and blocked executor absent, healthy independent operation survives, disposal removes registration'], scope='one shared ordered trigger mechanism, no test per hook name; parallel17 proves independent failures but uses one registered callback', sources=mechanisms['hook-failure-order-and-disposal']['sources']),
]
mechanisms['json-response-decode'].update(status='matching-current-N-and-shared-K', missing=[], covered='malformed200/401, empty JSON, unsupported content type and body-read Transport observed', evidence=mechanisms['json-response-decode']['evidence'] + [ref(body_file,'/passed/0','empty JSON body -> MalformedResponse'),ref(body_file,'/passed/1','body-read failure -> Transport')])
mechanisms['response-body-cancel'].update(status='matching-current-control-N-and-shared-K', missing=[], evidence=[ref(body_file,'/passed/2','unexpected-status body cancelled exactly once'),ref(body_file,'/passed/3','unsupported-content-type body cancelled exactly once')])
mechanisms['hook-failure-order-and-disposal'].update(status='matching-current-ordered-trigger-N-and-shared-K', missing=[], evidence=mechanisms['hook-failure-order-and-disposal']['evidence'] + [ref(hook_file18,'/gates/0','paired actual A/B/failure then A/C after disposal; no tool executor was involved')])
for scenario in scenarios:
    scenario['status'] = 'observed-attempt18'
    if scenario['id'] == 'HE-HOOK-ORDER-01':
        scenario['cases'] = ['actual trigger records AB and fails; after disposing B, records AC with expected mutation; no executor claim']

guard_groups = {
    'main.provide': dict(sources=[anchor('packages/desktop/src/main/plugin/host.ts','if (token.kind !== "ipc")'),anchor('packages/desktop/src/main/plugin/host.ts','if (!isMethod(method))')], guards=['Contract token rejected','foreign IPC ownership rejected','conflicting provider rejected','missing implementation method rejected'], disposition='exact deterministic source guards; direct negative MainContext witness not joined'),
    'main.returned-ipc-call': dict(sources=[anchor('packages/desktop/src/main/plugin/host.ts','if (!provider) throw new PluginError'),anchor('packages/desktop/src/main/plugin/host.ts','if (!method || !spec)'),anchor('packages/desktop/src/main/plugin/host.ts','if (ipcs.get(request.ipc) !== provider)')], guards=['unavailable target','missing method','input codec failure','provider withdrawn while awaiting input decode','output codec failure'], disposition='specific published bridge error mapping identified; target/schema/withdrawal runtime observations not joined'),
    'main.returned-ipc-provider': dict(sources=[anchor('packages/desktop/src/main/plugin/host.ts','if (!schema) throw new Error(`Ipc')], guards=['unknown event name throws','event encode failure logged/dropped','stale provider changed/emit does nothing'], disposition='returned control family, outside direct15; no blanket positive-provider-to-error transfer'),
    'gui.provide': dict(sources=[anchor('packages/app/src/runtime/plugin/host.tsx','if (token.kind === "ipc") throw'),anchor('packages/app/src/runtime/plugin/host.tsx','if (!owns(plugin, token.id)) throw')], guards=['IPC token belongs in main','foreign contract ownership'], disposition='foreign contract failure/retained provider observed in component34 case1103; token-kind guard exact K only', evidence=ref(SUCCESS/'current-gui-browser-v232/run34.json','/returncode','plugin-host.spec.ts1103–1178: thief fails once, legitimate provider retained')),
    'gui.setup': dict(sources=[anchor('packages/app/src/runtime/plugin/host.tsx','Window setup must be synchronous')], guards=['Promise setup rejected','thenable setup rejected','pre-failure and late contributions removed'], disposition='component34 actually observes both generated setup cases; no new async-setup test', evidence=ref(SUCCESS/'current-gui-browser-v232/run34.json','/returncode','plugin-host.spec.ts1454+')),
    'tui.markdown.registerCodeBlockRenderer': dict(sources=[anchor('packages/tui/src/plugin/api.tsx','Markdown code-block language is required'),anchor('packages/tui/src/plugin/api.tsx','Markdown code-block renderer already registered')], guards=['missing language','duplicate renderer'], disposition='exact source guards; missing negative observation with retained original renderer'),
    'tui.ui.router.register': dict(sources=[anchor('packages/tui/src/plugin/api.tsx','Route already registered')], guards=['duplicate route'], disposition='exact source guard; negative call/preserved original route observation not joined'),
    'tui.ui.slot': dict(sources=[anchor('packages/tui/src/plugin/api.tsx','Slot claim requires exactly one placement key'),anchor('packages/tui/src/plugin/api.tsx','rendered bare text; wrap it in <text>')], guards=['invalid placement arity','bare rendered text'], disposition='bare-text isolation has exact passed TUI stock case26 (overall stock run has failures); invalid-placement negative observation not joined'),
    'gui.system.copy': dict(sources=[anchor('packages/app/src/runtime/plugin/host-apis.tsx','if (!(await writeClipboard(text))) throw')], guards=['clipboard fallback returns false'], disposition='deterministic source error branch; successful clipboard roundtrip is not its failure witness'),
    'gui.desktop.pick': dict(sources=[anchor('packages/app/src/runtime/plugin/host-apis.tsx','if (!platform.openFilePathPickerDialog) throw')], guards=['file picker capability absent'], disposition='deterministic capability guard; cancelled selection is normal empty result, not this rejection'),
    'gui.storage.store': dict(sources=[anchor('packages/app/src/runtime/plugin/host-apis.tsx','Session storage requires a session location')], guards=['session scope lacks location'], disposition='guard is in target resolver; deferred-store path must be traced before asserting it reaches public call'),
    'gui.tabs.open': dict(sources=[anchor('packages/app/src/runtime/plugin/host-apis.tsx','if (!connection(id)) throw')], guards=['attached server unavailable'], disposition='target guard; deferred write exception is isolated by write queue, so exact public outcome requires tracing attachment wrapper'),
}

def method_row(identity, declaration, signatures, observed=None, sdk=None, editor=False):
    surface, member = identity.split('.',1)
    references = []
    rejection = 'deterministic-source-applicability'
    ordering = 'no-additional-order-contract'
    mandatory = []
    if editor or surface in ['effect','promise'] and (member.endswith('.transform') or member.endswith('.reload')):
        references = ['state-replay-and-observer-failure','replacement-failure-persistence']
        ordering = 'shared-replay-registration-and-disposal-N'
        if editor:
            rejection = 'editor-no-separate-declared-error-channel'
            ordering = 'enclosing-transform-shared-replay-and-disposal-N'
    elif sdk is not None:
        canonical = sdk.get('canonicalSdkPath',member.removeprefix('client.'))
        references = ['http-declared-unexpected-transport'] if canonical in {card['sdkPath'] for card in cards} else []
        if canonical in {card['sdkPath'] for card in cards}:
            rejection = 'exact-SDK-boundary-N-with-shared-implementation'
            refs = [ref(http_file,'/passed/' + str(http_indexes[canonical+' '+kind]), canonical+' '+kind) for kind in ['unauthorized','unexpected','transport']]
            sdk = dict(sdkPath=sdk.get('sdkPath',canonical),canonicalSdkPath=canonical,evidence=refs,sourceAlias=sdk.get('alias'),execution='Promise SDK fixture only; GUI/TUI/Main paths share source, no loaded host denial claim')
            card = next(card for card in cards if card['sdkPath'] == canonical)
            sdk['successResponseKind'] = success_cards[canonical]['expectedResult']
            sdk['jsonDecodeApplicability'] = dict(declaredErrorBody=True,successBody=success_cards[canonical]['expectedResult'] not in ['bytes','undefined'])
            references.append('json-response-decode')
            mandatory.append('HE-JSON-01')
            references.append('response-body-cancel')
            mandatory.append('HE-CANCEL-01')
        elif canonical in ['event.subscribe','experimental.session.log','session.log']:
            references = ['sse-protocol-and-listener-cancel']
            rejection = 'matching-stream-decoder-and-cleanup-N'
            ordering = 'matching-listener-control-N'
        elif canonical == 'rpc' or canonical.startswith('rpc.'):
            references = ['typed-rpc-failures']
            rejection = 'shared-typed-rpc-current-N'
        else:
            references = ['typed-service-boundary']
    elif surface in ['effect','promise']:
        references = ['typed-service-boundary']
        if member == 'rpc' or member.startswith('rpc.'):
            references.append('typed-rpc-failures')
        if member.endswith('.hook'):
            references.append('hook-failure-order-and-disposal')
            ordering = 'sequential-trigger-K-plus-parallel-and-disposal-N'
            if member == 'tool.hook':
                mandatory.append('HE-HOOK-ORDER-01')
    else:
        references = ['local-outcome-and-lifetime']
        rejection = 'no-additional-declared-rejection-variant; exact-normal-outcomes-scoped'
        if member.startswith('storage.'):
            references.append('storage-write-order-and-invalid-draft')
            ordering = 'matching-storage-order-N-at-distinct-host-boundaries'
        if member in ['onCleanup','add','provide','main','use']:
            references.append('cleanup-finalizer-isolation')
            ordering = 'shared-lifetime-and-local-control-N'
    return dict(id=identity, declaration=declaration, signatures=signatures, applicability=references, rejectionStatus=rejection, orderingStatus=ordering, mandatoryScenarioRefs=mandatory, sdk=sdk, normalOutcomeWitnesses=observed.get('witnesses',[]) if observed else [], limits='Positive outcomes and empty/false/undefined results retain original scopes; no blanket backend denial, platform failure, side-effect rollback or universal parity claim.')

rows = []
for method in inventory['contexts']:
    identity = method['id']
    observed = normal[identity]
    sdk = observed if identity.startswith(('gui.client.','tui.client.')) else None
    rows.append(method_row(identity,method['origin'],method['signatures'],observed,sdk))
main = dict(onCleanup='onCleanup(fn:', **{'storage.store':'store<S extends Schema.ConstraintCodec','storage.remove':'remove(key: string)','log.write':'write<Data extends Readonly<Record<string, unknown>>>','serverEndpoints.get':'get(id: string): ServerEndpoint','windows.get':'get(id: number): BrowserWindow','windows.list':'list(): readonly BrowserWindow','windows.focused':'focused(): BrowserWindow','windows.on':'on(event: "open" | "close"','embeds.create':'create(view: WebContentsView','provide':'provide<S extends IpcSpec>','add':'add<T>(registry: Registry<T>','list':'list<T>(registry: Registry<T>','t':'t(key: string','plural':'plural(key: string'})
for member,needle in main.items():
    rows.append(method_row('main.'+member,anchor('packages/plugin/src/gui/' + ('core.ts' if member in ['add','list','t','plural'] else 'main.ts'),needle),[],None))
for method in inventory['contexts']:
    if method['id'].startswith('gui.client.'):
        observed = normal[method['id']]
        rows.append(method_row('main.'+method['id'][4:],method['origin'],method['signatures'],None,observed))
for method in editors['rows']:
    rows.append(method_row('editor.'+method['id'],method['sourceContract'],[],None,editor=True))
assert len(rows) == 1124 and len({row['id'] for row in rows}) == 1124
service_bindings = {
    'session.create': (0,'sessions.create({','missing parent / existing id; existing transcript unchanged'),
    'session.switchAgent': (0,'switchAgent: sessions.switchAgent','missing Session; service NotFound retained'),
    'session.switchModel': (0,'switchModel: sessions.switchModel','missing Session; service NotFound retained'),
    'session.list': (1,'list: sessions.list','invalid cursor rejected'),
    'permission.assert': (2,'permission.assert(input).pipe(','decline remains a defect; blocked/corrected/not-found branches separately wrapped as Tool.Error'),
    'vcs.base': (4,'base: () => response(vcs.base())','missing explicit/default base; no clean result fabricated'),
    'vcs.diff': (4,'diff: (input) => response(vcs.diff','provider diff failure and missing branch/committed base typed errors'),
    'worktree.refresh': (3,'worktrees.refresh(input, currentWorktreeStrategies)','failed strategy does not block healthy discovery'),
    'worktree.list': (3,'list: worktrees.list','healthy discovered worktree remains visible despite failed sibling strategy'),
}
for row in rows:
    identity = row['id']
    surface, member = identity.split('.',1)
    if row['rejectionStatus'] == 'deterministic-source-applicability':
        row['rejectionStatus'] = 'method-implementation-audit-unresolved'
        row['implementationAudit'] = dict(status='unresolved',reason='declaration and generic facade wrapper are insufficient; exact delegated service method/guard must be traced',declaration=row['declaration'])
    if row['rejectionStatus'].startswith('no-additional-declared-rejection'):
        row['rejectionStatus'] = 'local-guard-audit-unresolved'
        row['implementationAudit'] = dict(status='unresolved',reason='normal success/empty/false result does not discharge a distinct implementation guard; per-method implementation trace pending',declaration=row['declaration'])
    if surface in ['effect','promise'] and member in service_bindings:
        index, needle, scope = service_bindings[member]
        row.update(rejectionStatus='matching-service-N-with-exact-facade-delegation-K',implementationAudit=dict(status='exact-delegation-and-scoped-service-witness',sources=[anchor('packages/core/src/plugin/host.ts',needle)],scope=scope,facade='Effect host direct delegation; Promise adapter preserves its result/error channel; service test is not relabelled as direct facade execution'),serviceErrorEvidence=[ref(service_file,'/boundObservations/'+str(index),scope)])
    if identity in guard_groups:
        row['implementationAudit'] = dict(status='exact-guard-source-with-stated-runtime-limits',**guard_groups[identity])
        row['rejectionStatus'] = 'specific-guard-K-runtime-scope-explicit'
    if identity in ['effect.tool.hook','promise.tool.hook']:
        row['rejectionStatus'] = 'paired-current-ordered-hook-trigger-N'
        row['implementationAudit'] = dict(status='matching-scoped-N',sources=mechanisms['hook-failure-order-and-disposal']['sources'],scope='actual trigger only; AB failure, AC after B disposal; no executor claim')
    if identity.startswith(('editor.effect.tool.','editor.promise.tool.')) and identity.split('.')[-1] in ['update','namespace','add']:
        method = identity.split('.')[-1]
        row['implementationAudit'] = dict(status='exact-service-editor-validation-source-plus-scoped-N',sources=[anchor('packages/core/src/tool.ts',{'update':'update: (id, update) =>','namespace':'namespace: (namespace) =>','add':'add: (tool) =>'}[method])],scope='invalid update preserves existing executable definition; invalid namespace/tool entry logged/skipped while healthy sibling remains; service-level test, not direct Promise rejection')
        row['serviceErrorEvidence'] = [ref(service_file,'/boundObservations/5','three actual Tool registry validation/isolation cases; matching exact editor operations')]
        row['rejectionStatus'] = 'matching-service-editor-normal-skip-N'
    row['mandatoryScenarioRefs'] = []

# Resolve owned implementation declarations independently of observed receipts.
implementation_source = load(HERE/'implementation-source.json.gz')
assert implementation_source['revision'] == REV
implementation_entries = {entry['id']: entry for entry in implementation_source['entries']}
assert len(implementation_entries) == 419
for item in implementation_source['sourceHashes']:
    assert hashlib.sha256(source(item['file']).encode()).hexdigest() == item['sha256'], item['file']
for row in rows:
    entry = implementation_entries.get(row['id'])
    if not entry:
        continue
    row['implementationSource'] = entry
    if row['id'].startswith('promise.'):
        equivalent = implementation_entries.get('effect.'+row['id'].split('.',1)[1])
        if equivalent:
            row['hostReceiverImplementation'] = equivalent
    if row.get('implementationAudit',{}).get('status') != 'unresolved':
        continue
    facts = entry['implementations']
    host = row.get('hostReceiverImplementation',{}).get('implementations',[])
    evidence = facts + host
    guards = [guard for item in evidence for guard in item['ownedGuards']]
    delegations = [delegate for item in evidence for delegate in item['serviceDelegations']]
    delegated_guards = [guard for delegate in delegations for guard in delegate.get('mechanism',{}).get('ownedGuards',[])]
    local = [callee for item in evidence for callee in item['localCallees']]
    status = 'owned-guard-source-K' if guards else 'resolved-service-receiver-source-K' if delegations else 'owned-implementation-source-K'
    row['implementationAudit'] = dict(status=status,sources=[item['source'] for item in evidence],ownedGuards=guards,serviceDelegations=delegations,delegatedGuards=delegated_guards,localCallees=local,scope='Exact owned implementation and resolved receivers, deterministic source only. Absence of an extracted throw is not proof that callbacks, reactive state, native capabilities, or delegated effects cannot fail.',runtimeExecution=False)
    row['rejectionStatus'] = status+'-observation-scope-open'
    row['implementationAudit']['remainingBoundary'] = ('Matching guard/error-effect observation must be joined only where publicly observable; existing mechanism receipts are not per-method execution.' if guards or delegated_guards else 'Local callee/attached capability branches require receiver-specific audit; no invented rejection or blanket non-applicability.' if local or row['id'].startswith(('tui.','gui.','main.')) else 'Resolved service result/error channel is source-backed; deeper dependencies are not automatically failure-mechanism observations.')

# The callable rpc factory also has an own raw HTTP call property. It is a
# supplemental compound value member, not Function.prototype.call.
compound_rows = []
for surface in ['tui','gui','main']:
    template = normal['tui.client.rpc']
    rpc_row = method_row(surface+'.client.rpc.call',anchor('packages/client/src/promise/generated/client.ts','call: (input: RpcCallInput'),[],None,dict(sdkPath='rpc.call',canonicalSdkPath='rpc.call'))
    rpc_row['mandatoryScenarioRefs'] = []
    rpc_row['compoundValueProof'] = anchor('packages/client/src/promise/client.ts','rpc: Object.assign(makeRpc(raw, events), raw.rpc)')
    compound_rows.append(rpc_row)
returned_controls = [
    dict(family='Promise Registration.dispose / Effect dispose value',disposition='State17 dispose-once/remaining replay, catalog65 restoration and hook18 removal are actual controls; Effect dispose is an effect value, not another callable',sources=[anchor('packages/core/src/state.ts','transform: Effect.fn')],evidence=[case_evidence['registry:0'],ref(hook_file18,'/gates/0','AB failure then AC after B dispose')]),
    dict(family='Main IpcProvider.changed/emit/dispose and typed returned client methods',disposition='precise known guards, missing event/schema/target/withdrawal observations; not closed by generic transport errors or successful provider calls',guardRefs=['main.returned-ipc-call','main.returned-ipc-provider']),
    dict(family='GUI/window/Main Persisted.ready/update/set',disposition='invalid replacement and write-order already observed at distinct host boundaries',evidence=mechanisms['storage-write-order-and-invalid-draft']['evidence']),
    dict(family='dialog close / toast dismiss / contribution cleanup',disposition='matching component34 dialog ownership/close-once and contribution disposal; not a failure expectation for every callback implementation',sources=[anchor('packages/app/src/runtime/plugin/host.tsx','const factories =')]),
    dict(family='typed RPC definition-selected methods / registration events.emit',disposition='typed rpc.internal handler/schema errors current17; arbitrary definition methods are parametric contracts, not infinite new public methods. Event invalid-name/schema guard still requires source-specific audit',evidence=mechanisms['typed-rpc-failures']['evidence']),
    dict(family='async iterator next/return and listener unsubscribe',disposition='current client17 malformed/oversize/listener cancel and pre-aborted controls; no separate test for every standard iterator member',evidence=mechanisms['sse-protocol-and-listener-cancel']['evidence']),
]
guard_scenarios = [
    dict(id='HE-MAIN-IPC-GUARDS',priority=1,owner='Main IPC fixture owner',status='specific-source-guards-runtime-witness-unjoined',cases=guard_groups['main.provide']['guards']+guard_groups['main.returned-ipc-call']['guards'],scope='one owned provider/client fixture with exact error reasons and no retained provider after invalid registration; post-await withdrawal is distinct temporal control'),
    dict(id='HE-TUI-REGISTRATION-GUARDS',priority=2,owner='TUI fixture owner',status='specific-source-guards-runtime-witness-unjoined',cases=['missing/duplicate markdown renderer language','duplicate route preserves original','invalid slot placement arity'],scope='one loaded plugin fixture; bare-text render isolation already observed separately'),
    dict(id='HE-LOCAL-SOURCE-AUDIT',priority=3,owner='source/evidence reconciler',status='exact-implementation-joins-saved-capability-branches-open',cases=['419 owned receiver declarations resolved; 390 prior generic joins replaced','153 exact service receivers need mechanism-specific reuse rather than per-method tests','214 local method sources retain precise call sites; attached/native/reactive capability outcomes not proved by no throw syntax','23 owned guard paths require scoped existing witness reconciliation; a source-only path is not automatically a new mandatory runtime test'],scope='Exact IDs and locations are in sourceOnlyMechanismGroups and implementationSource; two concrete fixture groups above remain prioritized. No per-method hypothetical failure matrix.'),
]
exports = load(SUCCESS/'current-public-v232/export-dispositions.json')
data = dict(contract='HE1.0',story='1-038',revision=REV,rows=rows,mechanisms=mechanisms,scenarios=scenarios,caseEvidence=case_evidence,verifiedStocks=verified_stocks,denominators=dict(fourContexts=794,mainOwnedMethods=15,mainSharedSDK=195,editors=120,total=1124),helpers=dict(artifact='specs/evidence/rust-m0r2-plugin-success/current-public-v232/export-dispositions.json',scope='pure constructors, identical aliases, type/schema data and host-only reexports retain explicit dispositions; no invented hypothetical rejection variants',consumerMethods=exports['consumerMethodSummary']['canonicalMethods']),historical=dict(revision=OLD,rollback='specs/evidence/rust-m0r3-plugin-rejections/effect-rollback/projection.json',rpc='specs/evidence/rust-m0r3-plugin-rejections/rpc-errors-candidate-attempt4.json',scope='historical receipts retained explicitly; current17 supplies independent State/RPC observations; no historical ID counts promoted'),limits=['HTTP501 outcomes are controlled Promise SDK boundaries, never backend denied side effects.', 'Source proof closes deterministic shared applicability, not unobserved ordering/cleanup effects.', 'Method rows may share a finite mandatory scenario; row counts are not new required tests.', 'Native or foreign platform defects without a declared plugin rejection contract are not manufactured variants.'])
data['sourceOnlyObservationScope'] = dict(exactOwnedImplementationJoins=390,notRuntimeExecution=True,unresolved='214 local capability boundaries and 153 service forwarding channels are not automatically error-free; owned guards remain K unless exact matching N is separately joined',concretePriorityGroups=['HE-MAIN-IPC-GUARDS','HE-TUI-REGISTRATION-GUARDS'])
data['implementationSourceAudit'] = dict(file='specs/evidence/rust-m0r3-plugin-rejections/current-public-v232/implementation-source.json.gz',counts=implementation_source['counts'],scope='419 owned targets include all 390 previously pending joins; exact source locations replace generic wrappers, without blanket rejection or temporal claims')
data['cumulativeStockVerifications'] = cumulative_stocks
data['serviceErrorObservations18'] = dict(file=str(service_file.relative_to(ROOT)),cases=12,observations=service18['boundObservations'],scope='actual service-level outcomes; exact plugin delegation source proof retained separately')
data['bodyAndHook18'] = dict(body=ref(body_file,'/passed','4 exact decoder/cancel outcomes'),hook=ref(hook_file18,'/gates/0','2 paired trigger outcomes; no executor claim'))
data['compoundSupplementRows'] = compound_rows
data['returnedControls'] = returned_controls
data['specificGuardGroups'] = guard_groups
data['guardScenarios'] = guard_scenarios
data['declaredCallbackGuards'] = dict(asyncGuiSetup=guard_groups['gui.setup'],corpus=dict(disposition='unchanged user-plugin positive corpus is not rejection coverage; no unavailable negative corpus or arbitrary external plugin callbacks invented',historical='historical frozen corpus IDs remain separate',currentEvidence='specs/evidence/rust-epic1-v232-reference'))
data['cumulativeStockCaseCount'] = sum(item['passedCases'] for item in cumulative_stocks)
data['cumulativeStockCountScope'] = '819 case outcomes are source/hash verified as available evidence; only exact selected assertions are joined, never blanket method coverage.'
# HE24 reviewed concrete guard observations; source-only rows stay source-only.
native_file = REJECT/'native-controls-v232/run23.json.gz'
tui_file = REJECT/'tui-guards-v232/run24.json.gz'
native24, tui24 = load(native_file), load(tui_file)
for receipt, hash_key in [(native24,'hashes'),(tui24,'inputHashes')]:
    assert receipt['revision'] == REV and receipt['status'] == 'passed' and receipt['exitCode'] == 0 and receipt['rootRemoved']
    for filename, digest in receipt[hash_key].items():
        assert hashlib.sha256((ROOT/filename).read_bytes()).hexdigest() == digest, filename
assert native24['closed'] and native24['observations']['invalidInputHandlerCount'] == 0
assert native24['observations']['withdrawalDuringDecode'] == dict(entered=True,handlerCount=0)
assert native24['observations']['parentOwnedChildIpc'] == dict(before='parent-owned',after='parent-owned')
assert len(tui24['boots']) == 3 and all(boot['exitCode']==0 and boot['reaped'] for boot in tui24['boots'])
boot_a = tui24['boots'][0]['observations']['guards']
assert boot_a['matchingFence'] == 'TG original renderer' and boot_a['releasedRenderer'] == 'TG replacement renderer'
assert boot_a['originalRoute'] == 'TG original route' and boot_a['replacementRoute'] == 'TG replacement route'
assert boot_a['slotVisible'] and boot_a['slotDisposed'] and not boot_a['invalidSlotContent']
negative_joins = {
    'main.provide': (native_file,['/observations/provisionErrors','/observations/contractTokenUnavailable','/observations/foreignIpcUnavailable','/observations/missingImplementationUnavailable','/observations/childCollision','/observations/parentOwnedChildIpc'],'actual Main provision failures leave invalid targets unavailable; real parent/child collision preserves original provider; observer.ts49–56,90–106'),
    'main.returned-ipc-call': (native_file,['/observations/missingMethod','/observations/invalidInput','/observations/invalidInputHandlerCount','/observations/invalidOutput','/observations/withdrawnWhileInputDecoding','/observations/withdrawalDuringDecode','/observations/withdrawnUnavailable','/observations/withdrawnSnapshot'],'actual bridge method/input/output/unavailable outcomes; entered async decode then withdraw then release prevents handler execution; observer.ts57–73,88–112'),
    'tui.markdown.registerCodeBlockRenderer': (tui_file,['/boots/0/observations/guards/blankLanguage','/boots/0/observations/guards/duplicateLanguage','/boots/0/observations/guards/matchingFence','/boots/0/observations/guards/releasedRenderer'],'actual blank/normalized duplicate rejection and rendered original/replacement; rust/e2e/tests/plugin-tui-guards/plugin/tui.tsx21–54; guards.test.ts boot A'),
    'tui.ui.router.register': (tui_file,['/boots/0/observations/guards/duplicateRoute','/boots/0/observations/guards/originalRoute','/boots/0/observations/guards/replacementRoute'],'actual duplicate route rejection, rendered original retained, disposal permits rendered replacement; rust/e2e/tests/plugin-tui-guards/plugin/tui.tsx56–71'),
    'tui.ui.slot': (tui_file,['/boots/0/observations/guards/emptySlotClaim','/boots/0/observations/guards/multipleSlotClaim','/boots/0/observations/guards/slotVisible','/boots/0/observations/guards/slotDisposed','/boots/0/observations/guards/invalidSlotContent'],'actual invalid placement arity leaves invalid contribution absent; valid slot rendered then disposed; rust/e2e/tests/plugin-tui-guards/plugin/tui.tsx74–94'),
}
for identity,(file,pointers,scope) in negative_joins.items():
    witnesses = [ref(file,pointer,scope) for pointer in pointers]
    guard_groups[identity].update(disposition='reviewed current matching N with exact deterministic implementation K; scope restricted to listed assertions',evidence=witnesses)
    for row in rows:
        if row['id'] == identity:
            row['rejectionStatus'] = 'matching-current-guard-and-preservation-N'
            row['negativeGuardEvidence'] = witnesses
            row['implementationAudit'].update(status='matching-scoped-guard-N',runtimeExecution=True,scope=scope)
returned_controls[1].update(disposition='Main bridge/provide registration, codec, real collision, async withdrawal and unavailable snapshot observed in native23; unknown event, failed event encoding and stale emission remain deterministic K with no delivery-effect claim',evidence=guard_groups['main.returned-ipc-call']['evidence'],optionalKBoundaries=['unknown event name','event encode failure logged/dropped','stale provider changed/emit no-op'])
for scenario in guard_scenarios:
    scenario['status'] = 'closed-at-reviewed-HE1.0-scope'
    scenario['mandatoryOutstanding'] = []
    if scenario['id']=='HE-MAIN-IPC-GUARDS': scenario['evidence'] = guard_groups['main.provide']['evidence']+guard_groups['main.returned-ipc-call']['evidence']
    if scenario['id']=='HE-TUI-REGISTRATION-GUARDS': scenario['evidence'] = [w for key in ['tui.markdown.registerCodeBlockRenderer','tui.ui.router.register','tui.ui.slot'] for w in guard_groups[key]['evidence']]
for row in rows:
    if row['rejectionStatus'].endswith('-observation-scope-open'):
        row['rejectionStatus'] = row['rejectionStatus'].replace('-observation-scope-open','-optional-observation-boundary')
        row['implementationAudit']['classification'] = 'K implementation/channel applicability; shared accepted mechanisms apply within their recorded scope, no direct per-path runtime claim'
        row['implementationAudit']['mandatoryOutstanding'] = []
data['mandatoryOutstanding'] = []
data['HE04MandatoryComplete'] = True
data['optionalKBoundaries'] = ['Direct runtime rejection execution of every source-only method is not claimed or required by HE1.0.', 'Attached/native/reactive capability defects remain exact source/channel boundaries, not universal error parity.', 'Provider unknown event, encode drop and stale emission retain K only; no unobserved delivery effects claimed.']
data['reviewedGuardReceipts24'] = dict(native=ref(native_file,'/observations','native23 reviewed matching concrete guard outcomes'),tui=ref(tui_file,'/boots','three actual passed/reaped TUI child tests; boot A guards and B/C storage restart scopes'))
data['sourceOnlyObservationScope'].update(unresolved='No additional mandatory distinct mechanism identified at reviewed HE1.0 scope; all source-only execution limits remain explicit.',concretePriorityGroups=[],mandatoryOutstanding=[])

payload = (json.dumps(data,indent=2,sort_keys=True)+'\n').encode()
(HERE/'map.json.gz').write_bytes(gzip.compress(payload,mtime=0))
summary = dict(contract='HE1.0',story='1-038',revision=REV,denominators=data['denominators'],compoundSupplementCount=3,http=dict(validatedMethods=167,observedErrors=501,scope='Promise SDK only'),currentStockCases=sum(item['cases'] for item in verified_stocks),serviceErrorCases18=12,rejectionCounts=dict(collections.Counter(row['rejectionStatus'] for row in rows)),orderingCounts=dict(collections.Counter(row['orderingStatus'] for row in rows)),completedScenarios=scenarios,mandatoryScenarios=guard_scenarios,sourceOrRelatedOnlyMethods=[row['id'] for row in rows if row['rejectionStatus'] in ['method-implementation-audit-unresolved','local-guard-audit-unresolved','owned-guard-source-K-optional-observation-boundary','resolved-service-receiver-source-K-optional-observation-boundary','owned-implementation-source-K-optional-observation-boundary']],implementationAuditPendingMethods=[row['id'] for row in rows if row.get('implementationAudit',{}).get('status')=='unresolved'],specificGuardGroups=guard_groups,sha256=hashlib.sha256(payload).hexdigest(),wholeStoryAccepted=False)
summary['implementationAuditPendingGroups'] = {owner:[row['id'] for row in rows if row.get('implementationAudit',{}).get('status')=='unresolved' and '.'.join(row['id'].split('.')[:2])==owner] for owner in sorted({'.'.join(row['id'].split('.')[:2]) for row in rows if row.get('implementationAudit',{}).get('status')=='unresolved'})}
summary['acceptanceDecision'] = 'HE04 mandatory mechanisms reconciled; whole-story acceptance remains coordinator-owned'
summary['mandatoryOutstanding'] = []
summary['HE04MandatoryComplete'] = True
summary['optionalKBoundaries'] = data['optionalKBoundaries']
summary['reviewedGuardReceipts24'] = data['reviewedGuardReceipts24']
summary['implementationSourceAudit'] = data['implementationSourceAudit']
summary['sourceOnlyMechanismGroups'] = {status:[row['id'] for row in rows if row['rejectionStatus']==status] for status in sorted({row['rejectionStatus'] for row in rows if row['rejectionStatus'].endswith('-optional-observation-boundary')})}
summary['cumulativeStockCasesVerified'] = data['cumulativeStockCaseCount']
summary['sourceOrRelatedOnlyScope'] = 'Listed methods have typed/source applicability plus related representative observations, not an exact per-method rejection run. Editors and local normal-outcome rows separately retain justified declared-contract scope; shared SDK aliases have SDK evidence only.'
(HERE/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
(HERE/'prioritized-scenarios.json').write_text(json.dumps(guard_scenarios,indent=2,sort_keys=True)+'\n')
print(json.dumps({key:summary[key] for key in ['denominators','compoundSupplementCount','currentStockCases','rejectionCounts','sha256']}))
