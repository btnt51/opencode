from pathlib import Path
import tempfile, json, os, threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from test_m2a_agent import Agent

ready = threading.Event()
release = threading.Event()
peers = []
class Held(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['content-length'])))
        peers.append({'localPort':self.client_address[1], 'path':self.path, 'model':body['model']})
        ready.set()
        if not release.wait(50): return
        self.send_response(200); self.send_header('Content-type','text/event-stream'); self.end_headers()
        self.wfile.write(b'data: {"choices":[{"index":0,"delta":{"content":"native-owner"},"finish_reason":null}]}\n\ndata: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')
def sample(agent,inode):
    todo=[agent.proc.pid]; seen=set(); result=[]
    while todo:
        pid=todo.pop()
        if pid in seen:continue
        seen.add(pid);proc=Path('/proc')/str(pid)
        children={int(pid) for f in proc.glob('task/*/children') for pid in f.read_text().split()}
        todo.extend(children-seen)
        args=(proc/'cmdline').read_bytes().split(b'\0')
        binary=Path(os.readlink(proc/'exe')).name
        flags={'pid':pid,'exe':binary,'bridgeMain':any(arg.endswith(b'/rust/bridge-host/main.ts') for arg in args),'providerSocket':False,'profileFiles':[]}
        for fd in (proc/'fd').iterdir():
            try: target=os.readlink(fd)
            except FileNotFoundError:continue
            if inode and target=='socket:['+inode+']':flags['providerSocket']=True
            if target in [str(agent.db)+ext for ext in ('','-shm','-wal','-journal')]:flags['profileFiles'].append(Path(target).name)
        result.append(flags)
    assert all(r['exe']=='bun' and r['bridgeMain'] and not r['profileFiles'] and not r['providerSocket'] for r in result if r['pid']!=agent.proc.pid), result
    assert len(result)>1 and result[0]['exe']=='opencode-rust' and result[0]['profileFiles'],result
    return result
with ThreadingHTTPServer(('127.0.0.1',0),Held) as server,tempfile.TemporaryDirectory() as name:
    server.url=f'http://127.0.0.1:{server.server_port}';threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        for index in range(2):
            a=Agent(name,server,timeout_ms=60000)
            def call(op,**args):
                reply=a.request({'id':op,'op':op,**args});assert reply['ok'],reply;return reply['result']
            s={'sessionID':'socket-owner'}
            try:
                a.ready()
                if index==0:
                    call('session.create',**s);call('session.prompt',**s,itemID='owned-prompt',text='Who owns this request?')
                    assert ready.wait(10)
                    src=f":{peers[0]['localPort']:04X}";dst=f":{server.server_port:04X}"
                    matches=[parts[9] for f in ('/proc/net/tcp','/proc/net/tcp6') for ln in Path(f).read_text().splitlines()[1:] if (parts:=ln.split())[1].endswith(src) and parts[2].endswith(dst) and parts[3]=='01']
                    assert len(matches)==1,matches
                    active=sample(a,matches[0]);assert active[0]['providerSocket']
                    release.set();a.event('execution.completed');call('session.awaitIdle',**s)
                    history=call('session.history',**s);assert history['messages'][-1]['content']=='native-owner'
                else:
                    reopened=call('session.history',**s);assert reopened==history and len(peers)==1 and call('session.execution.active')==[]
                    idle=sample(a,None)
                call('close');assert a.proc.wait(10)==0
            finally:
                release.set()
                if a.proc.poll() is None:a.proc.kill();a.proc.wait()
                a.close_streams()
    finally:release.set();server.shutdown()
p=Path(__file__).resolve().parents[1] / 'owner.json'
p.write_text(json.dumps({'story':'3-033','candidate':'c35a133d1dd629189f1d93e62c4819735b253eb2','scope':'Linux ARM64, fixed echo, physical accounting, isolated SQLite; /proc socket and profile fd sampling while single request was held. Bun argv checked for bridge-host only. Both processes exited 0.','provider':peers,'activeTree':active,'reopenTree':idle,'history':history,'identicalReopen':reopened==history,'reopenedActiveSessions':[]},indent=2)+'\n')
