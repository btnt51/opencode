#!/usr/bin/env python3
"""Validate retained public inventory joins; emit a scoped effect crosswalk to stdout."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
BASE = 'specs/evidence/rust-m0r2-plugin-success/'
REVISION = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'


def read(path):
    raw = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(raw) if path.endswith('.gz') else raw)


def binding(path):
    raw = (ROOT / path).read_bytes()
    return {'path': path, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def pointer(document, address):
    for part in address.removeprefix('/').split('/') if address else []:
        key = part.replace('~1', '/').replace('~0', '~')
        document = document[int(key)] if isinstance(document, list) else document[key]
    return document


def witness(item):
    path = item.get('file') or item.get('receipt')
    if not path:
        raise ValueError(f'Witness has no retained path: {item}')
    if not path.startswith('specs/'):
        path = BASE + path
    address = item.get('pointer') or ''
    if '.json' in path:
        pointer(read(path), address)
    else:
        raw = (ROOT / path).read_bytes()
        content = (gzip.decompress(raw) if path.endswith('.gz') else raw).decode()
        title = item.get('passingCaseTitle')
        if not title or title not in content:
            raise ValueError(f'Missing retained text witness: {path}: {title}')
    return {**item, **binding(path), 'pointer': address}


def main():
    qualification = read('specs/rust-m0r2-plugin-success-qualification.json')
    if qualification['status'] != 'accepted' or qualification['baseline']['forkRevision'] != REVISION:
        raise ValueError('Accepted current baseline does not match')
    inputs = []
    for item in qualification['evidence'].values():
        if not isinstance(item, dict) or 'path' not in item:
            continue
        actual = binding(item['path'])
        if actual['sha256'] != item['sha256']:
            raise ValueError(f"Accepted input digest mismatch: {item['path']}")
        inputs.append(actual)
    contexts = read(BASE + 'current-public-v232/success-map.json.gz')
    inventory = read(BASE + 'current-public-v232/inventory.json.gz')
    editors = read(BASE + 'editor-public-v232/map.json.gz')
    exports = read(BASE + 'current-public-v232/export-dispositions.json')
    main_map = read(BASE + 'desktop-main-v232/method-map.json.gz')
    native = BASE + 'desktop-main-v232/run71.json.gz'
    native_data = read(native)
    rows = []
    for item in contexts['rows']:
        mechanism = item['mechanism']
        alias = item.get('alias') or item.get('aliasOf') or item.get('canonical')
        rows.append({'denominator': 'context', 'id': item['id'],
                     'effectDisposition': 'same-function-source-alias' if alias else 'wire-or-pure-boundary' if mechanism.startswith('K-') else 'scoped-runtime-observation',
                     'mechanism': mechanism, 'claim': item.get('scope', ''),
                     'sameFunctionAlias': alias,
                     'sourceContract': item.get('source'),
                     'facets': item.get('facets', []),
                     'witnesses': [witness(x) for x in item.get('witnesses', [])],
                     'limits': 'Only the stated receiver and readbacks are observed; no additional backend, persistence, provider or visible-state effect is inferred.'})
    if {r['id'] for r in rows} != {r['id'] for r in inventory['contexts']}:
        raise ValueError('Context inventory join is not exact')
    for item in editors['rows']:
        rows.append({'denominator': 'callback-editor', 'id': item['id'],
                     'effectDisposition': 'scoped-runtime-observation',
                     'claim': 'Editor callback behavior only; external MCP connection is excluded.',
                     'sourceContract': item.get('sourceContract'),
                     'witnesses': [witness(x) for x in item.get('witnesses', [])]})
    helper_keys = set()
    for item in exports['rows']:
        if not isinstance(item.get('methods'), list):
            continue
        for method in item.get('methods', []):
            if not isinstance(method, dict) or 'method' not in method:
                continue
            key = (item['canonical']['file'], method['method'])
            canonical_helpers = {(x['source'], x['method']) for x in exports['consumerMethodSummary']['methods']}
            if key not in canonical_helpers or key in helper_keys:
                continue
            helper_keys.add(key)
            rows.append({'denominator': 'consumer-helper', 'id': item['id'] + '.' + method['method'],
                         'effectDisposition': 'scoped-runtime-observation',
                         'witnesses': [witness(method['evidence'])]})
    observations = {x['id']: x for entry in native_data['logs']
                    if isinstance((x := entry.get('data')), dict) and 'id' in x}
    for name, item in main_map['methods'].items():
        receipts = []
        for observation in item.get('observations', []):
            if observation in observations:
                receipts.append({'observation': observation, 'result': observations[observation], **binding(native)})
        rows.append({'denominator': 'main', 'id': name,
                     'effectDisposition': 'same-function-source-alias' if item['kind'] == 'same-function' else 'scoped-native-observation',
                     'claim': 'HTTP entries observe controlled wire requests. Native IPC entries observe actual Electron IPC. No backend effect follows from HTTP success alone.',
                     'mapping': item, 'witnesses': receipts,
                     'nativeReceipt': binding(native)})
    controls = editors['returnedControls']
    supplements = []
    for relative in ['session-operations-v232', 'activation-registries-v232', 'failure-cleanup', 'event-delivery-v232', 'service-effects-v232']:
        path = f'specs/evidence/rust-m0r4-plugin-effects/{relative}/projection.json'
        document = read(path)
        supplements.append({'receipt': binding(path), 'scope': document})
    service_path = 'specs/evidence/rust-m0r4-plugin-effects/service-effects-v232/projection.json'
    service = read(service_path)
    if service['baseline'] != REVISION or service['result'] != 'passed':
        raise ValueError('Service receipt does not match current baseline')
    for retained in [service['binding'], *[x['log'] for x in service['boundObservations']]]:
        if binding(retained['path']) != retained:
            raise ValueError(f'Service binding mismatch: {retained}')
    for row in rows:
        if row['denominator'] != 'context':
            continue
        name = row['id'].split('.', 1)[1]
        gate = (0 if name in {'experimental.generate.text', 'experimental.generate.image',
                             'experimental.generate.decisions', 'generate.text'} else
                1 if name in {'permission.assert', 'permission.get', 'permission.list', 'permission.reply'} else
                2 if name == 'session.generate' else None)
        if gate is not None and row['id'].startswith(('effect.', 'promise.')):
            row['composedReceiverEffect'] = {
                'basis': 'Public facade forwarding witness plus genuine service observation at the same pinned revision; separate executions, not a single end-to-end plugin run.',
                'receipt': witness({'file': service_path, 'pointer': f'/boundObservations/{gate}'}),
                'claim': service['boundObservations'][gate]['asserted'],
            }
    visible_ids = [r['id'] for r in rows if r['denominator'] == 'context'
                   and r.get('mechanism') == 'N-mounted-GUI-window-fixture'
                   and r['id'] not in {'gui.system.copy', 'gui.system.save'}
                   and not any(r['id'].endswith('.' + suffix) for suffix in
                               ['current', 'list', 'get', 'active', 'direction', 'locale', 'state',
                                'stored', 'path', 'routing', 'ready', 'opened', 'width', 'narrow',
                                'exists', 'font', 'mode', 'keybind', 'matches', 'memory'])]
    terminal_ids = [r['id'] for r in rows if r['id'] in
                    ['effect.experimental.terminal.read', 'promise.experimental.terminal.read']]
    persistence_ids = [r['id'] for r in rows if r['denominator'] == 'context'
                       and r['id'].startswith(('effect.storage.', 'promise.storage.', 'gui.storage.', 'tui.storage.'))
                       and not r['id'].endswith('.memory')]
    command_ids = [r['id'] for r in rows if r['id'] in ['effect.session.command', 'promise.session.command']]
    counts = {name: sum(r['denominator'] == name for r in rows)
              for name in ['context', 'callback-editor', 'consumer-helper', 'main']}
    if counts != {'context': 794, 'callback-editor': 120, 'consumer-helper': 19, 'main': 211}:
        raise ValueError(f'Denominator mismatch: {counts}')
    return {'contract': 'PE1.1', 'revision': REVISION, 'release': '2.3.2',
            'status': 'partial-effect-crosswalk', 'inputs': inputs, 'counts': counts,
            'rows': rows, 'returnedControls': controls, 'supplements': supplements,
            'unchangedPlugins': qualification['coverage']['unchangedPlugins'],
            'residuals': [
                {'group': 'service.session-command', 'ids': command_ids,
                 'scope': 'Existing runtime55 records controlled Session.command arguments; genuine command admission receiver observation not yet joined.'},
                {'group': 'service.terminal-output', 'ids': terminal_ids,
                 'scope': 'Retained runtime55 observes null for an unowned terminal; owned native terminal output pending.'},
                {'group': 'visible.gui-window-controls', 'ids': visible_ids,
                 'scope': 'Mounted stand-in application receivers; assess exact real visible state promises. Chromium dialog/toast/component/clipboard/download witnesses are already retained separately.'},
                {'group': 'persistence.storage', 'ids': persistence_ids,
                 'scope': 'SQLite runtime26 is in-memory. Historical desktop/Rust persistence receipts require implementation/dependency/environment transfer; current positive persistence pending.'}],
            'completionRule': 'All rows are disposed at their exact retained scope. This partial map does not assert every stronger promised effect is observed.'}


def update_effect_receipts(result):
    base = 'specs/evidence/rust-m0r4-plugin-effects/'
    qualification_path = base + 'native-v232/qualification.json'
    qualification = read(qualification_path)
    if qualification['forkRevision'] != REVISION or qualification['status'] != 'verified-scope':
        raise ValueError('Native qualification is not current')
    native_receipts = []
    for run in qualification['runs']:
        bound = binding(run['receipt'])
        document = read(run['receipt'])
        if bound['sha256'] != run['sha256'] or not run['reapedBeforeNextBoot']:
            raise ValueError('Native receipt binding/reap mismatch')
        if document['observations']['server_exit_codes'] != {'boot1': 143, 'boot2': 143, 'boot3': 143}:
            raise ValueError('Native boots were not all terminated')
        native_receipts.append(witness({'file': run['receipt'], 'pointer': '/checks'}))
    command_path = base + 'session-command-v232/projection.json'
    command = read(command_path)
    if command['baseline'] != REVISION or command['result'] != 'passed':
        raise ValueError('Session command observation is not current')
    storage_path = base + 'visible-shell-v232/storage23.json.gz'
    storage = read(storage_path)
    if storage['revision'] != REVISION or storage['status'] != 'passed':
        raise ValueError('GUI storage observation is not current')
    native_control_path = 'specs/evidence/rust-m0r3-plugin-rejections/native-controls-v232/run23.json.gz'
    native_control = read(native_control_path)
    if native_control['revision'] != REVISION or native_control['status'] != 'passed':
        raise ValueError('Native controls observation is not current')
    visible_path = base + 'visible-shell-v232/run20.json.gz'
    visible = read(visible_path)
    embedded = json.JSONDecoder().raw_decode(visible['failure'][visible['failure'].index('{'):])[0]
    visible_methods = {
        'layout.open': ['gui.layout.open'],
        'layout.hide': ['gui.layout.hide'],
        'layout.side.resize': ['gui.layout.side.resize'],
        'layout.scroll': ['gui.layout.scroll.set'],
        'layout.side.toggle': ['gui.layout.side.toggle'],
        'layout.close': ['gui.layout.close'],
        'tabs.open-A-B': ['gui.tabs.open', 'gui.tabs.focus'],
        'tabs.move-B-to-zero': ['gui.tabs.move'],
        'tabs.close-B': ['gui.tabs.close'],
        'tabs.missing-ids-no-op': ['gui.tabs.focus', 'gui.tabs.move', 'gui.tabs.close'],
        'layout.settings': ['gui.layout.settings'],
        'commands.run': ['gui.commands.run'],
        'commands.run-missing': ['gui.commands.run'],
    }
    qualified_ids = set()
    for row in result['rows']:
        name = row['id']
        added = []
        if name in ['effect.session.command', 'promise.session.command']:
            added.append({'claim': command['boundObservations'][0]['asserted'],
                          'basis': 'Composed exact public forwarding and genuine Session receiver observations.',
                          'witnesses': [witness({'file': command_path, 'pointer': '/boundObservations/0'})]})
        if name.startswith(('effect.storage.', 'promise.storage.')) or name in ['effect.experimental.terminal.read', 'promise.experimental.terminal.read']:
            added.append({'claim': qualification['scope'], 'basis': 'Actual loaded unchanged fixtures on fork and published 2.3.2; three sequential reaped server processes. Scope excludes other platforms.',
                          'witnesses': native_receipts})
        if name in ['gui.storage.store', 'gui.storage.remove']:
            added.append({'claim': 'Three fresh GUI documents observe 0 then 4, persisted 4, then removed 0.',
                          'witnesses': [witness({'file': storage_path, 'pointer': '/boots'})]})
        if name in ['main.provide', 'main.embeds.create']:
            added.append({'claim': 'Actual Electron IPC state/event/error guards and visible native content with nonempty capture.',
                          'witnesses': [witness({'file': native_control_path, 'pointer': '/observations'})]})
        for number, observation in enumerate(embedded['observations']):
            if name not in visible_methods.get(observation['key'], []):
                continue
            added.append({'claim': observation, 'basis': 'Individual successful observation inside a failed overall run; group failures retained separately.',
                          'witnesses': [{**binding(visible_path), 'pointer': '/failure',
                                         'embeddedFormat': 'JSON object following Error: prefix',
                                         'embeddedPointer': f'/observations/{number}'}]})
        if name in ['gui.attention.notify', 'gui.links.open', 'gui.system.openExternal']:
            row['platformDelegationContract'] = {
                'name': 'Attention.notify' if name == 'gui.attention.notify' else 'Links.open' if name == 'gui.links.open' else 'System.openExternal',
                'promise': 'Notification asks the selected platform and reports its result; no OS banner is promised.' if name == 'gui.attention.notify' else 'Links dispatches to the matching local plugin handler; external URLs delegate to the selected platform. No OS browser visibility is promised.',
                'source': 'packages/plugin/src/gui/host-apis.ts',
                'runtimeQualification': 'Existing scope retained; source contract alone does not prove platform dispatch or successful local handler invocation.'}
        if added:
            row['additionalEffectObservations'] = added
            qualified_ids.add(name)
    result['supplements'].extend([
        {'receipt': binding(qualification_path), 'scope': qualification},
        {'receipt': binding(command_path), 'scope': command},
        {'receipt': binding(storage_path), 'scope': 'Three independent fresh GUI documents; retained boot observations.'},
        {'receipt': binding(native_control_path), 'scope': 'Native Electron IPC controls and visible capture.'},
        {'receipt': binding(visible_path), 'scope': 'Partial successful individual observations only.',
         'groups': embedded['groups'],
         'unresolvedObservations': [x for x in embedded['observations'] if 'error' in x]},
    ])
    result['residuals'] = [{**group, 'ids': [name for name in group['ids'] if name not in qualified_ids]}
                           for group in result['residuals']]
    result['residuals'] = [group for group in result['residuals'] if group['ids']]
    for group in result['residuals']:
        if group['group'] == 'visible.gui-window-controls':
            group['scope'] = 'Real visible shell run20 remains partial. Missing-panel, side-menu, draft, project picker and matching local link observations unresolved; notification platform delegation and embed capture bridge retain their exact existing scopes.'
        if group['group'] == 'persistence.storage':
            group['scope'] = 'Remaining TUI storage persistence not transferred from GUI documents without matching storage host implementation evidence.'


def update_tui_and_capture(result):
    tui_path = 'specs/evidence/rust-m0r3-plugin-rejections/tui-guards-v232/run24.json.gz'
    tui = read(tui_path)
    if tui['status'] != 'passed' or tui['revision'] != REVISION:
        raise ValueError('TUI receipt is not current')
    if len(tui['boots']) != 3 or not all(x['exitCode'] == 0 and x['reaped'] for x in tui['boots']):
        raise ValueError('TUI independent process cleanup is incomplete')
    expected = [(0, 2, 0, 9), (2, 3, 0, 0), (3, 3, 0, 0)]
    for boot, values in zip(tui['boots'], expected):
        storage = boot['observations']['storage']
        if tuple(storage[x] for x in ['durableStart', 'durableEnd', 'memoryStart', 'memoryEnd']) != values:
            raise ValueError('TUI storage boot observations changed')
    capture_path = 'specs/evidence/rust-m0r3-plugin-rejections/native-controls-v232/run23.json.gz'
    captures = read(capture_path)['observations']['nativeContent']
    if not captures['visible'] or captures['captureBytes'] <= 0:
        raise ValueError('Native capture has no visible output')
    for row in result['rows']:
        added = row.setdefault('additionalEffectObservations', [])
        if row['id'] in ['tui.storage.store', 'tui.storage.memory']:
            added.append({'claim': 'Three independently reaped TUI processes observe durable 0→2→3→3; memory 9 in A and 0 in fresh B/C.',
                          'witnesses': [witness({'file': tui_path, 'pointer': f'/boots/{i}/observations/storage'}) for i in range(3)]})
        if row['id'] in ['tui.ui.slot', 'tui.ui.router.register', 'tui.ui.router.navigate', 'tui.markdown.registerCodeBlockRenderer']:
            added.append({'claim': 'Actual rendered TUI guard/replacement/disposal observations, limited to named guards.',
                          'witnesses': [witness({'file': tui_path, 'pointer': '/boots/0/observations/guards'})]})
        if row['id'] == 'gui.embeds.capture':
            added.append({'claim': 'Compositional K forwarding plus matching N native capture; optional desktop bridge returns JPEG bytes when native content exists, undefined without bridge.',
                          'basis': 'Separate source contract and native execution, not a renderer-to-native end-to-end run.',
                          'sourceContracts': [
                              {**binding('packages/app/src/runtime/plugin/embeds.tsx'), 'line': 69,
                               'anchor': 'capture: (id) => input.bridge?.capture(id) ?? Promise.resolve(undefined)'},
                              {**binding('packages/desktop/src/main/plugin/host.ts'), 'line': 1056,
                               'anchor': 'embeds.capture(window, id).then((image) => (image ? new Uint8Array(image.toJPEG(90)) : undefined))'}],
                          'witnesses': [witness({'file': capture_path, 'pointer': '/observations/nativeContent'})]})
    result['supplements'].append({'receipt': binding(tui_path), 'scope': 'Three actual independently reaped TUI processes; storage lifecycle plus rendered guards.'})
    resolved = {'tui.storage.store', 'gui.embeds.capture'}
    result['residuals'] = [{**group, 'ids': [name for name in group['ids'] if name not in resolved]}
                           for group in result['residuals']]
    result['residuals'] = [group for group in result['residuals'] if group['ids']]
    result['aggregationState'] = 'Await real GUI successor run; partial successful run20 observations preserved.'


def update_compound_and_visible(result):
    for row in result['rows']:
        row['rowKey'] = row['denominator'] + ':' + row['id']
    rejection_path = 'specs/evidence/rust-m0r3-plugin-rejections/current-public-v232/map.json.gz'
    rejection = read(rejection_path)
    compounds = []
    for index, card in enumerate(rejection['compoundSupplementRows']):
        compounds.append({
            'id': card['id'], 'denominator': 'compound-raw-member-supplement',
            'rowKey': 'compound-raw-member-supplement:' + card['id'],
            'alreadyCountedMainRow': card['id'] == 'main.client.rpc.call',
            'sourceContract': card['compoundValueProof'],
            'claim': 'Own raw HTTP member of callable RPC factory, not Function.prototype.call. Shared Promise SDK error observations and source composition only; GUI/TUI typed echo observations do not establish direct raw member invocation.',
            'positiveExactRawInvocation': card['id'] == 'main.client.rpc.call',
            'rejectionScope': card['sdk']['execution'],
            'witnesses': [witness(x) for x in card['sdk']['evidence']],
            'card': witness({'file': rejection_path, 'pointer': f'/compoundSupplementRows/{index}'}),
        })
    result['compoundSupplementRows'] = compounds
    base = 'specs/evidence/rust-m0r4-plugin-effects/visible-shell-v232/'
    candidate = base + 'run22.json.gz'
    path = candidate if (ROOT / candidate).exists() else base + 'run21.json.gz'
    document = read(path)
    if document['revision'] != REVISION:
        raise ValueError('Visible GUI receipt baseline changed')
    if document['status'] == 'passed':
        partial = document['observations']
        if not isinstance(partial, dict) or not isinstance(partial.get('observations'), list):
            raise ValueError('Passed GUI receipt lacks structured observations/groups')
    else:
        failure = document['failure']
        partial = json.JSONDecoder().raw_decode(failure[failure.index('{'):])[0]
    observations = partial.get('observations', [])
    mapping = {
        'layout.toggle-open-close': ['gui.layout.toggle'],
        'layout.draft': ['gui.layout.draft'],
        'menu.opens-panel': ['gui.layout.side.menu'],
        'layout.project': ['gui.layout.project'],
        'links.open-matched': ['gui.links.open'],
        'links.open-missing': ['gui.links.open'],
        'attention.first': ['gui.attention.notify'],
        'attention.second': ['gui.attention.notify'],
        'attention.same-key-suppression': ['gui.attention.notify'],
        'embeds.capture-missing': ['gui.embeds.capture'],
        'commands.run': ['gui.commands.run'],
        'commands.run-missing': ['gui.commands.run'],
    }
    successful = set()
    for index, observation in enumerate(observations):
        key = observation['key']
        if key not in mapping:
            continue
        value = observation.get('value')
        if key.startswith('attention.') and key != 'attention.same-key-suppression':
            if value != {'notification': False, 'sound': False}:
                raise ValueError('Attention suppression booleans differ')
        if key == 'links.open-matched' and (value['marker'] != 'link:pe-visible://fixture' or value['state']['linkResult'] is not True or value['state']['linkCalls'] != 1):
            raise ValueError('Matched local link readback differs')
        if key == 'links.open-missing' and value['linkCalls'] != 1:
            raise ValueError('Missing local link dispatched a handler')
        if key == 'commands.run' and (value['state']['commandResult'] is not True or value['state']['commandCalls'] != 1):
            raise ValueError('Command result differs')
        if key == 'commands.run-missing' and value['commandResult'] is not False:
            raise ValueError('Missing command result differs')
        if key == 'layout.draft' and (value['prompt'] != 'PE unsent draft' or '/new-session?' not in value['route']):
            raise ValueError('Draft content/route differs')
        if key == 'layout.toggle-open-close' and value['panel'] != 'closed':
            raise ValueError('Panel toggle did not close')
        if key == 'menu.opens-panel':
            items = value['panelMenu']
            if items != sorted(items, key=lambda x: x['order']) or not any(x['id'] == 'open' and x['title'] == 'PE panel' and x['menu'] == 'session.panel' for x in items):
                raise ValueError('Menu entries differ')
        if key == 'layout.project':
            if '/new-session' not in value['route'] or not value['directory'] or len(value['fileListings']) != 1:
                raise ValueError('Project picker route/listing differs')
            if value['fileListings'][0] != {'path': 'C:/OpenCode', 'directory': value['directory']}:
                raise ValueError('Project picker controlled listing differs')
        for row in result['rows']:
            if row['denominator'] != 'context' or row['id'] not in mapping[key]:
                continue
            address = f'/observations/observations/{index}' if document['status'] == 'passed' else '/failure'
            evidence = witness({'file': path, 'pointer': address})
            if document['status'] != 'passed':
                evidence.update(embeddedFormat='JSON object following Error: prefix', embeddedPointer=f'/observations/{index}')
            row.setdefault('additionalEffectObservations', []).append({
                'claim': observation,
                'basis': 'Actual real mounted GUI observation. Project picker filesystem listing is controlled; notification observed suppression only, not OS banner. Menu callback readback and real body visibility are separate assertions in the retained run.',
                'witnesses': [evidence],
            })
            successful.add(row['id'])
    result['residuals'] = [{**group, 'ids': [name for name in group['ids'] if name not in successful]} for group in result['residuals']]
    result['residuals'] = [group for group in result['residuals'] if group['ids']]
    result['supplements'].append({'receipt': binding(path), 'scope': 'Individual actual visible GUI observations.', 'groups': partial.get('groups', [])})
    for group in result['residuals']:
        group['scope'] = 'Actual surviving GUI observations joined; only listed side-menu/project picker IDs lack successful real-shell observations.'
    groups = partial.get('groups', [])
    expected_groups = {'panel', 'tabs', 'menu', 'settings', 'draft', 'picker', 'actions', 'attention', 'embeds'}
    all_groups_passed = ({group['name'] for group in groups} == expected_groups
                         and all(group['status'] == 'passed' for group in groups))
    if not all_groups_passed and not result['residuals']:
        result['residuals'].append({'group': 'visible.gui-group-validation', 'ids': [],
                                   'scope': 'All nine required real GUI groups must pass.'})
    result['status'] = 'partial-effect-crosswalk' if result['residuals'] else 'effect-crosswalk-complete'
    result['aggregationState'] = (f'{path}: all nine real GUI groups passed; validated remaining gaps closed.'
                                  if not result['residuals'] else
                                  f'{path}: successful individual observations retained; listed gaps remain.')
    result['completionRule'] = ('All required IDs and effect facets are disposed at their exact evidence scopes. '
                                'Composition, controlled service/HTTP boundaries and Linux desktop limits remain explicit.')
    for supplement in result['supplements']:
        if supplement.get('receipt', {}).get('path', '').endswith('/visible-shell-v232/run20.json.gz'):
            supplement['historicalDisposition'] = ('Superseded partial run; failures retained for attempt history. '
                                                    'Current GUI group disposition is established by ' + path)
    for row in result['rows']:
        contract = row.get('platformDelegationContract')
        if contract and row['id'] in successful:
            contract['runtimeQualification'] = ('Real GUI observes suppressed false notification/sound results; no OS banner inferred.'
                                                if row['id'] == 'gui.attention.notify' else
                                                'Real GUI observes matched local handler exactly once and missing local link does not invoke it. No OS browser visibility inferred.')


if __name__ == '__main__':
    result = main()
    update_effect_receipts(result)
    update_tui_and_capture(result)
    update_compound_and_visible(result)
    json.dump(result, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write('\n')
