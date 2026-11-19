# Native SSE Unicode framing

The shared persistent server-process run observed the same Unicode rename in the durable session log and volatile event stream. Both selected frames contained one `data: ` JSON line and a blank line. The frames carried no explicit SSE `id` or `event` field, so clients use the default `message` event type. The application event ID is part of the JSON data.

The title includes Cyrillic, CJK, a combining mark, a joined emoji sequence, CRLF, a lone LF, quotes and a backslash. The decoded title matches on both surfaces. Embedded line endings are JSON escapes within the single data line.

The body captures are HTTP entity-body prefixes through the selected event. The independent test reconstructs frames from whole buffers and 1-, 3- and 7-byte partitions. These partitions exercise UTF-8 and frame recovery from captured bytes.

The tracked [byte archive](evidence/rust-m0r2-sse-live/capture-attempt3/frame-bytes.json) preserves the original bodies losslessly. To revalidate locally, run this command from the checkout root before the public checker.

```sh
python3 - <<'PY'
import base64
import hashlib
import json
from pathlib import Path

source = Path("specs/evidence/rust-m0r2-sse-live/capture-attempt3/frame-bytes.json")
for value in json.loads(source.read_text()).values():
    data = base64.b64decode(value["base64"], validate=True)
    assert len(data) == value["bytes"]
    assert hashlib.sha256(data).hexdigest() == value["sha256"]
    destination = Path(value["path"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
PY
```
