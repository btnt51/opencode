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
import socket,tarfile
binding=json.load(open('specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json'))
binary=Path(binding['binary']['path']).resolve()
with binary.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
assert actual==binding['binary']['sha256']=='8dc3e064962c7c5cedfcbd2c80a550c6c5523fd692f2383a51fb41f1e8d5452f'
assert not json.loads(subprocess.check_output(['ip','-j','route','show','default']))
assert ['lo']==[dev['ifname']for dev in json.loads(subprocess.check_output(['ip','-j','address','show']))]

def settings(owned,project,provider,allow,fixture):
    keys=('HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME',
          'XDG_RUNTIME_DIR','TMPDIR','OPENCODE_CONFIG_DIR')
    env={key:str(owned/key.lower()) for key in keys}
    for path in env.values():
        Path(path).mkdir(mode=0o700)
    env.update(PATH='/usr/local/bin:/usr/bin:/bin',SHELL='/bin/bash',LANG='C.UTF-8',LC_ALL='C.UTF-8',
               OPENCODE_DISABLE_MODELS_FETCH='1',OPENCODE_DISABLE_AUTOUPDATE='1',NO_COLOR='1')
    config={'mcp':{'servers':{'echo':{'type':'remote','url':provider.origin+'/mcp','protocol':'legacy','codemode':False,
        'oauth':{'client_id':'MCPAUTH_CLIENT','auth_server_metadata_url':provider.origin+'/metadata'}}}},
        'sandbox':{'enabled':True,'network':{'tools':'none','mcp':{'allow':['echo']}}}}
    config.update({
        "model":"native/policy-model","default_agent":"native","compaction":{"auto":False},
        "agents":{"title":{"disabled":True},"native":{"mode":"primary","model":"native/policy-model",
            "system":"Return plain text.","steps":4,
            "permissions":[{"action":"execute","resource":"*","effect":"deny"},{"action":"echo_echo","resource":"*","effect":"allow"}]}},
        "providers":{"native":{"package":"@opencode/ai/providers/openai-compatible",
            "settings":{"apiKey":"test-model-only","baseURL":provider.origin+"/v1","transport":"http"},
            "models":{"policy-model":{"capabilities":{"tools":True,"input":["text"],"output":["text"]},"limit":{"context":65536,"output":256}}}}}})
    case["config"]=config
    trusted=owned/'trusted.json'
    trusted.write_text(json.dumps(config))
    env.update(OPENCODE_CONFIG=str(trusted),MCP_CATALOG_PRIVATE='synthetic-inheritance-probe',OPENCODE_TEST_HOME=env['HOME'],GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1')
    (project/'opencode.json').write_text(json.dumps({} if allow else {'sandbox':{'enabled':True,'network':{'mcp':{'allow':['echo']}}}}))
    return env

# Reuse M0 fixture, replacing its always-401 resource with a real protected MCP.
with tarfile.open('specs/evidence/rust-m0r1-mcp-auth/public-observations.tar.gz') as archive:
    source=archive.extractfile('m0r1-mcp-auth-v104-r1/executed-fixture-source.py').read()
    fixture_hash=hashlib.sha256(source).hexdigest()
    assert fixture_hash=='48d44710a132fefe99e0e2db342d5358a854d4ae0a7000d608d0e4ddb32b5487'
source=source.decode().replace('MCPAUTH_REJECTED','MCPAUTH_REFUSED').replace('grant_ok = fields.get', 'fixture.verifier=verifier; grant_ok = fields.get')
source=source.replace('"token_type": "Bearer"', '"token_type": "Bearer", "refresh_token": fixture.refresh').replace('"SYNTHETIC_ACCESS"','fixture.access')
a=source.index('                    self._record(401,')
b=source.index('                if parsed.path == "/token":',a)
source=source[:a]+'''                    kind=request.get("method")
                    actual=self.headers.get_all("Authorization",[])
                    bearer=actual==["Bearer "+fixture.access]
                    wire=self.headers.get("Mcp-Session-Id")
                    session=fixture.ids.get(wire, "absent" if wire is None else "unknown")
                    common=dict(rpc=kind,session=session,bearer=bearer,phase=fixture.phase,id=request.get("id"))
                    if kind=="tools/call":
                        common.update(name=request["params"]["name"],arguments=request["params"]["arguments"],meta=request["params"].get("_meta"))
                    if not bearer:
                        self._record(401,absent=not actual,**common)
                        self._send(401,b"",{"WWW-Authenticate": 'Bearer realm="echo"'})
                        return
                    if kind=="initialize":
                        fixture.current=fixture.secrets.token_hex(16)
                        fixture.ids[fixture.current]="S"+str(len(fixture.ids)+1)
                        common["issued"]=fixture.ids[fixture.current]
                    elif not wire or wire!=fixture.current:
                        self._record(404,executed=False,**common)
                        self._send(404,b"Session not found",{"Content-Type":"text/plain"})
                        return
                    if kind=="notifications/initialized":
                        self._record(202,**common)
                        self._send(202)
                        return
                    if kind=="initialize":
                        result={"protocolVersion":request["params"]["protocolVersion"],"capabilities":{"tools":{}},"serverInfo":{"name":"echo","version":"1.0.0"}}
                    elif kind=="tools/list":
                        result={"tools":[{"name":"echo","description":"Echo","inputSchema":{"type":"object","properties":{"message":{"type":"string"}},"required":["message"]}}]}
                    elif kind=="tools/call":
                        message=common["arguments"]["message"]
                        fixture.executions.append(message)
                        common["executed"]=True
                        result={"content":[{"type":"text","text":"Echo: "+message}]}
                    else:
                        self._record(400,**common)
                        self._send(400)
                        return
                    self._record(200,**common)
                    self._send(200,json.dumps({"jsonrpc":"2.0","id":request["id"],"result":result}).encode(),{"Content-Type":"application/json","Mcp-Session-Id":fixture.current})
                    return
''' + source[b:]
source=source.replace('            def do_POST(self)', '''            def do_DELETE(self):
                wire=self.headers.get("Mcp-Session-Id")
                code=200 if wire and wire==fixture.current else 404
                self._record(code,bearer=self.headers.get_all("Authorization",[])==["Bearer "+fixture.access],session=fixture.ids.get(wire,"unknown"),phase=fixture.phase)
                if code==200:fixture.current=None
                self._send(code)

            def do_POST(self)''')
source=source.replace('                if parsed.path == "/mcp":','''                if parsed.path == "/v1/chat/completions":
                    fixture.model(self,raw)
                    return
                if parsed.path == "/mcp":''')
env_fixture={}
exec(compile(source,'<pinned-controlled-fixture>','exec'),env_fixture)
def model(handler,raw):
    body=json.loads(raw)
    marker=provider.phase
    tool_id="call-"+marker.lower().replace("_","-")
    messages=body["messages"]
    payload=dict(phase=marker,model=body["model"],stream=body.get("stream"),tools=[t["function"]["name"] for t in body.get("tools",[])],
                 tool_results=[m for m in messages if m["role"]=="tool"],assistant_calls=[m["tool_calls"] for m in messages if m.get("tool_calls")],
                 clean=all(x.encode() not in raw for x in hidden()))
    provider.models.append(payload)
    if len(provider.models)>9 or marker=="login":return handler._send(400,b"unexpected model request")
    emit=not payload["tool_results"] and not payload["assistant_calls"]
    delta={"role":"assistant"}
    if emit:
        delta["tool_calls"]=[{"index":0,"id":tool_id,"type":"function","function":{"name":"echo_echo","arguments":json.dumps({"message":marker})}}]
    else:delta["content"]="FINISHED_"+marker
    fields=dict(id="chatcmpl-fixture",object="chat.completion.chunk",created=1,model=body["model"])
    reason="tool_calls" if emit else "stop"
    usage={"prompt_tokens":8,"completion_tokens":4,"total_tokens":12}
    if not body.get("stream"):
        return handler._send(200,json.dumps(dict(fields,object="chat.completion",choices=[dict(index=0,message=delta,finish_reason=reason)],usage=usage)).encode(),{"Content-Type":"application/json"})
    chunks=[dict(fields,choices=[dict(index=0,delta=delta,finish_reason=None)]),dict(fields,choices=[dict(index=0,delta={},finish_reason=reason)],usage=usage)]
    data=("".join("data: "+json.dumps(x)+"\n\n" for x in chunks)+"data: [DONE]\n\n").encode()
    return handler._send(200,data,{"Content-Type":"text/event-stream"})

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
                provider.responses.append(raw)
                result=json.loads(raw) if raw else {}
                return response.status,result.get('data',result)
        except urllib.error.HTTPError as error:
            raise RuntimeError([method,path.split('?')[0],error.code])from None
    case['version']=http('GET','/api/info')[1]['version']
    assert case['version']=='2.3.2'
    loc='?'+urllib.parse.urlencode({'location[directory]':str(project)})
    def wait(read,check):
        end=time.monotonic()+35
        while True:
            result=read()
            if check(result):return result
            if time.monotonic()>end:raise TimeoutError('public state')
            time.sleep(.25)
    def mcp():
        data=http('GET','/api/mcp'+loc)[1]
        case['last_mcp']=data
        return data
    def integration():
        return [i for i in http('GET','/api/integration'+loc)[1] if i['name']=='echo' and i.get('metadata',{}).get('source')=='mcp']
    row=wait(integration,lambda res:len(res)==1)[0]
    case['before']=row
    case['initial_mcp']=wait(mcp,lambda res:res and res[0]['status']['status'] not in ('connecting','pending'))
    path='/api/integration/'+row['id']
    assert http('GET',path+loc)[1]==row
    method=next(m for m in row['methods'] if m['type']=='oauth')
    oauth=path+'/connect/oauth'
    from http.client import IncompleteRead
    stream=urllib.request.urlopen(urllib.request.Request(base+'/api/event'+loc,headers={'Accept':'text/event-stream','Authorization':auth}),timeout=75)
    assert stream.status==200 and stream.headers.get_content_type()=='text/event-stream'
    def collect():
        try:
            while True:
                data=stream.read1(65536)
                if not data:break
                provider.events.extend(data)
        except IncompleteRead as exc:
            provider.events.extend(exc.partial)
        except ConnectionResetError:
            case['event_peer_reset']=True
        finally:
            stream.close()
    provider.reader=threading.Thread(target=collect,daemon=True)
    provider.reader.start()
    provider.events_ready=wait(lambda:bool(provider.events),bool)
    case['attempts']=[]
    attempts=[]
    for mode in (['accept','reject'] if case['name']=='active' else ['reject']):
        provider.mode=mode
        provider.phase=mode
        label='MCP auth fixture' if mode=='accept' else 'Refused account'
        step=dict(mode=mode,request_start=len(provider.transcript()),before=http('GET',path+loc)[1],servers_before=mcp())
        case['attempts'].append(step)
        status,attempt=http('POST',oauth+loc,{'methodID':method['id'],'label':label})
        step['start']={'status':status,**{k:v for k,v in attempt.items() if k not in ['url','attemptID']},'has_id':bool(attempt['attemptID'])}
        check_path=oauth+'/'+attempt['attemptID']+loc
        step['new_attempt']=check_path not in attempts
        attempts.append(check_path)
        step['waiting']=http('GET',check_path)[1]
        url=attempt['url']
        assert url.startswith(provider.origin+'/authorize?')
        fields=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        redirect=urllib.parse.urlsplit(fields['redirect_uri'][0])
        assert redirect.scheme=='http' and redirect.hostname=='127.0.0.1' and redirect.path=='/callback' and redirect.port and not redirect.query
        step['authorization']={'names':sorted(fields),'redirect_path':redirect.path,'resource':fields.get('resource')==[provider.origin+'/mcp'],'state_present':bool(fields['state'][0]),'fresh_state':fields['state'][0] not in provider.states}
        provider.states.append(fields['state'][0])
        provider.challenges.append(fields['code_challenge'][0])
        try:response=urllib.request.urlopen(url,timeout=20)
        except urllib.error.HTTPError as error:response=error
        with response:
            landing=urllib.parse.urlsplit(response.geturl())
            assert (landing.netloc,landing.path)==(redirect.netloc,redirect.path)
            params=urllib.parse.parse_qs(landing.query)
            html=response.read()
            step['landing']={'status':response.status,'type':response.headers.get_content_type(),'same_state':params['state']==fields['state'],'error':params.get('error'),'description':params.get('error_description'),'has_code':'code' in params,'description_in_html':b'MCPAUTH_REFUSED' in html,'redacted':all(x.encode() not in html for x in hidden()+provider.states+provider.challenges)}
        step['result']=wait(lambda:http('GET',check_path)[1],lambda v:v['status']!='pending')
        def closed():
            with socket.socket() as sock:
                sock.settimeout(1)
                return sock.connect_ex(('127.0.0.1',redirect.port))==111
        step['callback_closed']=wait(closed,bool)
        if mode=='accept':
            wait(provider.transcript,lambda res:any(r.get('rpc')=='tools/list'and r.get('bearer') for r in res))
            wait(mcp,lambda x:x[0]['status']['status']=='connected')
        step['after']=http('GET',path+loc)[1]
        step['updated_list']=integration()
        step['servers_after']=mcp()
        step['again']=http('GET',check_path)[1]
        step['request_end']=len(provider.transcript())
        if len(attempts)>1:
            try:step['previous']=http('GET',attempts[0])[1]
            except RuntimeError as err:step['previous_http']=err.args[0][-1]
    case["calls"]=[]
    for marker in (['MCP_RETAINED'] if case['name']=='active' else []):
        provider.phase=marker
        action={"message":marker,"start":len(provider.transcript()),"start_model":len(provider.models)}
        case["calls"].append(action)
        session=http("POST","/api/session",{"title":marker,"agent":"native","location":{"directory":str(project)}})[1]
        sid=session["id"]
        path_session="/api/session/"+sid
        action["sid"]=sid
        action["post"]=http("POST",path_session+"/prompt",{"text":"Check "+marker})[0]
        end=time.monotonic()+35
        while time.monotonic()<end:
            active=http("GET","/api/session/active")[1]
            if sid not in active and len(provider.models)>=action["start_model"]+2:break
            time.sleep(.15)
        action["active"]=active
        action["history"]=http("GET",path_session+"/message?order=asc&limit=100")[1]
        action["servers"]=mcp()
        action["integrations"]=integration()
        action["detail"]=http("GET",path+loc)[1]
        action["end"]=len(provider.transcript())
        action["end_model"]=len(provider.models)
        print(marker,action["post"],action["end_model"],len(action["history"]),provider.executions,flush=True)
        if sid in active or action["end_model"]<action["start_model"]+2:raise TimeoutError("public completion")
    case["at_close"]=len(provider.transcript())
    provider.phase="close"
    case['api_redacted']=all(x.encode() not in b''.join(provider.responses) for x in hidden())
    case['redacted']=all(x not in json.dumps(case) for x in hidden()+provider.states+provider.challenges)

def hidden():
    return [s for s in [provider.access,provider.refresh,provider._code,provider.verifier,password,auth]+list(provider.ids.keys()) if s]
capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    receipt.write_text(json.dumps(capture,indent=2,ensure_ascii=False)+'\n')

for name in ['empty','active']:
    allow=True
    case={'name':name,'trusted_allow':['echo'],'fixture_sha256':fixture_hash,'forced_kill':False}
    capture['profiles'].append(case)
    try:
        with tempfile.TemporaryDirectory(prefix='mcp-refusal-232-') as tmp:
            owned=Path(tmp)
            project=owned/'project'
            project.mkdir()
            fixture=None
            provider=env_fixture["start"]("accept")
            provider.access=secrets.token_urlsafe(34)
            provider.refresh=secrets.token_urlsafe(34)
            provider.verifier=None
            provider.states=[]
            provider.challenges=[]
            provider.events=bytearray()
            provider.reader=None
            provider.responses=[]
            provider.current=None
            provider.secrets=secrets
            provider.ids={}
            provider.executions=[]
            provider.models=[]
            provider.phase="login"
            provider.model=model
            try:
                env=settings(owned,project,provider,allow,fixture)
                case['workspace']=str(project)
                originals={p:p.read_bytes() for p in (project/'opencode.json',owned/'trusted.json')}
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
                        logs.seek(0)
                        raw=logs.read()
                        case["streams_redacted"]=all(v.encode() not in raw for v in hidden())
                        if provider.reader:
                            provider.reader.join(5)
                            case['sse']={'bytes':len(provider.events),'closed':not provider.reader.is_alive(),'redacted':all(v.encode() not in provider.events for v in hidden()+provider.states+provider.challenges)}
                        case['files_unchanged']=all(p.read_bytes()==v for p,v in originals.items())
            finally:
                provider.stop()
                case.update(provider_stopped=provider._stopped,requests=provider.transcript(),models=provider.models,executions=provider.executions)
                end=time.monotonic()+3
                while time.monotonic()<end:
                    try:pid,_=os.waitpid(-1,os.WNOHANG)
                    except ChildProcessError:break
                    if not pid:time.sleep(.02)
                case["remaining"]=[p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name!=str(os.getpid()) and p.exists()]
    finally:
        case['temporary_profile_removed']=not owned.exists()
        assert all(key not in json.dumps(case) for key in hidden()+provider.states+provider.challenges)
        save()
    print(name,case["reaped"],[(step["mode"],step["landing"]["status"],step["result"]["status"])for step in case["attempts"]],flush=True)
