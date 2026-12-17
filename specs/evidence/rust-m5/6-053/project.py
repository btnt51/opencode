"""Публичные примеры 2.3.2 с заменой путей временных каталогов и идентификатора коммита."""
import gzip
import json
from pathlib import Path

folder = Path(__file__).parent
record = json.loads(gzip.decompress((folder / 'reference.json.gz').read_bytes()))
a = record['before']['selected']['head']
assert record['cases'][0]['query']['base'] == a
assert record['before']['source']['head'] != a
projection = {key: record[key] for key in ['version', 'plugin_sha256', 'providers', 'cases']}
raw = json.dumps(projection, ensure_ascii=False, indent=2)
raw = raw.replace(record['source'], 'SOURCE').replace(record['selected'], 'SELECTED').replace(a, 'SHA_A')
assert '/tmp/' not in raw
(folder / 'public.json').write_text(raw + '\n')
