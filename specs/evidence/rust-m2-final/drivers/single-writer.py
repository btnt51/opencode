from pathlib import Path
import tempfile,subprocess,json,os,hashlib
root=Path(__file__).resolve().parents[4]
frozen=root/'rust/target/epic3-frozen/c35a133d1dd629189f1d93e62c4819735b253eb2'
with tempfile.TemporaryDirectory(prefix='epic3-owner-') as name:
 d=Path(name);db=d/'profile.db'
 cmd=[os.environ['OPENCODE_RUST_BIN'],'agent','--directory',str(d),'--db',str(db),'--base-url','http://127.0.0.1:1','--model','fixture','--bun',os.environ['OPENCODE_BUN'],'--host',os.environ['OPENCODE_BRIDGE_HOST']]
 def call(p,op,**args):
  p.stdin.write(json.dumps({'id':op,'op':op,**args})+'\n');p.stdin.flush()
  row=json.loads(p.stdout.readline());assert row['ok'],row;return row
 def start():
  p=subprocess.Popen(cmd,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  assert json.loads(p.stdout.readline())['event']=='ready';return p
 def snapshot(p):
  todo=[p.pid];done=set();rows=[]
  while todo:
   pid=todo.pop()
   if pid in done:continue
   done.add(pid);proc=Path('/proc')/str(pid)
   children={int(c) for f in proc.glob('task/*/children') for c in f.read_text().split()};todo.extend(children-done)
   files=[]
   for fd in (proc/'fd').iterdir():
    target=os.readlink(fd)
    if target==str(db) or target in [str(db)+ext for ext in ['-shm','-wal','-journal']]:
     flags=next(line.split()[1] for line in (proc/'fdinfo'/fd.name).read_text().splitlines() if line.startswith('flags:'))
     files.append({'file':Path(target).name,'access':int(flags,8)&os.O_ACCMODE})
   rows.append({'pid':pid,'exe':Path(os.readlink(proc/'exe')).name,'profileDescriptors':files})
  return rows
 p=start()
 try:
  call(p,'session.create',sessionID='owner')
  call(p,'session.prompt',sessionID='owner',itemID='saved',text='owner-check',resume=False)
  rows=snapshot(p)
  assert len(rows)>1 and any(x['exe']=='bun' for x in rows) and any(f['access']==2 for x in rows if x['pid']==p.pid for f in x['profileDescriptors']) and all(not x['profileDescriptors'] for x in rows if x['pid']!=p.pid),rows
  refused=subprocess.run(cmd,capture_output=True,text=True,input='',timeout=70)
  assert refused.returncode==1 and not refused.stdout and 'DB_BUSY' in refused.stderr
  call(p,'close');assert p.wait(timeout=10)==0
  nextp=start()
  try:
   state=call(nextp,'session.history',sessionID='owner')['result'];assert state['inbox']==[{'itemID':'saved','text':'owner-check'}]
   call(nextp,'close');assert nextp.wait(timeout=10)==0
  finally:
   if nextp.poll() is None:nextp.kill();nextp.wait()
  out={'task':'M2.02.r05','build':'../rust-m2-active-tool-cancel/build.json','observation':'Owned process tree and file descriptor access modes sampled after confirmed admit-only write; no model requests needed. O_RDWR=2. This observation is for the isolated profile.','processes':rows,'secondProcess':{'exit':refused.returncode,'stdout':refused.stdout,'stderr':refused.stderr.strip()},'firstExit':p.returncode,'reopen':state}
  (root/'specs/evidence/rust-m2-final/single-writer.json').write_text(json.dumps(out,indent=2)+'\n')
  print([(x['exe'],x['profileDescriptors']) for x in rows],refused.stderr.strip())
 finally:
  if p.poll() is None:p.kill();p.wait()
