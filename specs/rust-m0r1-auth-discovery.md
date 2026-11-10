# Auth CLI discovery checkpoint — 10 November 2026

Status: discovery complete; **auth qualification, native Rust auth parity and M0 remain open**.
Pinned TypeScript baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

The actual phase2-r3 capture completed 4 scenarios, 12 CLI calls and 36 HTTP
operations. Phase3-r1 completed 2 scenarios, 7 CLI calls and 20 HTTP operations.
These pilots establish deterministic owned fixtures and settle unknown public
behavior before the complete 88-case auth qualification. They do not replace it.

Observed: terminal key input, command login, OAuth auto/code success and failures,
expiry, loopback well-known discovery, typed form values/defaults/conditions and
invalid-answer rejection. Invalid forms leave the authorize-input marker and
credential state unchanged. Pending OAuth/command cancellation exits0 with
`Canceled`; account-picker prompt cancellation previously exited130 with
`Cancelled`. These paths must have separate expectations.

Phase2 raw SHA256: `ddd7244126a375ae4b6bc1ba66d8f84b3a86bdeb8c6485ec16a8198ec864b328`.
Phase3 raw SHA256: `21b91d05ed7c7b9d40a7af614cf43495246044510c1fa93ba6ac9bb51ae71f18`.
Independent physical audits found all 1180/1100 reported paths and 41/27 process
generations absent respectively. Both captures verified 663 preserved inputs,
7908 baseline records and 1485 resolved/native inputs unchanged.

[Evidence manifest](evidence/rust-m0r1-auth-discovery/manifest.json) binds gzip
archives, uncompressed hashes, original modes and lengths. All73 archived files
passed decompression/hash/length verification. Failed attempts remain included:
the first adapter failed after cleanup; two subsequent fixture attempts supplied
a file where V2 configuration requires a plugin directory. A directory with
`package.json` and `server.js` resolved admission without changing the application.
Runtime overlays and browser stubs use only owned synthetic inputs; no live
provider requests or actual user credentials were used.

Next gate: freeze the paired public/private briefs and finite88-case operation
catalog; implement capture and fresh-context independent tests; execute all88
cases, required checks and final review. No new M2/M3 functionality starts here.
