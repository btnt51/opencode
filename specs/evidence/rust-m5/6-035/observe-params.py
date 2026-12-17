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
receipt = artifact / 'reference.json'
model = 'policy-model'
call_id = 'call-mcp-policy-owned'
call_input = 'MCP_ALLOWED'
call_output = 'Echo: MCP_ALLOWED'
plugins_expected = {'opencode.config.policy', 'opencode.config.agent', 'opencode.config.provider', 'opencode.config.mcp'}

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
    config['commands']={'fixture-params':{'template':'PARAMETERS_ACCEPTED'}}
    skill=owned/'opencode_config_dir'/'skills'/'params-one'
    skill.mkdir(parents=True)
    (skill/'SKILL.md').write_text('---\nname: Param skill\ndescription: Param validation fixture\n---\nPARAM_SKILL_BODY\n')
    trusted=owned/'trusted.json'
    trusted.write_text(json.dumps(config))
    env.update(OPENCODE_CONFIG=str(trusted),OPENCODE_TEST_HOME=env['HOME'],GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1')
    (project/'opencode.json').write_text(json.dumps({} if allow else {'sandbox':{'enabled':True,'network':{'mcp':{'allow':['echo']}}}}))
    return env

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
        skills=http('GET','/api/skill'+loc)[1]
        if any(c['name']=='fixture-params'for c in commands) and any(t['id']=='params-one' for t in skills):break
        if time.monotonic()>end:raise TimeoutError('command and skill discovery')
        time.sleep(.2)
    case['command']=next(c for c in commands if c['name']=='fixture-params')
    case['skill']=next(t for t in skills if t['id']=='params-one')
    def session():return http('POST','/api/session',args)[1]['id']
    def snapshot(sid):
        return {'messages':http('GET',f'/api/session/{sid}/message?order=asc&limit=100')[1],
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
    valid={'command':{'name':'fixture-params','text':'one'},'skill':{'id':'params-one','resume':False}}
    sid=session()
    case['negative_session']=sid
    case['negative_baseline']=snapshot(sid)
    case['negative']=[]
    def reject(op,payload,ident):
        item=invoke(sid,op,payload,ident)
        case['negative'].append(item)
        if item['http']<300:
            time.sleep(.6)
            while http('GET','/api/session/active')[1]:time.sleep(.15)
        actual=snapshot(sid)
        item['unchanged']=actual==case['negative_baseline']
        if not item['unchanged']:item['after']=actual
    for op,body in valid.items():
        reject(op,None,'null')
        reject(op,[],'array')
        for field in (['name','text'] if op=='command' else ['id']):
            reject(op,{k:v for k,v in body.items() if k!=field},field+'_omitted')
            reject(op,{**body,field:None},field+'_null')
            reject(op,{**body,field:1},field+'_number')
        if op=='skill':
            reject(op,{**body,'resume':None},'resume_null')
            reject(op,{**body,'resume':'false'},'resume_string')
            reject(op,{**body,'id':''},'id_empty')
            continue
        reject(op,{**body,'name':''},'name_empty')
        reject(op,{**body,'delivery':None},'delivery_null')
        reject(op,{**body,'delivery':'invalid'},'delivery_unknown')
        for field,key in [('files','uri'),('agents','name'),('skills','id')]:
            for typ,value in [('null',None),('object',{}),('missing',[{}]),('number',[{key:1}]),('item-null',[None]),('mention',[{key:'none','mention':{'start':'x','end':1,'text':'t'}}])]:
                reject(op,{**body,field:value},field+'_'+typ)
        for typ,value in [('source',{'type':'uri'}),('name',True),('description',1)]:
            reject(op,{**body,'files':[{'uri':'data:text/plain;base64,QQ==',typ:value}]},'file_'+typ)
    time.sleep(.25)
    case['negative_after']=snapshot(sid)
    case['positive']=[]
    for op,payload,ident in [
        ('command',{'name':'fixture-params','text':''},'empty_text'),
        ('command',{'name':'fixture-params','text':'"alpha beta" tail','delivery':'steer','files':[],'agents':[],'skills':[]},'steer'),
        ('command',{**valid['command'],'delivery':'queue'},'queue'),
        ('skill',valid['skill'],'skill_deferred')]:
        current=session()
        before=snapshot(current)
        row=invoke(current,op,payload,ident)
        row.update(session=current,before=before)
        case['positive'].append(row)
        until=time.monotonic()+32
        while True:
            if not http('GET','/api/session/active')[1]:
                state=snapshot(current)
                if op=='skill' or row['http']!=204 or any(m.get('type')=='assistant' and m.get('time',{}).get('completed') for m in state['messages']):break
            if time.monotonic()>until:raise TimeoutError('session completion')
            time.sleep(.2)
        row.update(after=state)
    case['model_requests']=provider.requests
    case['service_alive_at_check']=process.poll() is None

class CatalogReceiver(LocalHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['content-length'])))
        self.server.requests.append({'model':body.get('model'),'user_content':[m['content'] for m in body.get('messages',[]) if m.get('role')=='user']})
        delta={'role':'assistant','content':'PARAMS_DONE'}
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
        with tempfile.TemporaryDirectory(prefix='params-232-') as tmp:
            owned=Path(tmp)
            project=owned/'project'
            project.mkdir()
            fixture=None
            provider,pt=start_server(CatalogReceiver)
            provider.arrived=threading.Event()
            try:
                env=settings(owned,project,provider,allow,fixture)
                case['workspace']=str(project)
                originals={p:p.read_bytes() for p in (project/'opencode.json',owned/'trusted.json',owned/'opencode_config_dir'/'skills'/'params-one'/'SKILL.md')}
                password=secrets.token_hex(24)
                auth='Basic '+base64.b64encode(('opencode:'+password).encode()).decode()
                env.update(OPENCODE_PASSWORD=password)
                with tempfile.TemporaryFile()as logs:
                    proc=subprocess.Popen([binary,'serve','--hostname','127.0.0.1','--port','0'],env=env,cwd=project,stdin=subprocess.DEVNULL,stdout=logs,stderr=logs)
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
            finally:
                case['provider_stopped']=stop_server(provider,pt)
    finally:
        case['temporary_profile_removed']=not owned.exists()
        save()
    print(len(case['negative']),[r['http'] for r in case['positive']],case['reaped'],case['temporary_profile_removed'])
