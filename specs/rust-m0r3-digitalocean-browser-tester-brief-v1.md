# Public tester brief v1 — M0.32.r03.provider-digitalocean.browser

Return a QA plan first, then wait for READY. Read only supplied public facts,
reference and accepted observation projections. Do not inspect production, fixture,
helper or private brief files; write code; import application modules; invoke SDKs,
browsers, cloud services, Original or tests. Byte-hash private provenance/authority
files without decoding them. No new validator or framework is needed.

DO01: Require Core identity `digitalocean` / `browser`. Keep native applicability
separate: do not invent an unlisted native DigitalOcean Config API.
DO02: Require D01–D07 below as K, separately from any exact accepted observation.
DO03: Credential/expiry rules are K; literal DigitalOcean completion and persistence
must remain unobserved.
DO04: Bind EXTERNAL acceptance8/runtime7 case AUTH_DIGITALOCEAN: literal begin,
unmatched404, cancellation, refusal and cleanup. Bind Auth-v1.5 O01/O05 (generic
auto/code OAuth persistence), O02 (callback failure, no account), O04 (pending
cancellation), I07 (generic command-method persistence across standalone invocations).
These synthetic Auth cases did not complete DigitalOcean authorization. The EXTERNAL
endpoint was ::1, family6, port1456 in one environment; this is not an IPv6 or
platform requirement.
DO05: Require managedRenewal `source_not_applicable` because no refresh hook is
registered. Stored-value resolution does not establish validity, renewal or automatic
expiry removal. Router discovery has a separate owner.
DO06: Require `source_composed`, literalDigitalOceanCompletionObserved:false, zero
new Original/runtime tests, unchanged14family IDs/13other obligations, and false
whole-r03/M0.32/Epic flags. Verify hashes, origins, classifications and limits.
Return PASS/FAIL for DO01–06 and D01–07, plus reviewed artifact hashes.

Seven declared K facts:

- D01: auto authorization; https://cloud.digitalocean.com/v1/oauth/authorize;
  decoded query response_type=token, client_id=b1a6c5158156caac821fd1b30253ca8acb52454a48fa744420e41889cb589f82,
  scope="genai:read inference:query", generated state, redirect
  http://localhost:1456/auth/callback.
- D02: GET /auth/callback returns HTML; POST /auth/token processes JSON; unrelated
  paths/methods return404.
- D03: Optional string fields access_token, expires_in, state, error,
  error_description. Truthy error_description takes priority over error.
- D04: Error, missing/empty access or mismatched state gives HTTP400 and failed
  callback. Message is supplied error; otherwise Invalid OAuth state when access
  exists, otherwise Missing access token.
- D05: Successful POST returns200 {ok:true}. Base10 parseInt expires_in; positive
  finite result is seconds, otherwise2592000seconds.
- D06: OAuth method browser, supplied access, empty refresh, expiry=current epoch
  milliseconds+lifetime*1000.
- D07: No registered refresh hook; managed renewal source N/A; catalog/router
  synchronization is separate.

Actual browser/cloud authorization, token POST completion, provider-specific
persistence and router discovery remain unobserved.

Public authority hashes: EXTERNAL qual ad3cd45ba1c8dfdf26046c068dab499908e639d4cd635fa6f44c329274119376;
Auth-v15 qual12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0;
Auth contract2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a;
shared qualfe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2.
READY supplies exact paths and allowed public projections.
