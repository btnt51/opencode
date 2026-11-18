"""Private, source-only phase-A extraction. No TS imports, SQL execution or DB writes.
Run from repository root. Any failed Git read raises and ends this invocation.
"""
from pathlib import Path
import hashlib
import json
import re
import subprocess

ROOT = Path('specs/evidence/rust-m0r1-source-schema-fixtures/phase-a')
PINS = {'current': '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a', 'historical': '03e978906483c0547789c3cbbf1981428563c501'}

def git(*args):
    return subprocess.run(['git', *args], check=True, stdout=subprocess.PIPE).stdout

def save(name, data):
    (ROOT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')

sources = []
journals = {}
texts = {}
for lineage, pin in PINS.items():
    paths = git('ls-tree', '-r', '--name-only', pin, 'packages/core/src/database', 'packages/core/test').decode().splitlines()
    selected = [p for p in paths if '/database/migration/' in p or p in [
        'packages/core/src/database/migration.gen.ts', 'packages/core/src/database/migration.ts',
        'packages/core/src/database/schema.gen.ts', 'packages/core/src/database/schema.sql.ts',
        'packages/core/src/database/v1-migration.bun.ts', 'packages/core/test/v1-migration.test.ts',
        'packages/core/test/database-migration.test.ts']]
    for path in selected:
        data = git('show', f'{pin}:{path}')
        local = f'private-sources/{lineage}/{path}.txt'
        (ROOT / local).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / local).write_bytes(data)
        identity = {'lineage': lineage, 'commit': pin, 'path': path, 'git_blob': git('rev-parse', f'{pin}:{path}').decode().strip(),
                    'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'lines': len(data.splitlines()), 'capture': local}
        sources.append(identity)
        texts[(lineage, path)] = data.decode()
    journal = texts[(lineage, 'packages/core/src/database/migration.gen.ts')]
    journals[lineage] = re.findall(r'(?:from\s+|import\()"\./migration/([^".]+)(?:\.js)?"', journal)

marker = '20260730195856_optional_session_title'
suffix = journals['current'][journals['current'].index('20260804233008_loose_psylocke'):]
states = []
for lineage, revisions in journals.items():
    states.extend({'schema_id': f'{lineage}:{revision}', 'lineage': lineage, 'revision': revision,
                   'ordered_revision_ids': revisions[:n+1], 'source_commit': PINS[lineage]} for n, revision in enumerate(revisions))
states.extend({'schema_id': f'bridge:{revision}', 'lineage': 'bridge', 'revision': revision,
               'ordered_revision_ids': journals['historical'] + suffix[:n+1], 'source_commit': PINS['current'],
               'entry_marker': marker, 'historical_source_commit': PINS['historical']} for n, revision in enumerate(suffix))
states.extend({'schema_id': f'next:{profile}', 'lineage': 'next', 'revision': profile, 'ordered_revision_ids': [],
               'source_commit': PINS['current']} for profile in ['full', 'minimal'])
states.append({'schema_id': 'initialization:empty', 'lineage': 'initialization', 'revision': 'empty', 'ordered_revision_ids': [],
               'source_commit': PINS['current'], 'positive_nonempty_schema': False})
save('source-index.json', {'evidence_kind': 'K', 'runtime_executed': False, 'sources': sources})
save('state-index.json', {'pins': PINS, 'counts_are_not_support_counts': True, 'counts': {**{k: len(v) for k,v in journals.items()}, 'bridge': len(suffix), 'next': 2, 'initialization': 1}, 'states': states})
print(json.dumps({'sources': len(sources), 'state_counts': {**{k:len(v) for k,v in journals.items()}, 'bridge':len(suffix), 'next':2, 'initialization':1}}))
