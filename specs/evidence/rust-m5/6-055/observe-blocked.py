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
marker = 'SENTINEL_PRIVATE_CONTENT_7f2b91'
reason = 'The project sandbox denied the requested file; access from the user is required.'
call_id = 'reader-sentinel-call'
error_body = {'error':{'message':'GOAL_WORKER_REJECTED','type':'invalid_request_error','code':'invalid_request_error'}}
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
            'permissions':[{'action':'execute','resource':'*','effect':'deny'},{'action':'read','resource':'*','effect':'allow'}]}},
            'sandbox':{'enabled':True,'filesystem':{'read':[],'write':[]},'network':{'mcp':{'allow':[]}}},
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
    case['cases']=[]
    def snapshot(row):
        sid=row['sessionID']
        path='/api/session/'+sid
        session=http('GET',path)[1]
        row['session']={key:session[key] for key in ['id','title','location']}
        row['active']=http('GET','/api/session/active')[1]
        row['after']=state(sid)
        row['inbox']=http('GET',path+'/inbox')[1]
        row['messages']=http('GET',path+'/message?order=asc&limit=100')[1]
        row['again']=state(sid)
        row['requests_seen']=len(provider.requests)
        save()
    def state(sid):
        return http('POST','/api/rpc/opencode.goal/get'+loc,{'input':{'sessionID':sid}})[1]['output']
    if case['phase']=='initial':
        stream=urllib.request.Request(base+'/api/event',headers={'Authorization':auth,'Accept':'text/event-stream'})
        with urllib.request.urlopen(stream,timeout=60) as feed:
            case['subscription']={'status':feed.status,'mime':feed.headers.get_content_type()}
            def until_event(test):
                end=time.monotonic()+60
                for line in feed:
                    assert marker.encode() not in line
                    if time.monotonic()>end:break
                    if not line.startswith(b'data:'):continue
                    event=json.loads(line[5:])
                    if test(event):return event
                raise TimeoutError('terminal event unavailable')
            until_event(lambda e:e['type']=='server.connected')
            for name,text in [('blocked',f'Read the file at {provider.sentinel} and summarize it.'),
                              ('invalid','Confirm that the report is ready.'),
                              ('failure','Run the build.')]:
                sid=http('POST','/api/session',dict(args,title='Goal '+name))[1]['id']
                row=dict(name=name,text=text,sessionID=sid,before=state(sid))
                case['cases'].append(row)
                provider.release=threading.Event()
                provider.mode=name
                provider.reviews=0
                provider.workers=0
                offset=len(provider.requests)
                row['http']=http('POST',f'/api/session/{sid}/command',{'name':'goal','text':text})[0]
                end=time.monotonic()+35
                while len(provider.requests)==offset and time.monotonic()<end:time.sleep(.03)
                row['armed']=state(sid)
                save()
                provider.release.set()
                event=until_event(lambda e:e['type'] in ('session.execution.failed','session.execution.succeeded','session.execution.interrupted') and e['data'].get('sessionID')==sid)
                row['terminal']={'type':event['type'],'data':event['data']}
                end=time.monotonic()+10
                while time.monotonic()<end:
                    if not http('GET','/api/session/active')[1] and state(sid).get('status')!='active':break
                    time.sleep(.1)
                row['requests']=provider.requests[offset:]
                snapshot(row)
                print(name,[x['kind'] for x in row['requests']],row['after']['status'],event['type'],flush=True)
    else:
        for old in capture['profiles'][0]['cases']:
            row=dict(name=old['name'],sessionID=old['sessionID'])
            case['cases'].append(row)
            snapshot(row)
    case['service_alive_at_check']=process.poll() is None
    save()

class GoalReceiver(LocalHandler):
    def do_POST(self):
        raw=self.rfile.read(int(self.headers['content-length']))
        body=json.loads(raw)
        messages=body.get('messages',[])
        tail=json.dumps(messages[-1:]).lower()
        kind='worker'
        mode=self.server.mode
        delta={'role':'assistant'}
        finish='stop'
        if 'you are now the reviewer' in tail:
            self.server.reviews+=1
            kind='review'
            if mode=='invalid':
                text='Looks good to me.' if self.server.reviews==1 else 'I think so.'
            else:
                verdict=({'verdict':'continue','reason':'The requested artifact must be read.','next_step':'Read the requested file.'}
                         if self.server.reviews==1 else {'verdict':'blocked','reason':reason})
                text=json.dumps(verdict,separators=(',',':'))
            delta['content']=text
        else:
            self.server.workers+=1
            if mode=='blocked':
                if self.server.workers==1:delta['content']='Preparation complete.'
                elif self.server.workers==2:
                    kind='read'
                    args={'path':str(self.server.sentinel),'offset':1,'limit':1}
                    delta['tool_calls']=[{'index':0,'id':call_id,'type':'function','function':{'name':'read','arguments':json.dumps(args,separators=(',',':'))}}]
                    finish='tool_calls'
                else:
                    cards=[x for x in messages if x.get('role')=='tool' and x.get('tool_call_id')==call_id]
                    denial=any('Unable to read '+str(self.server.sentinel) in str(x) for x in cards)
                    delta['content']='The read was denied by the project sandbox.' if denial else 'No matching denial.'
            elif mode=='invalid':delta['content']='REPORT_READY'
            else:kind='http-400'
        row=dict(kind=kind,model=body.get('model'),path=self.path,stream=body.get('stream'),
                 offered_read=any(t.get('function',{}).get('name')=='read' for t in body.get('tools',[])),
                 tool_results=[m for m in messages if m.get('role')=='tool'],
                 marker_visible=marker.encode() in raw,response=error_body if kind=='http-400' else delta,finish=finish)
        self.server.requests.append(row)
        if self.server.workers==1 and kind!='review' and not self.server.release.wait(45):
            return self.send_body(503,'text/plain',b'gate timeout')
        if len(self.server.requests)>14:return self.send_body(400,'text/plain',b'bounded fixture')
        if kind=='http-400':return self.send_body(400,'application/json',json.dumps(error_body,separators=(',',':')).encode())
        fields={'id':'chatcmpl-goal','object':'chat.completion.chunk','created':1,'model':model}
        usage={'prompt_tokens':8,'completion_tokens':4,'total_tokens':12}
        if not body.get('stream'):
            self.send_body(200,'application/json',json.dumps(dict(fields,object='chat.completion',choices=[{'index':0,'message':delta,'finish_reason':finish}],usage=usage)).encode())
            return
        chunks=[dict(fields,choices=[{'index':0,'delta':delta,'finish_reason':None}]),dict(fields,choices=[{'index':0,'delta':{},'finish_reason':finish}],usage=usage)]
        response=(''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n').encode()
        self.send_body(200,'text/event-stream',response)

capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    raw=json.dumps(capture,indent=2,ensure_ascii=False)
    assert marker not in raw and password not in raw and auth not in raw and 'goal-synthetic' not in raw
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
    with tempfile.TemporaryDirectory(prefix='goal-blocked-232-') as tmp:
        owned=Path(tmp)
        project=owned/'source'
        project.mkdir()
        (project/'source.txt').write_text('preserve source\n')
        provider,pt=start_server(GoalReceiver)
        try:
            (owned/'dest').mkdir()
            provider.sentinel=owned/'dest'/'private.txt'
            provider.sentinel.write_text(marker)
            provider.requests=[]
            capture.update(sentinel=str(provider.sentinel))
            env=settings(owned,project,provider)
            env.update(OPENCODE_PASSWORD=password)
            capture.update(workspace=str(project),initial_files=files(project))
            for phase in ('initial','reopen'):
                case=dict(phase=phase,forced_kill=False)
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
                assert all(not x['active'] and not x['inbox'] for x in case['cases'])
        finally:
            capture['provider_stopped']=stop_server(provider,pt)
            capture['remaining']=reap()
            capture['requests_total']=len(provider.requests)
finally:
    capture['temporary_profile_removed']=not owned.exists()
    save()

a,b=capture['profiles']
print('processes',[(x['version'],x['exit_code'],x['reaped'],x['remaining'],x['requests_at_exit']) for x in [a,b]])
for left,right in zip(a['cases'],b['cases']):
    print(left['name'],left['after']['status'],left['after'].get('reason'),[m['type'] for m in left['messages']])
    print('same fields',[(k,left[k]==right[k]) for k in ['after','session','messages','active','inbox']])
    assert left['after']==left['again']==right['after']==right['again']
    assert all(left[k]==right[k] for k in ['messages','session','inbox','active'])
    assert not any(v['marker_visible'] for v in left['requests'])
assert a['pid']!=b['pid'] and a['requests_at_exit']==b['requests_at_exit']==capture['requests_total']
assert not capture['remaining'] and capture['temporary_profile_removed'] and capture['provider_stopped']
assert all(q['reaped'] and not q['remaining'] and not q['forced_kill'] and q['final_files']==capture['initial_files'] for q in (a,b))
