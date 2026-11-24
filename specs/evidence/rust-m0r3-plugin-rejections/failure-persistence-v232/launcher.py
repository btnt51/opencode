import hashlib,json,platform,subprocess,sys,tempfile,time
from pathlib import Path
repo=Path.cwd()
checkout=repo/'rust/target/v2-base-upgrade'
baseline='ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
bun=Path('/home/btnt51/ai/opencode/rust/target/opencode-231-tools/bun')
bpath=Path(sys.argv[1])
base=bpath.parent
b=json.loads(bpath.read_bytes())
def git(*args):
 return subprocess.check_output(['git',*args],cwd=checkout)
def identity(raw):
 return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
assert (platform.system(),platform.machine())==('Linux','aarch64')
assert git('rev-parse','HEAD').decode().strip()==baseline
assert not git('status','--porcelain','--untracked-files=no')
for binding in b['sources']:
 path=binding['path']
 data=(checkout/path).read_bytes()
 assert data==git('show',f'{baseline}:{path}'),path
 assert identity(data)=={k:binding[k] for k in ('bytes','sha256')},path
gates=[]
for i,g in enumerate(b['gates'],1):
 rel='packages/core/test/'+g['file']
 source=git('show',f'{baseline}:{rel}')
 assert (checkout/rel).read_bytes()==source
 argv=['/usr/bin/unshare','--user','--map-root-user','--mount','--pid','--fork','--kill-child=SIGTERM','--net','--mount-proc',
       '/bin/sh','-c','ip link set lo up && ip -j link && exec "$@"','pinned-core-gate',
       str(bun),'run','test','./test/'+g['file'],'--test-name-pattern',g['selector']]
 start=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='opencode-pinned-gate-',dir='/tmp') as root:
  env={'PATH':str(bun.parent)+':/usr/sbin:/usr/bin:/sbin:/bin','HOME':root,'TMPDIR':root,'LANG':'C.UTF-8',
       'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','OPENCODE_DISABLE_MODELS_FETCH':'1'}
  result=subprocess.run(argv,cwd=checkout/'packages/core',env=env,capture_output=True,timeout=90)
 lines=result.stdout.splitlines()
 links=json.loads(lines[0]) if lines else []
 loopback=len(links)==1 and links[0]['ifname']=='lo' and 'UP' in links[0]['flags']
 out=result.stdout+result.stderr
 log=base/f"runtime-attempt{b['attempt']}-gate{i}.log"
 log.write_bytes(out)
 passed=result.returncode==0 and loopback and not Path(root).exists() and (
  f"\n {g['passed']} pass".encode() in out and b'\n 0 fail' in out)
 gates.append({'test':{'path':rel,**identity(source)},'argv':argv,'exitCode':result.returncode,'passed':passed,
  'ownedRoot': root, 'loopbackOnly':loopback,'ownedRootAbsent':not Path(root).exists(),
  'elapsedSeconds':round(time.monotonic()-start,3),'log':{'path':str(log),**identity(out)},
  'asserted':g['asserted'] if passed else None})
 if not passed:break
passed=len(gates)==len(b['gates']) and all(g['passed'] for g in gates)
d={**{k:b[k] for k in ('task','story','attempt')},'baseline':baseline,'host':'Linux ARM64',
   'binding':{'path':str(bpath),**identity(bpath.read_bytes())},
   'bun':{'path':str(bun),**identity(bun.read_bytes())},
   'boundObservations':gates,'result':'passed' if passed else 'failed'}
(base/'projection.json').write_text(json.dumps(d,indent=2)+'\n')
print(b['task'],d['result'],len(gates),'gates')
raise SystemExit(0 if passed else 1)
