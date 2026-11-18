# Configured platform and runtime support

M0.36.r01 / story1-014 freezes source-declared release lanes at Original commit `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, application2.0.16. The24-row union has12 Bun CLI,5 Node SEA,6 desktop and1 managed Workerd configuration. It is not a Cartesian product or a universal SDK support promise.

| ID | Lane | OS | Arch | Libc | CPU | Runtime/version | Bundled CLI |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B01 | bun-cli | linux | arm64 | glibc | default | bun/1.4.2 | not applicable |
| B02 | bun-cli | linux | x64 | glibc | default | bun/1.4.2 | not applicable |
| B03 | bun-cli | linux | x64 | glibc | baseline | bun/1.4.2 | not applicable |
| B04 | bun-cli | linux | arm64 | musl | default | bun/1.4.2 | not applicable |
| B05 | bun-cli | linux | x64 | musl | default | bun/1.4.2 | not applicable |
| B06 | bun-cli | linux | x64 | musl | baseline | bun/1.4.2 | not applicable |
| B07 | bun-cli | darwin | arm64 | not-applicable | default | bun/1.4.2 | not applicable |
| B08 | bun-cli | darwin | x64 | not-applicable | default | bun/1.4.2 | not applicable |
| B09 | bun-cli | darwin | x64 | not-applicable | baseline | bun/1.4.2 | not applicable |
| B10 | bun-cli | windows | arm64 | not-applicable | default | bun/1.4.2 | not applicable |
| B11 | bun-cli | windows | x64 | not-applicable | default | bun/1.4.2 | not applicable |
| B12 | bun-cli | windows | x64 | not-applicable | baseline | bun/1.4.2 | not applicable |
| N01 | node-sea-cli | linux | arm64 | glibc | not-applicable | node/26.4.0 | not applicable |
| N02 | node-sea-cli | linux | x64 | glibc | not-applicable | node/26.4.0 | not applicable |
| N03 | node-sea-cli | darwin | arm64 | not-applicable | not-applicable | node/26.4.0 | not applicable |
| N04 | node-sea-cli | windows | arm64 | not-applicable | not-applicable | node/26.4.0 | not applicable |
| N05 | node-sea-cli | windows | x64 | not-applicable | not-applicable | node/26.4.0 | not applicable |
| D01 | desktop | darwin | arm64 | not-applicable | not-applicable | electron/44.4.3 | B07 |
| D02 | desktop | darwin | x64 | not-applicable | not-applicable | electron/44.4.3 | B09 |
| D03 | desktop | windows | arm64 | not-applicable | not-applicable | electron/44.4.3 | B10 |
| D04 | desktop | windows | x64 | not-applicable | not-applicable | electron/44.4.3 | B12 |
| D05 | desktop | linux | x64 | glibc | not-applicable | electron/44.4.3 | B03 |
| D06 | desktop | linux | arm64 | glibc | not-applicable | electron/44.4.3 | B01 |
| W01 | sdk-workerd | not-applicable | not-applicable | not-applicable | not-applicable | workerd/unpinned | not applicable |

Bun raw dimensions remain separate from normalized labels: raw win32 maps to windows; omitted Linux ABI maps to glibc; avx2 false identifies baseline artifacts. Default CPU is a configuration label, not an independently tested instruction-set floor. Windows/Darwin libc is not-applicable. Desktop mappings preserve the selected bundled CLI variant.

Node SEA macOS x64 is excluded by this baseline build configuration. Managed Workerd describes the documented Durable Object SDK host; its production runtime version and host OS/architecture are not pinned by these declarations. Electron44.4.3 is a declared package pin; packaging tooling and development Workerd dependencies do not become observed production versions.

All24 runtime_evidence values remain unestablished. G01 leaves native minimum OS versions open; G02 leaves managed production version open; G03 requires build/start/version/exit observations; G04 requires capabilities; G05 defers runner availability and blockers. Owners are M0.36.r02, r03 and r04. Configuration is not evidence of a successful build, startup, exit, capability or unavailable runner.

[Candidate inventory](evidence/rust-m0r1-platform-support/candidate1.json) matches the [independently frozen expectation](evidence/rust-m0r1-platform-support/expected-bundle1.json). [Public anchors](evidence/rust-m0r1-platform-support/public-anchors1.json) distinguish eight Original source authorities from the separate inventory document authority, all describing the same baseline. [Publication status](evidence/rust-m0r1-platform-support/public-status1.json) records historical candidate status. Later acceptance is a separate receipt bound to unchanged hashes, rather than mutation of the snapshot.

This qualification covers only the r01 declaration freeze. Parent M0.36, platform runtime acceptance and dependent gates remain unchanged. No Original execution, new runtime tests or platform simulation was performed.
