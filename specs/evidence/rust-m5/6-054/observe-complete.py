import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import os,time,secrets,base64,re,signal,urllib.request,urllib.parse,urllib.error
import subprocess
import sys
import tempfile
import threading

artifact = Path(sys.argv[1])
receipt = artifact / 'original.json'
model = 'goal-model'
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
    config={'model':'native/'+model, 'default_agent':'native','compaction':{'auto':False,'background':False,'keep':{'tokens':0}},
            'agents':{'title':{'disabled':True},'native':{'mode':'primary','model':'native/'+model,
            'system':'Return plain text.','steps':12,
            'permissions':[{'action':'execute','resource':'*','effect':'deny'},{'action':'unused','resource':'*','effect':'allow'}]}},
            'sandbox':{'enabled':True,'network':{'mcp':{'allow':[]}}},
            'providers':{'native':{'package':'@opencode/ai/providers/openai-compatible',
            'settings':{'apiKey':'goal-synthetic','baseURL':f'http://127.0.0.1:{provider.server_port}/v1','transport':'http'},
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
            raise RuntimeError([method,path.split('?')[0],error.code,error.read(300)])from None
    case['version']=http('GET','/api/info')[1]['version']
    assert case['version']=='2.3.2'
    loc='?'+urllib.parse.urlencode({'location[directory]':str(project)})
    args={'agent':'native','model':{'providerID':'native','id':model},'location':{'directory':str(project)}}
    end=time.monotonic()+40
    while True:
        agents=http('GET','/api/agent'+loc)[1]
        models=http('GET','/api/model'+loc)[1]
        if any(x.get('name')=='goal' for x in http('GET','/api/command'+loc)[1]) and any(a.get('id')=='native' for a in agents) and any(m.get('id')==model for m in models):break
        if time.monotonic()>end:raise TimeoutError('model or agent unavailable')
        time.sleep(.2)
    if not case.get('sessionID'):
        case['sessionID']=http('POST','/api/session',dict(args,title='Goal fixture'))[1]['id']
    sid=case['sessionID']
    path=f'/api/session/{sid}'
    def state():
        return http('POST','/api/rpc/opencode.goal/get'+loc,{'input':{'sessionID':sid}})[1]['output']
    if case['phase']=='initial':
        provider.release=threading.Event()
        provider.requests=[]
        provider.reviews=0
        provider.workers=0
        text='  “Make <CI> & ${feedback} pass”  '
        case.update(text=text,before=state())
        case['http']=http('POST',path+'/command',{'name':'goal','text':text})[0]
        until=time.monotonic()+35
        while not provider.requests and time.monotonic()<until:time.sleep(.03)
        case['armed']=state()
        save()
        provider.release.set()
        until=time.monotonic()+50
        while time.monotonic()<until:
            if provider.requests and not http('GET','/api/session/active')[1]: break
            time.sleep(.15)
    else:
        case['first_read']=state()
    session=http('GET',path)[1]
    case['session']={key:session[key] for key in ['id','title','location']}
    case['active']=http('GET','/api/session/active')[1]
    case['after']=state()
    case['inbox']=http('GET',path+'/inbox')[1]
    case['messages']=http('GET',path+'/message?order=asc&limit=100')[1]
    case['requests_seen']=len(provider.requests)
    case['service_alive_at_check']=process.poll() is None
    save()

class GoalReceiver(LocalHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['content-length'])))
        messages=body.get('messages',[])
        tail=json.dumps(messages[-1:]).lower()
        if 'you are now the reviewer' in tail:
            self.server.reviews+=1
            kind='review'
            verdict=({'verdict':'continue','reason':'The parser test still fails.','next_step':'Fix the date parser.'}
                     if self.server.reviews==1 else {'verdict':'done','reason':'All 12 tests pass.'})
            text=json.dumps(verdict,separators=(',',':'))
        else:
            self.server.workers+=1
            kind='worker'
            text='WORK_'+str(self.server.workers)
        first=not self.server.requests
        self.server.requests.append(dict(kind=kind,model=body.get('model'),path=self.path,stream=body.get('stream'),
                                         tools=[t.get('function',{}).get('name') for t in body.get('tools',[])],
                                         messages=messages,response=text))
        if first and not self.server.release.wait(45):return self.send_body(503,'text/plain',b'gate timeout')
        if len(self.server.requests)>12:return self.send_body(400,'text/plain',b'bounded fixture')
        delta={'role':'assistant','content':text}
        fields={'id':'chatcmpl-goal','object':'chat.completion.chunk','created':1,'model':model}
        usage={'prompt_tokens':8,'completion_tokens':4,'total_tokens':12}
        if not body.get('stream'):
            self.send_body(200,'application/json',json.dumps(dict(fields,object='chat.completion',choices=[{'index':0,'message':delta,'finish_reason':'stop'}],usage=usage)).encode())
            return
        chunks=[dict(fields,choices=[{'index':0,'delta':delta,'finish_reason':None}]),dict(fields,choices=[{'index':0,'delta':{},'finish_reason':'stop'}],usage=usage)]
        response=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode()
        self.send_body(200,'text/event-stream',response)

capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    raw=json.dumps(capture,indent=2,ensure_ascii=False)
    assert password not in raw and auth not in raw and 'goal-synthetic' not in raw
    receipt.write_text(raw+'\n')

def reap():
    deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        try:child,_=os.waitpid(-1,os.WNOHANG)
        except ChildProcessError:break
        if not child:time.sleep(.02)
    return [p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name!=str(os.getpid()) and p.exists()]

password=secrets.token_hex(24)
auth='Basic '+base64.b64encode(('opencode:'+password).encode()).decode()
try:
    with tempfile.TemporaryDirectory(prefix='goal-complete-232-') as tmp:
        owned=Path(tmp)
        project=owned/'source'
        project.mkdir()
        (project/'source.txt').write_text('preserve source\n')
        provider,pt=start_server(GoalReceiver)
        try:
            env=settings(owned,project,provider)
            env.update(OPENCODE_PASSWORD=password)
            capture.update(workspace=str(project),initial_files=files(project))
            for phase in ('initial','reopen'):
                case=dict(phase=phase,forced_kill=False)
                if phase=='reopen':case['sessionID']=capture['profiles'][0]['sessionID']
                capture['profiles'].append(case)
                with tempfile.TemporaryFile()as logs:
                    proc=subprocess.Popen([binary,'serve','--hostname','127.0.0.1','--port','0'],env=env,cwd=project,stdin=subprocess.DEVNULL,stdout=logs,stderr=logs)
                    case['pid']=proc.pid
                    try:
                        operate(proc,logs,project,auth,provider,case)
                    finally:
                        if hasattr(provider,'release'):provider.release.set()
                        if proc.poll() is None:proc.send_signal(signal.SIGINT)
                        try:proc.wait(20)
                        except subprocess.TimeoutExpired:
                            case['forced_kill']=True
                            proc.kill()
                            proc.wait(5)
                        case['exit_code']=proc.returncode
                        case['reaped']=proc.poll() is not None
                        case['final_files']=files(project)
                        case['remaining']=reap()
                        case['requests_at_exit']=len(provider.requests)
                        save()
                assert case['after']['status']=='complete' and not case['active'] and not case['inbox']
        finally:
            capture['provider_stopped']=stop_server(provider,pt)
            capture['remaining']=reap()
            capture['requests']=[{'kind':v['kind'],'response':v['response']} for v in provider.requests]
finally:
    capture['temporary_profile_removed']=not owned.exists()
    save()
a,b=capture['profiles']
print('processes',[(x['version'],x['exit_code'],x['reaped'],x['remaining'],x['requests_at_exit']) for x in [a,b]])
print('same fields',[(k,a[k]==b[k]) for k in ['after','session','messages','active','inbox']])
print('count',len(capture['requests']),'cleanup',capture['remaining'],capture['temporary_profile_removed'])
assert a['pid']!=b['pid'] and a['after']==b['after']==b['first_read']
assert all(a[k]==b[k] for k in ['session','messages','active','inbox'])
assert a['requests_at_exit']==b['requests_at_exit']==len(capture['requests'])==4
assert not capture['remaining'] and capture['temporary_profile_removed'] and capture['provider_stopped']
assert all(q['reaped'] and not q['remaining'] and not q['forced_kill'] and q['final_files']==capture['initial_files'] for q in (a,b))
