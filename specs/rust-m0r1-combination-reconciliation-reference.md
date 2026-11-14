# M0.30.r03 — finite combinations reconciliation

Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`; attempt1/14. Existing M0.02 inventory only.
40 top-level items:10profiles+6globals+4runtimeinputs+8channels+12targets.
These are documentary joins, not40executions or a Cartesian product. Source keys,
exact hashes and safe selected material are in [references1](evidence/rust-m0r1-combination-reconciliation/references1.json).
A `KEY:/pointer` resolves against that source. Original operations, finite members
and accepted K/literal/related/composed N limits remain authoritative.

## profiles

| ID | Inventory; finite members | Authority or owned gap | Scope |
| --- | --- | --- | --- |
| `profile:option-rules` | `M:/profiles/0`; `M:/cases/959/operation` | R05:/profile_verdict | K/N finite accepted members only |
| `profile:config-location` | `M:/profiles/1`; `M:/cases/960/operation` | A14:/; A15:/; A16:/captures | K/N finite accepted members only |
| `profile:env-paths` | `M:/profiles/2`; `M:/cases/961/operation` | A14:/; A15:/; A16:/captures | K/N finite accepted members only |
| `profile:auth-config` | `M:/profiles/3`; `M:/cases/962/operation` | A17:/profile_reference | K/N finite accepted members only |
| `profile:service-channels` | `M:/profiles/4`; `M:/cases/963/operation` | A18:/channel_reference | K/N finite accepted members only |
| `profile:plugin-cold` | `M:/profiles/5`; `M:/cases/964/operation` | A19:/residual_references/cold | K/N finite accepted members only |
| `profile:plugin-remote` | `M:/profiles/6`; `M:/cases/965/operation` | A20:/remote_profile | K/N finite accepted members only |
| `profile:connections` | `M:/profiles/7`; `M:/cases/966/operation` | R06:/profile_verdict | K/N finite accepted members only |
| `profile:platforms` | `M:/profiles/8`; `M:/cases/967/operation` | known_gap:M0.36:profile:platforms; M:/cases/967 | K/N finite accepted members only |
| `profile:runtime-build-inputs` | `M:/profiles/9`; `M:/cases/968/operation` | FW:/; FWB:/; FWN:/captures | K/N finite accepted members only |

## globals

| ID | Inventory; finite members | Authority or owned gap | Scope |
| --- | --- | --- | --- |
| `global:help` | `M:/globals/0`; `M:/globals/0/cases` | FW:/; R05:/profile_verdict | Historical accepted_help_only; current member cases accepted; print-logs has one logical identity |
| `global:version` | `M:/globals/1`; `M:/globals/1/cases` | FW:/; R05:/profile_verdict | Historical missing_behavior; current member cases accepted; print-logs has one logical identity |
| `global:wizard` | `M:/globals/2`; `M:/globals/2/cases` | FW:/; R05:/profile_verdict | Historical missing_behavior; current member cases accepted; print-logs has one logical identity |
| `global:completions` | `M:/globals/3`; `M:/globals/3/cases` | FW:/; R05:/profile_verdict | Historical missing_behavior; current member cases accepted; print-logs has one logical identity |
| `global:log-level` | `M:/globals/4`; `M:/globals/4/cases` | FW:/; R05:/profile_verdict | Historical missing_behavior; current member cases accepted; print-logs has one logical identity |
| `global:print-logs` | `M:/globals/5`; `M:/globals/5/cases` | FW:/; R05:/profile_verdict | Historical missing_behavior; current member cases accepted; print-logs has one logical identity |

## runtime_inputs

| ID | Inventory; finite members | Authority or owned gap | Scope |
| --- | --- | --- | --- |
| `root_name_build_override` | `M:/runtime_inputs/0`; `CLI:/runtime_inputs/0` | FW:/; FWB:/ | K/N finite accepted members only |
| `version_build_value_or_local` | `M:/runtime_inputs/1`; `CLI:/runtime_inputs/1` | FW:/; FWB:/ | K/N finite accepted members only |
| `channel_build_value_or_local` | `M:/runtime_inputs/2`; `CLI:/runtime_inputs/2` | FW:/; FWB:/ | K/N finite accepted members only |
| `artifact_build_value_or_cli` | `M:/runtime_inputs/3`; `CLI:/runtime_inputs/3` | FW:/; FWB:/ | K/N finite accepted members only |

## build_channels

| ID | Inventory; finite members | Authority or owned gap | Scope |
| --- | --- | --- | --- |
| `latest` | `M:/build_channels/0`; `ART:/artifacts/0` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 cc76b6c3fcbe5d61937632483902cdfea7d7ecce77c93aa8414cc49e580d71cb; source/local != compiledlocal |
| `dev` | `M:/build_channels/1`; `ART:/artifacts/1` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 659d8b9cbed4783aba3da374d30c47ca5f1cd472803634e045f9f657200c5a78; source/local != compiledlocal |
| `beta` | `M:/build_channels/2`; `ART:/artifacts/2` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 67a50150f677e0dfc643afb0f12158715e1911d21265b5d141185d03dd963103; source/local != compiledlocal |
| `next` | `M:/build_channels/3`; `ART:/artifacts/3` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 b40cae1a3cb3192db4fb748244b88e4e87e6bc3aa3d35483d89af9d1f3ef5c40; source/local != compiledlocal |
| `local` | `M:/build_channels/4`; `ART:/artifacts/4` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 03b8643597dcf5103525672a5b0534e0330251dfcd171e5378d82ddccad1d9d3; source/local != compiledlocal |
| `prod` | `M:/build_channels/5`; `ART:/artifacts/5` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 199b097e269778ee41751cdd23575303a8610f99d0a88e9e59c55d52dcd64b8e; source/local != compiledlocal |
| `feature/a` | `M:/build_channels/6`; `ART:/artifacts/6` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 58d1d5c2e796bece5013f7f3cc589b8c7050726b61ba867726ef97ceb272d725; source/local != compiledlocal |
| `feature?a` | `M:/build_channels/7`; `ART:/artifacts/7` | A17:/profile_reference; A18:/channel_reference; FWB:/artifacts | Accepted genuine artifact SHA256 f33cdd3b4109d2cbf1b2c2a2aa92f517571c157d251fb654e9896d73eef278ab; source/local != compiledlocal |

## release_targets

| ID | Inventory; finite members | Authority or owned gap | Scope |
| --- | --- | --- | --- |
| `target:01` | `M:/release_targets/0`; `INV:/release_targets/0` | known_gap:M0.36:target:01; M:/cases/967 | {"os":"darwin","arch":"arm64","abi":null,"avx2":null}; runtime unqualified |
| `target:02` | `M:/release_targets/1`; `INV:/release_targets/1` | known_gap:M0.36:target:02; M:/cases/967 | {"os":"darwin","arch":"x64","abi":null,"avx2":false}; runtime unqualified |
| `target:03` | `M:/release_targets/2`; `INV:/release_targets/2` | known_gap:M0.36:target:03; M:/cases/967 | {"os":"darwin","arch":"x64","abi":null,"avx2":null}; runtime unqualified |
| `target:04` | `M:/release_targets/3`; `INV:/release_targets/3` | known_gap:M0.36:target:04; M:/cases/967 | {"os":"linux","arch":"arm64","abi":null,"avx2":null}; runtime unqualified |
| `target:05` | `M:/release_targets/4`; `INV:/release_targets/4` | known_gap:M0.36:target:05; M:/cases/967 | {"os":"linux","arch":"arm64","abi":"musl","avx2":null}; runtime unqualified |
| `target:06` | `M:/release_targets/5`; `INV:/release_targets/5` | known_gap:M0.36:target:06; M:/cases/967 | {"os":"linux","arch":"x64","abi":null,"avx2":false}; runtime unqualified |
| `target:07` | `M:/release_targets/6`; `INV:/release_targets/6` | known_gap:M0.36:target:07; M:/cases/967 | {"os":"linux","arch":"x64","abi":null,"avx2":null}; runtime unqualified |
| `target:08` | `M:/release_targets/7`; `INV:/release_targets/7` | known_gap:M0.36:target:08; M:/cases/967 | {"os":"linux","arch":"x64","abi":"musl","avx2":false}; runtime unqualified |
| `target:09` | `M:/release_targets/8`; `INV:/release_targets/8` | known_gap:M0.36:target:09; M:/cases/967 | {"os":"linux","arch":"x64","abi":"musl","avx2":null}; runtime unqualified |
| `target:10` | `M:/release_targets/9`; `INV:/release_targets/9` | known_gap:M0.36:target:10; M:/cases/967 | {"os":"win32","arch":"arm64","abi":null,"avx2":null}; runtime unqualified |
| `target:11` | `M:/release_targets/10`; `INV:/release_targets/10` | known_gap:M0.36:target:11; M:/cases/967 | {"os":"win32","arch":"x64","abi":null,"avx2":false}; runtime unqualified |
| `target:12` | `M:/release_targets/11`; `INV:/release_targets/11` | known_gap:M0.36:target:12; M:/cases/967 | {"os":"win32","arch":"x64","abi":null,"avx2":null}; runtime unqualified |

## Applicability and limits

Config-location keeps no/global/upward/explicit-config and config-dir/XDG contrasts.
CFG binds effective directory/value N and composed no-file K with its influential-layer
predicates; no literal absent-all-config debug-output capture is invented.
Env-paths keeps each selector, OPENCODE_DB relative/absolute/:memory:/empty and
DISABLE_CHANNEL_DB 0/1/false/true. Exact members and original effects remain linked.
Auth-config keeps two config roots and eight channel representatives, without multiplying
roots by channels. Service keeps sharing/collision/migration and finite lifecycle cases.
Plugin-cold activation failure and plugin-remote genuine retrieval remain distinct.
Connections preserves15owners/30declarations and related/composed N; whole handlers
are not accepted. Runtime build inputs use source/local plus genuine compiled identities;
compiledlocal/dev are distinct artifacts. No universal channel isolation is inferred.
Globals merge application cli:global:print-logs with global:print-logs (six, not seven).
Stale profile missing_case/global missing_behavior fields are historical projections;
the accepted current cases and authorities govern, with no matrix edits.
Framework material retains actual exit outcomes, unknown standalone child waits,
unproven differentiated log filtering, functional/diagnostic and sampling limits.

Platform gap `known_gap:M0.36:profile:platforms` has per-target IDs shown above.
Each target keeps its declared nullable ABI/AVX2 fields. Exact Linux aarch64 observations
do not qualify all targets, or all obligations of even that target. M0.30.r04 is blocked
by M0.36. No new nonplatform mandatory gap is identified by this reconciliation.
Next executable child requires dependency check; M0.31.r01 is the next candidate.

Matrix968/1/969,M029/65,193parents42/58/93 unchanged. M0.30 remains partial.
This document does not requalify profiles, platforms, fullCLI, native or Rust behavior.
