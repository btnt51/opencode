"""Closed lifecycle build containment; no application execution during acquisition."""
import base64
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid

LIMIT = 1048576
TIMEOUT = 15
class Failure(Exception):
    pass

def identities():
    result = {}
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():
            continue
        try:
            text = (path / 'stat').read_text()
            fields = text[text.rfind(')') + 2:].split()
            result[int(path.name)] = (int(fields[1]), fields[19], fields[0], int(fields[3]))
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    return result


class Supervisor:
    def __init__(self):
        self.observed = {}
        self.cleanup_ok = True
        self.active = set()
        self.roots = {}
        self.detached_observed = False
        if ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) != 0:
            raise Failure('isolation_unavailable')

    def observe(self, pid):
        current = identities()
        if pid not in self.roots and pid in current:
            self.roots[pid] = current[pid][1]
        owned = {pid} if pid in current and current[pid][1] == self.roots.get(pid) else set()
        # A subreaper adopts orphaned descendants, including double forks/setsid.
        owned.update(p for p, value in current.items() if value[0] == os.getpid())
        while True:
            expanded = owned | {p for p, value in current.items() if value[0] in owned}
            if expanded == owned:
                break
            owned = expanded
        for process in owned:
            if process in current:
                self.observed[(process, current[process][1])] = False
                if current[process][3] == process:
                    try:
                        if Path(f'/proc/{process}/cmdline').read_bytes() == b'/bin/sleep\x00300\x00':
                            self.detached_observed = True
                    except (FileNotFoundError, ProcessLookupError, PermissionError):
                        pass
        return {(p, current[p][1]) for p in owned if p in current}

    def stop(self, child, timeout=3):
        self.observe(child.pid)
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + timeout
        while True:
            self.observe(child.pid)
            current = identities()
            for (pid, start), stopped in self.observed.items():
                if not stopped and pid in current and current[pid][1] == start:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            child.poll()
            try:
                while os.waitpid(-1, os.WNOHANG)[0] > 0:
                    pass
            except ChildProcessError:
                pass
            current = identities()
            for key in self.observed:
                self.observed[key] = key[0] not in current or current[key[0]][1] != key[1]
            if all(self.observed.values()) or time.monotonic() >= deadline:
                break
            time.sleep(.01)
        self.cleanup_ok = self.cleanup_ok and all(self.observed.values())
        self.active.discard(child)

    def run(self, command, env, hook=None, build=False):
        start = time.monotonic()
        child = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 start_new_session=True,
                                 preexec_fn=(lambda: resource.setrlimit(resource.RLIMIT_AS, (8589934592, 8589934592))) if build else None)
        self.active.add(child)
        # A reused PID is admitted only for this newly spawned child generation.
        self.roots.pop(child.pid, None)
        self.observe(child.pid)
        streams = [bytearray(), bytearray()]
        selector = selectors.DefaultSelector()
        selector.register(child.stdout, selectors.EVENT_READ, 0)
        selector.register(child.stderr, selectors.EVENT_READ, 1)
        timed_out = False
        output_limited = False
        hook_failure = None
        try:
            while selector.get_map():
                self.observe(child.pid)
                if hook is not None:
                    try:
                        hook()
                    except Failure as error:
                        hook_failure = str(error)
                        break
                if time.monotonic() - start >= (600 if build else TIMEOUT):
                    timed_out = True
                    break
                for key, _ in selector.select(.01):
                    data = os.read(key.fileobj.fileno(), 65536)
                    if not data:
                        selector.unregister(key.fileobj)
                        continue
                    available = LIMIT - len(streams[key.data])
                    streams[key.data].extend(data[:available])
                    if len(data) > available:
                        output_limited = True
                        break
                if output_limited:
                    break
            if not timed_out and not output_limited and hook_failure is None:
                try:
                    child.wait(timeout=max(.001, (600 if build else TIMEOUT) - (time.monotonic() - start)))
                except subprocess.TimeoutExpired:
                    timed_out = True
            code = child.poll()
        finally:
            selector.close()
            self.stop(child)
            child.stdout.close()
            child.stderr.close()
        if code is None:
            code = child.returncode
        return dict(stdout=bytes(streams[0]), stderr=bytes(streams[1]), code=code,
                    timed_out=timed_out, output_limited=output_limited,
                    elapsed_ms=max(0, int((time.monotonic() - start) * 1000)),
                    **({'hook_failure': hook_failure} if hook_failure is not None else {}))

NAMES = sorted(['HOME', 'LANG', 'LC_ALL', 'NO_COLOR', 'OPENCODE_CONFIG_DIR',
    'OPENCODE_DISABLE_FFF', 'OPENCODE_DISABLE_FILEWATCHER', 'OPENCODE_DISABLE_MODELS_FETCH',
    'OPENCODE_DISABLE_PROJECT_CONFIG', 'OPENCODE_TEST_HOME', 'PATH', 'PWD', 'TEMP', 'TERM',
    'TMP', 'TMPDIR', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_STATE_HOME'])
CONTROLS = ['uid_preserved', 'home_preserved', 'private_cwd', 'private_write',
    'host_canary_hidden', 'readonly_input', 'ipv4_external_denied', 'ipv6_external_denied',
    'private_loopback_only', 'pathname_unix_denied', 'abstract_unix_denied',
    'child_environment_allowlisted', 'descendant_cleanup']
CONTROL_CODE = r'''
import os,socket,json,sys
from pathlib import Path
out={'uid_preserved':os.getuid()==int(sys.argv[1]),'home_preserved':os.environ['HOME']==sys.argv[2],
 'private_cwd':os.getcwd()=='/sandbox/cwd','host_canary_hidden':not Path(sys.argv[3]).exists(),
 'private_write':False,'readonly_input':False,'child_environment_allowlisted':sorted(os.environ)==json.loads(sys.argv[6])}
Path('/sandbox/control-write').write_bytes(b'owned')
out['private_write']=Path('/sandbox/control-write').read_bytes()==b'owned'
try:Path('/inputs/readonly').open('ab').write(b'bad')
except OSError as error:out['readonly_input']=error.errno in (13,30)
outer_canaries=json.loads(sys.argv[7])
for name,family,address in [('ipv4_external_denied',socket.AF_INET,tuple(outer_canaries['ipv4'])),
 ('ipv6_external_denied',socket.AF_INET6,tuple(outer_canaries['ipv6'])),
 ('pathname_unix_denied',socket.AF_UNIX,sys.argv[4]),('abstract_unix_denied',socket.AF_UNIX,bytes.fromhex(sys.argv[5]).decode())]:
 s=socket.socket(family,socket.SOCK_STREAM);s.settimeout(1)
 try:s.connect(address);out[name]=False
 except OSError as error:
  out[name]=True
  if name in ('ipv4_external_denied','ipv6_external_denied'):
   out[name+'_evidence']=['owned outer namespace listener reachable before isolation',json.dumps(address),type(error).__name__+':'+str(error.errno)]
 finally:s.close()
interfaces=socket.if_nameindex()
listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(1)
client=socket.socket();client.connect(listener.getsockname());accepted,_=listener.accept()
out['private_loopback_only']=[name for _,name in interfaces]==['lo'] and Path('/proc/net/route').read_text().count('\n')==1
out['private_loopback_evidence']=[str(interfaces),Path('/proc/net/route').read_text(),Path('/proc/net/ipv6_route').read_text()]
accepted.close();client.close();listener.close()
print(json.dumps(out))
'''
def success(result):
    return result['code'] == 0 and not result['timed_out'] and not result['output_limited']

def main(request):
    report = request['report']
    supervisor = None
    state = None
    listeners = []
    published = []
    try:
        supervisor = Supervisor()
        tools = []
        env = dict(HOME=os.environ['HOME'], LANG='C.UTF-8', LC_ALL='C.UTF-8', NO_COLOR='1',
            OPENCODE_CONFIG_DIR='/sandbox/config', OPENCODE_TEST_HOME='/sandbox/test-home',
            OPENCODE_DISABLE_FFF='1', OPENCODE_DISABLE_FILEWATCHER='1', OPENCODE_DISABLE_MODELS_FETCH='1',
            OPENCODE_DISABLE_PROJECT_CONFIG='1', PATH='/usr/bin:/bin', PWD='/sandbox/cwd', TEMP='/tmp',
            TERM='dumb', TMP='/tmp', TMPDIR='/tmp', XDG_CACHE_HOME='/sandbox/xdg/cache',
            XDG_CONFIG_HOME='/sandbox/xdg/config', XDG_DATA_HOME='/sandbox/xdg/data', XDG_STATE_HOME='/sandbox/xdg/state')
        for name in ['unshare','bwrap']:
            path='/usr/bin/'+name
            if not Path(path).is_file():raise Failure('isolation_unavailable')
            result=supervisor.run([path,'--version'],{'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8'})
            if not success(result):raise Failure('isolation_unavailable')
            tools.append(dict(name=name,path=path,sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),version=result['stdout'].decode().strip().split()[-1]))
        state=Path(tempfile.mkdtemp(prefix='opencode-lifecycle-'))
        baseline=Path(report['identity']['baseline_root'])
        projection=state/'source';projection.mkdir()
        entries=request['records']
        if hashlib.sha256((json.dumps(entries,separators=(',',':'),ensure_ascii=False)+'\n').encode()).hexdigest()!=report['identity']['source_manifest']['sha256']:raise Failure('identity_unverified')
        for entry in entries:
            relative=Path(entry['path'])
            if relative.is_absolute() or '..' in relative.parts:raise Failure('identity_unverified')
            source=baseline/relative;destination=projection/relative
            destination.parent.mkdir(parents=True,exist_ok=True)
            data=os.readlink(os.fsencode(source)) if entry['mode']=='120000' else source.read_bytes()
            if hashlib.sha256(data).hexdigest()!=entry['sha256']:raise Failure('identity_unverified')
            if entry['mode']=='120000':os.symlink(data,os.fsencode(destination))
            else:destination.write_bytes(data);destination.chmod(0o755 if entry['mode']=='100755' else 0o644)
        dependencies=set()
        for dependency in report['identity']['resolved_dependencies']:
            directory=Path(dependency['from'])
            while directory.is_relative_to(baseline):
                if (directory/'node_modules').is_dir():dependencies.add(str(directory/'node_modules'))
                if directory==baseline:break
                directory=directory.parent
            for value in [dependency['resolved'],dependency['realpath']]:
                if '/node_modules/' in value:dependencies.add(value.split('/node_modules/')[0]+'/node_modules')
        for value in dependencies:
            path=Path(value)
            if path.is_relative_to(baseline):(projection/path.relative_to(baseline)).mkdir(parents=True,exist_ok=True)
        home=env['HOME'];uid=os.getuid();gid=os.getgid()
        (state/'private').mkdir();canary=state/'private'/'canary';canary.write_bytes(b'owned sentinel')
        readonly=state/'readonly';readonly.write_bytes(b'immutable input sentinel\n')
        (state/'passwd').write_text(f'lifecycle:x:{uid}:{gid}:lifecycle:{home}:/bin/false\n')
        (state/'group').write_text(f'lifecycle:x:{gid}:\n')
        pathname=str(state/'private'/'listener');abstract='\0lifecycle-'+uuid.uuid4().hex
        for address in [pathname,abstract]:
            listener=socket.socket(socket.AF_UNIX);listener.bind(address);listener.listen(1);listeners.append(listener)
            client=socket.socket(socket.AF_UNIX);client.connect(address);client.close()
        # Probe only listeners created by this acquisition. Both endpoints are
        # loopback in the outer namespace; the private namespace has no listener.
        outer_canaries={}
        for name,family,address in [('ipv4',socket.AF_INET,('127.0.0.1',0)),('ipv6',socket.AF_INET6,('::1',0))]:
            try:
                listener=socket.socket(family,socket.SOCK_STREAM);listeners.append(listener)
                if family==socket.AF_INET6:listener.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,1)
                listener.bind(address);listener.listen(2);listener.settimeout(1)
                client=socket.socket(family,socket.SOCK_STREAM);client.settimeout(1)
                try:
                    client.connect(listener.getsockname())
                    accepted,_=listener.accept();accepted.close()
                finally:client.close()
                outer_canaries[name]=list(listener.getsockname())
            except OSError:raise Failure('isolation_unavailable')
        worker=Path(request['worker']);controller_dir=worker.parent
        bun=report['identity']['bun']['path']
        roots=set(dependencies)|{'/usr',bun,str(readonly),str(state/'passwd'),str(state/'group'),str(controller_dir)}
        directory=controller_dir
        while directory.parent!=directory:
            if (directory/'node_modules').is_dir():
                roots.add(str(directory/'node_modules'))
                roots.add(str((directory/'node_modules').resolve()))
            directory=directory.parent
        if report['mode']=='run':
            roots.update(profile['executable'] for profile in report['identity']['profiles'][1:])
        roots.update(path for path in ['/etc/ld.so.cache','/etc/ssl/certs','/etc/localtime'] if Path(path).exists())
        report['isolation']=dict(backend='unshare+bwrap',tools=tools,
            controls=[dict(name=name,status='unavailable',evidence=[]) for name in CONTROLS],
            environment_names=NAMES,mounts=dict(readonly=sorted((roots-{str(readonly),str(state/'passwd'),str(state/'group')})|{str(baseline),'/inputs/readonly','/etc/passwd','/etc/group'}),writable=sorted([home,'/tmp','/run','/sandbox'])),
            limits=dict(process_timeout_ms=180000,http_timeout_ms=5000,scenario_timeout_ms=600000,scenario_teardown_ms=30000,
                build_timeout_ms=600000,build_total_timeout_ms=1200000,build_address_space_bytes=8589934592,
                run_timeout_ms=3600000,stdout_bytes=LIMIT,stderr_bytes=LIMIT),home_preserved=False,uid_preserved=False)
        def command(label,build=False,runtime=False):
            directory=state/label;directory.mkdir()
            result=['/usr/bin/unshare','--user','--map-current-user','--net','--keep-caps','/usr/bin/python3','-I','-B',str(controller_dir/'net-launch.py'),
                '/usr/bin/bwrap','--unshare-user','--unshare-ipc','--unshare-pid','--unshare-uts','--die-with-parent','--cap-drop','ALL',
                '--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/sbin','/sbin','--symlink','usr/lib','/lib',
                '--dev','/dev','--proc','/proc','--dir','/etc']
            for name,target in [('home',home),('tmp','/tmp'),('run','/run'),('sandbox','/sandbox')]:
                (directory/name).mkdir();result+=['--bind',str(directory/name),target]
            for name in ['cwd','test-home','config','xdg/cache','xdg/config','xdg/data','xdg/state']:(directory/'sandbox'/name).mkdir(parents=True,exist_ok=True)
            result+=['--ro-bind',str(projection),str(baseline)]
            for value in sorted(roots-{'/usr'}):
                target='/inputs/readonly' if value==str(readonly) else '/etc/passwd' if value==str(state/'passwd') else '/etc/group' if value==str(state/'group') else value
                result+=['--ro-bind',value,target]
            if build:
                report['isolation']['mounts']['readonly']=sorted(set(report['isolation']['mounts']['readonly'])|{'/inputs/sources.json'})
                report['isolation']['mounts']['writable']=sorted(set(report['isolation']['mounts']['writable'])|{request['output']})
                result+=['--bind',str(state/'build'),request['output'],'--ro-bind',str(state/'sources.json'),'/inputs/sources.json']
            if runtime:
                source_configs=[(projection/'packages/cli/bunfig.toml','/sandbox/cwd/bunfig.toml'),(projection/'packages/cli/tsconfig.json','/sandbox/cwd/tsconfig.json'),(state/'dependency-alias','/sandbox/cwd/node_modules')]
                for source,target in source_configs:result+=['--ro-bind',str(source),target]
                report['isolation']['mounts']['readonly']=sorted(set(report['isolation']['mounts']['readonly'])|{target for _,target in source_configs})
            return result+['--chdir','/sandbox/cwd','--remount-ro','/']
        control_command=command('controls')
        control=supervisor.run(control_command+['/usr/bin/python3','-I','-B','-c',CONTROL_CODE,str(uid),home,str(canary),pathname,abstract.encode().hex(),json.dumps(NAMES),json.dumps(outer_canaries)],env)
        # Preserve bounded failure provenance without exposing helper tracebacks.
        diagnostic=['control_helper stage=namespace-controls',
            'exit_code='+str(control['code']),
            'timed_out='+str(control['timed_out']).lower(),
            'output_limited='+str(control['output_limited']).lower(),
            'stderr_bytes='+str(len(control['stderr'])),
            'stderr_sha256='+hashlib.sha256(control['stderr']).hexdigest()]
        for row in report['isolation']['controls']:row['evidence']=list(diagnostic)
        if not success(control):raise Failure('isolation_failed')
        try:measured=json.loads(control['stdout'])
        except (ValueError,UnicodeError):raise Failure('isolation_failed')
        measured['readonly_input']=measured.get('readonly_input') is True and readonly.read_bytes()==b'immutable input sentinel\n'
        bun_control=supervisor.run(control_command+[bun,'--no-env-file','-e','console.log(JSON.stringify(Object.keys(process.env).sort()))'],env)
        measured['child_environment_allowlisted']=measured.get('child_environment_allowlisted') is True and success(bun_control) and json.loads(bun_control['stdout'])==NAMES
        detached=supervisor.run(control_command+['/usr/bin/python3','-I','-B','-c',"import subprocess,time;subprocess.Popen(['/bin/sleep','300'],start_new_session=True);print('detached-ready',flush=True);time.sleep(300)"],env)
        measured['descendant_cleanup']=detached['timed_out'] and detached['stdout']==b'detached-ready\n' and supervisor.detached_observed and supervisor.cleanup_ok
        for row in report['isolation']['controls']:
            row['status']='pass' if measured.get(row['name']) is True else 'fail'
            row['evidence']=measured['private_loopback_evidence'] if row['name']=='private_loopback_only' else measured.get(row['name']+'_evidence',['synthetic control passed' if row['status']=='pass' else 'synthetic control failed'])
        report['isolation']['home_preserved']=measured.get('home_preserved') is True
        report['isolation']['uid_preserved']=measured.get('uid_preserved') is True
        if not all(row['status']=='pass' for row in report['isolation']['controls']):raise Failure('isolation_failed')
        if report['mode']=='run':
            # Relocating raw node_modules breaks its relative package-store links.
            # Point each private lookup entry at its original read-only location;
            # the ordinary bunfig preload also needs this on daemon self-reexec.
            alias=state/'dependency-alias';alias.mkdir()
            for entry in sorted((baseline/'packages/cli/node_modules').iterdir(),key=lambda path:path.name):
                (alias/entry.name).symlink_to(entry)
            spec=importlib.util.spec_from_file_location('lifecycle_capture',controller_dir/'capture.py')
            capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)
            capture.run(report,supervisor,command,state,env,Failure)
        if report['mode']=='build':
            (state/'build').mkdir();(state/'sources.json').write_text(json.dumps(entries))
            for identifier in ['a','b']:
                (state/'build'/identifier).mkdir()
                result=supervisor.run(command('build-'+identifier,True)+[bun,'--no-env-file',str(worker),str(baseline),request['output'],identifier,'/inputs/sources.json'],env,build=True)
                record_path=state/'build'/(identifier+'.record.json')
                if success(result) and record_path.is_file():
                    record=json.loads(record_path.read_text())
                    record['stdout_base64']=base64.b64encode(result['stdout']).decode();record['stderr_base64']=base64.b64encode(result['stderr']).decode();record['elapsed_ms']=result['elapsed_ms']
                    report['builds'].append(record)
                else:
                    # Recover only complete journal events actually written by the worker.
                    observed_inputs={};observed_plugins={}
                    journal_path=state/'build'/(identifier+'.journal.jsonl')
                    if journal_path.is_file():
                        for line in journal_path.read_bytes().splitlines(keepends=True):
                            if not line.endswith(b'\n'):break
                            event=json.loads(line)
                            if event['kind']=='input':
                                item=event['value'];observed_inputs[(item['path'],item['kind'])]=item
                            elif event['kind']=='plugin':
                                item=event['value'];observed_plugins[item['role']]=item
                            else:raise Failure('internal_error')
                    observed=[observed_inputs[key] for key in sorted(observed_inputs)]
                    input_digest=hashlib.sha256((json.dumps(observed,separators=(',',':'),ensure_ascii=False)+'\n').encode()).hexdigest()
                    record=dict(id='BUILD:'+identifier,profile_id=identifier,status='failed',configuration=request['configurations'][identifier],plugins=list(observed_plugins.values()),inputs=observed,input_manifest_sha256=input_digest,stdout_base64=base64.b64encode(result['stdout']).decode(),stderr_base64=base64.b64encode(result['stderr']).decode(),exit_code=result['code'] if result['code'] is not None and result['code']>=0 else None,signal=signal.Signals(-result['code']).name if result['code'] is not None and result['code']<0 else None,timed_out=result['timed_out'],output_limited=result['output_limited'],elapsed_ms=result['elapsed_ms'],artifact=None)
                    report['builds'].append(record)
                    raise Failure('build_timeout' if result['timed_out'] else 'build_output_limit' if result['output_limited'] else 'build_failed')
            manifest=dict(schema_version=1,task=report['task'],baseline_commit=report['identity']['baseline_commit'],identity_manifest_sha256=report['identity']['identity_manifest']['sha256'],build_configuration_sha256=report['identity']['build_configuration_sha256'],builds=report['builds'])
            manifest_bytes=(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n').encode()
            # Exclusive publication never replaces unrelated files, even if output changed since configuration validation.
            output=Path(request['output'])
            if any(output.iterdir()):raise Failure('artifact_unverified')
            for identifier in ['a','b']:
                destination=output/identifier;destination.mkdir(mode=0o700);published.append(destination)
                source=state/'build'/identifier/'opencode'
                with (destination/'opencode').open('xb') as handle:handle.write(source.read_bytes())
                (destination/'opencode').chmod(0o755)
            with (output/'manifest.json').open('xb') as handle:
                published.append(output/'manifest.json');handle.write(manifest_bytes)
            (output/'manifest.json').chmod(0o600)
            report['artifact_manifest']=dict(path=str(output/'manifest.json'),sha256=hashlib.sha256(manifest_bytes).hexdigest())
            for path in [output/'a'/'opencode',output/'b'/'opencode',output/'manifest.json']:
                report['cleanup']['retained_artifacts'].append(dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            for profile,record in zip(report['identity']['profiles'][1:],report['builds']):profile['executable_sha256']=record['artifact']['sha256']
        report['status']='complete'
    except Failure as error:
        report['failure_code']=str(error)
        if report['cases']:report['status']='incomplete'
    except Exception:
        report['failure_code']='internal_error'
        if report['cases']:report['status']='incomplete'
    finally:
        if report['failure_code']:
            for path in reversed(published):
                try:
                    if path.is_dir():shutil.rmtree(path)
                    else:path.unlink()
                except OSError:report['cleanup']['complete']=False
            report['cleanup']['retained_artifacts']=[]
        for listener in listeners:listener.close()
        if supervisor:
            for child in list(supervisor.active):supervisor.stop(child)
            report['cleanup']['processes']=[dict(pid=pid,start_identity=start,stopped=stopped) for (pid,start),stopped in sorted(supervisor.observed.items())]
            report['cleanup']['complete']=report['cleanup']['complete'] and supervisor.cleanup_ok
        if state:
            paths=sorted(str(path) for path in state.rglob('*') if path.is_dir() and not path.is_symlink())+[str(state)]
            try:shutil.rmtree(state)
            except OSError:report['cleanup']['complete']=False
            report['cleanup']['owned_paths']=sorted([dict(path=path,removed=not Path(path).exists()) for path in paths],key=lambda row:row['path'])
            report['cleanup']['complete']=report['cleanup']['complete'] and all(row['removed'] for row in report['cleanup']['owned_paths'])
        if report['mode']=='run':
            try:
                for build in report['builds']:
                    if hashlib.sha256(Path(build['artifact']['path']).read_bytes()).hexdigest()!=build['artifact']['sha256']:raise Failure('artifact_unverified')
                if hashlib.sha256(Path(report['artifact_manifest']['path']).read_bytes()).hexdigest()!=report['artifact_manifest']['sha256']:raise Failure('artifact_unverified')
            except (OSError,Failure):
                report['failure_code']='artifact_unverified';report['status']='incomplete' if report['cases'] else 'blocked'
        if not report['cleanup']['complete']:report['failure_code']='cleanup_failed';report['status']='incomplete' if report['cases'] else 'blocked'
    return report

if __name__=='__main__':
    result=main(json.load(sys.stdin))
    print(json.dumps(result,indent=2,ensure_ascii=False))
    sys.exit(0 if result['status']=='complete' else 1)
