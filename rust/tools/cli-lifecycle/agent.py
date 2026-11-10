"""Persistent private-namespace executor for the closed lifecycle matrix."""
import base64
import ctypes
import http.client
import json
import os
from pathlib import Path
import selectors
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit

LIMIT=1048576
if ctypes.CDLL(None).prctl(36,1,0,0,0)!=0:sys.exit(1)
fixtures=[]
def emit(value):
    print(json.dumps(value,separators=(',',':')),flush=True)
def reap(active=()):
    for path in Path('/proc').iterdir():
        if not path.name.isdigit() or int(path.name) in active:continue
        try:
            fields=(path/'stat').read_text().rsplit(')',1)[1].split()
            if int(fields[1])==os.getpid():os.waitpid(int(path.name),os.WNOHANG)
        except (OSError,ChildProcessError):pass

def cli(request):
    epoch=request['epoch'];children=[];selector=selectors.DefaultSelector()
    for member_index,member in enumerate(request['members']):
        profile=member['profile']
        command=[profile['executable']]
        if profile['id']=='s':command+=['--no-env-file','--preload',member['preload'],profile['entrypoint']]
        started=int((time.monotonic()-epoch)*1000)
        child=subprocess.Popen(command+member['argv'],env=dict(os.environ),cwd='/sandbox/cwd',stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        item=dict(child=child,started=started,ended=None,streams=[bytearray(),bytearray()],timed_out=False,output_limited=False)
        children.append(item)
        emit(dict(event='launch',namespace_pid=child.pid,member_index=member_index,started_ms=started))
        for index,stream in enumerate([child.stdout,child.stderr]):selector.register(stream,selectors.EVENT_READ,(item,index))
    while selector.get_map() or any(item['child'].poll() is None for item in children):
        now=time.monotonic()
        for item in children:
            child=item['child']
            # The deadline covers pipe draining even after the direct CLI exits.
            # Keep its observed exit code/signal and termination timestamp intact.
            if (child.poll() is None or any(key.data[0] is item for key in selector.get_map().values())) and (now-epoch-item['started']/1000>=180 or item['output_limited']):
                item['timed_out']=not item['output_limited']
                if child.poll() is None:child.kill()
                for stream in [child.stdout,child.stderr]:
                    if stream.closed:continue
                    try:selector.unregister(stream)
                    except KeyError:pass
                    stream.close()
            if child.poll() is not None and item['ended'] is None:item['ended']=int((now-epoch)*1000)
        for key,_ in selector.select(.01):
            item,index=key.data
            data=os.read(key.fileobj.fileno(),65536)
            if not data:selector.unregister(key.fileobj);continue
            available=LIMIT-len(item['streams'][index]);item['streams'][index].extend(data[:available])
            emit(dict(event='output',member_index=children.index(item),stream=index,bytes_base64=base64.b64encode(data[:available]).decode()))
            if len(data)>available:item['output_limited']=True
        reap([item['child'].pid for item in children])
    selector.close();results=[]
    for item in children:
        child=item['child'];code=child.wait();child.stdout.close();child.stderr.close()
        ended=item['ended'] if item['ended'] is not None else int((time.monotonic()-epoch)*1000)
        results.append(dict(stdout_base64=base64.b64encode(item['streams'][0]).decode(),stderr_base64=base64.b64encode(item['streams'][1]).decode(),exit_code=code if code>=0 else None,signal=signal.Signals(-code).name if code<0 else None,timed_out=item['timed_out'],output_limited=item['output_limited'],started_ms=item['started'],ended_ms=ended,elapsed_ms=ended-item['started']))
    reap()
    return results

def request_http(request):
    started=time.monotonic();status=None;headers=[];body=b'';error=None;connection=None
    try:
        parsed=urlsplit(request['url'])
        # RPC is internal, but keep every network destination within private loopback.
        if parsed.scheme!='http' or parsed.hostname not in ('127.0.0.1','127.0.0.2','::1'):raise ValueError('nonprivate destination')
        connection=http.client.HTTPConnection(parsed.hostname,parsed.port,timeout=5)
        connection.request(request['method'],parsed.path or '/',body=base64.b64decode(request['body_base64']),headers=dict(request['headers']))
        response=connection.getresponse();status=response.status
        headers=sorted([(name.lower(),value) for name,value in response.getheaders()],key=lambda item:item[0])
        body=response.read(LIMIT+1)
        if len(body)>LIMIT:body=body[:LIMIT];error='output_limit'
    except (TimeoutError,socket.timeout):error='timeout'
    except (OSError,http.client.HTTPException,ValueError):error='transport'
    finally:
        if connection:connection.close()
    return dict(status=status,headers=headers,body_base64=base64.b64encode(body).decode(),error=error,elapsed_ms=int((time.monotonic()-started)*1000))

emit(dict(event='boot',namespace_pid=os.getpid(),pid_namespace=os.readlink('/proc/self/ns/pid'),network_namespace=os.readlink('/proc/self/ns/net')))
for line in sys.stdin:
    try:
        request=json.loads(line);reap()
        if request['action']=='cli':result=cli(request)
        elif request['action']=='http':result=request_http(request['request'])
        elif request['action']=='fixture':
            code="import socket,time;s=socket.socket();s.bind(('127.0.0.1',41001));s.listen(1);print('ready',flush=True);time.sleep(600)"
            child=subprocess.Popen(['/usr/bin/python3','-I','-B','-c',code],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            fixtures.append(child)
            result=dict(namespace_pid=child.pid,ready=child.stdout.readline()==b'ready\n')
            child.stdout.close()
        elif request['action']=='reap':reap();result=True
        elif request['action']=='quit':emit(dict(event='result',value=True));break
        else:raise ValueError('unknown action')
        emit(dict(event='result',value=result))
    except Exception:emit(dict(event='failure',code='capture_failed'))
