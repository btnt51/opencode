# Public tester brief v1.1 — M1F

Analyst clarification v1.1 (same IDs): M1F-02 record valid if reply OR event;
extra fields compatible. In particular {stream:"s",seq:0,event:{},id:"metadata"}
must forward without protocolfailure. No undocumented private-record testing.
M1F-03 SIGINT/TERM requires terminated AND REAPED within5s: same-identity zombie
fails. Record /proc PIDstart identity; disappearance or replacement proves original
gone. Protocol close/EOF preserve60s constructor+separate5scleanup: public legacy
factory awaits6000ms before returning asyncdispose writingmarker. Pipeline open
thenclose withoutawaitingopen, repeatEOF. Require successfulopen/drain, closeack
whereapplicable, disposalmarker andexit0. Do not apply5s signal deadline here.
M1F-04 parentSIGKILL permits zombie but must matchoriginalPIDstart identity.

Blackbox process-supervisor qualification. Return plan FIRST. Own only
rust/e2e/test_m1f_supervisor.py and fixtures/m1f/**. No production/dependency reads,
network/providers/secrets. Not alone; preserve existing edits.

M1F-01 Start `opencode-rust bridge --bun ABS_EXECUTABLE --host ABS_SCRIPT`.
Executable receives script as firstarg: own Python hosts may use absolute Python;
realhost uses supplied Bun/main. Host fixture can write PID marker, readinput,
then exit17/exit0/be killed. Unexpected exit while input open and no close/EOF
requested -> exactly1 null-ID HOST_FAILED diagnostic and nonzero supervisor exit
within5s. Preserve prior valid replies. No replay/restart: startup/sideeffect
counter remains1. Oldhandles die with process.

M1F-02 Public replies {id:null|string|safeinteger,ok:true,result:JSON} or
{id,ok:false,error:{code:string,message:string}}; events {stream:string,
seq:nonnegative_safe_integer,event:object}. Invalid UTF8/JSON, nonobject/invalid
envelope -> null-ID HOST_PROTOCOL_ERROR/nonzero within5s. Error nonempty, no
offending sentinel/body/stack; malformed bytes never publicstdout. Valid final
reply without LF accepted/normalized. Incomplete fragmentEOF fails. Above1048576
bytes excludingLF -> FRAME_TOO_LARGE. No undocumented private-record testing.

M1F-03 Linux SIGINT/SIGTERM only supervisor -> nonzero and direct host
terminated/reaped within5s. No signal asyncfinalizer promise. Protocol close/EOF
still await cleanup; retain realhost fixture proving distinction. Closing stdout
must not strand host. Exercise termination with blocked pipe traffic, no reading
stdout; diagnostics besteffort when unread. Fixtureheld descriptors cannot
indefinitely postpone supervisor exit after directhost dies.

M1F-04 Linuxonly: after PID/start marker, SIGKILL ONLY supervisor; directhost
nonrunning within5s inclCPUbusy. PID identity and /proc states; dead/zombie counts
nonrunning here, deadparent not requiredreap. Tests clean ownremainingprocesses.
No arbitrarydescendant/nonLinuxforceddeath guarantee.

M1F-05 Env OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST identify real
artifacts. From rust/: `PYTHONPATH=e2e python3 -m unittest test_m1f_supervisor`.
Bound reads/waits, keep temp sources/workdirs untilcleanup. Separate stdout/stderr,
assert sanitized public results. Coordinator runs110retained. Preserve graceful
close/EOF, existing limits/isolation. No weakening assertions for implementation.
