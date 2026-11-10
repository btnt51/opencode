"""Second real managed server, with independent private registration and data."""
explicit = None
debug_reap = reap


def reap(active=()):
    debug_reap(list(active) + ([explicit['child'].pid] if explicit else []))


def explicit_launch(request):
    global explicit
    profile = request['profile']
    environment = dict(os.environ, **request['environment_overlay'])
    for name in ['OPENCODE_CONFIG_DIR', 'XDG_STATE_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'TMPDIR', 'OPENCODE_TEST_HOME']:
        Path(environment[name]).mkdir(parents=True, exist_ok=True)
    explicit = dict(started=time.monotonic(), streams=[bytearray(), bytearray()], limited=False)
    child = subprocess.Popen([profile['executable'], '--no-env-file', '--preload', request['preload'], profile['entrypoint'], 'serve', '--service'], env=environment, cwd='/sandbox/cwd', stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    explicit['child'] = child
    capture = explicit

    def consume(pipe, index):
        while True:
            data = pipe.read(65536)
            if not data:
                break
            available = LIMIT - len(capture['streams'][index])
            capture['streams'][index].extend(data[:available])
            if len(data) > available:
                capture['limited'] = True
                child.kill()
        pipe.close()

    explicit['threads'] = [threading.Thread(target=consume, args=(pipe, index), daemon=True) for index, pipe in enumerate([child.stdout, child.stderr])]
    for thread in explicit['threads']:
        thread.start()
    return dict(namespace_pid=child.pid)


def explicit_finish():
    global explicit
    child = explicit['child']
    if child.poll() is None:
        child.terminate()
    timed_out = False
    try:
        code = child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        timed_out = True
        child.kill()
        code = child.wait()
    for thread in explicit['threads']:
        thread.join(timeout=1)
    if any(thread.is_alive() for thread in explicit['threads']):
        raise ValueError('undrained explicit server output')
    result = dict(stdout_base64=base64.b64encode(explicit['streams'][0]).decode(), stderr_base64=base64.b64encode(explicit['streams'][1]).decode(), exit_code=code if code >= 0 else None, signal=signal.Signals(-code).name if code < 0 else None, timed_out=timed_out, output_limited=explicit['limited'], elapsed_ms=int((time.monotonic()-explicit['started'])*1000))
    explicit = None
    return result
