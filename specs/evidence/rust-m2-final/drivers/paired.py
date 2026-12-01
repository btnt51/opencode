from pathlib import Path
import tempfile,subprocess,http.client,os,json,threading,hashlib,time
from urllib.parse import urlsplit
from test_m2a_agent import Provider
from test_m2b_http import JSONLReader,SSEReader
ROOT=Path(__file__).resolve().parents[4]
SHA='c35a133d1dd629189f1d93e62c4819735b253eb2'
F=ROOT/'rust/target/epic3-frozen'/SHA
token='synthetic_epic3_local_loopback_gate_token'
def encode(frames):
 return [b'data: '+json.dumps(f).encode()+b'\n\n' for f in frames]+[b'data: [DONE]\n\n']
def frame(delta,finish=None):return {'choices':[{'index':0,'delta':delta,'finish_reason':finish}]}
def outcome(mode):
 responses=[encode([frame({'tool_calls':[{'index':0,'id':'r-c1','type':'function','function':{'name':'echo','arguments':'{"text":"echo-fixture"}'}}]}),frame({},'tool_calls'),{'choices':[],'usage':{'prompt_tokens':8,'completion_tokens':2}}]),encode([frame({'content':'final-é'}),frame({},'stop'),{'choices':[],'usage':{'prompt_tokens':15,'completion_tokens':3}}])]
 with tempfile.TemporaryDirectory(prefix='epic3-gate-') as name,Provider(responses=responses) as provider:
  pth=Path(name);args=[os.environ['OPENCODE_RUST_BIN'],mode,'--db',str(pth/'agent.db'),'--directory',str(pth),'--base-url',provider.url,'--model','test-model','--bun',os.environ['OPENCODE_BUN'],'--host',os.environ['OPENCODE_BRIDGE_HOST'],'--step-accounting','physical','--tool-policy','auto']
  if mode=='serve':args+=['--port','0']
  phases=[]
  for i in range(2):
   p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,'OPENCODE_RUST_HTTP_TOKEN':token})
   stream_conn=None;events=[]
   try:
    jr=JSONLReader(p.stdout);ready=jr.next(70);assert ready['event']=='ready';record={'readyProtocol':ready['protocol'],'commands':[],'events':events};phases.append(record)
    if mode=='serve':
     port=urlsplit(ready['url']).port
     if i==0:
      stream_conn=http.client.HTTPConnection('127.0.0.1',port,timeout=60);stream_conn.request('GET','/experimental/m2/events',headers={'Authorization':'Bearer '+token})
      stream_res=stream_conn.getresponse();assert stream_res.status==200;sr=SSEReader(stream_res,stream_conn);kind,_=sr.next(60);assert kind=='connected'
    def op(name,**fields):
     q={'op':name,'id':name,**fields}
     if mode=='serve':
      c=http.client.HTTPConnection('127.0.0.1',port,timeout=60);c.request('POST','/experimental/m2/command',body=json.dumps(q).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'});r=c.getresponse();reply=json.loads(r.read());assert r.status==200,reply;c.close()
     else:
      p.stdin.write(json.dumps(q).encode()+b'\n');p.stdin.flush()
      while True:
       reply=jr.next(60)
       if reply.get('id')==name:break
       events.append(reply)
     record['commands'].append({'request':q,'reply':reply});assert reply['ok'],reply;return reply['result']
    s={'sessionID':'same-session'}
    if i==0:
     op('session.create',**s);op('session.prompt',**s,itemID='same-prompt',text='Use the echo fixture.')
     while not any(e.get('event')=='execution.period.settled' for e in events):
      e=jr.next(60) if mode=='agent' else sr.next(60)[1];events.append(e)
    h=op('session.history',**s)
    assert h['lastExecution']['status']=='completed'
    if i==0:before=h
    else:assert h==before
    op('close');assert p.wait(10)==0;record['exit']=p.returncode
   finally:
    if stream_conn:stream_conn.close()
    if p.poll() is None:p.kill();p.wait()
    for fd in [p.stdin,p.stdout,p.stderr]:fd.close()
  m=before['messages'];assert [r['role'] for r in m]==['user','assistant','tool','assistant'];assert m[1]['tool_calls'][0]['id']==m[2]['tool_call_id']=='r-c1';assert m[2]['content']=='JS:echo-fixture' and m[3]['content']=='final-é'
  assert [m[k]['usage']['totalTokens'] for k in [1,3]]==[10,18]
  requests=[{'path':r[0],'body':r[2]} for r in provider.requests];assert len(requests)==2
  assert [x['function']['name'] for x in requests[0]['body']['tools']]==['echo']
  assert requests[1]['body']['messages'][-1]['tool_call_id']=='r-c1' and all('usage' not in row for row in requests[1]['body']['messages'])
  return {'phases':phases,'requests':requests},before
res={}
for surface in ['agent','serve']:
 data,h=outcome(surface);res[surface]=data
 if surface=='agent':first=h
 else:assert h==first
out={'build':'../rust-m2-active-tool-cancel/build.json','candidate':SHA,'profile':'physical, auto, shared prompt/model/provider fixture; independent temporary profiles. Each transport reopened its own durable store.','identicalPublicHistory':True,**res}
p=ROOT/'specs/evidence/rust-m2-final/paired-gate.json'
p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print('PASS JSONL/HTTP prompt -> tool -> answer -> restart, exact history equality, 2 model requests per profile')
