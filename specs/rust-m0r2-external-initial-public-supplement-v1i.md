# Public tester supplement v1i — EX01–06

Same twelve cases. Correct callback operation and add actual endpoint evidence.
Decoded redirect: HTTP, hostname localhost or127.0.0.1, validated numeric port, no
username/password. Preserve hostname and normal resolution when requesting:
```ts
get(new URL("/external-unmatched", redirect), {
  headers: { Connection: "close" }, timeout: 3000,
}, responseHandler)
```
Require404 and fully consume response. During successful response capture public
response.socket.remoteAddress, remoteFamily, remotePort before closure. Validate once
at boundary: defined numeric address in127.0.0.0/8 or ::1; family IPv4/IPv6 maps4/6;
remote port equals validated callback port. No required address family.

Extend both records with endpoint:{address:string,family:4|6,port:number}.
probe404.endpoint is the actual successful socket. After guaranteed cancellation,
node:net.connect uses the same numeric address, family and port. Persist identical
refusal.endpoint, require actual ECONNREFUSED within3s. Timeout/accepted connection/
other error fails. Keep timestamps/order. Partial failures maynull as before, but
complete endpoints mandatory for PASS. Never infer IPv6 from IPv4 refusal.

Keep watchdog/cancellation/cleanup/error separation. Changed runner needs fresh strict,
current3/3regressions/readiness and complete native operation. Coordinator attempt7:
OWN_TEST_ATTEMPT=7; CLI --attempt 7; strict7.json is a new compiler run, not strict3 reuse.
