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
    trusted=owned/'trusted.json'
    trusted.write_text(json.dumps(config))
    env.update(OPENCODE_CONFIG=str(trusted),MCP_CATALOG_PRIVATE='synthetic-inheritance-probe',OPENCODE_TEST_HOME=env['HOME'],GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1')
    (project/'opencode.json').write_text(json.dumps({} if allow else {'sandbox':{'enabled':True,'network':{'mcp':{'allow':['echo']}}}}))
    return env

# Reuse 6-034 OAuth and M0 setup. The only accepted bearer depends on the controlled phase.
with tarfile.open('specs/evidence/rust-m0r1-mcp-auth/public-observations.tar.gz') as archive:
    source=archive.extractfile('m0r1-mcp-auth-v104-r1/executed-fixture-source.py').read()
    fixture_hash=hashlib.sha256(source).hexdigest()
    assert fixture_hash=='48d44710a132fefe99e0e2db342d5358a854d4ae0a7000d608d0e4ddb32b5487'
source=source.decode().replace('"SYNTHETIC_ACCESS"', 'fixture.access, "refresh_token": fixture.r1')
source=source.replace('"grant_types_supported": ["authorization_code"]','"grant_types_supported": ["authorization_code","refresh_token"]')
a=source.index('                    self._record(401,')
b=source.index('                if parsed.path == "/token":',a)
source=source[:a]+'''                    kind=request.get("method")
                    actual=self.headers.get_all("Authorization",[])
                    bearer=fixture.bearer(actual)
                    common=dict(phase=fixture.phase, bearer=bearer, session=self.headers.get("Mcp-Session-Id")=="owned-echo-session")
                    if bearer != ("A" if fixture.phase == "login" else "B" if fixture.phase in ("rotate","restored","remove","repeat","final") else "none-accepted"):
                        self._record(401,rpc=kind,**common)
                        self._send(401,b"",{"WWW-Authenticate": 'Bearer realm="echo"'})
                        return
                    if kind=="notifications/initialized":
                        self._record(202,rpc=kind,**common)
                        self._send(202)
                        return
                    if kind=="initialize":
                        result={"protocolVersion":request["params"]["protocolVersion"],"capabilities":{"tools":{}},"serverInfo":{"name":"echo","version":"1.0.0"}}
                    elif kind=="tools/list":
                        result={"tools":[{"name":"echo","description":"Echo","inputSchema":{"type":"object","properties":{"message":{"type":"string"}}}}]}
                    else:
                        self._record(400,rpc=kind,**common)
                        self._send(400)
                        return
                    self._record(200,rpc=kind,**common)
                    self._send(200,json.dumps({"jsonrpc":"2.0","id":request["id"],"result":result}).encode(),{"Content-Type":"application/json","Mcp-Session-Id":"owned-echo-session"})
                    return
''' + source[b:]
source=source.replace('            def do_POST(self)', '''            def do_DELETE(self):
                self._record(200,bearer=fixture.bearer(self.headers.get_all("Authorization",[])),phase=fixture.phase,session=self.headers.get("Mcp-Session-Id")=="owned-echo-session")
                self._send(200)

            def do_POST(self)''')
source=source.replace('                if parsed.path == "/token":', '''                if parsed.path == "/token" and fields.get("grant_type") == ["refresh_token"]:
                    grant = fields.get("refresh_token")
                    token = "R1" if grant == [fixture.r1] else "R2" if grant == [fixture.r2] else "other"
                    valid = token == ("R2" if fixture.phase == "rejected" else "R1")
                    client = fields.get("client_id") == ["MCPAUTH_CLIENT"]
                    resource = fields.get("resource") == [fixture.origin+"/mcp"]
                    auth = bool(self.headers.get_all("Authorization",[]))
                    status = 400 if not (valid and client and resource) or fixture.phase=="rejected" else 503 if fixture.phase=="unavailable" else 200
                    self._record(status,phase=fixture.phase,grant="refresh_token",keys=sorted(fields),client=client,resource=resource,token=token,auth=auth)
                    reply = {"access_token":fixture.next_access,"refresh_token":fixture.r2,"token_type":"Bearer"} if status==200 else {"error":"invalid_grant" if status==400 else "temporarily_unavailable","error_description":fixture.detail}
                    self._send(status,json.dumps(reply).encode(),{"Content-Type":"application/json"})
                    return
                if parsed.path == "/token":''')
env_fixture={}
exec(compile(source,'<pinned-controlled-fixture>','exec'),env_fixture)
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
                if not path.startswith("/api/integration/") or "/connect/oauth?" not in path:
                    assert not any(key.encode() in raw for key in provider.private), "secret in public response"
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
    if variant!="A":
        def snapshot():
            details=http("GET",path+loc)[1]
            return dict(integration=details,listed=integration(),servers=mcp())
        case["restored"]=snapshot()
        if variant=="B":
            credentials=row["connections"]
            assert len(credentials)==1 and credentials==capture["profiles"][0]["after"]["connections"]
            wait(provider.transcript,lambda rows:any(x.get("rpc")=="tools/list" and x.get("bearer")=="B" for x in rows[case["offset"]:]))
            credential="/api/credential/"+credentials[0]["id"]
            case["logout"]=[]
            for phase in ["remove","repeat"]:
                provider.phase=phase
                item={"phase":phase,"offset":len(provider.transcript())}
                case["logout"].append(item)
                item["status"],item["response"]=http("DELETE",credential)
                item["immediate"]=snapshot()
                wait(lambda:http("GET",path+loc)[1],lambda value:not value["connections"])
                wait(mcp,lambda rows:len(rows)==1 and rows[0]["status"]["status"]=="needs_auth")
                item["settled"]=snapshot()
                time.sleep(.35)
                item["again"]=snapshot()
                item["end"]=len(provider.transcript())
        else:
            wait(mcp,lambda rows:len(rows)==1 and rows[0]["status"]["status"]=="needs_auth")
            case["after_restart"]=snapshot()
        case["redacted"]=all(secret not in json.dumps(case) for secret in provider.private+[auth])
        assert case["redacted"]
        return
    method=next(m for m in row['methods'] if m['type']=='oauth')
    oauth=path+'/connect/oauth'
    status,attempt=http('POST',oauth+loc,{'methodID':method['id'],'label':'MCP auth fixture'})
    case['start']={'status':status,**{k:v for k,v in attempt.items() if k not in ['url','attemptID']},'has_id':bool(attempt['attemptID'])}
    check_path=oauth+'/'+attempt['attemptID']+loc
    case['waiting']=http('GET',check_path)[1]
    url=attempt['url']
    assert url.startswith(provider.origin+'/authorize?')
    fields=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    redirect=urllib.parse.urlsplit(fields['redirect_uri'][0])
    assert redirect.scheme=='http' and redirect.hostname=='127.0.0.1' and redirect.path=='/callback' and redirect.port and not redirect.query
    case['authorization']={'names':sorted(fields),'redirect_path':redirect.path,'resource':fields.get('resource')==[provider.origin+'/mcp'],'state_present':bool(fields['state'][0])}
    with urllib.request.urlopen(url,timeout=20)as response:
        landing=urllib.parse.urlsplit(response.geturl())
        assert (landing.netloc,landing.path)==(redirect.netloc,redirect.path)
        case['landing']={'status':response.status,'type':response.headers.get_content_type(),'same_state':urllib.parse.parse_qs(landing.query)['state']==fields['state']}
        html=response.read()
        assert not any(key.encode() in html for key in provider.private)
    case['result']=wait(lambda:http('GET',check_path)[1],lambda v:v['status']!='pending')
    case['after']=http('GET',path+loc)[1]
    case['updated_list']=integration()
    case['connected']=wait(mcp,lambda res:res and res[0]['status']['status']=='connected')
    wait(provider.transcript,lambda res:any(r.get('rpc')=='tools/list'and r.get('bearer') for r in res))
    def closed():
        with socket.socket() as sock:
            sock.settimeout(1)
            return sock.connect_ex(('127.0.0.1',redirect.port))==111
    case['callback_closed']=wait(closed,bool)
    case["operations"]=[]
    def action(operation,phase):
        provider.phase=phase
        events=len(provider.transcript())
        step={"operation":operation,"phase":phase,"offset":events}
        case["operations"].append(step)
        route="/api/experimental/mcp/echo/"+operation+loc
        step["http"],step["body"]=http("POST",route,timeout=45)
        def done(rows):
            if not rows or rows[0]["status"]["status"] in ["pending","connecting"]:return False
            if operation=="disconnect":return rows[0]["status"]["status"]!="connected"
            if rows[0]["status"]["status"]=="disabled":return False
            return any(x.get("grant")=="refresh_token" for x in provider.transcript()[events:])
        step["servers"]=wait(mcp,done)
        if phase=="rejected":
            wait(lambda:http("GET",path+loc)[1],lambda value:not value["connections"])
        if operation=="connect" and step["servers"][0]["status"]["status"]=="connected":
            wait(provider.transcript,lambda rows:any(x.get("rpc")=="tools/list" and x.get("bearer")=="B" for x in rows[events:]))
        time.sleep(.35)
        step["servers_after"]=mcp()
        step["detail"]=http("GET",path+loc)[1]
        step["listed"]=integration()
        step["login"]=http("GET",check_path)[1]
        step["stop"]=len(provider.transcript())
        assert step["listed"]==[step["detail"]]
        print(variant,phase,operation,step["http"],step["servers_after"][0]["status"]["status"],len(step["detail"]["connections"]),flush=True)
    action("disconnect","detach-a")
    action("connect","rotate")
    case["callback_still_closed"]=closed()
    case["redacted"]=all(secret not in json.dumps(case) for secret in provider.private+[fields["state"][0],fields["code_challenge"][0],auth])
    assert case["redacted"]

capture={'source_revision':binding['sourceRevision'],'binary_sha256':actual,'platform':binding['platform'],'network':'loopback','net':os.readlink('/proc/self/ns/net'),'observer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'profiles':[]}
def save():
    receipt.write_text(json.dumps(capture,indent=2,ensure_ascii=False)+'\n')


try:
    with tempfile.TemporaryDirectory(prefix="mcp-logout-232-") as tmp:
        owned=Path(tmp)
        project=owned/"project"
        project.mkdir()
        provider=env_fixture["start"]("accept")
        provider.access,provider.next_access,provider.r1,provider.r2,provider.detail=[secrets.token_urlsafe(34) for _ in range(5)]
        provider.private=[provider.access,provider.next_access,provider.r1,provider.r2,provider.detail,provider._code]
        provider.bearer=lambda actual:"A" if actual==["Bearer "+provider.access] else "B" if actual==["Bearer "+provider.next_access] else "absent" if not actual else "other"
        try:
            env=settings(owned,project,provider,True,None)
            originals={p:p.read_bytes() for p in (project/"opencode.json",owned/"trusted.json")}
            capture["config"]=json.loads(originals[owned/"trusted.json"])
            capture["fixture_sha256"]=fixture_hash
            for variant,phase in [("A","login"),("B","restored"),("C","final")]:
                provider.phase=phase
                case={"variant":variant,"offset":len(provider.transcript()),"forced_kill":False}
                capture["profiles"].append(case)
                password=secrets.token_hex(24)
                auth="Basic "+base64.b64encode(("opencode:"+password).encode()).decode()
                env.update(OPENCODE_PASSWORD=password)
                with tempfile.TemporaryFile() as logs:
                    proc=subprocess.Popen([binary,"serve","--hostname","127.0.0.1","--port","0"],env=env,cwd=project,stdin=subprocess.DEVNULL,stdout=logs,stderr=logs)
                    case["pid"]=proc.pid
                    try:
                        operate(proc,logs,project,auth,provider,None,case)
                    finally:
                        case["stop_offset"]=len(provider.transcript())
                        if proc.poll() is None:proc.send_signal(signal.SIGINT)
                        try:proc.wait(15)
                        except subprocess.TimeoutExpired:
                            case["forced_kill"]=True
                            proc.kill()
                            proc.wait(5)
                        case["exit_code"]=proc.returncode
                        case["reaped"]=proc.poll() is not None
                        logs.seek(0)
                        raw=logs.read()
                        case["streams_redacted"]=all(v.encode() not in raw for v in provider.private+[password,auth])
                        case["files_unchanged"]=all(p.read_bytes()==v for p,v in originals.items())
                        end=time.monotonic()+3
                        while time.monotonic()<end:
                            try:pid,_=os.waitpid(-1,os.WNOHANG)
                            except ChildProcessError:break
                            if not pid:time.sleep(.02)
                        case["remaining"]=[p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name!=str(os.getpid()) and p.exists()]
                        case["end"]=len(provider.transcript())
                        assert all(key not in json.dumps(case) for key in provider.private+[password,auth])
                        print(variant,case["pid"],case["exit_code"],case["remaining"],case["offset"],case["end"],flush=True)
        finally:
            provider.stop()
            capture.update(provider_stopped=provider._stopped,requests=provider.transcript())
finally:
    capture["temporary_profile_removed"]=not owned.exists()
    assert all(key not in json.dumps(capture) for key in provider.private+[password,auth])
    save()
