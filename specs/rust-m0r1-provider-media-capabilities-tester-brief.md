# M0.31.r05 — public tester brief v2

Documentary public capability inventory. Plan first; exact public allowlist/operations
follow. Standard bounded manual read/hash only; no apps/imports/raw sources/snippets/
validator programs. No edits/models/network/install.

- CAP01: retain257roots,197AIkeys,43providers,23media; explicit integration exclusions
  and bounded public-interface references.
- CAP02: four roles: callable operation, callback contract, Effect action, Stream action.
  Noncallable values can be lifecycle operations. Every public Effect/Stream candidate
  has role or reasoned disposition; hardcoded names do not prove completeness.
  Required coverage: Generation.Route status/result/optional cancel; credential loading;
  TransportExecution frames/optional complete; WebSocketChannelExecution frames/complete;
  WebSocketConnection messages/close; exported deferred direct channel-executor
  acquisition; public testing gate acquisition and Gate started/release; Effect
  registration disposal. Verify actual public owner/member/signature references;
  aliases may share canonical IDs. No predetermined final count.
  Effect/Stream input data, callback returns, ordinary config/Layer values and schema
  construction need non-operation dispositions. Check meaningful included/excluded cases.
- CAP03: stable IDs/signatures/optionality/provenance/alias and implementation links.
  Type similarity or graph reachability cannot merge operations or imply support.
- CAP04: direct provider exposures separate from related contracts. Media direct slots:
  Inline2(body.from,response.decode);Queued8(start.prepare,start.body.from,start.decode,
  status.path/decode,result.path/decode,cancel.path);Streamed5(body.from,frames,initial,
  step,finish). Optional applicability retained. Declaration counts6inline/9queued/8stream
  differ from action counts per declaration. Context/type refs do not inflate membership.
- CAP05: complete public candidate/disposition inventory and material action references.
  Recorded exhaustive semantic accounting differs from independent manual samples.
  Missing lifecycle values/unresolved required classification fails. No execution,
  HTTP/auth success, actual cleanup or runtime identity inferred.
- CAP06: first failed check STOP/report. QA PASS/FAIL r05only; reviewerCLEAR separate.
  Matrix/parent counts unchanged,next r06; previous failed history preserved.

## Analyst clarification v2.1 — callable slots and anonymous input signatures

A function type belonging to a named public callable member requires that member's
capability ID, even when represented as a separate signature. Anonymous callback
parameters need no independent capability ID when the complete contract remains in
the enclosing public signature: disposition input_callback_signature_not_independent_operation
links to that owner/signature. Independently named public callback properties retain
callback-contract IDs. Callback-return Effect/Stream values are not standalone actions.
