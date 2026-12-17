import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import io,os,time,secrets,base64,re,signal,select,urllib.request,urllib.parse,urllib.error
import subprocess
import sys
import tempfile
import threading

artifact = Path(sys.argv[1])
receipt = artifact / 'original.json'
model = 'move-model'
class CountedServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, handler):
        self.accepts = 0
        self.requests = []
        super().__init__(('127.0.0.1', 0), handler)

    def get_request(self):
        accepted = super().get_request()
        self.accepts += 1
        return accepted

class LocalHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *_):
        pass

    def send_body(self, status, content_type, body, session=False):
        self.send_response(status)
        if content_type:
            self.send_header('Content-Type', content_type)
        if session:
            self.send_header('Mcp-Session-Id', 'owned-echo-session')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        self.end_headers()
        if body:
            self.wfile.write(body)
            self.wfile.flush()
        self.close_connection = True

def start_server(handler):
    fixture=CountedServer(handler)
    thread=threading.Thread(target=fixture.serve_forever,daemon=True)
    thread.start()
    return fixture,thread

def stop_server(server,thread):
    server.shutdown()
    server.server_close()
    thread.join(3)
    return not thread.is_alive()

def settings(owned,project,provider):
    keys=('HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME',
          'XDG_RUNTIME_DIR','TMPDIR','OPENCODE_CONFIG_DIR')
    env={key:str(owned/key.lower()) for key in keys}
    for path in env.values():
        Path(path).mkdir(mode=0o700)
    env.update(PATH='/usr/local/bin:/usr/bin:/bin',SHELL='/bin/bash',LANG='C.UTF-8',LC_ALL='C.UTF-8',
               OPENCODE_DISABLE_MODELS_FETCH='1',OPENCODE_DISABLE_AUTOUPDATE='1',NO_COLOR='1')
    config={'model':'native/'+model, 'default_agent':'native','compaction':{'auto':False},
            'agents':{'title':{'disabled':True},'native':{'mode':'primary','model':'native/'+model,
            'system':'Return plain text.','steps':2,
            'permissions':[{'action':'execute','resource':'*','effect':'deny'},{'action':'unused','resource':'*','effect':'allow'}]}},
            'sandbox':{'enabled':True,'network':{'mcp':{'allow':[]}}},
            'providers':{'native':{'package':'@opencode/ai/providers/openai-compatible',
            'settings':{'apiKey':'params-synthetic','baseURL':f'http://127.0.0.1:{provider.server_port}/v1','transport':'http'},
            'models':{model:{'capabilities':{'tools':True,'input':['text'],'output':['text']},
            'limit':{'context':65536,'output':256}}}}}}
    trusted=owned/'trusted.json'
    trusted.write_text(json.dumps(config))
    env.update(OPENCODE_CONFIG=str(trusted),OPENCODE_TEST_HOME=env['HOME'],GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1')
    return env

def files(project):
    return {str(p.relative_to(project.parent)):hashlib.sha256(p.read_bytes()).hexdigest()
            for root in [project,project.parent/'dest'] for p in sorted(root.rglob('*')) if p.is_file()}

binding=json.load(open('specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json'))
binary=Path(binding['binary']['path']).resolve()
with binary.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
assert actual==binding['binary']['sha256']=='8dc3e064962c7c5cedfcbd2c80a550c6c5523fd692f2383a51fb41f1e8d5452f'
assert not json.loads(subprocess.check_output(['ip','-j','route','show','default']))
assert ['lo']==[dev['ifname']for dev in json.loads(subprocess.check_output(['ip','-j','address','show']))]

def operate(process,logs,project,auth,provider,case):
    until=time.monotonic()+70
    while process.poll() is None and time.monotonic()<until:
        match=re.search(rb'server listening on (http://127\.0\.0\.1:\d+)',os.pread(logs.fileno(),1000000,0))
        if match:break
        time.sleep(.15)
    else: raise RuntimeError('service readiness')
    base=match[1].decode()
    def http(method,path,body=None,timeout=20):
        request=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),method=method,headers={'Authorization':auth,'Accept':'application/json','Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(request,timeout=timeout)as response:
                raw=response.read()
                result=json.loads(raw) if raw else {}
                return response.status,result.get('data',result)
        except urllib.error.HTTPError as error:
            raise RuntimeError([method,path.split('?')[0],error.code])from None
    case['version']=http('GET','/api/info')[1]['version']
    assert case['version']=='2.3.2'
    loc='?'+urllib.parse.urlencode({'location[directory]':str(project)})
    args={'agent':'native','model':{'providerID':'native','id':model},'location':{'directory':str(project)}}
    end=time.monotonic()+40
    while True:
        agents=http('GET','/api/agent'+loc)[1]
        models=http('GET','/api/model'+loc)[1]
        if any(a.get('id')=='native' for a in agents) and any(m.get('id')==model for m in models):break
        if time.monotonic()>end:raise TimeoutError('model or agent unavailable')
        time.sleep(.2)
    sid=http('POST','/api/session',args)[1]['id']
    path=f'/api/session/{sid}'
    def snapshot():
        return dict(session=http('GET',path)[1],messages=http('GET',path+'/message?order=asc&limit=100')[1],
                    inbox=http('GET',path+'/inbox')[1],active=http('GET','/api/session/active')[1],
                    files=files(project),model_count=len(provider.requests))
    def completed(n):
        until=time.monotonic()+40
        while time.monotonic()<until:
            if len(provider.requests)>=n and not http('GET','/api/session/active')[1]:
                state=snapshot()
                if len([m for m in state['messages']if m.get('type')=='assistant' and m.get('time',{}).get('completed')])>=n:
                    return state
            time.sleep(.15)
        raise TimeoutError('model completion')
    case['first_admission']=http('POST',path+'/prompt',{'text':'MOVE_FIRST'})[1]
    case['first']=completed(1)
    case['pending']=http('POST',path+'/prompt',{'text':'MOVE_QUEUED','delivery':'queue','resume':False})[1]
    case['baseline']=snapshot()
    case['attempts']=[]
    for name in ['missing','target.txt']:
        before=snapshot()
        target=project.parent/'dest'/name
        payload={'directory':str(target)}
        req=urllib.request.Request(base+path+'/move',data=json.dumps(payload).encode(),method='POST',headers={'Authorization':auth,'Accept':'application/json','Content-Type':'application/json'})
        try:res=urllib.request.urlopen(req,timeout=20)
        except urllib.error.HTTPError as error:res=error
        with res:
            raw=res.read()
            row=dict(payload=payload,status=res.status,body=json.loads(raw) if raw else '',before=before)
        row.update(after=snapshot(),missing_path_created=(project.parent/'dest'/'missing').exists())
        case['attempts'].append(row)
        save()
    pending_id=case['pending']['id']
    case['steer_status']=http('PATCH',path+'/inbox/'+urllib.parse.quote(pending_id,safe=''),{'delivery':'steer'})[0]
    case['final']=completed(2)
    case['model_requests']=provider.requests
    case['service_alive_at_check']=process.poll() is None

class MoveReceiver(LocalHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['content-length'])))
        self.server.requests.append({'model':body.get('model'),'user_content':[m['content'] for m in body.get('messages',[]) if m.get('role')=='user']})
        delta={'role':'assistant','content':'FIRST_DONE' if len(self.server.requests)==1 else 'QUEUED_DONE'}
        reason='stop'
        fields={'id':'chatcmpl-move','object':'chat.completion.chunk','created':1,'model':model}
        chunks=[dict(fields,choices=[{'index':0,'delta':delta,'finish_reason':None}]),dict(fields,choices=[{'index':0,'delta':{},'finish_reason':reason}],usage={'prompt_tokens':8,'completion_tokens':4,'total_tokens':12})]
        response=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode()
        self.send_body(200,'text/event-stream',response)

capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    receipt.write_text(json.dumps(capture,indent=2,ensure_ascii=False)+'\n')

case={'forced_kill':False}
capture['profiles'].append(case)
try:
    with tempfile.TemporaryDirectory(prefix='move-232-') as tmp:
        owned=Path(tmp)
        project=owned/'source'
        dest=owned/'dest'
        project.mkdir()
        dest.mkdir()
        (project/'source.txt').write_text('preserve source\n')
        (dest/'target.txt').write_text('ordinary file\n')
        (dest/'keep.txt').write_text('preserve destination\n')
        provider,pt=start_server(MoveReceiver)
        try:
            env=settings(owned,project,provider)
            case['workspace']=str(project)
            case['initial_files']=files(project)
            password=secrets.token_hex(24)
            auth='Basic '+base64.b64encode(('opencode:'+password).encode()).decode()
            env.update(OPENCODE_PASSWORD=password)
            with tempfile.TemporaryFile()as logs:
                proc=subprocess.Popen([binary,'serve','--hostname','127.0.0.1','--port','0'],env=env,cwd=project,stdin=subprocess.DEVNULL,stdout=logs,stderr=logs)
                try:
                    operate(proc,logs,project,auth,provider,case)
                finally:
                    if proc.poll() is None:proc.send_signal(signal.SIGINT)
                    try:proc.wait(20)
                    except subprocess.TimeoutExpired:
                        case['forced_kill']=True
                        proc.kill()
                        proc.wait(5)
                    case['exit_code']=proc.returncode
                    case['reaped']=proc.poll() is not None
                    case['final_files']=files(project)
                    case['missing_after_stop']=(dest/'missing').exists()
        finally:
            case['provider_stopped']=stop_server(provider,pt)
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                try:child,_=os.waitpid(-1,os.WNOHANG)
                except ChildProcessError:break
                if not child:time.sleep(.02)
            case['remaining']=[p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name!=str(os.getpid()) and p.exists()]
finally:
    case['temporary_profile_removed']=not owned.exists()
    save()
print(case['version'],case['steer_status'],len(case['model_requests']),case['remaining'],case['exit_code'])
for item in case['attempts']:print(item['status'],item['body'],item['before']==item['after'])
