#!/usr/bin/env python3
"""Substantive non-HTTP facet enumeration; observations retain their exact versions."""
import collections
import functools
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = 'specs/evidence/rust-m0-37-enumeration-v232/'
FEATURES = 'specs/evidence/rust-m0r2-epic-unmapped/features.json.gz'
OWNERS = 'specs/evidence/rust-m0r2-capability-ownership/projection.json'
IDENTITIES = 'specs/evidence/rust-m0r1-capability-identities/projection.json'
LEDGER = 'specs/evidence/rust-m0r3-capability-scenarios/projection.json'
CURRENT = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
CORPUS = 'a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3'
RECON = 'specs/evidence/rust-m0r5-plugin-reconciliation/map.json.gz'


@functools.cache
def raw(path):
    return (ROOT / path).read_bytes()


@functools.cache
def load(path):
    content = raw(path)
    return json.loads(gzip.decompress(content) if path.endswith('.gz') else content)


@functools.cache
def bind(path):
    content = raw(path)
    return {'path': path, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}


def resolve(document, pointer):
    for token in pointer.removeprefix('/').split('/') if pointer else []:
        token = token.replace('~1', '/').replace('~0', '~')
        document = document[int(token)] if isinstance(document, list) else document[token]
    return document


def ref(path, pointer=''):
    resolve(load(path), pointer)
    return {**bind(path), 'pointer': pointer}


@functools.cache
def source(path):
    content = subprocess.check_output(['git', '-C', str(ROOT), 'show', CURRENT + ':' + path])
    return {'revision': CURRENT, 'path': path, 'sha256': hashlib.sha256(content).hexdigest(), 'bytes': len(content)}


def metadata(rows):
    # Readonly compiler queries: no generated fixtures, runtime invocation or git
    # subprocess from Node. Bound declarations are checked against git below.
    script = r'''
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const root = process.argv[1], checkout = path.join(root, 'rust/target/v2-base-upgrade');
const ts = require(path.join(checkout, 'node_modules/typescript'));
const pkg = path.join(checkout, 'packages/plugin');
const config = ts.readConfigFile(path.join(pkg, 'tsconfig.json'), ts.sys.readFile);
const options = ts.parseJsonConfigFileContent(config.config, ts.sys, pkg).options;
const files = {promise:'src/promise/plugin.ts',effect:'src/effect/plugin.ts',tui:'src/tui/context.ts'};
const program = ts.createProgram(Object.values(files).map(f=>path.join(pkg,f)),options);
const checker = program.getTypeChecker();
const roots = Object.fromEntries(Object.entries(files).map(([family,file])=>{
 const sf=program.getSourceFile(path.join(pkg,file));
 const node=sf.statements.find(n=>ts.isInterfaceDeclaration(n)&&n.name.text==='Context');
 if(!node) throw Error('Missing Context '+family);
 return [family,{type:checker.getTypeAtLocation(node),node}];
}));
const requested=JSON.parse(fs.readFileSync(0,'utf8'));
const out={};
for(const row of requested){
 let type=roots[row.family].type,node=roots[row.family].node,present=true,nearest=[];
 for(const name of row.id.split(':Context.')[1].split('.')){
  const clean=checker.getNonNullableType(type),prop=checker.getPropertyOfType(clean,name);
  if(!prop){present=false;nearest=checker.getPropertiesOfType(clean).map(p=>p.name);break;}
  node=prop.valueDeclaration||prop.declarations?.[0]||node;
  type=checker.getTypeOfSymbolAtLocation(prop,node);
 }
 const text=checker.typeToString(type,node,ts.TypeFormatFlags.NoTruncation);
 const scalar=t=>Boolean(t.flags&(ts.TypeFlags.StringLike|ts.TypeFlags.NumberLike|ts.TypeFlags.BooleanLike|ts.TypeFlags.Undefined|ts.TypeFlags.Null));
 const scalarType=scalar(type)||(type.isUnion()&&type.types.every(scalar));
 const union=type.isUnion()?type.types.map(t=>checker.typeToString(t,node)):[];
 const children=present&&!scalarType?checker.getPropertiesOfType(checker.getNonNullableType(type)).map(p=>p.name):[];
 const sf=node.getSourceFile(),relative=path.relative(checkout,sf.fileName).split(path.sep).join('/');
 out[row.id]={present,declaredType:text.length<=2400?text:node.getText(sf),
  typeDisplaySHA256:crypto.createHash('sha256').update(text).digest('hex'),scalar:scalarType,union,
  children,nearestProperties:nearest,callable:checker.getSignaturesOfType(type,ts.SignatureKind.Call).length>0,
  source:{path:relative,line:sf.getLineAndCharacterOfPosition(node.getStart(sf)).line+1,
          sha256:crypto.createHash('sha256').update(sf.text).digest('hex'),declaration:node.getText(sf)}};
}
process.stdout.write(JSON.stringify(out));
'''
    selected = [row for row in rows if row['family'] in ['effect', 'promise', 'tui'] and row['currentAssessment']['status'] == 'relationship-only']
    if len(selected) != 147:
        raise ValueError('Metadata denominator differs from 147')
    output = subprocess.check_output(['/home/btnt51/.local/share/bmad-node/bin/node', '-e', script, str(ROOT)],
                                     input=json.dumps(selected).encode(), cwd=ROOT, timeout=120)
    result = json.loads(output)
    for identity, item in result.items():
        item['childPaths'] = ['ctx.' + identity.split(':Context.', 1)[1] + '.' + child for child in item['children']]
        actual = source(item['source']['path'])
        if actual['sha256'] != item['source']['sha256']:
            raise ValueError('Current declaration was not read from pinned source')
        item['source']['revision'] = CURRENT
    return result


def linked_target(link):
    path = link.get('path') or link['file']
    return resolve(load(path), link.get('pointer', ''))


def witness_clauses(value):
    clauses = []
    for witness in value.get('witnesses', []) + value.get('stockPositiveWitnesses', []):
        receipt = witness.get('receipt')
        link = receipt if isinstance(receipt, dict) else witness
        path = link.get('file') or link.get('path') or (receipt if isinstance(receipt, str) else None)
        if not isinstance(path, str):
            raise ValueError('Unsupported accepted witness link shape')
        address = link.get('pointer', witness.get('pointer'))
        name = witness.get('caseTitle') or witness.get('title') or witness.get('passingCaseTitle') or witness.get('selectedTitle')
        clause = {'name': name, 'scope': witness.get('scope', link.get('scope', value.get('scope')))}
        if '.json' in path:
            actual = resolve(load(path), address or '')
            evidence = ref(path, address or '')
            if link.get('embeddedPointer'):
                if not isinstance(actual, str):
                    raise ValueError('Embedded JSON selector does not target text')
                embedded = json.JSONDecoder().raw_decode(actual[actual.index('{'):])[0]
                actual = resolve(embedded, link['embeddedPointer'])
                evidence.update(embeddedFormat=link['embeddedFormat'], embeddedPointer=link['embeddedPointer'])
            clause['evidence'] = evidence
            if not name and isinstance(actual, list) and len(actual) >= 2 and actual[0] == 'pass':
                clause['name'] = actual[1]
            if len(json.dumps(actual, separators=(',', ':'))) <= 1800:
                clause['recordedValue'] = actual
            elif isinstance(actual, dict) and 'summary' in actual:
                clause['namedCaseResults'] = actual['summary'].get('caseResults', [])
        else:
            content = raw(path)
            text = (gzip.decompress(content) if path.endswith('.gz') else content).decode()
            if address not in [None, ''] or not name or name not in text:
                raise ValueError('Invalid accepted text-log selector: ' + path)
            clause['evidence'] = {**bind(path), 'pointer': None, 'declaredPointer': address, 'textAnchor': name}
        postcondition = witness.get('distinguishingPostcondition')
        if postcondition:
            clause['distinguishingPostcondition'] = postcondition.get('description') if isinstance(postcondition, dict) else postcondition
        clauses.append(clause)
    return clauses


def main_scenarios():
    path = 'specs/evidence/rust-m0r2-plugin-success/desktop-main-v232/method-map.json.gz'
    receipt = 'specs/evidence/rust-m0r2-plugin-success/desktop-main-v232/run71.json.gz'
    methods, run = load(path)['methods'], load(receipt)
    checks = {entry['data']['id']: i for i, entry in enumerate(run['logs'])
              if entry.get('message') == 'dm.check' and isinstance(entry.get('data'), dict) and 'id' in entry['data']}
    result = []
    for name, method in methods.items():
        canonical, seen = name, set()
        while 'canonical' in methods[canonical]:
            if canonical in seen:
                raise ValueError('Cyclic Main source alias')
            seen.add(canonical)
            canonical = methods[canonical]['canonical']
        observations = []
        for selector in methods[canonical].get('observations', []):
            if selector in checks:
                address = '/logs/' + str(checks[selector]) + '/data'
            elif selector == 'dm.empty':
                number = next(i for i, entry in enumerate(run['logs']) if entry['message'] == selector)
                address = '/logs/' + str(number)
            else:
                number = next(i for i, entry in enumerate(run['checks']) if entry['name'] == selector)
                address = '/checks/' + str(number)
            observations.append({'selector': selector, 'outcome': resolve(run, address), 'evidence': ref(receipt, address)})
        if not observations:
            raise ValueError('No canonical Main observation: ' + name)
        result.append({'id': name, 'canonical': canonical, 'kind': 'K-same-function-alias+canonical-N' if seen else 'N-exact-native-boundary',
                       'input': {'operation': canonical, 'observationSelectors': methods[canonical].get('observations', [])},
                       'expected': observations, 'contract': ref(path, '/methods/' + name),
                       'limits': 'Actual Linux ARM64 Electron host; SDK HTTP operations observe controlled wire effects, not backend execution. Alias paths reuse canonical callable proof without separate alias invocation.'})
    return result


def preflight_inputs():
    success = load('specs/evidence/rust-m0r2-plugin-success/current-public-v232/success-map.json.gz')
    editors = load('specs/evidence/rust-m0r2-plugin-success/editor-public-v232/map.json.gz')
    effects = load('specs/evidence/rust-m0r4-plugin-effects/current-public-v232/map.json.gz')
    normalized = 0
    for row in success['rows'] + editors['rows']:
        clauses = witness_clauses(row)
        if not clauses:
            raise ValueError('No accepted stock/alias/current witness: ' + row['id'])
        normalized += len(clauses)
    for row in effects['rows']:
        if row['denominator'] != 'main':
            normalized += len(witness_clauses(row))
        for observation in row.get('additionalEffectObservations', []):
            normalized += len(witness_clauses(observation))
        composed = row.get('composedReceiverEffect')
        if composed:
            normalized += len(witness_clauses({'witnesses': [composed['receipt']]}))
    main = main_scenarios()
    return {'contexts': len(success['rows']), 'editors': len(editors['rows']), 'effects': len(effects['rows']),
            'main': len(main), 'normalizedWitnesses': normalized}, main


def boundary_contract(feature, facet):
    current = feature['currentAssessment']
    chosen = {'scenario': 'success', 'errors': 'rejection', 'side_effects': 'effects', 'ordering': 'rejection', 'lifecycle': 'effects', 'parameterized_return': 'success'}[facet]
    card = current['facets'][chosen]
    value = linked_target(card['evidence'])
    signatures = []
    if current.get('signatureSource'):
        signatures = linked_target(current['signatureSource']).get('signatures', [])
    declared = value.get('sourceContract') or value.get('declaration') or value.get('source')
    clauses = witness_clauses(value)
    expected = {key: value[key] for key in ['scope', 'claim', 'applicability'] if key in value}
    if clauses:
        expected['exactNamedWitnessClauses'] = clauses
    if facet == 'errors':
        audit = value.get('implementationAudit') or {}
        expected['declaredBoundary'] = {
            'applicableMechanisms': value.get('applicability', []),
            'ownedGuards': audit.get('ownedGuards', []),
            'delegatedGuards': audit.get('delegatedGuards', []),
            'delegatedChannels': audit.get('serviceDelegations', []),
            'scope': value.get('limits'),
        }
        if value.get('sdk'):
            expected['exactSDKContract'] = value['sdk']
    kind = 'K+scoped-N'
    reason = 'Exact current accepted operation boundary, not historical behavior transfer.'
    if facet == 'ordering':
        expected['declaredOrderingContract'] = value['orderingStatus']
        if value['orderingStatus'] == 'no-additional-order-contract':
            kind, reason = 'K-independent-non-applicability', 'This exact operation has no additional ordering promise in its accepted current contract; fixture order is not universal scheduling.'
    if facet == 'lifecycle':
        expected['ownedLifetimeBounds'] = value.get('limits')
        reason = 'Exact effect claim and its owned cleanup/reload/admission bounds. Returned resources and cancellation remain separate control/transport boundaries; one-shot calls do not acquire an invented disposer.'
    if facet == 'parameterized_return':
        expected['genericContract'] = 'The supplied portable D selects returned method/event input/output types; only named accepted fixture definitions are observed, not an infinite method inventory.'
    if not expected:
        raise ValueError('Missing exact witness/source clause: ' + feature['id'] + '::' + facet)
    return {'kind': kind, 'input': {'operation': current['currentKey'], 'declaredSignatures': signatures,
                                  'typedSourceContract': declared,
                                  'fixtureBoundary': value.get('scope') or value.get('claim') or (value.get('sdk') or {}).get('execution'),
                                  'namedCases': [clause['name'] for clause in clauses]},
            'expected': expected, 'evidence': [card['evidence']], 'why': reason,
            'limits': value.get('limits', 'Preserve the linked receiver, fixture, version and alias scope.')}


def structural_contract(feature, facet, detail):
    path = feature['id'].split(':Context.', 1)[1]
    scalar = detail.get('scalar', False)
    value = {'declaredType': detail.get('declaredType'), 'allowedValues': detail.get('union', []),
             'children': detail.get('children', []), 'childPaths': detail.get('childPaths', []), 'present': detail.get('present', True)}
    if not value['present']:
        value['nearestCurrentProperties'] = detail.get('nearestProperties', [])
    reasons = {
        'scenario': f'Inspect the exact current declaration for ctx.{path}; scalar value domains and namespace child names are explicit below.',
        'errors': f'ctx.{path} has declared type {value["declaredType"]}; inspecting this value is not invoking a fallible child operation. Optional/undefined types are valid values, not invented failures.',
        'side_effects': f'Reading the bound declaration of ctx.{path} does not invoke its children. Child effects remain attached to the listed child paths, not to namespace access.',
        'ordering': f'ctx.{path} is a scalar view or namespace property, not an event sequence. The exact type does not add an independent scheduling guarantee.',
        'lifecycle': f'ctx.{path} property access acquires no independently declared resource/disposer. Host/registration and any child handles keep their separately enumerated lifecycles.',
    }
    return {'kind': 'K-scalar-domain' if scalar else 'K-independent-non-applicability' if facet != 'scenario' else 'K-structural-access',
            'input': {'action': 'inspect declared property without invoking children', 'property': 'ctx.' + path},
            'expected': value, 'source': detail.get('source'), 'why': reasons[facet],
            'limits': 'This is an immutable current source contract, not a fresh runtime getter/readback observation or earlier-version completion.'}


def cli_contract(feature, facet, paths, helps):
    token = feature['id'].split(':', 1)[1]
    matches = [(i, row) for i, row in enumerate(paths['current']['rows']) if row['args'] and (row['args'][-1] == token or token in row['aliases'])]
    scenarios = []
    for i, row in matches:
        case_indices = [j for j, case in enumerate(helps['cases']) if case['argv'][:-1] in [row['args'], *[[*row['args'][:-1], a] for a in row['aliases']]]]
        handler = 'packages/cli/src/commands/handlers/' + '/'.join(row['args']) + '.ts'
        tracked = subprocess.check_output(['git', '-C', str(ROOT), 'ls-tree', '--name-only', CURRENT, handler], text=True).strip()
        handler_source = source(handler) if tracked else None
        supplements = []
        if row['args'] in [['auth', 'import'], ['auth', 'export']]:
            transfer = load(BASE + 'cli-transfer14.json')
            if transfer['status'] != 'passed' or transfer['revision'] != CURRENT or not transfer['serverReaped'] or not transfer['profileRemoved']:
                raise ValueError('Auth transfer observation is not qualified')
            supplements.append({'evidence': ref(BASE + 'cli-transfer14.json'),
                                'caseResults': [case for case in transfer['cases'] if case['case'] in (['stdin-import', 'duplicate-file-import', 'invalid-input'] if row['args'][-1] == 'import' else ['empty-export', 'populated-export'])], 'readback': transfer['readback'],
                                'scope': transfer['scope']})
        if row['args'] == ['debug', 'heap-dump']:
            heap = load(BASE + 'cli-heap14.json')
            if not heap['passed'] or heap['exitCode'] != 0 or heap['revision'] != CURRENT:
                raise ValueError('Heap CLI observation is not qualified')
            supplements.append({'evidence': ref(BASE + 'cli-heap14.json'),
                                'namedCases': heap['passingTitles'],
                                'scope': 'Actual isolated CLI handler tests: registered-server path printing and directory propagation, absent server and old-server errors. This is not a new backend heap-collection observation.'})
        scenarios.append({'argvPath': row['args'], 'declaredParameters': row['keys'], 'description': row['description'],
                          'currentHandlerSupplements': supplements,
                          'declaration': ref(BASE + 'cli-paths.json.gz', '/current/rows/' + str(i)),
                          'helpObservations': [ref(BASE + 'cli-help11.json.gz', '/cases/' + str(j)) for j in case_indices],
                          'handlerSource': handler_source, 'handlerDisposition': 'Dedicated handler source, no new handler execution claimed' if tracked else 'Group dispatch/help boundary; no separate group handler is declared',
                          'previousDisposition': row['previousDisposition']})
    wording = {
        'scenario': 'Run the matched full argv path with --help: actual selected cases exit0 with the declared description. This does not run its handler.',
        'errors': 'Parser/argument contracts are the exact declared parameter keys and underlying bound Spec declaration; retained handler errors stay at their old969 case scopes. Help exit0 is not an error-path observation.',
        'side_effects': 'Only help output is newly observed here. Dedicated handler source identifies the effect owner; package/service/filesystem effects are not inferred from help or an ambiguous token.',
        'ordering': 'Each exact help call is independent. No cross-command execution order is promised; old ordering observations retain their exact argv/phase scopes.',
        'lifecycle': 'Help cases record exitCode and rootRemoved. Handler/service lifecycles are independently covered by retained case authorities, never by help invocation.',
    }
    has_handler_cases = any(case['currentHandlerSupplements'] for case in scenarios)
    return {'kind': 'K+N-help-and-selected-handler-cases' if has_handler_cases else 'K+N-help-only' if facet in ['scenario', 'lifecycle'] else 'K-declared-cli-boundary',
            'input': {'originalLexerToken': token, 'fullCommandPaths': [row['argvPath'] for row in scenarios]},
            'expected': {'contracts': scenarios, 'rule': wording[facet], 'supplementRule': 'When present, exact new auth transfer or heap CLI handler receipts add only their named positive/negative effects; all other help cases remain help-only.'},
            'historicalCases': feature['commandRelationships'], 'why': 'Exact nested path matching prevents standalone promotion of tokens such as list/get/add.',
            'limits': 'Changed declarations are not assumed behavior-equivalent. Unchanged declaration and old969 receipt scope remain explicit; no newly claimed handler execution.'}


def main():
    feature_map = load(FEATURES)
    features = feature_map['rows']
    if len(features) != 818 or feature_map['counts']['semantic']['directCurrentFacetMaps'] != 527:
        raise ValueError('Wrong corrected 1-169 input')
    owner_map, identities, ledger = load(OWNERS), load(IDENTITIES), load(LEDGER)
    identity_index = {row['id']: i for i, row in enumerate(identities['records'])}
    ledger_index = {row['id']: i for i, row in enumerate(ledger['records'])}
    operations = {row['id']: (i, row) for i, row in enumerate(owner_map['operations'])}
    preflight, main = preflight_inputs()
    meta = metadata(features)
    paths, helps, packages = [load(BASE + name) for name in ['cli-paths.json.gz', 'cli-help11.json.gz', 'packages.json.gz']]
    if (len(paths['historical']['rows']), len(paths['current']['rows']), len(helps['cases'])) != (45, 48, 41):
        raise ValueError('CLI denominator mismatch')
    if helps['status'] != 'passed' or any(row['exitCode'] != 0 or not row['rootRemoved'] for row in helps['cases']):
        raise ValueError('Help observation failed')
    if (len(packages['historicalPackages']), len(packages['currentPackages']), len(packages['addedWorkspaceNames']), len(packages['droppedWorkspaceNames'])) != (41, 37, 11, 15):
        raise ValueError('Package denominator mismatch')
    package_index = {row['id']: i for i, row in enumerate(packages['historicalPackages'])}
    current_package_index = {row['id']: i for i, row in enumerate(packages['currentPackages'])}
    recon = load(RECON)
    if len(recon['facets']) != 1144 or recon['exports']['publicIdentities'] != 579 or recon['exports']['workspaceIdentities'] != 633:
        raise ValueError('Current public denominator mismatch')
    feature_rows, slots = [], []
    for number, feature in enumerate(features):
        op_index, operation = operations[feature['id']]
        owner = resolve(owner_map, operation['ownershipPointer'])
        assessment = feature['currentAssessment']
        summary = {'id': feature['id'], 'kind': feature['kind'], 'family': feature['family'], 'historicalSource': feature['source'],
                   'historicalVersion': feature['historicalVersion'], 'currentRevision': CURRENT,
                   'owner': owner, 'ownerEvidence': ref(OWNERS, '/operations/' + str(op_index)),
                   'acceptedClassification': ref(FEATURES, '/rows/' + str(number)),
                   'currentAssessment': assessment}
        if feature['id'] in meta:
            summary['currentProperty'] = meta[feature['id']]
        feature_rows.append(summary)
        for old in feature['historicalUnknownFacets']:
            facet = old['facet']
            stable = feature['id'] + '::' + facet
            if stable not in identity_index or stable not in ledger_index:
                raise ValueError('Missing original stable facet: ' + stable)
            if assessment.get('facets'):
                contract = boundary_contract(feature, facet)
            elif feature['id'] in meta:
                contract = structural_contract(feature, facet, meta[feature['id']])
            elif assessment.get('children'):
                child_names = [child['key'] for child in assessment['children']]
                contract = {'kind': 'K-structural-editor-namespace', 'input': {'property': feature['id'], 'action': 'inspect editor namespace without calling a child'},
                            'expected': {'availableChildPaths': child_names}, 'evidence': [child['reconciliation'] for child in assessment['children']],
                            'why': f'{facet} belongs to the exact listed child methods or enclosing transform/registration; this structural object has no separate call/effect/error/lifecycle operation.'}
            elif feature.get('semanticCategory') in ['executable-returned-control', 'structural-returned-object']:
                contract = {'kind': 'K-structural-events' if not feature['executable'] else 'K+scoped-N-returned-control',
                            'input': {'parent': assessment['parent']['key'], 'returnedMember': assessment['returnedMember'], 'executable': feature['executable'], 'callable': feature['callable']},
                            'expected': {'member': assessment['returnedMember'], 'namedControls': assessment['returnedControls']},
                            'why': f'{facet} is bounded by the named registration/RPC control receipts and parent signature. Effect dispose is executed as an Effect, not called; events objects are structural. Named shared-mechanism cases do not assert every domain was separately run.'}
            elif feature['id'] == 'tui:Context.client.rpc.call':
                contract = {'kind': 'K+shared-SDK-N', 'input': {'operation': 'tui.client.rpc.call', 'boundary': 'own raw HTTP member on callable RPC factory'},
                            'expected': {'sharedSource': assessment['why'], 'perHostRawInvocationObserved': False}, 'evidence': [assessment['evidence']],
                            'why': f'{facet} uses the accepted SDK source/transport contract. No positive loaded-TUI raw call is invented; typed echo is a different member.'}
            elif feature['family'] == 'cli':
                contract = cli_contract(feature, facet, paths, helps)
            elif feature['family'] == 'package':
                index = package_index[feature['id']]
                package = packages['historicalPackages'][index]
                contract = {'kind': 'K-package-declaration', 'input': package['scenario'],
                            'expected': {'name': feature['id'][8:], 'role': package['role'], 'currentDisposition': package['currentDisposition'], 'currentManifest': package.get('currentManifest'),
                                         'declaredExportBoundary': ref(BASE + 'packages.json.gz', '/currentPackages/' + str(current_package_index[feature['id']]) + '/declaredEntrypoints') if feature['id'] in current_package_index else None,
                                         'boundaryClass': {'role': package['role'], 'targetOwner': package['targetOwner'], 'stages': package['stages'], 'executionCredit': False}},
                            'evidence': [ref(BASE + 'packages.json.gz', '/historicalPackages/' + str(index)), ref(BASE + 'packages.json.gz', '/facetContracts/' + facet)],
                            'why': packages['facetContracts'][facet], 'limits': 'Actual exported methods and lifecycle classes remain separate capabilities; package names receive no runtime execution credit.'}
            elif feature['family'] == 'platform':
                contract = {'kind': 'K+scoped-N-platform-characterization' if assessment['status'] != 'deferred platform' else 'K-approved-deferred-platform',
                            'input': {'structuralBuildDimensions': json.loads(feature['id'].split(':', 1)[1]), 'tupleID': assessment['tupleID']},
                            'expected': {'availability': assessment['availability'], 'disposition': assessment['status']},
                            'evidence': [feature['declaredTuple'], feature['availability']],
                            'why': f'{facet} is qualified only at the exact tuple/version launch/capability boundary; B04 restriction is genuine, other native tuples are approved deferrals. Future Rust target parity is not Original runtime evidence.'}
            else:
                raise ValueError('No substantive current facet contract: ' + stable)
            if not contract.get('input') or not contract.get('expected'):
                raise ValueError('Unbounded facet contract: ' + stable)
            slots.append({'id': stable, 'featureID': feature['id'], 'facet': facet, 'featurePointer': '/features/' + str(number),
                          'historicalIdentity': ref(IDENTITIES, '/records/' + str(identity_index[stable])),
                          'historicalDisposition': ref(LEDGER, '/records/' + str(ledger_index[stable])),
                          'historicalStatusUnchanged': ledger['records'][ledger_index[stable]]['disposition'],
                          'currentContract': contract})
    if len(slots) != 4093 or len({row['id'] for row in slots}) != 4093:
        raise ValueError('Non-HTTP stable slot denominator mismatch')
    # Illustrative binding checks are assertions over produced real source/data,
    # not product tests or additional execution observations.
    theme = meta['tui:Context.themeMode']
    if set(theme['union']) != {'"dark"', '"light"'} or not theme['scalar']:
        raise ValueError('Theme mode scalar domain was not resolved exactly')
    effect_dispose = next(row for row in feature_rows if row['id'] == 'effect:Context.agent.transform.return.dispose')['currentAssessment']
    if not effect_dispose['executable'] or effect_dispose['callable']:
        raise ValueError('Effect disposal semantic binding differs')
    editor = next(row for row in slots if row['id'] == 'effect:Context.agent.transform.callback.input.default::scenario')
    if not editor['currentContract']['expected']['exactNamedWitnessClauses']:
        raise ValueError('Editor default source/witness scenario missing')
    if not all(set(row['facets']) >= {'success', 'rejection', 'effects'} for row in recon['facets']):
        raise ValueError('Missing current public facet disposition')
    return {'contract': 'CE01–04-non-HTTP', 'task': 'M0.37', 'revision': CURRENT, 'features': feature_rows, 'slots': slots,
            'preflight': preflight, 'mainCanonicalScenarios': main,
            'counts': {'historicalFeatures': 818, 'historicalSlots': 4093, 'metadataProperties': 147, 'currentNamespacedFacets': 1144,
                       'currentCanonicalCLIPaths': 48, 'historicalCanonicalCLIPaths': 45, 'newHelpObservations': 41,
                       'historicalPackages': 41, 'currentPackages': 37, 'addedWorkspacePackages': 11, 'removedWorkspacePackages': 15,
                       'shippedExportIdentities': 579, 'workspaceExportIdentities': 633,
                       'facetKinds': dict(collections.Counter(row['currentContract']['kind'] for row in slots))},
            'currentDenominator': {'facets': [{'key': row['key'], 'evidence': ref(RECON, '/facets/' + str(i))} for i, row in enumerate(recon['facets'])],
                                   'supplementalCompoundMembers': ref(RECON, '/compoundProperties'), 'exports': ref(RECON, '/exports')},
            'currentCLIPaths': ref(BASE + 'cli-paths.json.gz', '/current'),
            'newCurrentCLIHandlerCases': [
                {'path': ['auth', 'import'], 'evidence': ref(BASE + 'cli-transfer14.json', '/cases'), 'readback': ref(BASE + 'cli-transfer14.json', '/readback')},
                {'path': ['auth', 'export'], 'evidence': ref(BASE + 'cli-transfer14.json', '/cases'), 'readback': ref(BASE + 'cli-transfer14.json', '/readback')},
                {'path': ['debug', 'heap-dump'], 'evidence': ref(BASE + 'cli-heap14.json', '/passingTitles'), 'scope': 'Actual isolated CLI handler assertions; backend heap capture not newly asserted.'}], 'currentPackages': ref(BASE + 'packages.json.gz', '/currentPackages'),
            'verifiedCandidateBoundaries': {'repairedWorkerd': ref('specs/evidence/rust-m0r4-workerd-limits/candidate-verification.json'),
                                            'fixedCLI': ref('specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json'),
                                            'scope': 'Separate repaired candidate receipts; never rewrite pinned Original failures or old target observations.'},
            'remainingCurrentMandatoryUnknowns': [],
            'limits': ['No HTTP facets duplicated; 680 historical and 173 current HTTP operations belong to sibling enumeration.',
                       'No new product execution or passing counts arise from this catalog.',
                       'Historical dispositions remain immutable; per-property source contracts and bounded current K/N evidence do not transfer runtime coverage across revisions.',
                       'Help is not handler execution; manifests are not package execution; structural namespace inspection is not invoking its child operations.']}


if __name__ == '__main__':
    json.dump(main(), sys.stdout, separators=(',', ':'), sort_keys=True)
    sys.stdout.write('\n')
