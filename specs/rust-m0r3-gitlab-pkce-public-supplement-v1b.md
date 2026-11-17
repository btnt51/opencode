# Public supplement v1b — exact projection pointers, unchanged contract

Read supplied JSON; do not invent nesting. Manual reading or Python stdlib is sufficient.
In the literal projection publicOutcome and publicCallback are TOP-LEVEL siblings of
observation. Use these exact pointers:

| Pointer | Expected value/shape |
| --- | --- |
| /originAuthority | {id,path,sha256,accepted,scope}, EXTERNAL |
| /acceptanceAttempt | 8 |
| /runtimeAttempt | 7 |
| /observation/id | AUTH_GITLAB |
| /observation/outcome | Success |
| /observation/scope_close_ms | 240 |
| /observation/child_exit_code | 0 |
| /observation/child_reaped | true |
| /observation/root_removed | true |
| /observation/record, /observation/result, /observation/parent | {path,sha256} |
| /observation/callback_endpoint | {address:127.0.0.1,family:4,port:8080} |
| /publicOutcome | {_tag,attemptID,mode,authorizationURL,redirectURI} |
| /publicOutcome/_tag | Success |
| /publicOutcome/mode | auto |
| /publicOutcome/redirectURI | http://127.0.0.1:8080/callback |
| /publicCallback | callback resource at ROOT |
| /publicCallback/port | 8080 |
| /publicCallback/redirectURI | same redirect |
| /publicCallback/probe404/status | 404 |
| /publicCallback/probe404/endpoint | same numeric endpoint |
| /publicCallback/cancelStartedAt, /publicCallback/cancelledAt | UTC ISO |
| /publicCallback/refusal/code | ECONNREFUSED |
| /publicCallback/refusal/error | null |
| /publicCallback/refusal/endpoint | same numeric endpoint |
| /originalErrors | {operationError:null,cleanupError:null,cleanupErrors:[]} |

probe404/refusal each have startedAt/observedAt; preserve observed ordering around
cancellation. They are not children of observation.

Console projection: /originQualification={id,path,sha256,accepted,scope},
/originAggregate={path,sha256}, /acceptanceAttempt=7; /cases/0/case=OC01,
/cases/0/originAttempt=4, /cases/1/case=OC05, /cases/1/originAttempt=5.
Each case executedInCurrentAttempt:false, refs {path,sha256} named result,parent,watch,
inputBinding,isolationProof,lifecycle; also requests,scopeMs,receiverRefusal,operationError,
cleanupErrors,childExitCode,childReaped,rootRemoved. /caseScope preserves Console scopes;
/notLiteralGitLabGrantOrRefresh and /notGitLabConcurrencyOrCacheObservation are true.

L11 ends BEFORE the exact separate line Expected authority hashes: in the public
contract. Preserve all preceding L11 clauses. No authority metadata belongs to L11.

Exact absolute paths:
```
/home/btnt51/ai/opencode/specs/rust-m0r3-gitlab-pkce-tester-brief-v1.md
/home/btnt51/ai/opencode/specs/rust-m0r3-gitlab-pkce-public-contract-v1.md
/home/btnt51/ai/opencode/specs/rust-m0r3-gitlab-pkce-public-supplement-v1a.md
/home/btnt51/ai/opencode/specs/rust-m0r3-gitlab-pkce-reference.md
/home/btnt51/ai/opencode/specs/evidence/rust-m0r3-gitlab-pkce/facts-v1.json
/home/btnt51/ai/opencode/specs/evidence/rust-m0r3-gitlab-pkce/accepted-literal-projection1.json
/home/btnt51/ai/opencode/specs/evidence/rust-m0r3-gitlab-pkce/accepted-console-projection1.json
/home/btnt51/ai/opencode/specs/evidence/rust-m0r3-gitlab-pkce/source-proof1.json
```
Last file HASHONLY SHA333e2435e8693a1095c6fcbf56bb02430b144786de7768cb954eca2ab83ab2ce.
All relative refs resolve from /home/btnt51/ai/opencode. Stop first failed required
step; no guessing/retries, data/code changes, app/Original/test execution or writes.
