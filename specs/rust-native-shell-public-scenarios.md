# Native shell public scenarios v1.0.4

1 Success: ownedsubdirectory workdir, timeout5000. Python3 writes exactly131072 ASCIIE bytes tostderr BEFOREstdout; prints OUT, actualcwd, BASH_TEST_VALUE; confirmsstdinEOF; flushesstdout, writesbyte0xD0, sleeps0.15s, writesbytes0xAF/0x0A, sleeps0.3s, printsLAST. Expectedstdout addsЯ+LF immediatelybeforeLAST. Exactstdout/stderr, exit0/signalnull/flagsfalse, outputevent BEFOREcompletion.
2 Nonzero: `printf 'BEFORE\n'; printf 'ERR7\n' >&2; exit 7`. Exit7/signalnull/exactseparatestreams/notimeout/cancel.
3 Crash: `ulimit -c 0; kill -SEGV $$`. Exitnull/signal11/notimeout/cancel; agentalive.
4 Timeout: `printf 'READY\n'; (sleep 2; printf 'LEAK\n' > ABS_MARKER) & wait`, timeout200ms. timedOuttrue; markerabsentafter3s; ownedgroupgonebeforeterminalack.
5 Cancel: samecommand/timeout10000; afterREADY tool.output sendinterrupt/awaitSettlementtrue. cancelledtrue/interruptedexecution; markerabsentafter3s; sameprocessnexttextworks.
6 Disabled: providerattemptsshell `printf BAD > ABS_MARKER`, policy none; nochild/marker, sameprocessnexttextworks.

Originalcases1–5 use SAMEcommandstrings/environment; nativeworkdir→sourcecwd. Cwdcomparedagainstexpectedownedabsoluteprojectpath, noarbitrarypathnormalization. Native separateI/O vsoriginalcombinedoutput and signalstatusdifferences documented explicitly. Case6 isnativeprotection, not agentpermissionsclaimforauthenticateddirectoriginalshellHTTP.
