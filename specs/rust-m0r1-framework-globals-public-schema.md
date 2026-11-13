# M0.28 public corpus/operation annex v1.0.1

Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. P supplied immutable source argv prefix; BIN accepted genuine latest9.8.9 artifact. Source runtime/aliases in every actual cwd /sandbox/cwd before preflights.

Fixed22 targets, no retries/replacement by later successful attempts:
- V01 P -v; V02 BIN -v.
- C01–C05 P --completions SHELL respectively bash,zsh,fish,sh,__invalid__.
- W01/W02 P --wizard models, complete/cancel.
- L01–L09 P --log-level LEVEL --print-logs models --server REFUSED_URL; respectively all,trace,debug,info,warn,warning,error,fatal,none.
- P01 P models --server OWN_URL; P02 P --print-logs models --server OWN_URL.
- P03 P models --standalone; P04 P --print-logs models --standalone.

Private /sandbox/HOME contents, preserved HOME string, config/test-home/XDG/tmp; no user dotenv/credentials/exporters. Updates/models fetching disabled. OPENCODE_PRINT_LOGS/OPENCODE_LOG_LEVEL absent base env. Frozen full per-launch environment. Owned catalog{}+LF via OPENCODE_MODELS_PATH; no providers/inference. Explicit server synthetic password mcp-list-test-password; client OPENCODE_PASSWORD matching, Basic username opencode. REFUSED_URL private-loopback bound/non-listening socket held throughout call. P01/P02 same explicit-server environment, separate retained stderr, declared server logging enablement; flag cannot modify existing server env.

Wizard PTY80x24,TERM=xterm-256color,ECHO disabled/readback,separate stderr,private raw/public logical presentation. W01 actual prompts choose standalone false/include explicit server true/supply OWN_URL, CR where requested. Capture freezes exact actual sequence/keys, never blindly guesses. Generated command selects owned endpoint; command-ready presentation+subsequent models request. W02 Ctrl-C once after first genuine prompt; no handler/models request; exact cancel exit/format from capability, no timeout substitution.

Reuse: accepted state/service/auth long versions/channel builds; root-help/version CLI name; channel config/service/registration filenames; all8 genuine artifacts specs/fixtures/rust-m0r1-auth-residual/artifacts.json exact hashes/provenance. Exact artifact/pointer/hash/scope accepted-bindings supplied. Do not replay accepted cases or multiply commands/channels/platforms. applies_to marks applicability only.

Ref={path:absolute,bytes:nonnegative_integer,sha256:lowercase_SHA256}; Identity={pid:positive_integer,start_identity:string}; Stream={bytes,sha256,public_base64:string|null,private_original:Ref|null}.
Capture={id,profile,argv:string[],cwd,environment:object,process:Identity,result:{process_started,exit,signal,timed_out,reaped,elapsed_seconds,fallback_actions,stdout:Stream,stderr:Stream},before:object,after:object,terminal:{geometry,echo,actions,frames,timing_clock,absolute_origin}|null,endpoint_requests:object[]}.
Report={schema_version:1,task:M0.28,contract_version:1.0.0,baseline_commit:PIN,accepted_bindings:Ref,fixture:Ref,oracles:Ref,operations:object[],captures:Capture[],profiles:object[],cleanup_audit:Ref,status:complete|incomplete}.
Bindings={report:Ref,fixture:Ref,oracles:Ref,accepted_bindings:Ref,cleanup_audit:Ref,process_mappings:object[]}.

Root freezes concrete fields before assertion GO; no undeclared field assumptions. CLI elapsed_seconds normative; PTY clocks absolute_origin:null allowed, never equate unknown origin to outer timestamps. Audit canonical {baseline_commit,operations,captures,profiles}, sorted-key compact UTF8 JSON+LF; report binds audit, bindings final report. Enumerate every launch instance/controller host generation/namespace pair/mandatory independent sample/physical absence including failures; IDs may recycle. Public sanitized whitelist only; private raw/operator refs opaque. Capability gates exact wizard interaction/cancel; completion bytes/errors; logging formatting/filtering/routing/permitted normalization. No broad ANSI/timestamp/frame stripping authorized; no extra tester scenarios/apps.

## Paired clarification v1.0.1

Transparent owned loopback counting proxy allowed for W01/P01/P02: target OWN_URL http://127.0.0.1:49378 forwards method/path/query/body/Basic unchanged to real Source backend http://127.0.0.1:49375. Proxy sees only target traffic; readiness/support direct to backend. Backend identity/info.urls refer to backend, never proxy. Credentials private; proxy generation/listener audited. W02 separate fresh namespace without service/proxy. P03/P04 real standalone leasechild without proxy; role/log/cleanup proof, no exhaustive internal HTTP wire claim. Wizard false/true are semantic answers: wait actual prompt; n/y physical bytes, CR only where actually needed, never extra CR after immediate submit. Exact interaction capability-captured before assertions. Fixed22 targets unchanged; report contract_version1.0.1.

## Paired v1.0.1 wizard and standalone lifecycle clarification

W01 after Command ready waits actual Run this command? prompt, records fourth semantic answer true using default-yes physical CR, then actual models request through owned proxy. Command presentation without run confirmation/execution fails W01. For P03/P04 independently verify actual serve--stdio--port0 child generation/parentage and absence within cleanup bound after natural Source parent outcome, without Root fallback. Source lease/finalizer owns child wait status: if unobserved record exit:null,signal:null,wait_status_observed:false (unknown, never exit0/no-signal proof). No independent child stderr pipe or exact kernel exit timestamp claim. No extra targets/tracing.

## Paired v1.0.1 capability/derived cleanup clarification

Logging capability: all9 levels in this fixed refused-endpoint profile observe INFO cli starting+ERROR cli process failed in private file; ERROR plus separate operational diagnostic in stderr, including none. This does NOT prove differentiated threshold filtering; warn/warning semantic equality stays required. P01/P02 stderr empty, P03 empty, P04 combined actual parent/child logs need role corroboration.

Producer zombie argv selection was incomplete for standalone children; preserve reported empty selector observation. Recover actual child identity/parentage from independent first samples and matching raw after-snapshot nonrunning host/start records. P03/P04 cleanup_proof={provenance:derived_from_recorded_order_and_wait,recorded_scalar_seconds,wait_lower_bound_seconds:10,observation_upper_bound_seconds,precision_allowance_seconds,executed_operator:opaqueRef,source_evidence_refs:[opaqueRef],root_verified:true}. Frozen executed order: C outer capture completed; A after-snapshot confirms child nonrunning; D0 observer-wait starts; E recorded final clock. Empty final selector proves full minimum10s wait, E>=D0+10 and A<=D0; hence A-C<=recorded_scalar_seconds-10. Add conservative precision/observed-parent-clock allowance. Never label helper10.429/10.238s as actual cleanup latency, invent A timestamp/kernel exit, or subtract10 without code/order/common-clock corroboration. Derived bounds ~0.429/0.238s (before allowances) may meet bound. Child wait status remains unknown. No rerun/extra targets.

## Paired v1.0.1 public interface and stable test handoff clarification

Archive Ref points to index, whose archive Ref is tar. Cwd comes from profile recipe, corpus may omit it. Oracle stream requires bytes/SHA256; public_base64 optional. Log source is pipe origin client_stderr/shared_file/managed_server_stderr; logical role in role_annotation. argv_matched true mandatory for target CLI mappings, nullable other roles. Semantic negatives require passing positive base, coherent non-target canonical/hash/archive mirrors and intended semantic rejection (never any pre-existing/stale hash error). Several unittest methods allowed in the one dedicated file; report actual RanN. Tester finishes edits, FINAL stable SHA handoff then stops writing until follow-up; changes require newSHA. No application rerun/version/scope change.
