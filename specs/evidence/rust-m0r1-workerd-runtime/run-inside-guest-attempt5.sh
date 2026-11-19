#!/bin/sh

export PATH=/bin
busybox mount -t devtmpfs devtmpfs /dev
busybox mount -t proc proc /proc
busybox mount -t sysfs sysfs /sys
busybox ip link set lo up
printf 'W56_GUEST_KERNEL='
busybox uname -r
printf 'W56_WORKER_VERSION='
/bin/workerd --version
cd /scenario || busybox poweroff -f
/bin/workerd serve probe.capnp config &
probe=$!
probe_ready=0
for check in $(busybox seq 1 20); do
  if busybox wget -q -T 2 -O /tmp/probe http://127.0.0.1:8877/ready; then
    if [ "$(busybox cat /tmp/probe)" = WORKERD_PROBE ]; then
      probe_ready=1
      break
    fi
  fi
  if ! kill -0 "$probe" 2>/dev/null; then break; fi
  busybox sleep 1
done
printf 'W56_PROBE_READY=%s\n' "$probe_ready"
if kill -0 "$probe" 2>/dev/null; then kill -TERM "$probe"; fi
for _ in $(busybox seq 1 5); do
  if ! kill -0 "$probe" 2>/dev/null; then break; fi
  busybox sleep 1
done
if kill -0 "$probe" 2>/dev/null; then kill -KILL "$probe"; fi
wait "$probe"
printf 'W56_PROBE_EXIT=%s\n' "$?"
if [ "$probe_ready" != 1 ]; then
  printf 'W56_CASES_PASSED=0\nW56_SHUTDOWN=1\n'
  busybox poweroff -f
fi
/bin/workerd serve worker.capnp config &
worker=$!
printf 'W56_WORKER_PID=%s\n' "$worker"

passed=0
ready=0
for check in $(busybox seq 1 120); do
  if busybox wget -q -T 2 -O /tmp/ready http://127.0.0.1:8878/ready; then
    ready=1
    break
  fi
  if ! kill -0 "$worker" 2>/dev/null; then
    break
  fi
  busybox sleep 1
done
printf 'W56_READY=%s\n' "$ready"
if [ "$ready" = 0 ] && kill -0 "$worker" 2>/dev/null; then
  printf 'W56_PROCESS_WCHAN='
  busybox cat "/proc/$worker/wchan"
  printf '\nW56_PROCESS_STAT='
  busybox awk '{ print "state=" $3 ",utime=" $14 ",stime=" $15 }' "/proc/$worker/stat"
fi

if [ "$ready" = 1 ]; then
  for scenario in promise effect layer server; do
    printf 'W56_CASE_BEGIN=%s\n' "$scenario"
    if busybox wget -T 25 -O "/tmp/$scenario.json" "http://127.0.0.1:8878/case/$scenario"; then
      printf 'W56_CASE_JSON=%s\n' "$(busybox cat "/tmp/$scenario.json")"
      passed=$((passed + 1))
    else
      printf 'W56_CASE_FAILED=%s\n' "$scenario"
      break
    fi
    printf 'W56_CASE_END=%s\n' "$scenario"
  done
fi

if kill -0 "$worker" 2>/dev/null; then
  kill -TERM "$worker"
  for _ in $(busybox seq 1 8); do
    if ! kill -0 "$worker" 2>/dev/null; then break; fi
    busybox sleep 1
  done
  if kill -0 "$worker" 2>/dev/null; then
    printf 'W56_FORCED_KILL=1\n'
    kill -KILL "$worker"
  fi
fi
wait "$worker"
worker_exit=$?
printf 'W56_WORKER_EXIT=%s\n' "$worker_exit"
busybox wget -T 2 -O /tmp/after http://127.0.0.1:8878/ready >/tmp/refusal 2>&1
if busybox grep -qi 'connection refused' /tmp/refusal; then
  printf 'W56_LISTENER_REFUSED=1\n'
else
  printf 'W56_LISTENER_REFUSED=0\n'
  busybox cat /tmp/refusal
fi
printf 'W56_CASES_PASSED=%s\n' "$passed"
printf 'W56_SHUTDOWN=1\n'
busybox poweroff -f
