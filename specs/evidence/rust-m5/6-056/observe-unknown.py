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
    config={'model':'fixture-a/alias-a','default_agent':'fixture-default','compaction':{'auto':False},
            'agents':{'title':{'disabled':True},'fixture-default':{'mode':'primary','system':'Return plain text.','steps':4},
                      'fixture-override':{'mode':'primary','system':'Return plain text.','steps':4,'model':'fixture-b/alias-b'}},
            'providers':{'fixture-'+key:{'package':'@opencode/ai/providers/openai-compatible',
             'settings':{'apiKey':'public','baseURL':f'http://127.0.0.1:{server.server_port}/v1','transport':'http'},
             'models':{'alias-'+key:{'modelID':'wire-'+key,'capabilities':{'tools':False,'input':['text'],'output':['text']},
                      'limit':{'context':65536,'output':256}}}} for key,server in provider.items()}}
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
                result=json.loads(raw) if raw else {}
                case.setdefault('http',[]).append(dict(method=method,path=path,status=response.status,body=result))
                return response.status,result.get('data',result)
        except urllib.error.HTTPError as error:
            raw=error.read()
            result=json.loads(raw) if raw else {}
            case.setdefault('http',[]).append(dict(method=method,path=path,status=error.code,body=result))
            return error.code,result
    case['version']=http('GET','/api/info')[1]['version']
    assert case['version']=='2.3.2'
    loc='?'+urllib.parse.urlencode({'location[directory]':str(project)})
    end=time.monotonic()+45
    while True:
        agents=http('GET','/api/agent'+loc)[1]
        models=http('GET','/api/model'+loc)[1]
        if all(any(a.get('id')=='fixture-'+suffix for a in agents)for suffix in ['default','override']) and all(any(m.get('providerID')=='fixture-'+k and m.get('id')=='alias-'+k for m in models)for k in 'ab'):break
        if time.monotonic()>end:raise TimeoutError('configured model or agent missing')
        time.sleep(.2)
    case['default']=http('GET','/api/model/default'+loc)[1]
    case['cases']=[]
    def traffic():
        return {key:{'requests':len(server.requests),'accepts':server.accepts} for key,server in provider.items()}
    good={'providerID':'fixture-a','id':'alias-a'}
    wrong=[{'providerID':'fixture-missing-provider','id':'alias-a'},
           {'providerID':'fixture-a','id':'fixture-missing-model'}]
    def create(name,model):
        return http('POST','/api/session',{'title':name,'agent':'fixture-default','location':{'directory':str(project)},'model':model})
    def snapshot(sid):
        path='/api/session/'+sid
        return dict(session=http('GET',path)[1],messages=http('GET',path+'/message?order=asc&limit=100')[1],
                    inbox=http('GET',path+'/inbox')[1],active=http('GET','/api/session/active')[1],traffic=traffic())
    control=create('Control',good)[1]['id']
    case['control_before']=snapshot(control)
    case['direct']=[]
    def probe(method,path,body=None):
        step=dict(method=method,path=path,input=body,before=traffic())
        step['status'],step['response']=http(method,path,body)
        step['after']=traffic()
        case['direct'].append(step)
        save()
    probe('GET','/api/provider/fixture-missing-provider'+loc)
    probe('GET','/api/provider/fixture-a'+loc)
    for route in ('/api/experimental/generate/text','/api/experimental/generate'):
        for model in wrong:
            probe('POST',route,{'prompt':'UNKNOWN_SELECTION','model':model})
    case['control_after']=snapshot(control)
    probe('POST','/api/experimental/generate/text',{'prompt':'KNOWN_SELECTION','model':good})
    stream=urllib.request.Request(base+'/api/event',headers={'Authorization':auth,'Accept':'text/event-stream'})
    with urllib.request.urlopen(stream,timeout=60) as feed:
        def until_event(test):
            end=time.monotonic()+60
            for line in feed:
                if time.monotonic()>end:break
                if not line.startswith(b'data:'):continue
                event=json.loads(line[5:])
                if test(event):return event
            raise TimeoutError('terminal event unavailable')
        until_event(lambda e:e['type']=='server.connected')
        def execute(sid,text):
            step=dict(before=traffic(),text=text)
            step['status'],step['admission']=http('POST','/api/session/'+sid+'/prompt',dict(text=text,resume=True))
            if step['status']==200:
                event=until_event(lambda e:e['type'] in ('session.execution.failed','session.execution.succeeded','session.execution.interrupted') and e['data'].get('sessionID')==sid)
                step['terminal']={k:event[k] for k in ('type','data')}
                end=time.monotonic()+10
                while http('GET','/api/session/active')[1] and time.monotonic()<end:time.sleep(.1)
            step.update(snapshot(sid))
            return step
        for model in wrong:
            for mode in ('create','switch'):
                name=mode+'-'+model['id']
                row=dict(name=name,mode=mode,model=model,before=traffic())
                case['cases'].append(row)
                row['status'],row['created']=create(name,model if mode=='create' else good)
                save()
                if row['status']!=200:continue
                sid=row['created']['id']
                path='/api/session/'+sid
                if mode=='switch':
                    row['initial']=execute(sid,'FIRST_SELECTION')
                    row['switch']=http('POST',path+'/model',{'model':model})
                row['selected']=snapshot(sid)
                save()
                row['failure']=execute(sid,'UNKNOWN_SELECTION')
                save()
                row['reset']=http('POST',path+'/model',{'model':good})
                row['recovered']=execute(sid,'KNOWN_SELECTION')
                save()
    case['control_final']=snapshot(control)
    case['traffic']=traffic()
    case['requests']={key:p.requests for key,p in provider.items()}
    case['service_alive_at_check']=process.poll() is None

class ModelReceiver(LocalHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['content-length'])))
        model=body.get('model','unknown')
        text='RESULT_'+self.server.name.upper()+'_'+str(len(self.server.requests)+1)
        self.server.requests.append(dict(path=self.path,body=body,response=text))
        delta={'role':'assistant','content':text}
        fields={'id':'chatcmpl-selection','object':'chat.completion.chunk','created':1,'model':model}
        usage={'prompt_tokens':8,'completion_tokens':4,'total_tokens':12}
        if not body.get('stream'):
            self.send_body(200,'application/json',json.dumps(dict(fields,object='chat.completion',choices=[{'index':0,'message':delta,'finish_reason':'stop'}],usage=usage)).encode())
            return
        chunks=[dict(fields,choices=[{'index':0,'delta':delta,'finish_reason':None}]),dict(fields,choices=[{'index':0,'delta':{},'finish_reason':'stop'}],usage=usage)]
        response=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode()
        self.send_body(200,'text/event-stream',response)

capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    receipt.write_text(json.dumps(capture,indent=2,ensure_ascii=False)+'\n')

case={'forced_kill':False}
capture['profiles'].append(case)
try:
    with tempfile.TemporaryDirectory(prefix='unknown-232-') as tmp:
        owned=Path(tmp)
        project=owned/'source'
        dest=owned/'dest'
        project.mkdir()
        dest.mkdir()
        (project/'source.txt').write_text('preserve source\n')
        (dest/'target.txt').write_text('ordinary file\n')
        (dest/'keep.txt').write_text('preserve destination\n')
        servers={key:start_server(ModelReceiver)for key in 'ab'}
        provider={key:pair[0]for key,pair in servers.items()}
        for key,p in provider.items():p.name=key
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
                    case['missing_after_stop']=(dest/'missing').exists()
        finally:
            case['provider_stopped']={key:stop_server(*pair)for key,pair in servers.items()}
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
print([r['status'] for r in case['direct']],case['traffic'])
for item in case['cases']:
    print(item['name'],item['status'],item.get('switch'),item.get('failure',{}).get('terminal'))
