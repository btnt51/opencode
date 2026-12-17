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
    plugins=[(Path(__file__).with_name('refusal.ts'),'b4708be390b0e05e2bcff012855bcc4cf02364ad7776d313ae74e3d7fdda7d1f'),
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
    session=http('POST','/api/session',{'title':'Refusal','agent':'fixture-default','location':{'directory':str(project)}})[1]
    path='/api/session/'+session['id']

    connect=integration+'/connect/oauth'
    case['connect']=http('POST',connect+loc,{'methodID':'fixture-code','label':'Test expired'})[1]
    poll=connect+'/'+case['connect']['attemptID']
    case['complete']=http('POST',poll+'/complete'+loc,{'code':'expired'})[0]
    case['status']=http('GET',poll+loc)[1]
    case['cases']=[]
    stream=urllib.request.Request(base+'/api/event',headers={'Authorization':auth,'Accept':'text/event-stream'})
    with urllib.request.urlopen(stream,timeout=45) as feed:
        case['subscription']={'status':feed.status,'mime':feed.headers.get_content_type()}
        def event_until(predicate):
            due=time.monotonic()+45
            for line in feed:
                assert clean(line),'credential in public event'
                if time.monotonic()>due:break
                if not line.startswith(b'data:'):continue
                event=json.loads(line[5:])
                if predicate(event):return event
            raise TimeoutError('public event not received')
        case['connected']=event_until(lambda e:e['type']=='server.connected')
        for i,name in enumerate(['refused','retry','reuse']):
            row={'name':name,'requests_before':len(provider.requests),'accepts_before':provider.accepts}
            case['cases'].append(row)
            row['connections_before']=read()['connections']
            row['events_before']=marker()
            row['admission']=http('POST',path+'/prompt',{'text':'REFUSAL_'+str(i+1)})[1]
            row['terminal']=event_until(lambda e:e['type'] in ('session.execution.failed','session.execution.succeeded','session.execution.interrupted') and e['data'].get('sessionID')==session['id'])
            deadline=time.monotonic()+10
            while time.monotonic()<deadline:
                if not http('GET','/api/session/active')[1]:break
                time.sleep(.1)
            row['active']=http('GET','/api/session/active')[1]
            row['messages']=http('GET',path+'/message?order=asc&limit=100')[1]
            row['inbox']=http('GET',path+'/inbox')[1]
            row['events_after']=marker()
            row['connections_after']=read()['connections']
            row['requests']=provider.requests[row['requests_before']:]
            row['accepts_after']=provider.accepts
            if row['active']:break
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
            auth_count=len(auth),matches={key:auth==['Bearer synthetic-access-'+key] for key in 'ab'},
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

case={'forced_kill':False}
capture['profiles'].append(case)
try:
    with tempfile.TemporaryDirectory(prefix='refusal-232-') as tmp:
        owned=Path(tmp)
        project=owned/'source'
        dest=owned/'dest'
        project.mkdir()
        dest.mkdir()
        (project/'source.txt').write_text('preserve source\n')
        (dest/'target.txt').write_text('ordinary file\n')
        (dest/'keep.txt').write_text('preserve destination\n')

        provider,thread=start_server(ModelReceiver)
        try:
            env=settings(owned,project,provider)
            case['workspace']=str(project)
            case['initial_files']=files(project)
            case['trusted_before']=hashlib.sha256((owned/'trusted.json').read_bytes()).hexdigest()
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
                    case['trusted_after']=hashlib.sha256((owned/'trusted.json').read_bytes()).hexdigest()
                    logfile=Path(env['XDG_DATA_HOME'])/'opencode/log/opencode.log'
                    case['application_log_clean']=logfile.exists() and clean(logfile.read_bytes())
                    if logfile.exists():
                        case['diagnostics']=[line[:300]for line in logfile.read_text().splitlines() if re.search('level=(WARN|ERROR)',line) and clean(line.encode()) and not re.search('password|secret|authorization|token|Bearer|Basic',line,re.I)][:8]
                    case['logs_clean']=clean(os.pread(logs.fileno(),os.fstat(logs.fileno()).st_size,0))
                    case['fixture_unchanged']=all(hashlib.sha256((owned/'plugins'/Path(f).stem/'server.ts').read_bytes()).hexdigest()==sha for f,sha in case['plugins'].items())
        finally:
            case['provider_stopped']=stop_server(provider,thread)
            case['traffic']=provider.requests
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                try:child,_=os.waitpid(-1,os.WNOHANG)
                except ChildProcessError:break
                if not child:time.sleep(.02)
            case['remaining']=[p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name!=str(os.getpid()) and p.exists()]
finally:
    case['temporary_profile_removed']=not owned.exists()
    save()
print(case['version'],case['remaining'],case['exit_code'])
print(case['traffic'],case['logs_clean'])
for row in case['cases']:
    print(row['name'],row['events_after'],row['terminal']['type'],row['terminal']['data'].get('error'),[m['type'] for m in row['messages']])
