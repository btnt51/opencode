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
class CountedServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, handler):
        self.accepts = 0
        self.requests = []
        super().__init__(('127.0.0.1', 49377), handler)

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

    plugdir=owned/'plugins'
    modules=plugdir/'node_modules'
    (modules/'@opencode').mkdir(parents=True)
    lib=Path('rust/target/continuation-worktree/packages/plugin').resolve()
    (modules/'@opencode/plugin').symlink_to(lib,target_is_directory=True)
    (modules/'effect').symlink_to((lib/'node_modules/effect').resolve(),target_is_directory=True)
    plugins=[(Path(__file__).parent.parent/'6-044'/'refresh.ts','5bc0fd9c4dab6cbb1d746d7452e7ed01b563935f68b9b28b267c38dbb8a8ea8a'),
             (Path('rust/target/seq-refactor-worktree/rust/e2e/tests/provider-token/token_consumer.ts'),'b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686')]
    case['plugins']={}
    for path,sha in plugins:
        data=path.read_bytes()
        assert hashlib.sha256(data).hexdigest()==sha
        package=plugdir/path.stem
        package.mkdir()
        (package/'server.ts').write_bytes(data)
        (package/'package.json').write_text(json.dumps({'name':'test-'+path.stem.replace('_','-'),'version':'1.0.0','type':'module','exports':{'./server':'./server.ts'}}))
        case['plugins'][path.name]=sha
    config={'model':'native/token-model','default_agent':'fixture-default','compaction':{'auto':False},
            'agents':{'title':{'disabled':True},'fixture-default':{'mode':'primary','system':'Return plain text.','steps':4}},
            'plugins':[str(plugdir/Path(k).stem) for k in case['plugins']],
            'providers':{'native':{'package':'@opencode/ai/providers/openai-compatible',
             'settings':{'baseURL':'http://127.0.0.1:49377/v1','transport':'http'},
             'models':{'token-model':{'modelID':'token-model','capabilities':{'tools':False,'input':['text'],'output':['text']},
                      'limit':{'context':65536,'output':256}}}}}}
    case['config']=config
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
                assert response.status!=204 or not raw
                assert clean(raw), 'sensitive public reply'
                result=json.loads(raw) if raw else {}
                if path.startswith('/api/plugin?'):
                    result={'data':[{k:item.get(k) for k in ['id','status']} for item in result['data'] if 'fixture' in str(item)]}
                case.setdefault('http',[]).append(dict(method=method,path=path,status=response.status,body=result))
                return response.status,result.get('data',result)
        except urllib.error.HTTPError as error:
            if error.code==404 and method=='GET' and path.startswith('/api/integration/fixture-login?'):
                return 404,{}
            raise RuntimeError([method,path.split('?')[0],error.code])from None
    case['version']=http('GET','/api/info')[1]['version']
    assert case['version']=='2.3.2'
    loc='?'+urllib.parse.urlencode({'location[directory]':str(project)})

    integration='/api/integration/fixture-login'
    def read():
        return http('GET',integration+loc)[1]
    def marker():
        path=project/'refresh-events.jsonl'
        if not path.exists():return []
        data=path.read_bytes()
        assert clean(data)
        return [json.loads(row)['event'] for row in data.splitlines()]
    end=time.monotonic()+45
    while True:
        current=read()
        if any(m.get('id')=='fixture-code' for m in current.get('methods',[])):break
        if time.monotonic()>end:
            case['registrations']=http('GET','/api/plugin'+loc)[1]
            raise TimeoutError('integration readiness')
        time.sleep(.2)

    case['initial']=current
    case['events_before']=marker()
    session=http('POST','/api/session',{'title':'Logout '+case['phase'],'agent':'fixture-default','location':{'directory':str(project)}})[1]
    path='/api/session/'+session['id']
    case['operations']=[]
    def login(code):
        connect=integration+'/connect/oauth'
        started=http('POST',connect+loc,{'methodID':'fixture-code','label':'Test '+code})[1]
        poll=connect+'/'+started['attemptID']
        status=http('POST',poll+'/complete'+loc,{'code':code})[0]
        result=http('GET',poll+loc)[1]
        connections=read()['connections']
        case['operations'].append(dict(name='login',code=code,mode=started['mode'],complete=status,status=result['status'],connections=connections,events=marker()))
        ids[code]=next(c['id'] for c in connections if c['label']=='Test '+code)
    def remove(code):
        ident=ids[code]
        target='/api/credential/'+urllib.parse.quote(ident,safe='')
        row=dict(name='delete',id=ident,first=http('DELETE',target)[0],reads=[read()['connections'],read()['connections']])
        row['second']=http('DELETE',target)[0]
        row['connections']=read()['connections']
        row['events']=marker()
        case['operations'].append(row)
    def prompt():
        n=len(provider.requests)
        row=dict(name='prompt',input='LOGOUT_'+str(n+1),connections_before=read()['connections'],events_before=marker())
        case['operations'].append(row)
        row['admission']=http('POST',path+'/prompt',{'text':row['input']})[1]
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            if not http('GET','/api/session/active')[1] and len(provider.requests)>n:break
            time.sleep(.15)
        row['active']=http('GET','/api/session/active')[1]
        row['messages']=http('GET',path+'/message?order=asc&limit=100')[1]
        row['events']=marker()
        row['connections']=read()['connections']
        row['requests']=provider.requests[n:]
        assert row['active']=={} and len(row['requests'])==1 and row['messages'][-1].get('outcome')=='succeeded'
    if case['phase']=='A':
        login('valid')
        login('expired')
        prompt()
    if case['phase']=='B':
        prompt()
        remove('expired')
        prompt()
        remove('valid')
        prompt()
    if case['phase']=='C':
        prompt()
    case['service_alive_at_check']=process.poll() is None

def clean(raw):
    return not any(x in raw for x in (b'synthetic-access-',b'synthetic-refresh-'))

class ModelReceiver(LocalHandler):
    def do_POST(self):
        raw=self.rfile.read(int(self.headers['content-length']))
        body=json.loads(raw)
        model=body.get('model','unknown')
        auth=self.headers.get_all('Authorization',[])
        non_auth=[v for k,v in self.headers.items() if k.lower()!='authorization']
        text='RESULT_'+str(len(self.server.requests)+1)
        self.server.requests.append(dict(path=self.path,model=model,response=text,
            auth_count=len(auth),absent=not auth,matches={key:auth==['Bearer synthetic-access-'+key] for key in 'abc'},
            others_clean=clean(raw) and clean(json.dumps(non_auth).encode()) and clean(self.path.encode())))
        delta={'role':'assistant','content':text}
        fields={'id':'chatcmpl-refresh','object':'chat.completion.chunk','created':1,'model':model}
        usage={'prompt_tokens':8,'completion_tokens':4,'total_tokens':12}
        if not body.get('stream'):
            self.send_body(200,'application/json',json.dumps(dict(fields,object='chat.completion',choices=[{'index':0,'message':delta,'finish_reason':'stop'}],usage=usage)).encode())
            return
        chunks=[dict(fields,choices=[{'index':0,'delta':delta,'finish_reason':None}]),dict(fields,choices=[{'index':0,'delta':{},'finish_reason':'stop'}],usage=usage)]
        response=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode()
        self.send_body(200,'text/event-stream',response)

capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    data=json.dumps(capture,indent=2,ensure_ascii=False)+'\n'
    assert clean(data.encode())
    receipt.write_text(data)


ids={}
case={}
try:
    with tempfile.TemporaryDirectory(prefix='logout-232-') as tmp:
        owned=Path(tmp)
        project=owned/'source'
        project.mkdir()
        (project/'source.txt').write_text('preserve source\n')
        provider,thread=start_server(ModelReceiver)
        try:
            env=settings(owned,project,provider)
            capture.update(case)
            capture['workspace']=str(project)
            capture['storage']={k:env[k] for k in ('HOME','XDG_DATA_HOME','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME')}
            for phase in 'ABC':
                case={'phase':phase,'forced_kill':False}
                capture['profiles'].append(case)
                case['initial_files']=files(project)
                case['trusted_before']=hashlib.sha256((owned/'trusted.json').read_bytes()).hexdigest()
                password=secrets.token_hex(24)
                auth='Basic '+base64.b64encode(('opencode:'+password).encode()).decode()
                env.update(OPENCODE_PASSWORD=password)
                with tempfile.TemporaryFile()as logs:
                    proc=subprocess.Popen([binary,'serve','--hostname','127.0.0.1','--port','0'],env=env,cwd=project,stdin=subprocess.DEVNULL,stdout=logs,stderr=logs)
                    case['pid']=proc.pid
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
                        case['trusted_after']=hashlib.sha256((owned/'trusted.json').read_bytes()).hexdigest()
                        logfile=Path(env['XDG_DATA_HOME'])/'opencode/log/opencode.log'
                        case['application_log_clean']=logfile.exists() and clean(logfile.read_bytes())
                        case['logs_clean']=clean(os.pread(logs.fileno(),os.fstat(logs.fileno()).st_size,0))
                        case['fixture_unchanged']=all(hashlib.sha256((owned/'plugins'/Path(f).stem/'server.ts').read_bytes()).hexdigest()==sha for f,sha in capture['plugins'].items())
                        deadline=time.monotonic()+3
                        while time.monotonic()<deadline:
                            try:child,_=os.waitpid(-1,os.WNOHANG)
                            except ChildProcessError:break
                            if not child:time.sleep(.02)
                        case['remaining']=[p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name!=str(os.getpid()) and p.exists()]
                        save()
                assert case['reaped'] and not case['remaining'] and not case['forced_kill']
        finally:
            capture['provider_stopped']=stop_server(provider,thread)
            capture['traffic']=provider.requests
finally:
    capture['temporary_profile_removed']=not owned.exists()
    save()
for item in capture['profiles']:
    print(item['phase'],item['version'],item['exit_code'],item['remaining'],[(o['name'],len(o['connections']),o.get('first'),o.get('second')) for o in item['operations']])
print([(q['matches'],q['absent']) for q in capture['traffic']])
