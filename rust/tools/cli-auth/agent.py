"""Bounded pipe/PTY request extension loaded inside the accepted namespace."""
import errno
import fcntl
import pty
import re
import struct
import termios


def auth_cli(request):
    terminal = request['stream_mode'] == 'pty'
    master = None
    slave = None
    environment = dict(os.environ)
    for key, value in request.get('environment_overlay', {}).items():
        if value is None:
            environment.pop(key, None)
        else:
            environment[key] = value
    if terminal:
        environment['TERM'] = 'xterm-256color'
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 100, 0, 0))
        attributes = termios.tcgetattr(slave)
        attributes[3] &= ~(termios.ECHO | termios.ECHONL)
        termios.tcsetattr(slave, termios.TCSANOW, attributes)
    profile = request['profile']
    command = [profile['executable'], '--no-env-file', '--preload', request['preload'], profile['entrypoint']] + request['argv']
    started = time.monotonic()
    child = subprocess.Popen(command, env=environment, cwd='/sandbox/cwd', stdin=slave if terminal else subprocess.DEVNULL, stdout=slave if terminal else subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    if terminal:
        os.close(slave)
    emit(dict(event='launch', namespace_pid=child.pid, member_index=0, started_ms=int((started-request['epoch'])*1000)))
    selector = selectors.DefaultSelector()
    selector.register(master if terminal else child.stdout, selectors.EVENT_READ, 0)
    selector.register(child.stderr, selectors.EVENT_READ, 1)
    output = [bytearray(), bytearray()]
    chunks = []
    sent = []
    next_action = 0
    search_start = [0, 0]
    timed_out = False
    limited = False
    deadline = started + request['timeout_ms']/1000
    try:
        while selector.get_map() or child.poll() is None:
            if time.monotonic() >= deadline:
                timed_out = True
                if child.poll() is None:
                    child.kill()
                break
            for key, _ in selector.select(.02):
                try:
                    data = os.read(key.fd, 65536)
                except OSError as error:
                    if terminal and key.data == 0 and error.errno == errno.EIO:
                        data = b''
                    else:
                        raise
                if not data:
                    selector.unregister(key.fileobj)
                    continue
                available = LIMIT - len(output[key.data])
                bounded = data[:available]
                offset = len(output[key.data])
                output[key.data].extend(bounded)
                chunks.append(dict(stream='stdout' if key.data == 0 else 'stderr', offset=offset, length=len(bounded), at_ms=int((time.monotonic()-started)*1000)))
                if len(data) > available:
                    limited = True
                    if child.poll() is None:
                        child.kill()
                if terminal and next_action < len(request['input_actions']):
                    action = request['input_actions'][next_action]
                    text = re.sub(rb'\x1b\[[0-?]*[ -/]*[@-~]', b'', bytes(output[key.data][search_start[key.data]:])).decode(errors='replace')
                    if action['wait'] in text:
                        payload = base64.b64decode(action['bytes_base64'])
                        os.write(master, payload)
                        sent.append(dict(wait=action['wait'], bytes_base64=action['bytes_base64'], at_ms=int((time.monotonic()-started)*1000)))
                        next_action += 1
                        search_start = [len(value) for value in output]
            if limited:
                break
        code = child.wait(timeout=5)
        result = dict(stdout_base64=base64.b64encode(output[0]).decode(), stderr_base64=base64.b64encode(output[1]).decode(), exit_code=code if code >= 0 else None, signal=signal.Signals(-code).name if code < 0 else None, timed_out=timed_out, output_limited=limited, elapsed_ms=int((time.monotonic()-started)*1000), chunks=chunks)
        if terminal:
            result['pty'] = dict(rows=24, columns=100, stdin_is_tty=True, stdout_is_tty=True, stderr_is_tty=False, echo=False, term='xterm-256color', inputs=sent, all_inputs_sent=next_action == len(request['input_actions']))
        return result
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
        selector.close()
        if terminal:
            os.close(master)
        else:
            child.stdout.close()
        child.stderr.close()


def reserved_port(request):
    global auth_reserved_socket
    auth_reserved_socket = socket.socket()
    auth_reserved_socket.bind(('127.0.0.1', request['port']))
    return dict(url='http://127.0.0.1:' + str(auth_reserved_socket.getsockname()[1]))
