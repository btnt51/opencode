"""Launch the archived historical PTY test with npm network access disabled."""
import gzip
import hashlib
import os
from pathlib import Path

archive = Path(__file__).parent / "runtime-attempt14/runner.py.gz"
source = gzip.decompress(archive.read_bytes())
if hashlib.sha256(source).hexdigest() != "92ea8ed8c6ea7ef9aa6363f74148de995481deecf1987bcdba3ce257ee23ed8c":
    raise ValueError("Historical runner hash mismatch")
os.environ["npm_config_offline"] = "true"
os.environ["npm_config_fetch_retries"] = "0"
exec(compile(source, str(archive), "exec"), {"__name__": "__main__", "__file__": str(archive)})
