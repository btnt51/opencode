"""Публичные поля трёх проверенных исходов цели, без случайных путей и идентификаторов."""
from pathlib import Path
import gzip
import json

root = Path(__file__).parent
record = json.loads(gzip.decompress((root / 'reference.json.gz').read_bytes()))
a, b = record['profiles']
public = dict(version=a['version'], cases=[])
for left, right in zip(a['cases'], b['cases'], strict=True):
    assert left['after'] == left['again'] == right['after'] == right['again']
    assert left['messages'] == right['messages'] and left['session'] == right['session']
    assert left['sessionID'] == left['terminal']['data']['sessionID']
    assert left['armed']['id'] == left['after']['id'] and left['armed']['boot'] == left['after']['boot']
    row = {key: left[key] for key in ['name', 'text', 'before', 'http', 'terminal', 'active', 'inbox']}
    for field in ('armed', 'after'):
        row[field] = {k:v for k,v in left[field].items() if k not in ('id', 'boot', 'updatedAt')}
    row['messages'] = []
    for msg in left['messages']:
        visible = {k:v for k,v in msg.items() if k in ('type', 'metadata', 'description', 'text', 'content', 'finish', 'error', 'outcome')}
        for part in visible.get('content', []):
            part.pop('time', None)
        row['messages'].append(visible)
    row['requests'] = [{k: entry[k] for k in ('kind', 'response', 'finish', 'tool_results')} for entry in left['requests']]
    text = json.dumps(row, ensure_ascii=False)
    for value, name in [(left['sessionID'], 'SESSION_ID'), (left['after']['id'], 'GOAL_ID'), (record['sentinel'], 'SENTINEL_PATH')]:
        text = text.replace(value, name)
    assert '/tmp/' not in text
    public['cases'].append(json.loads(text))
(root / 'public.json').write_text(json.dumps(public, ensure_ascii=False, indent=2) + '\n')
