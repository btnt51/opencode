"""Ожидаемое состояние и пользовательское содержимое без случайных ID и временных меток."""
import gzip
import json
from pathlib import Path

folder = Path(__file__).parent
prior = json.loads(gzip.decompress((folder.parent / '6-042/reference.json.gz').read_bytes()))
reopen = json.loads(gzip.decompress((folder / 'reference.json.gz').read_bytes()))
case = prior['profiles'][0]['cases'][0]
first, second = reopen['profiles']
assert first['after'] == second['first_read'] == second['after']
assert first['messages'] == second['messages']
assert first['session'] == second['session']
assert first['requests_at_exit'] == second['requests_at_exit'] == len(reopen['requests']) == 4


def project(row):
    def stable(state):
        return {key: value for key, value in state.items() if key not in ('id', 'boot', 'updatedAt')}

    def visible(message):
        item = {key: message[key] for key in ('type', 'text', 'description', 'content', 'finish', 'outcome') if key in message}
        if 'metadata' in message:
            assert message['metadata'] == {'source': 'goal', 'goalID': row['armed']['id']}
            item['metadata'] = {'source': 'goal', 'goalID': 'GOAL_ID'}
        return item

    assert row['armed']['id'] == row['after']['id'] and row['armed']['boot'] == row['after']['boot']
    return dict(text=row['text'], before=row['before'], http=row['http'], active=row['active'], inbox=row['inbox'],
                armed=stable(row['armed']), after=stable(row['after']), messages=list(map(visible, row['messages'])))


projection = project(case)
assert projection == project(first)
assert reopen['requests'] == [{key: req[key] for key in ('kind', 'response')} for req in case['requests']]
projection.update(version=first['version'], requests=reopen['requests'])
(folder / 'public.json').write_text(json.dumps(projection, ensure_ascii=False, indent=2) + '\n')
