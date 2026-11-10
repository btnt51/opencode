"""Host-observed generations and private-namespace lifecycle capture."""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import socket
import stat
import subprocess
import time
from urllib.parse import urlsplit

OLD='lifecycle-old-password'
NEW='lifecycle-new-password'
MARKER='OPENCODE_LIFECYCLE_MARKER'
LIMIT=1048576
class Failure(Exception):pass

def encoded(data):return base64.b64encode(data).decode()
def generation(process):return dict(pid=process['pid'],start_identity=process['start_identity'])
def proc(pid):
    path=Path('/proc')/str(pid)
    fields=(path/'stat').read_text().rsplit(')',1)[1].split()
    status=dict(line.split(':',1) for line in (path/'status').read_text().splitlines() if ':' in line)
    nspid=[int(value) for value in status['NSpid'].split()]
    try:executable=os.readlink(path/'exe')
    except OSError:executable=None
    return dict(pid=pid,start_identity=fields[19],parent_pid=int(fields[1]),namespace_pid=nspid[-1],pid_namespace=os.readlink(path/'ns/pid'),nspid=nspid,role='other',alive=fields[0]!='Z',state=fields[0],executable=executable,argv=[value.decode(errors='replace') for value in (path/'cmdline').read_bytes().split(b'\0') if value],marker=None)

class Scenario:
    def __init__(self,identifier,profiles,report,supervisor,command,state,env,run_deadline):
        self.id=identifier;self.profiles={item['id']:item for item in report['identity']['profiles']}
        self.source_preload=next((item['realpath'] for item in report['identity']['resolved_dependencies'] if item['specifier']=='@opentui/solid/preload' and item['from']==str(Path(report['identity']['baseline_root'])/'packages/cli')),None)
        if self.source_preload is None:raise Failure('identity_unverified')
        self.supervisor=supervisor;self.seen={};self.cli_pids=set();self.fixture_pids=set();self.controller=None
        self.namespace=None;self.network=None;self.cli_number=0;self.operations=[];self.buffer=bytearray();self.stderr=bytearray()
        self.epoch=time.monotonic();self.deadline=min(self.epoch+600,run_deadline);self.attempted=False;self.pending=[]
        argv=command(identifier,runtime=True)
        self.directory=state/identifier/'sandbox'
        fixture=dict(hostname='127.0.0.1',port=41001,password=OLD,cors=['https://old.example.test'],env={MARKER:'old'})
        if identifier not in ['L01','C04']:
            name='service.json' if identifier.startswith('C') else 'service-local.json'
            path=self.directory/'config'/name;path.write_text(json.dumps(fixture,indent=2)+'\n');path.chmod(0o600)
        if identifier=='L05':
            path=self.directory/'xdg/state/opencode/service-local.json';path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'{\n');path.chmod(0o600)
        if identifier=='L09':
            path=self.directory/'xdg/data/opencode/opencode-local.db';path.parent.mkdir(parents=True,exist_ok=True);path.mkdir(mode=0o700);path.chmod(0o700)
        agent=Path(__file__).with_name('agent.py')
        self.child=subprocess.Popen(argv+['/usr/bin/python3','-I','-B',str(agent)],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        supervisor.active.add(self.child);supervisor.roots.pop(self.child.pid,None)
        self.selector=selectors.DefaultSelector();self.selector.register(self.child.stdout,selectors.EVENT_READ,'stdout');self.selector.register(self.child.stderr,selectors.EVENT_READ,'stderr')
        boot=self.message()
        if boot.get('event')!='boot':raise Failure('capture_failed')
        self.namespace=boot['pid_namespace'];self.network=boot['network_namespace'];self.collect()
        controllers=[item for item in self.seen.values() if item['namespace_pid']==boot['namespace_pid'] and item['alive']]
        if len(controllers)!=1:raise Failure('capture_failed')
        self.controller=generation(controllers[0]);self.collect()
        self.case=dict(id=identifier,fixture=identifier,profile_ids=profiles,isolation=dict(controller=self.controller,pid_namespace=self.namespace,network_namespace=self.network),initial=self.snapshot(),operations=self.operations,final=None)

    def collect(self):
        owned=self.supervisor.observe(self.child.pid)
        live=set()
        for pid,start in owned:
            try:
                item=proc(pid)
                if item['start_identity']!=start or item['pid_namespace']!=self.namespace:continue
                live.add((pid,start))
                if self.controller and generation(item)==self.controller:item['role']='controller'
                elif item['namespace_pid'] in self.cli_pids:item['role']='cli'
                elif item['namespace_pid'] in self.fixture_pids:item['role']='port-fixture'
                elif 'serve' in item['argv'] and '--service' in item['argv']:item['role']='daemon'
                elif any('opencode-pty' in arg for arg in item['argv']):item['role']='pty-helper'
                elif item['argv']==['/bin/sleep','300']:item['role']='terminal'
                elif (not item['argv'] or item['executable'] is None) and (pid,start) in self.seen:item['role']=self.seen[(pid,start)]['role']
                if item['role']=='daemon' and item['alive']:
                    try:
                        marker=next((value.split(b'=',1)[1].decode() for value in (Path('/proc')/str(pid)/'environ').read_bytes().split(b'\0') if value.startswith(MARKER.encode()+b'=')),None)
                        item['marker']=marker
                    except OSError:pass
                self.seen[(pid,start)]=item
            except (OSError,ValueError,KeyError):continue
        for key,item in self.seen.items():
            if key not in live:item['alive']=False;item['state']=None;item['marker']=None

    def message(self,deadline=None):
        while True:
            if b'\n' in self.buffer:
                line,_,remaining=self.buffer.partition(b'\n');self.buffer=bytearray(remaining)
                try:return json.loads(line)
                except (ValueError,UnicodeError):raise Failure('capture_failed')
            self.collect()
            if time.monotonic()>min(self.deadline,deadline if deadline is not None else self.deadline):raise Failure('capture_timeout')
            for key,_ in self.selector.select(.01):
                chunk=os.read(key.fileobj.fileno(),65536)
                if not chunk:raise Failure('capture_failed')
                if key.data=='stderr':
                    self.stderr.extend(chunk)
                    if len(self.stderr)>LIMIT:raise Failure('capture_output_limit')
                else:
                    self.buffer.extend(chunk)
                    if len(self.buffer)>6*LIMIT:raise Failure('capture_output_limit')

    def rpc(self,request,deadline=None):
        if request['action']=='cli':self.pending=[]
        try:self.child.stdin.write((json.dumps(request,separators=(',',':'))+'\n').encode());self.child.stdin.flush()
        except OSError:raise Failure('capture_failed')
        while True:
            message=self.message(deadline)
            if message.get('event')=='launch':
                self.attempted=True;self.cli_pids.add(message['namespace_pid']);self.collect()
                self.pending.append(dict(started=message['started_ms'],streams=[bytearray(),bytearray()]))
                continue
            if message.get('event')=='output':
                self.pending[message['member_index']]['streams'][message['stream']].extend(base64.b64decode(message['bytes_base64']))
                continue
            if message.get('event')=='failure':raise Failure(message['code'])
            if message.get('event')!='result':raise Failure('capture_failed')
            self.collect();return message['value']

    def file(self,path):
        target=self.directory/Path(path).relative_to('/sandbox')
        try:
            metadata=target.stat()
            return dict(path=path,exists=True,mode=metadata.st_mode&0o777,bytes_base64=encoded(target.read_bytes()))
        except FileNotFoundError:return dict(path=path,exists=False,mode=None,bytes_base64=None)

    def database(self,path):
        target=self.directory/Path(path).relative_to('/sandbox')
        try:metadata=target.lstat()
        except FileNotFoundError:return dict(path=path,exists=False,kind=None,mode=None)
        kind='file' if stat.S_ISREG(metadata.st_mode) else 'directory' if stat.S_ISDIR(metadata.st_mode) else None
        if kind is None:raise Failure('capture_failed')
        return dict(path=path,exists=True,kind=kind,mode=metadata.st_mode&0o7777)

    def registration(self,profile='s'):
        path=self.directory/'xdg/state/opencode'/('service-local.json' if profile=='s' else 'service.json')
        try:
            value=json.loads(path.read_text())
            if not isinstance(value,dict) or set(value)!=set(['id','version','url','pid','password']):return None
            return value
        except (OSError,ValueError):return None

    def daemon(self,profile='s'):
        self.collect();registration=self.registration(profile)
        if not registration:return None
        matches=[item for item in self.seen.values() if item['namespace_pid']==registration['pid'] and item['role']=='daemon' and item['alive']]
        return matches[0] if len(matches)==1 else None

    def listeners(self):
        if not self.controller:return []
        owners={}
        for item in self.seen.values():
            if not item['alive']:continue
            try:
                for path in (Path('/proc')/str(item['pid'])/'fd').iterdir():
                    try:
                        value=os.readlink(path)
                        if value.startswith('socket:['):owners[value[8:-1]]=generation(item)
                    except OSError:pass
            except OSError:pass
        rows=[]
        for filename,family in [('tcp',socket.AF_INET),('tcp6',socket.AF_INET6)]:
            try:lines=(Path('/proc')/str(self.controller['pid'])/'net'/filename).read_text().splitlines()[1:]
            except OSError:continue
            for line in lines:
                fields=line.split()
                if fields[3]!='0A' or fields[9] not in owners:continue
                address,port=fields[1].split(':');raw=bytes.fromhex(address)
                raw=raw[::-1] if family==socket.AF_INET else b''.join(raw[index:index+4][::-1] for index in range(0,16,4))
                rows.append(dict(address=socket.inet_ntop(family,raw),port=int(port,16),owner=owners[fields[9]]))
        return sorted(rows,key=lambda row:(row['address'],row['port'],row['owner']['pid'],row['owner']['start_identity']))

    def snapshot(self):
        self.collect()
        configs=sorted('/sandbox/config/'+name for name in ['opencode.json','service-local.json','service.json'])
        registrations=sorted('/sandbox/xdg/state/opencode/'+name for name in ['service-local.json','service.json'])
        directory=self.directory/'xdg/state/opencode'
        temporary=sorted('/sandbox/xdg/state/opencode/'+path.name for path in directory.glob('service*.tmp')) if directory.exists() else []
        databases=sorted('/sandbox/xdg/data/opencode/'+name+suffix for name in ['opencode-local.db','opencode.db'] for suffix in ['','-shm','-wal'])
        return dict(configs=[self.file(path) for path in configs],registrations=[self.file(path) for path in registrations],temporaries=[self.file(path+'.tmp') for path in configs],registration_temporaries=[self.file(path) for path in temporary],databases=[self.database(path) for path in databases],processes=[copy.deepcopy(self.seen[key]) for key in sorted(self.seen)],listeners=self.listeners())

    def cli(self,argv,profile='s',ready=True):
        results=self.cli_group([(profile,argv)],False)
        if ready and results[0]['exit_code']==0 and argv[:2] in [['service','start'],['service','restart']]:self.ready(profile,f'cli{self.cli_number:02}')
        return results[0]

    def cli_group(self,members,concurrent=True):
        before=self.snapshot()
        group=self.id+':group:01' if concurrent else None
        failure=None
        try:results=self.rpc(dict(action='cli',members=[dict(profile=self.profiles[profile],argv=argv,preload=self.source_preload if profile=='s' else None) for profile,argv in members],epoch=self.epoch))
        except Failure as caught:
            failure=caught;ended=int((time.monotonic()-self.epoch)*1000)
            results=[dict(stdout_base64=encoded(item['streams'][0]),stderr_base64=encoded(item['streams'][1]),exit_code=None,signal=None,timed_out=str(caught)=='capture_timeout',output_limited=False,started_ms=item['started'],ended_ms=ended,elapsed_ms=ended-item['started']) for item in self.pending]
        if concurrent and failure is None:
            deadline=min(self.deadline,time.monotonic()+15)
            while time.monotonic()<deadline:
                self.collect()
                daemons=[item for item in self.seen.values() if item['role']=='daemon' and item['alive']]
                if len(daemons)==1:break
                time.sleep(.02)
        after=self.snapshot()
        for (profile,argv),result in zip(members,results):
            self.cli_number+=1
            request=dict(argv=argv,executable=self.profiles[profile]['executable'],executable_sha256=self.profiles[profile]['executable_sha256'],environment_names=sorted(self.environment),concurrent_group=group)
            self.operations.append(dict(id=f'{self.id}:cli:{self.cli_number:02}',kind='cli',profile_id=profile,request=request,result=result,before=before,after=after))
        if failure:raise failure
        if any(item['timed_out'] for item in results):raise Failure('capture_timeout')
        if any(item['output_limited'] for item in results):raise Failure('capture_output_limit')
        if concurrent and any(item['exit_code']==0 for item in results):self.ready(members[0][0],'group01')
        return results

    def http(self,identifier,profile='s',method='GET',path='/api/info',body=b'',password='actual',origin=None):
        registration=self.registration(profile)
        url=(registration['url'] if registration else ('http://127.0.0.1:49375' if profile=='s' else 'http://127.0.0.1:49374'))+path
        headers=[['host',urlsplit(url).netloc],['accept-encoding','identity'],['content-length',str(len(body))]]
        if password is not None:
            secret=registration['password'] if password=='actual' and registration else OLD if password=='actual' else password
            headers.append(['authorization','Basic '+encoded(('opencode:'+secret).encode())])
        if origin:headers.append(['origin',origin])
        if method=='POST':headers.append(['content-type','application/json'])
        request=dict(method=method,url=url,headers=sorted(headers),body_base64=encoded(body))
        before=self.snapshot();result=self.rpc(dict(action='http',request=request));after=self.snapshot()
        self.operations.append(dict(id=self.id+':http:'+identifier,kind='http',profile_id=profile,request=request,result=result,before=before,after=after))
        return result

    def ready(self,profile,label):
        deadline=min(self.deadline,time.monotonic()+15);attempt=0
        while True:
            attempt+=1;result=self.http(f'{label}-ready:{attempt:04}',profile)
            registration=self.registration(profile);daemon=self.daemon(profile)
            try:
                info=json.loads(base64.b64decode(result['body_base64']))
                healthy=result['status']==200 and result['error'] is None and registration and daemon and info['pid']==registration['pid'] and info['version']==registration['version'] and info['urls']==[registration['url']] and info['paths']['tmp']=='/tmp/opencode'
            except (ValueError,KeyError,TypeError):healthy=False
            if healthy:return
            if time.monotonic()>=deadline:raise Failure('capture_failed')
            time.sleep(.05)

    def control(self,suffix,action,target=None,value=None):
        before=self.snapshot();started=time.monotonic();applied=False;error=None
        try:
            if action=='start-port-fixture':
                result=self.rpc(dict(action='fixture'));self.fixture_pids.add(result['namespace_pid']);self.collect();applied=result['ready']
            else:
                self.collect();key=(target['pid'],target['start_identity']) if target else None
                item=self.seen.get(key)
                if not item:raise ValueError('target_not_owned_generation')
                if action!='wait-exit':
                    if not item['alive']:raise ValueError('target_not_live_owned_generation')
                    measured=proc(item['pid'])
                    if measured['start_identity']!=item['start_identity'] or measured['pid_namespace']!=self.namespace:raise ValueError('generation_changed')
                    if action=='signal':
                        if value not in ['SIGSTOP','SIGKILL']:raise ValueError('signal_not_allowed')
                        os.kill(item['pid'],getattr(signal,value));applied=True
                    elif action=='replace-registration-id':
                        registration=self.registration()
                        if not registration or registration['pid']!=item['namespace_pid']:raise ValueError('registration_changed')
                        registration['id']=value
                        path=self.directory/'xdg/state/opencode/service-local.json';path.write_text(json.dumps(registration,separators=(',',':')));applied=True
                    else:raise ValueError('action_not_allowed')
                if action=='wait-exit':applied=True
                if action=='wait-exit':
                    deadline=min(self.deadline,time.monotonic()+15)
                    while time.monotonic()<deadline:
                        self.rpc(dict(action='reap'));self.collect()
                        try:current=proc(item['pid'])
                        except OSError:break
                        if current['start_identity']!=item['start_identity']:break
                        time.sleep(.02)
                    else:applied=False;error='generation_still_present'
        except (OSError,ValueError) as caught:error=str(caught);applied=False
        after=self.snapshot()
        request=dict(action=action,target=target,value=value,deadline_ms=15000)
        self.operations.append(dict(id=self.id+':control:'+suffix,kind='control',profile_id=None,request=request,result=dict(applied=applied,error=error,elapsed_ms=int((time.monotonic()-started)*1000)),before=before,after=after))
        if not applied:raise Failure('capture_failed')

    def settle_port(self):
        started=time.monotonic();before=self.snapshot();deadline=min(self.deadline,started+180)
        error=None;failure=None
        try:
            while True:
                self.rpc(dict(action='reap'),deadline)
                after=self.snapshot()
                if time.monotonic()>=deadline:raise Failure('capture_timeout')
                if not any(item['role']=='daemon' and item['alive'] for item in after['processes']):break
                time.sleep(.05)
        except Failure as caught:
            failure=caught;error='timeout' if str(caught)=='capture_timeout' else str(caught);after=self.snapshot()
        self.operations.append(dict(id='L08:observe:port-settled',kind='observe',profile_id=None,request=dict(subject='processes',target=None),result=dict(observed=after,error=error,elapsed_ms=int((time.monotonic()-started)*1000)),before=before,after=after))
        if failure:raise failure

    def origins(self,prefix):
        self.http(prefix+'-old-origin:0001',origin='https://old.example.test')
        self.http(prefix+'-new-origin:0001',origin='https://changed.example.test')

    def terminal(self):
        result=self.http('session-create:0001',method='POST',path='/api/session',body=b'{}')
        try:session=json.loads(base64.b64decode(result['body_base64']))['data']['id']
        except (ValueError,KeyError,TypeError):raise Failure('capture_failed')
        if not isinstance(session,str) or not session.startswith('ses'):raise Failure('capture_failed')
        body=json.dumps(dict(command='/bin/sleep',args=['300'],cwd='/sandbox/cwd',title='lifecycle-fixture',env={},size=dict(cols=80,rows=24)),separators=(',',':')).encode()
        result=self.http('terminal-create:0001',method='POST',path=f'/api/experimental/session/{session}/terminal',body=body)
        started=time.monotonic();before=self.snapshot();snapshot=before
        try:terminal_pid=json.loads(base64.b64decode(result['body_base64']))['data']['pid']
        except (ValueError,KeyError,TypeError):terminal_pid=None
        terminal=next((item for item in snapshot['processes'] if item['namespace_pid']==terminal_pid and item['role']=='terminal' and item['alive']),None)
        helper=next((item for item in snapshot['processes'] if item['role']=='pty-helper' and item['alive']),None)
        target=generation(terminal) if terminal else None
        error=None if terminal and helper else 'terminal_or_helper_not_observed'
        after=self.snapshot()
        self.operations.append(dict(id=self.id+':observe:terminal',kind='observe',profile_id=None,request=dict(subject='processes',target=target),result=dict(observed=after,error=error,elapsed_ms=int((time.monotonic()-started)*1000)),before=before,after=after))
        if error:raise Failure('capture_failed')
        return session

    def execute(self):
        identifier=self.id
        if identifier=='L01':
            for action in ['start','status','start','stop','status','stop','restart','stop']:self.cli(['service',action])
        elif identifier=='L02':
            self.cli(['service','start'],ready=False)
            self.http('no-auth:0001',password=None);self.http('wrong-auth:0001',password='lifecycle-wrong-password');self.ready('s','cli01');self.cli(['service','stop'])
        elif identifier in ['L03','C03']:
            self.cli_group([('s',['service','start']),('s',['service','start'])] if identifier=='L03' else [('a',['service','start']),('b',['service','start'])])
            if identifier=='L03':self.cli(['serve','--service'])
            self.cli(['service','stop'],'s' if identifier=='L03' else 'b')
        elif identifier in ['L04','P01','P02']:
            self.cli(['service','start'])
            if identifier.startswith('P'):
                session=self.terminal();self.cli(['service','stop' if identifier=='P01' else 'restart'])
                if identifier=='P01':self.cli(['service','status'])
                else:self.http('terminal-list:0001',path=f'/api/experimental/session/{session}/terminal');self.cli(['service','stop'])
            else:self.cli(['service','restart']);self.cli(['service','stop'])
        elif identifier in ['L05','L06','L07','L10']:
            self.cli(['service','start'])
            if identifier in ['L06','L07','L10']:
                daemon=self.daemon()
                if not daemon:raise Failure('capture_failed')
                target=generation(daemon)
                if identifier=='L06':self.control('kill','signal',target,'SIGKILL');self.control('reap','wait-exit',target)
                if identifier=='L07':self.control('stop','signal',target,'SIGSTOP');self.cli(['service','status'])
                if identifier=='L10':self.control('replace','replace-registration-id',target,'replaced-fixture');self.control('evict','wait-exit',target)
                self.cli(['service','start'])
            self.cli(['service','stop'])
        elif identifier=='L08':self.control('occupy','start-port-fixture',value='127.0.0.1:41001');self.cli(['service','start']);self.settle_port()
        elif identifier=='L09':
            self.cli(['service','start']);self.http('failed-info:0001',password=OLD);self.cli(['service','status']);self.cli(['service','start']);self.cli(['service','stop'])
        elif identifier.startswith('M'):
            mutations=[['set','hostname','127.0.0.2'],['set','port','41002'],['set','password',NEW],['set','cors','https://changed.example.test'],['set','env',MARKER,'new'],['unset','hostname'],['unset','port'],['unset','password'],['unset','cors'],['unset','env',MARKER]]
            self.cli(['service','start']);self.origins('before');self.cli(['service']+mutations[int(identifier[1:])-1]);self.cli(['service','status']);self.cli(['service','start']);self.origins('after')
            if identifier in ['M03','M08']:self.http('old-password:0001',password=OLD)
            self.cli(['service','stop'])
        elif identifier.startswith('N'):
            mutations=[['set','port','0'],['set','port','65536'],['set','cors','https://bad.example.test/'],['set','env',MARKER],['unset','env'],['set','unknown','x']]
            self.cli(['service','start']);self.cli(['service']+mutations[int(identifier[1:])-1]);self.cli(['service','status']);self.cli(['service','stop'])
        elif identifier=='C01':
            for action in ['start','status','stop']:self.cli(['service',action],'a')
        elif identifier=='C02':
            for profile,action in [('a','start'),('b','start'),('b','status'),('b','restart'),('b','stop')]:self.cli(['service',action],profile)
        elif identifier=='C04':
            for profile,action in [('s','start'),('a','start'),('a','stop'),('s','status'),('s','stop')]:self.cli(['service',action],profile)
        self.case['final']=self.snapshot()

    def close(self):
        self.supervisor.stop(self.child,timeout=30)
        self.selector.close();self.child.stdin.close();self.child.stdout.close();self.child.stderr.close()

def run(report,supervisor,command,state,env,failure):
    global Failure
    Failure=failure
    deadline=time.monotonic()+3600
    for family,count in [('L',10),('M',10),('N',6),('P',2),('C',4)]:
        for number in range(1,count+1):
            if time.monotonic()>deadline:raise Failure('capture_timeout')
            identifier=f'{family}{number:02}'
            profiles=['a'] if identifier=='C01' else ['a','b'] if identifier in ['C02','C03'] else ['s','a'] if identifier=='C04' else ['s']
            scenario=None
            try:
                scenario=Scenario(identifier,profiles,report,supervisor,command,state,env,deadline)
                scenario.environment=env
                scenario.execute()
            finally:
                if scenario:
                    if scenario.attempted:report['cases'].append(scenario.case)
                    if scenario.case['final'] is None:scenario.case['final']=scenario.snapshot()
                    scenario.close()
