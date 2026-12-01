"""Reproduce the isolated Linux ARM64 SQLite crash, reopen and rejection witnesses."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sqlite3
import subprocess
import tempfile

output = Path(__file__).resolve().parents[1] / 'store-replay.json'
with tempfile.TemporaryDirectory(prefix='m2-final-store-') as name:
    project = Path(name)
    db = project / 'state.sqlite'
    command = [os.environ['OPENCODE_RUST_BIN'], 'agent', '--db', str(db), '--directory', name,
               '--base-url', 'http://127.0.0.1:1', '--model', 'fixture',
               '--bun', os.environ['OPENCODE_BUN'], '--host', os.environ['OPENCODE_BRIDGE_HOST']]
    def phase(requests, limit=None):
        def restrict_file_size():
            signal.signal(signal.SIGXFSZ, signal.SIG_DFL)
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        with subprocess.Popen(command, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, preexec_fn=restrict_file_size if limit else None) as proc:
            try:
                ready = json.loads(proc.stdout.readline())
                assert ready['event'] == 'ready', ready
                replies = []
                for number, request in enumerate(requests):
                    proc.stdin.write(json.dumps({'id': number, **request})+'\n')
                    proc.stdin.flush()
                    wire = proc.stdout.readline()
                    if not wire:
                        break
                    reply = json.loads(wire)
                    assert reply['ok'], reply
                    replies.append(reply['result'])
                status = proc.wait(12)
                return {'ready': ready['protocol'], 'replies': replies, 'exit': status}
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(5)
    sid = {'sessionID':'store-atomic'}
    stop = {'op':'close'}
    admit = {'op':'session.prompt', **sid, 'itemID':'saved','text':'acknowledged','resume':False}
    seed = phase([{'op':'session.create', **sid}, admit, stop])
    assert seed['exit'] == 0 and seed['replies'][1] == {'sessionID':'store-atomic','itemID':'saved'}
    size = db.stat().st_size
    crash = phase([{**admit,'itemID':'oversizewrite','text':'x'*65000}], size)
    assert crash['exit'] == -signal.SIGXFSZ and crash['replies'] == [], crash
    reopen = phase([{'op':'session.history',**sid},stop])
    assert reopen['exit'] == 0 and reopen['replies'][0]['inbox'] == [{'itemID':'saved','text':'acknowledged'}]
    with sqlite3.connect(f'file:{db}?mode=ro', uri=True) as conn:
        header = [conn.execute('pragma '+key).fetchone()[0] for key in ('application_id','user_version','integrity_check')]
    assert header == [0x4d324131,1,'ok'], header
    cases = []
    for case in ('unknown-version','malformed'):
        if case == 'unknown-version':
            with sqlite3.connect(db) as conn: conn.execute('pragma user_version=999')
        else:
            db.write_bytes(b'isolated malformed SQLite fixture')
        before = hashlib.sha256(db.read_bytes()).hexdigest()
        result = subprocess.run(command, input='', text=True, capture_output=True, timeout=70)
        after = hashlib.sha256(db.read_bytes()).hexdigest()
        assert before == after and result.returncode == 1 and not result.stdout and 'DB_NOT_ISOLATED' in result.stderr, case
        cases.append({'profile':case,'fileUnchanged':True,'sha256':after,'exit':result.returncode,'stderr':result.stderr.strip()})
    record={'candidate':'c35a133d1dd629189f1d93e62c4819735b253eb2','initial':seed,'fileSizeLimit':size,
            'fault':crash,'reopened':reopen,'headerAndIntegrity':header,'rejected':cases}
    output.write_text(json.dumps(record,indent=2)+'\n')
