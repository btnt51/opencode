# Platform declaration contract v1.1

Schema_version1/task_id M0.36.r01/story_id story1-014; baseline `{commit:3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a,application_version:2.0.16}`, scope configured-release-and-declared-managed-runtime, claim_kind K. Inventory rows24, exclusions, gaps, qualification `{declaration_freeze:candidate,parent_m036_accepted:false,platform_runtime_accepted:false}`. Source-only, no new Original/runtime tests.

TupleRow fields: id,lane,os,arch,libc,cpu_variant,release_target,runtime,runtime_version,version_role,host_kind,bundled_cli_id,anchor_ids,raw_build_dimensions,runtime_evidence:unestablished,handoff `{execution:M0.36.r02,capabilities:M0.36.r03,availability:M0.36.r04}`. Use null for unavailable target/version/bundled CLI; literal not-applicable for inapplicable dimensions. Default CPU is a configured variant label, not a tested instruction-set guarantee.

Bun rows: lane bun-cli/runtime bun/version1.4.2/version_role declared-toolchain/host_kind native/bundled_cli_id null. Raw dimensions `{os,arch,abi,avx2}`: Windows raw os win32, otherwise normalized os; abi musl forB04–06, null otherwise; avx2 false forB03/B06/B09/B12, null otherwise. Raw null means omitted declaration, not unknown normalized libc. Non-Bun raw_build_dimensions null.

| ID | OS | Arch | Libc | CPU | release_target |
| --- | --- | --- | --- | --- | --- |
| B01 | linux | arm64 | glibc | default | opencode-linux-arm64 |
| B02 | linux | x64 | glibc | default | opencode-linux-x64 |
| B03 | linux | x64 | glibc | baseline | opencode-linux-x64-baseline |
| B04 | linux | arm64 | musl | default | opencode-linux-arm64-musl |
| B05 | linux | x64 | musl | default | opencode-linux-x64-musl |
| B06 | linux | x64 | musl | baseline | opencode-linux-x64-baseline-musl |
| B07 | darwin | arm64 | not-applicable | default | opencode-darwin-arm64 |
| B08 | darwin | x64 | not-applicable | default | opencode-darwin-x64 |
| B09 | darwin | x64 | not-applicable | baseline | opencode-darwin-x64-baseline |
| B10 | windows | arm64 | not-applicable | default | opencode-windows-arm64 |
| B11 | windows | x64 | not-applicable | default | opencode-windows-x64 |
| B12 | windows | x64 | not-applicable | baseline | opencode-windows-x64-baseline |

Node rows: lane node-sea-cli/runtime node/version26.4.0/version_role declared-sea-runtime/host native/CPU not-applicable/bundled CLI null.

| ID | OS | Arch | Libc | release_target |
| --- | --- | --- | --- | --- |
| N01 | linux | arm64 | glibc | linux-arm64 |
| N02 | linux | x64 | glibc | linux-x64 |
| N03 | darwin | arm64 | not-applicable | darwin-arm64 |
| N04 | windows | arm64 | not-applicable | windows-arm64 |
| N05 | windows | x64 | not-applicable | windows-x64 |

Desktop rows: lane desktop/runtime electron/version44.4.3/version_role declared-package-pin/host native/CPU not-applicable.

| ID | OS | Arch | Libc | release_target | bundled_cli_id |
| --- | --- | --- | --- | --- | --- |
| D01 | darwin | arm64 | not-applicable | aarch64-apple-darwin | B07 |
| D02 | darwin | x64 | not-applicable | x86_64-apple-darwin | B09 |
| D03 | windows | arm64 | not-applicable | aarch64-pc-windows-msvc | B10 |
| D04 | windows | x64 | not-applicable | x86_64-pc-windows-msvc | B12 |
| D05 | linux | x64 | glibc | x86_64-unknown-linux-gnu | B03 |
| D06 | linux | arm64 | glibc | aarch64-unknown-linux-gnu | B01 |

W01: lane sdk-workerd/runtime workerd/host managed-durable-object; os/arch/libc/CPU not-applicable; target/version/bundled CLI null; version_role production-version-unpinned. Both documented SDK Workerd entrypoints, no deployment execution or universal SDK runtime support.

X01 excludes node-sea-cli/darwin/x64: baseline Node26.4SEA build configuration rejects it; no supported row. Required open gaps: G01 native23 minimum OS versions unpinned→r02; G02 W01 production version unpinned→r02; G03 all24 build/start/version/exit observations unestablished→r02; G04 all24 capabilities unestablished→r03; G05 all24 availability/blocker determination deferred→r04.

Expected bundle `{schema_version,task_id,inventory,anchors}` independently source-reviewed/frozen before candidate. Candidate equals `/inventory`; public anchors mirror `/anchors`. Anchor fields anchor_id,authority_kind,document_commit,git_blob_oid,sha256,declared_baseline_commit,claim_ids,facts; no production paths/symbols/excerpts. S01–08 original-source authority at Original commit3c50; S09 migration-inventory document authority e2015c50a85436a992c0997bcd9259e6dd344692/blobf9fdee8e2638ec06ac4872ebb5c8aa1e9637abd2/SHAee0de1d602be5263ae395fc87c9fdc41c7b351ee53fed3813afe86ac2d772334, describing same Original baseline. Declaration/runtime pins retain distinct roles; tooling versions do not become observed runtime pins.

Public status is a publication snapshot with candidate status and exact candidate/expected/anchor refs. A separate later final accepted receipt refers to unchanged hashes; statuses differ by role, not contradiction. Public QA does not read private qualification. Parent/runtime/dependent gates remain unchanged; onlyr01 can be qualified.

Access manifest decode[{path,sha256,role}], hashOnly[{path,sha256}], formats{path:json|markdown-utf8}, candidate/expected Ref `{path,sha256,pointer}`. Empty pointer whole document; expected pointer /inventory. All collections unordered; normalize both comparison sides; identities unique. Iterate exact supplied paths, role free descriptive, no guessed fields/files/qualification. Hash-only source bytes never decoded/imported/executed. Scope prose manual, no substring/case classification. Read-only stdlib checks from non-root working directory; first failure stops without retry. No helper/test/app/runtime execution.
