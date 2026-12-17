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
model = 'policy-model'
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

    def send_body(self, status, content_type, body):
        self.send_response(status)
        if content_type:
            self.send_header('Content-Type', content_type)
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

def settings(owned,project,provider,allow,fixture):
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
    source="printf 'INVOKED\\n' >> invocation-marker.txt; cat invocation-input.txt"
    template="BEGIN\n!" + chr(96) + source + chr(96) + "\nEND"
    config['commands']={'fixture-invoke':{'description':'Controlled local invocation','template':template}}
    config['sandbox']['network']['tools']='none'
    trusted=owned/'trusted.json'
    trusted.write_text(json.dumps(config))
    env.update(OPENCODE_CONFIG=str(trusted),OPENCODE_TEST_HOME=env['HOME'],GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1')
    (project/'invocation-input.txt').write_bytes(b'LOCAL_RESULT\n')
    subprocess.run(['/usr/bin/git','init','-q','-b','main'],cwd=project,env=env,check=True)
    subprocess.run(['/usr/bin/git','add','--','invocation-input.txt'],cwd=project,env=env,check=True)
    subprocess.run(['/usr/bin/git','-c','user.name=Fixture','-c','user.email=fixture@localhost','commit','-qm','owned input'],cwd=project,env=env,check=True)
    provider.project=project
    case.update(source=source,commands=config['commands'],shell=env['SHELL'],sandbox=config['sandbox'],permissions=config['agents']['native']['permissions'])
    return env

def files(project):
    return {str(p.relative_to(project)):hashlib.sha256(p.read_bytes()).hexdigest() for p in project.rglob('*') if p.is_file() and '.git' not in p.relative_to(project).parts}

def marker(project):
    path=project/'invocation-marker.txt'
    return path.read_bytes().hex() if path.exists() else None

binding=json.load(open('specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json'))
binary=Path(binding['binary']['path']).resolve()
with binary.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
assert actual==binding['binary']['sha256']=='8dc3e064962c7c5cedfcbd2c80a550c6c5523fd692f2383a51fb41f1e8d5452f'
assert not json.loads(subprocess.check_output(['ip','-j','route','show','default']))
assert ['lo']==[dev['ifname']for dev in json.loads(subprocess.check_output(['ip','-j','address','show']))]

def operate(process,logs,project,auth,provider,fixture,case):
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
        commands=http('GET','/api/command'+loc)[1]
        agents=http('GET','/api/agent'+loc)[1]
        if any(c['name']=='fixture-invoke'for c in commands) and any(a.get('id')=='native' for a in agents):break
        if time.monotonic()>end:raise TimeoutError('command discovery')
        time.sleep(.2)
    case['catalog']=[c for c in commands if c['name']=='fixture-invoke']
    def session():return http('POST','/api/session',args)[1]['id']
    def snapshot(sid):
        return {'session':http('GET',f'/api/session/{sid}')[1],'messages':http('GET',f'/api/session/{sid}/message?order=asc&limit=100')[1],
                'inbox':http('GET',f'/api/session/{sid}/inbox')[1],
                'active':http('GET','/api/session/active')[1],'model_count':len(provider.requests)}
    def invoke(sid, op, payload, ident):
        path=(f'/api/session/{sid}/command' if op=='command' else f'/api/experimental/session/{sid}/skill')
        req=urllib.request.Request(base+path,data=json.dumps(payload).encode(),method='POST',headers={'Authorization':auth,'Accept':'application/json','Content-Type':'application/json'})
        try:res=urllib.request.urlopen(req,timeout=20)
        except urllib.error.HTTPError as error:res=error
        with res:
            raw=res.read()
            try:body=json.loads(raw)
            except ValueError:body=raw.decode('utf-8','replace')
            return {'case':ident,'operation':op,'payload':payload,'http':res.status,'bytes':len(raw),'content_type':res.headers.get('Content-Type'),'body':body}
    sid=session()
    case['before']=snapshot(sid)
    case['files_before']=files(project)
    case['marker_before']=marker(project)
    case['command']=invoke(sid,'command',{'name':'fixture-invoke','text':''},'invoke')
    case['marker_at_http_return']=marker(project)
    until=time.monotonic()+35
    while True:
        if not http('GET','/api/session/active')[1]:
            state=snapshot(sid)
            if case['command']['http']!=204 or any(m.get('type')=='idle' for m in state['messages']):break
        if time.monotonic()>until:raise TimeoutError('session completion')
        time.sleep(.2)
    case['after']=state
    case['files_after']=files(project)
    case['marker_after']=marker(project)
    case['model_requests']=provider.requests
    case['service_alive_at_check']=process.poll() is None

class CatalogReceiver(LocalHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['content-length'])))
        self.server.requests.append({'marker':marker(self.server.project),'path':self.path,'files':files(self.server.project),'model':body.get('model'),'user_content':[m['content'] for m in body.get('messages',[]) if m.get('role')=='user']})
        delta={'role':'assistant','content':'INVOKE_DONE'}
        reason='stop'
        fields={'id':'chatcmpl-params','object':'chat.completion.chunk','created':1,'model':model}
        chunks=[dict(fields,choices=[{'index':0,'delta':delta,'finish_reason':None}]),dict(fields,choices=[{'index':0,'delta':{},'finish_reason':reason}],usage={'prompt_tokens':8,'completion_tokens':4,'total_tokens':12})]
        response=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode()
        self.send_body(200,'text/event-stream',response)

capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    receipt.write_text(json.dumps(capture,indent=2,ensure_ascii=False)+'\n')

for allow in [True]:
    case={'trusted_allow':[],'execute':'deny','forced_kill':False}
    capture['profiles'].append(case)
    try:
        with tempfile.TemporaryDirectory(prefix='invocation-232-') as tmp:
            owned=Path(tmp)
            project=owned/'project'
            project.mkdir()
            fixture=None
            provider,pt=start_server(CatalogReceiver)
            try:
                env=settings(owned,project,provider,allow,fixture)
                case['workspace']=str(project)
                trace=owned/'exec.trace'
                inputs=[owned/'trusted.json',project/'invocation-input.txt']
                originals={p:p.read_bytes() for p in inputs}
                case['files_initial']=files(project)
                password=secrets.token_hex(24)
                auth='Basic '+base64.b64encode(('opencode:'+password).encode()).decode()
                env.update(OPENCODE_PASSWORD=password)
                with tempfile.TemporaryFile()as logs:
                    proc=subprocess.Popen(['strace','-D','-f','-s','512','-e','trace=execve,execveat','-o',str(trace),binary,'serve','--hostname','127.0.0.1','--port','0'],env=env,cwd=project,stdin=subprocess.DEVNULL,stdout=logs,stderr=logs)
                    try:
                        operate(proc,logs,project,auth,provider,fixture,case)
                    finally:
                        case['service_stop_start_ns']=time.monotonic_ns()
                        if proc.poll() is None:proc.send_signal(signal.SIGINT)
                        try:proc.wait(15)
                        except subprocess.TimeoutExpired:
                            case['forced_kill']=True
                            proc.kill()
                            proc.wait(5)
                        case['exit_code']=proc.returncode
                        case['reaped']=proc.poll() is not None
                        case['files_unchanged']=all(p.read_bytes()==v for p,v in originals.items())
                        case['files_at_exit']=files(project)
                        logs.seek(0)
                        raw=logs.read()
                        case['redacted']=all(x.encode() not in raw for x in [password,auth])
            finally:
                case['provider_stopped']=stop_server(provider,pt)
                end=time.monotonic()+4
                while time.monotonic()<end:
                    try:pid,_=os.waitpid(-1,os.WNOHANG)
                    except ChildProcessError:break
                    if not pid:time.sleep(.02)
                case['remaining']=[p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name!=str(os.getpid()) and p.exists()]
                if trace.exists():
                    lines=trace.read_text(errors='replace').splitlines()
                    case['processes']=[line for line in lines if 'execve(' in line and ('invocation-marker.txt' in line or 'invocation-input.txt' in line)]
                    assert all(x not in json.dumps(case) for x in [password,auth])
    finally:
        case['temporary_profile_removed']=not owned.exists()
        save()
    print(case['command']['http'],case['model_requests'],case['marker_after'],case.get('processes'),case['remaining'])
