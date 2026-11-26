"""Reconcile provider inventories without promoting source metadata to inference."""
from collections import Counter
from functools import cache
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = 'specs/evidence/rust-m0r3-epic-mandatory/'
INVENTORY = 'specs/evidence/rust-m0r7-provider-inventory/candidate1.json'
OLD = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
CURRENT = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
ARCHIVED = '26050b1681c12884db5b47384d98b9c59fc0cfad'
CORE = 'specs/evidence/rust-m0r2-plugin-success/current-stock-v232/core-run.json'


def require(value, message):
    if not value:
        raise ValueError(message)


@cache
def git(revision, path):
    return subprocess.check_output(['git', 'show', revision + ':' + path], cwd=ROOT)


@cache
def raw(path, expected=None):
    local = ROOT / path
    if local.is_file():
        value = local.read_bytes()
        if expected is None or hashlib.sha256(value).hexdigest() == expected:
            return value
    for revision in [ARCHIVED, OLD, CURRENT]:
        result = subprocess.run(['git', 'show', revision + ':' + path], cwd=ROOT, capture_output=True)
        if result.returncode == 0 and (expected is None or hashlib.sha256(result.stdout).hexdigest() == expected):
            return result.stdout
    raise ValueError('missing or changed input: ' + path)


@cache
def load(path, expected=None):
    value = raw(path, expected)
    return json.loads(gzip.decompress(value) if path.endswith('.gz') else value)


def pointer(value, fragment):
    for token in fragment.lstrip('/').split('/') if fragment else []:
        token = token.replace('~1', '/').replace('~0', '~')
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


@cache
def digest(path, expected=None):
    value = raw(path, expected)
    return hashlib.sha256(value).hexdigest(), len(value)


@cache
def ref(path, fragment='', expected=None):
    value = raw(path, expected)
    if path.endswith(('.json', '.json.gz')):
        pointer(load(path, expected), fragment)
    checksum, size = digest(path, expected)
    return {'path': path, 'sha256': checksum, 'bytes': size, 'pointer': fragment}


@cache
def source_document(revision, path):
    value = git(revision, path)
    return hashlib.sha256(value).hexdigest(), len(value)


@cache
def source_json(revision, path):
    return json.loads(git(revision, path))


@cache
def source(revision, path, fragment=None):
    value = git(revision, path)
    if fragment is not None:
        pointer(source_json(revision, path), fragment)
    checksum, size = source_document(revision, path)
    result = {'revision': revision, 'path': path, 'sha256': checksum, 'bytes': size}
    if fragment is not None:
        result['pointer'] = fragment
    return result


def escape(value):
    return value.replace('~', '~0').replace('/', '~1')


def tree(revision, directory):
    return subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', revision, directory], cwd=ROOT).decode().splitlines()


def exports(revision):
    manifest = json.loads(git(revision, 'packages/ai/package.json'))
    rows = []
    for name, target in manifest['exports'].items():
        require(isinstance(target, str), 'unexpected conditional ai export')
        if '*' in name:
            prefix, suffix = target.removeprefix('./').split('*')
            for path in tree(revision, 'packages/ai/' + prefix):
                relative = path.removeprefix('packages/ai/')
                if relative.startswith(prefix) and relative.endswith(suffix):
                    middle = relative[len(prefix):len(relative)-len(suffix)] if suffix else relative[len(prefix):]
                    rows.append({'path': name.replace('*', middle), 'target': './' + relative, 'origin': name})
            continue
        rows.append({'path': name, 'target': target, 'origin': name})
    result = {}
    for row in rows:
        # An explicit export wins over a wildcard with the same key.
        if row['path'] not in result or '*' not in row['origin']:
            result[row['path']] = row
    return manifest, [dict(row, source=source(revision, 'packages/ai/' + row['target'].removeprefix('./'))) for _, row in sorted(result.items())]


def plugins(revision):
    path = 'packages/core/src/plugin/provider.ts'
    text = git(revision, path).decode()
    imports = dict(re.findall(r'import\s*\{\s*(\w+)\s*\}\s*from\s*"([^"]+)"', text))
    array = re.search(r'ProviderPlugins[^=]*=\s*\[([\s\S]*?)\]', text)
    require(array, 'provider plugin registration array')
    result = []
    for name in re.findall(r'\b\w+Plugin\b', array[1]):
        target = imports[name]
        file = 'packages/core/src/plugin/' + target.removeprefix('./').removesuffix('.js') + '.ts'
        module = git(revision, file).decode()
        ids = re.findall(r'\bid:\s*"(opencode\.provider\.[^"]+)"', module)
        constants = dict(re.findall(r'\bconst\s+(\w+)\s*=\s*"([^"]+)"', module))
        ids.extend(constants[binding] for binding in re.findall(r'\bid:\s*(\w+)\s*[,\n]', module)
                   if binding in constants and constants[binding].startswith('opencode.provider.'))
        require(len(set(ids)) == 1, 'plugin identity not unique: ' + file)
        result.append({'id': ids[0], 'binding': name, 'source': source(revision, file), 'registration': source(revision, path)})
    require(len({r['id'] for r in result}) == len(result), 'duplicate provider plugins')
    return result


def main():
    inventory = load(INVENTORY)
    require(inventory['baseline'] == OLD, 'historical inventory revision')
    residuals = inventory['behaviorResiduals']
    require(len(residuals) == len({r['id'] for r in residuals}) == 576, 'residual denominator')
    require(len(inventory['broaderOwners']) == 20, 'owner denominator')
    expected = load('specs/evidence/rust-m0r7-provider-inventory/expected-domain-ids1.json')
    for domain, rows in inventory['domains'].items():
        require({r['id'] for r in rows} == set(expected['domains'][domain]), 'independent domain mismatch: ' + domain)
    probe_path = BASE + 'provider-probe3.json.gz'
    probe = load(probe_path)
    stock_path = BASE + 'provider-original3.json'
    stock = load(stock_path)
    core = load(CORE)
    activation_path = BASE + 'provider-activation3.json'
    activation = load(activation_path)
    require(probe['revision'] == stock['revision'] == core['baseline'] == activation['revision'] == CURRENT, 'current receipt revision')
    require(stock['passed'] is True and stock['exitCode'] == core['exitCode'] == 0 and len(stock['passingTitles']) == 88, 'stock results')
    require(sum(r[0] == 'pass' for r in core['testResults']) == 522, 'accepted core pass denominator')
    require(len(activation['cohorts']) == 2 and activation['profileRemoved'] is True, 'server lifecycle receipt')
    snapshots = {revision: json.loads(git(revision, 'packages/core/src/models-dev/snapshot.txt')) for revision in [OLD, CURRENT]}
    require(len(snapshots[OLD]) == 223 and len(snapshots[CURRENT]) == probe['rawProviderCount'] == 230, 'independent raw catalog counts')
    normalized = {row['info']['id']: i for i, row in enumerate(probe['normalized'])}
    require(len(normalized) == len(probe['normalized']) == 230 and set(normalized) == set(snapshots[CURRENT]), 'normalized provider identity')
    old_manifest, old_exports = exports(OLD)
    current_manifest, current_exports = exports(CURRENT)
    imports = {r['path']: i for i, r in enumerate(probe['imports'])}
    require(len(imports) == len(probe['imports']) == 151 and set(imports) == set(current_manifest['exports']), 'public imports exact manifest match')
    old_plugins, current_plugins = plugins(OLD), plugins(CURRENT)
    old_plugin_map = {r['id']: r for r in old_plugins}
    current_plugin_map = {r['id']: r for r in current_plugins}
    require(set(old_plugin_map) == {r['id'] for r in inventory['domains']['coreProviderPlugins']}, 'independent old plugin IDs')
    dynamic_path = 'packages/core/src/plugin/provider/dynamic.ts'
    dynamic_text = git(CURRENT, dynamic_path).decode()
    internal_path = 'packages/core/src/plugin/internal.ts'
    internal_text = git(CURRENT, internal_path).decode()
    require('id: "opencode.provider.dynamic"' in dynamic_text and
            re.search(r'\bDynamicProviderPlugin\s*,', internal_text), 'separate dynamic provider registration')
    dynamic = {'id': 'opencode.provider.dynamic', 'binding': 'DynamicProviderPlugin',
               'source': source(CURRENT, dynamic_path), 'registration': source(CURRENT, internal_path)}
    active_plugin_ids = set(current_plugin_map) | {dynamic['id']}
    current_plugin_map[dynamic['id']] = dynamic
    for cohort in activation['cohorts']:
        require(cohort['providerHTTP'] == cohort['modelHTTP'] == cohort['pluginHTTP'] == 200, 'public server responses')
        require({r['id'] for r in cohort['providerPlugins']} == active_plugin_ids, 'actual current plugin IDs')
        require(all(r['state'] == 'active' for r in cohort['providerPlugins']), 'actual plugin state')
    scenarios = []
    for i, title in enumerate(stock['passingTitles']):
        scenarios.append({'id': 'provider-stock:' + str(i), 'title': title, 'result': 'pass', 'version': '2.3.2', 'evidence': ref(stock_path, '/passingTitles/' + str(i)), 'scope': 'Exact pinned stock scenario; controlled dependencies/configuration, not live cloud acceptance.'})
    for i, result in enumerate(core['testResults']):
        if result[0] == 'pass':
            scenarios.append({'id': 'core-stock:' + str(i), 'title': result[1], 'result': 'pass', 'version': '2.3.2', 'evidence': ref(CORE, '/testResults/' + str(i)), 'scope': core['scope']})
    session_path = BASE + 'session-model-original9.json'
    session = load(session_path)
    require(session['revision'] == CURRENT and session['passed'] is True and session['exitCode'] == 0,
            'current Session model selection results')
    require(len(session['passingTitles']) == 6, 'Session model selection case count')
    for i, title in enumerate(session['passingTitles']):
        scenarios.append({'id': 'session-model:' + str(i), 'title': title, 'result': 'pass', 'version': '2.3.2',
                          'evidence': ref(session_path, '/passingTitles/' + str(i)),
                          'scope': 'Actual isolated stock execution with synthetic configured providers; no cloud request.'})
    selection_boundary = {
        'model': {'source': source(CURRENT, 'packages/core/src/model.ts'),
                  'get': 'Model.get(providerID, modelID) returns the indexed model, including a disabled candidate, or undefined when absent.',
                  'available': 'Model.available() returns the filtered enabled chat candidates; a known or configured model is not thereby available.'},
        'resolver': {'source': source(CURRENT, 'packages/core/src/model-resolver.ts'),
                     'resolve': 'ModelResolver.resolve(explicitRef) uses Model.get; missing identity returns undefined. Known identities proceed to package/variant/credential preparation and may fail those specific boundaries. Direct resolve is not the Session availability guard.'},
        'sessionRunner': {'source': source(CURRENT, 'packages/core/src/session/runner/model.ts'),
                          'resolve': 'An explicitly selected Session model must occur in the supplied available() list, otherwise SessionRunnerModel.ModelUnavailableError(providerID,modelID). Without an explicit model, agent preference then resolver fallback are tried; no fallback gives ModelNotSelectedError. A model hook may resolve a hidden same-provider model; cross-provider rewrites are rejected.'},
        'configuration': {'source': source(CURRENT, 'packages/core/src/config/plugin/provider.ts'),
                          'rule': 'Explicit providers/models configuration can introduce identities absent from the bundled catalog and late overrides can recreate or re-enable a model within an available provider. This conditional source contract does not assert that the four absent IDs were configured or executed.'},
        'observedCases': [
            {'case': ref(session_path, '/passingTitles/0'), 'input': 'Configured unavailable/chat with models.chat.disabled=true, explicitly selected by a Session.', 'expected': {'_tag': 'SessionRunnerModel.ModelUnavailableError', 'providerID': 'unavailable', 'modelID': 'chat'}},
            {'case': ref(session_path, '/passingTitles/2'), 'input': 'aliased/fast/high selected; package modelID=base.', 'expected': {'selectedRef': 'aliased/fast/high', 'runtimeModelID': 'base'}},
            {'case': ref(session_path, '/passingTitles/3'), 'input': 'Plugin hook redirects router/auto to hidden router/hidden, then to other/hidden.', 'expected': 'Same-provider hidden model resolves; cross-provider target returns ModelUnavailableError.'},
            {'case': ref(session_path, '/passingTitles/4'), 'input': 'Source, configuration and restriction plugins add company/chat and company/fast, reload fast to replacement, then unload.', 'expected': 'Known chat overrides merge; replacement becomes available; removed fast get is undefined; unload leaves no providers or available models.'},
        ],
        'scope': 'Named synthetic stock cases qualify the shared service boundaries; source-derived missing/disabled rules are separately labelled. No literal cloud or per-provider configuration execution inferred.'}
    removed_path = BASE + 'provider-removed9.json'
    override_path = BASE + 'provider-override9.json'
    removed, override = load(removed_path), load(override_path)
    require(removed['sourceRevision'] == override['productSource'] == CURRENT, 'absent/override current source')
    absent = {r['providerID']: i for i, r in enumerate(removed['observations'])}
    require(set(absent) == {'crof', 'iflowcn', 'llama', 'v0'} and len(removed['observations']) == 4,
            'four exact absent provider identities')
    require(removed['serverReaped'] is True and removed['temporaryProfileRemoved'] is True,
            'absent provider cleanup')
    for observation in removed['observations']:
        require(observation['exitCode'] == 1 and observation['expectedPairInOutput'] is True, 'absent provider command failure')
        error = observation['events'][0]['error']
        require(error == {'type': 'provider.no-route', 'message': 'Model unavailable: ' + observation['providerID'] + '/' + observation['modelID']},
                'exact absent provider outcome')
    require(override['selectedPublicModel'] == 'crof/test-model' and override['exactAssistantReplyPersisted'] is True
            and override['temporaryProfileRemoved'] is True and override['ownedProductProcessesReaped'] == 2,
            'configured provider actual conversation and persistence')
    require(all(override[key] == 200 for key in ['createHTTP', 'promptHTTP', 'transcriptHTTP', 'restartedTranscriptHTTP']),
            'configured provider public responses')
    require(override['modelTransport'] == [{'path': '/v1/chat/completions', 'selectedModel': 'test-model', 'stream': True, 'hasUserInput': True}],
            'configured provider actual streamed request')
    selection_boundary['cleanAbsentProviders'] = [
        {'id': name, 'input': removed['observations'][i]['providerID'] + '/' + removed['observations'][i]['modelID'],
         'exitCode': 1, 'expected': removed['observations'][i]['events'][0]['error'],
         'observation': ref(removed_path, '/observations/' + str(i) + '/events/0/error')}
        for name, i in sorted(absent.items())]
    selection_boundary['configuredOverride'] = {'input': 'Explicit user configuration registers crof/test-model with a deterministic loopback model endpoint.',
                                               'expected': 'Actual streamed request selects test-model and the exact assistant reply survives standalone server restart.',
                                               'transport': ref(override_path, '/modelTransport/0'),
                                               'persistence': ref(override_path, '/exactAssistantReplyPersisted'),
                                               'scope': override['scope']}
    catalog = []
    logical = inventory['domains']['logicalCatalogIDs']
    require(len(logical) == 221, 'logical denominator')
    catalog_seed = 'specs/evidence/rust-m0r2-credential-discovery-reconciliation/catalog1.json'
    seed = load(catalog_seed)
    require({r['id'] for r in seed['rows']} == {r['id'] for r in logical}, 'independent logical identity comparison')
    for i, row in enumerate(logical):
        name = row['id']
        old = snapshots[OLD].get(name)
        current = snapshots[CURRENT].get(name)
        require(old is not None, 'old logical provider absent from raw seed: ' + name)
        index = next(j for j, entry in enumerate(seed['rows']) if entry['id'] == name)
        entry = {'id': name, 'oldInventory': ref(INVENTORY, '/domains/logicalCatalogIDs/' + str(i)), 'oldRaw': source(OLD, 'packages/core/src/models-dev/snapshot.txt', '/' + escape(name)), 'oldFields': {k: v for k, v in old.items() if k != 'models'}, 'oldModelCount': len(old['models']), 'oldModelFamilies': dict(sorted(Counter(str(m.get('family')) for m in old['models'].values()).items())), 'oldModels': old['models'], 'oldSourceNormalizedSeed': dict(seed['rows'][index]), 'oldSeedSource': ref(catalog_seed, '/rows/' + str(index)), 'currentPresent': current is not None, 'crossVersionTransfer': False}
        if current is not None:
            n = probe['normalized'][normalized[name]]
            entry.update({'currentRaw': source(CURRENT, 'packages/core/src/models-dev/snapshot.txt', '/' + escape(name)), 'currentFields': {k: v for k, v in current.items() if k != 'models'}, 'currentModelCount': len(current['models']), 'currentModelFamilies': dict(sorted(Counter(str(m.get('family')) for m in current['models'].values()).items())), 'currentModels': current['models'], 'actualNormalization': ref(probe_path, '/normalized/' + str(normalized[name])), 'normalizedProvider': n['info'], 'normalizedEnvironment': n['environment'], 'normalizedModelCount': len(n['models']), 'normalizedModelFamilies': dict(sorted(Counter(str(m.get('family')) for m in n['models']).items())), 'status': 'source-metadata-and-actual-offline-normalization', 'scope': 'Metadata and package/routes/capabilities normalized from bundled data; not cloud/model execution, configuration, or credentials.'})
        else:
            require(name in absent, 'unexplained absent logical provider')
            entry.update({'status': 'historical-catalog-entry-absent-current', 'scope': 'Absent from current bundled raw snapshot; not a failed provider or universal unsupported-provider claim.'})
            entry['cleanSelectionObservation'] = ref(removed_path, '/observations/' + str(absent[name]) + '/events/0/error')
            entry['explicitConfigurationContract'] = selection_boundary['configuration']
            if name == 'crof':
                entry['actualExplicitConfiguration'] = selection_boundary['configuredOverride']
        catalog.append(entry)
    plugin_rows = []
    for i, row in enumerate(inventory['domains']['coreProviderPlugins']):
        name = row['id']
        current = current_plugin_map.get(name)
        actual = []
        if current:
            for c, cohort in enumerate(activation['cohorts']):
                j = next(j for j, item in enumerate(cohort['providerPlugins']) if item['id'] == name)
                actual.append(ref(activation_path, f'/cohorts/{c}/providerPlugins/{j}'))
        binding = current['binding'] if current else old_plugin_map[name]['binding']
        exact = [s['id'] for s in scenarios if s['title'].split(' > ')[0].startswith(binding)]
        plugin_rows.append({'id': name, 'historical': ref(INVENTORY, '/domains/coreProviderPlugins/' + str(i)), 'oldSource': old_plugin_map[name], 'currentSource': current, 'status': 'active-in-two-reaped-original-server-processes' if current else 'historical-registration-removed', 'actualActivation': actual, 'namedStockScenarios': exact, 'historicalPhaseBindings': row['phaseBindings'], 'scope': 'Plugin activation is literal; stock scenarios apply only their named operation and dependency boundary. No external authenticated request inferred. Removed registration remains historical; no failed runtime inferred.'})
    authorities = {}
    for authority in inventory['leafAuthorities']:
        for item in authority['evidence']:
            require(item['id'] not in authorities, 'duplicate accepted evidence ID')
            evidence = item['ref']
            # Accepted cards are the validation boundary; do not recursively reinterpret their leaves.
            reference = ref(evidence['path'], evidence.get('pointer') or '', evidence.get('sha256'))
            authorities[item['id']] = dict(item, ref=reference, actualVersion='2.0.16', crossVersionTransfer=False)
    source_paths = {
        'AUTH-GOOGLE': 'packages/core/src/plugin/provider/google-vertex.ts',
        'AUTH-AWS': 'packages/core/src/plugin/provider/amazon-bedrock.ts',
        'NATIVE-BUILTINS': 'packages/core/src/aisdk-native.ts',
        'NATIVE-NORMALIZE': 'packages/core/src/aisdk-native.ts',
        'NATIVE-RESOLVE': 'packages/core/src/model-resolver.ts',
        'NATIVE-CACHE': 'packages/core/src/aisdk.ts',
        'SDK-FACTORY': 'packages/core/src/plugin/provider/sdk-factory.ts',
        'PROVIDER-SDK-CALLBACK': 'packages/core/src/plugin/sdk.ts',
        'PROVIDER-DEFERRED': 'packages/core/src/plugin/provider.ts',
        'PROVIDER-AUTH-HELPERS': 'packages/core/src/credential.ts',
        'PLUGIN-ENTRY': 'packages/core/src/plugin.ts', 'PLUGIN-LOAD': 'packages/core/src/plugin.ts',
        'PLUGIN-DEFINITION': 'packages/plugin/src/effect/plugin.ts',
        'PLUGIN-SOURCE': 'packages/plugin/src/source.ts',
        'RUNTIME-MAPPING': 'packages/plugin/src/runtime-modules.ts',
        'RUNTIME-BUN': 'packages/plugin/src/runtime.ts', 'RUNTIME-NODE': 'packages/plugin/src/runtime.ts',
        'RUNTIME-WORKERD': 'packages/sdk/src/internal/workerd.ts',
        'SOURCE-BUN': 'packages/plugin/src/source.bun.ts', 'SOURCE-NODE': 'packages/plugin/src/source.node.ts',
        'SOURCE-PACKAGE': 'packages/plugin/src/source.package.ts',
        'SDK-MEMORY': 'packages/sdk/src/internal/instances.ts', 'SDK-EFFECT': 'packages/sdk/src/effect/opencode.ts',
        'SDK-PROMISE': 'packages/sdk/src/opencode.ts', 'SDK-DISPATCH': 'packages/sdk/src/index.ts',
        'NPM-DEPENDENCIES': 'packages/plugin/package.json',
        'PROMISE-ADAPTER-IMPORTS': 'packages/plugin/src/promise/plugin.ts',
    }
    contracts_path = 'specs/evidence/rust-m0r1-provider-loading-boundaries/contracts2.json'
    contracts = load(contracts_path)['boundaries']
    contract_index = {row['id']: i for i, row in enumerate(contracts)}
    require(len(contract_index) == 27 and set(contract_index) == set(source_paths), 'exact historical boundary contracts')
    supplemental = {
        'NATIVE-CACHE': ['55-r02-instance-cache'],
        'SDK-MEMORY': ['55-r01-instance-selection', '55-r02-instance-cache', '55-r03-instance-finalizers', '55-r04-reentrant-sdk', '55-r05-instance-storage', '55-r06-instance-rpc-cleanup'],
        'SDK-EFFECT': ['56-r02-effect-embed'], 'SDK-PROMISE': ['56-r01-promise-embed'],
        'RUNTIME-WORKERD': ['56-r04-embedding-runtime-limits'],
        'SDK-DISPATCH': ['56-r01-promise-embed', '56-r02-effect-embed'],
    }
    selectors = {
        'AUTH-GOOGLE': ['GoogleVertexPlugin >'], 'AUTH-AWS': ['AmazonBedrockPlugin >'],
        'NATIVE-BUILTINS': ['Provider >'], 'NATIVE-NORMALIZE': ['Provider >', 'normalizes permissive interleaved'],
        'NATIVE-RESOLVE': ['ModelResolver >'], 'NATIVE-CACHE': ['ModelResolver >'],
        'SDK-FACTORY': ['DynamicProviderPlugin >'], 'PROVIDER-SDK-CALLBACK': ['DynamicProviderPlugin >'],
        'PROVIDER-DEFERRED': ['DynamicProviderPlugin >'],
        'PROVIDER-AUTH-HELPERS': ['GitLabPlugin OAuth >', 'GoogleVertexPlugin >', 'AmazonBedrockPlugin >'],
        'PLUGIN-ENTRY': ['loads plugins and their transitive dependencies', 'loads a GUI-only package'],
        'PLUGIN-LOAD': ['interrupts pending watcher setup', 'redirects plugin dependencies', 'PluginSupervisor'],
        'PLUGIN-DEFINITION': ['Effect plugins', 'Promise plugins'],
        'PLUGIN-SOURCE': ['blocks a local plugin', 'blocks versioned package', 'discovers exported specifiers'],
        'RUNTIME-MAPPING': ['loads plugins and their transitive dependencies', 'redirects plugin dependencies'],
        'RUNTIME-BUN': ['loads plugins and their transitive dependencies'],
        'SOURCE-BUN': ['blocks versioned package', 'discovers exported specifiers'],
        'SOURCE-PACKAGE': ['blocks versioned package', 'discovers exported specifiers'],
        'NPM-DEPENDENCIES': ['blocks versioned package'],
        'PROMISE-ADAPTER-IMPORTS': ['Promise plugins', 'Promise tool'],
    }
    groups = []
    for domain in ['loadingBoundaries', 'broaderOwners']:
        rows = inventory['domains'][domain] if domain == 'loadingBoundaries' else inventory[domain]
        for i, row in enumerate(rows):
            name = row['id']
            evidence_ids = [e for phase in row.get('phaseBindings', []) for e in phase['evidenceIDs']]
            require(all(e in authorities for e in evidence_ids), 'unknown accepted evidence binding: ' + name)
            referenced = []
            for suffix in supplemental.get(name, []):
                path = 'specs/rust-m0-' + suffix + '-qualification.json'
                card = load(path)
                require(card['status'] == 'accepted', 'accepted supplemental qualification: ' + path)
                referenced.append({'qualification': ref(path), 'observed': ref(path, '/observed'), 'observedContent': card['observed'], 'scope': card['scope'], 'version': card['baseline'], 'transfer': False})
            selected = [s['id'] for s in scenarios if any(s['title'].startswith(selector) for selector in selectors.get(name, []))]
            contract = contracts[contract_index[name]]
            groups.append({'id': name, 'kind': domain, 'inventory': ref(INVENTORY, ('/domains/' if domain == 'loadingBoundaries' else '/') + domain + '/' + str(i)), 'source': source(CURRENT, source_paths[name]), 'historicalBoundaryContract': ref(contracts_path, '/boundaries/' + str(contract_index[name])), 'historicalRule': contract, 'acceptedHistoricalRules': evidence_ids, 'owner': row.get('owner', row.get('attributes', {}).get('historicalOwner')), 'currentNamedScenarios': selected, 'currentReferencedObservations': referenced, 'currentSourceScope': 'Source identity only; historical contract is not asserted textually equivalent to current source. Current behavior is limited to the individually named scenarios and referenced accepted observations.', 'limits': 'Named stock rules preserve controlled dependency boundaries, not live OAuth/cloud execution. Runtime/embedding qualifiers preserve their own platform and pinned-versus-repaired-candidate limits. No per-provider or cross-runtime behavior is inferred from module import or startup.'})
    catalog_index = {r['id']: i for i, r in enumerate(catalog)}
    plugin_index = {r['id']: i for i, r in enumerate(plugin_rows)}
    dispositions = []
    for i, residual in enumerate(residuals):
        domain, name = residual['domain'], residual['inventoryID']
        entry = {'id': residual['id'], 'inventory': ref(INVENTORY, '/behaviorResiduals/' + str(i)), 'domain': domain, 'inventoryID': name, 'claim': residual['claim'], 'historicalOwner': residual['owner'], 'historicalBlocker': residual['reason'], 'historicalBlockerRetained': True, 'crossVersionTransfer': False}
        if domain == 'logicalCatalogIDs':
            index = catalog_index[name]
            item = catalog[index]
            if residual['id'].endswith(':metadata'):
                entry.update({'disposition': item['status'], 'reportPointer': '/catalog/' + str(index), 'scope': item['scope'], 'actualEvidence': [item['actualNormalization']] if 'actualNormalization' in item else []})
            else:
                if not item['currentPresent']:
                    entry.update({'disposition': 'clean-current-catalog-absent-selection', 'reportPointer': '/catalog/' + str(index),
                                  'selectionBoundaryPointer': '/selectionBoundary', 'actualEvidence': [item['cleanSelectionObservation']],
                                  'scope': 'This historical identity is absent from the clean current bundled catalog. Do not treat it as a configured/current selectable provider. Explicit user configuration can add a provider/model at this name, subject to availability/package/auth guards; that is a separate conditional contract, not observed execution for this ID.'})
                else:
                    entry.update({'disposition': 'shared-current-selection-contract-with-named-stock-observations', 'reportPointer': '/catalog/' + str(index), 'selectionBoundaryPointer': '/selectionBoundary', 'actualEvidence': [s['evidence'] for s in scenarios if s['id'].startswith(('provider-stock:', 'session-model:')) and (s['title'].startswith(('ModelResolver >', 'Model >')) or s['id'].startswith('session-model:'))], 'scope': 'Generic selected package/model routing and unavailable/configuration guards only. No literal cloud selection/request per catalog ID; known-but-unconfigured differs from unknown identity and capability support. Public selection applicability comes from current normalized routes, not name similarity.'})
        elif domain == 'coreProviderPlugins':
            index = plugin_index[name]
            entry.update({'disposition': plugin_rows[index]['status'], 'reportPointer': '/plugins/' + str(index), 'actualEvidence': plugin_rows[index]['actualActivation'], 'scope': plugin_rows[index]['scope']})
        elif domain == 'publicProviderPaths':
            index = imports.get(name)
            old = next((row for row in old_exports if row['path'] == name), None)
            entry.update({'disposition': 'actual-current-public-module-import' if index is not None else 'historical-export-not-current-public-path', 'oldSource': old, 'actualEvidence': [ref(probe_path, '/imports/' + str(index))] if index is not None else [], 'scope': 'Exact path/module evaluation in Linux Bun; no callable invocation or credential/model execution inferred. Every current public export is independently enumerated, including non-provider paths.'})
        else:
            index = next(i for i, row in enumerate(groups) if row['kind'] == 'loadingBoundaries' and row['id'] == name)
            entry.update({'disposition': 'bounded-boundary-contract-and-referenced-rules', 'reportPointer': '/groups/' + str(index), 'actualEvidence': [], 'scope': groups[index]['limits']})
        dispositions.append(entry)
    require(len(dispositions) == 576, 'complete dispositions')
    result = {'schemaVersion': 1, 'requirements': ['PR01', 'PR02', 'PR03'], 'revision': CURRENT, 'historicalRevision': OLD, 'platform': 'linux-arm64', 'inventory': ref(INVENTORY), 'inputs': [ref(probe_path), ref(stock_path), ref(CORE), ref(activation_path)], 'counts': {'historicalResiduals': 576, 'broaderOwners': 20, 'loadingBoundaries': 27, 'historicalLogicalProviders': 221, 'historicalRawProviders': 223, 'currentRawProviders': 230, 'actualNormalizedProviders': len(normalized), 'historicalPlugins': len(old_plugins), 'currentProviderPluginsArray': len(current_plugins), 'currentActiveProviderPlugins': len(active_plugin_ids), 'currentPublicExports': len(current_exports), 'historicalExpandedPublicExports': len(old_exports), 'providerStockPassed': 88, 'coreStockPassed': 522, 'dispositions': dict(Counter(r['disposition'] for r in dispositions))}, 'catalog': catalog, 'currentCatalogAdditions': [{'id': name, 'source': source(CURRENT, 'packages/core/src/models-dev/snapshot.txt', '/' + escape(name)), 'actualNormalization': ref(probe_path, '/normalized/' + str(normalized[name]))} for name in sorted(set(snapshots[CURRENT]) - {r['id'] for r in logical})], 'rawCatalogChanges': {'added': sorted(set(snapshots[CURRENT]) - set(snapshots[OLD])), 'removed': sorted(set(snapshots[OLD]) - set(snapshots[CURRENT]))}, 'exports': {'oldManifest': source(OLD, 'packages/ai/package.json', '/exports'), 'currentManifest': source(CURRENT, 'packages/ai/package.json', '/exports'), 'old': old_exports, 'current': current_exports, 'removed': sorted({r['path'] for r in old_exports} - set(imports)), 'added': sorted(set(imports) - {r['path'] for r in old_exports})}, 'plugins': plugin_rows, 'pluginChanges': {'removed': sorted(set(old_plugin_map) - set(current_plugin_map)), 'added': [dict(current_plugin_map[name], actual=[ref(activation_path, f'/cohorts/{c}/providerPlugins/{next(i for i, r in enumerate(cohort["providerPlugins"]) if r["id"] == name)}') for c, cohort in enumerate(activation['cohorts'])]) for name in sorted(set(current_plugin_map) - set(old_plugin_map))]}, 'groups': groups, 'acceptedHistoricalEvidence': authorities, 'scenarios': scenarios, 'dispositions': dispositions, 'capabilityStages': ['raw declaration', 'successful source normalization into a supported package route', 'configured provider/auth method', 'registered active provider plugin', 'selected model constructor', 'actual controlled protocol request', 'external authenticated model execution'], 'scope': 'No stage implies a later one. ModelsDev decode is observed source normalization, not model execution. Offline imports and initial two-process activation are literal; stock/auth rules retain exact named boundaries. Old provider-specific evidence does not transfer automatically to current revision. Cloud credentials, platform crossproducts, and future Rust implementation parity are not required by this Linux offline reference audit.', 'mandatoryUnknowns': [], 'limits': ['No live cloud generation or live account OAuth renewal was attempted.', 'Historical residual IDs remain immutable historical blockers; their current bounded dispositions do not rewrite their earlier qualification.', 'Boundary rules and shared scenarios are not per-provider or all-runtime execution credit.']}
    result['selectionBoundary'] = selection_boundary
    result['inputs'].extend([ref(session_path), ref(removed_path), ref(override_path)])
    result['counts']['sessionModelStockPassed'] = len(session['passingTitles'])
    result['counts']['literalCleanAbsentProviderCommands'] = len(absent)
    result['counts']['literalConfiguredOverrideConversations'] = 1
    print(json.dumps(result, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
