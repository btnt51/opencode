# Public Poe browser declared facts v1

All10K, baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; no newexecution.
POK01: Core poe/browser, label Login with Poe (browser), issuer https://poe.com,
clientID client_728290227fc048cc9262091a1ea197ea. No dedicated nativePoe namespace;
source-derived generic compatibility applicability remains separate.
POK02: GeneratedPKCE verifier/challenge and independentstate. Bind127.0.0.1 ephemeral
numericport; redirect http://127.0.0.1:<port>/callback. No numericaddress fails
Missing OAuth callback port.
POK03: https://poe.com/oauth/authorize query response_type=code, client_id=<fixedID>,
redirect_uri=<ownedredirect>, scope=apikey:create, code_challenge=<base64urlSHA256>,
code_challenge_method=S256,state=<generatedstate>. Mode auto; instructions:
Complete authorization in your browser. This window will close automatically.
POK04: Only GET /callback; others404. Validation order: statemismatch Invalid OAuth state;
present iss unequal https://poe.com Invalid OAuth issuer; errorparameter truthy
error_description/error/Authorization denied but detail containingstate replaced
Poe authorization failed; otherwise missing/whitespace-onlycode Missing authorization code.
Invalidcallback400HTML; duplicatevaliddelivery409 OAuth callback already received.
Issuerparameter may be absent.
POK05: POST https://api.poe.com/token URL-form grant_type=authorization_code,
client_id=<fixedID>,code=<originalreceivedcode>,redirect_uri=<same>,code_verifier=<captured>.
Callback200HTML after successful exchange, exchangefailure400. Interrupted pending
callback response released duringcleanup.
POK06: Transporterror Poe token exchange request failed. Non2xx truthyerror_description
thenerror; if detailexists and containsneither code norverifier:
Poe token exchange failed: <detail>; otherwise Poe token exchange failed (<status>).
Invalidsuccessful token schema Invalid Poe token response.
POK07: api_key muststring, trimmed BEFORE nonempty/no-whitespace validation.
api_key_expires_in absent/null or nonnegativeinteger. Surroundingwhitespace trimmed;
emptyresult/internalwhitespace fails.
POK08: Absent/null lifetime expiry8640000000000000; else currentEpochMs+lifetime*1000,
zero immediateexpiry. Require safeinteger<=8640000000000000 else Invalid Poe API key expiry.
Credential oauth/browser,access=normalizedapi_key,refresh="".
POK09: Refreshhook makesno tokenrequest. expiry>currenttime returns samecredential;
otherwise Poe API key expired. Log in with Poe again. Serverrenewal sourceN/A while
expiryguardhook applicable; expiry0fails.
POK10: Core bypassesrefresh only expiry>now+300000ms. Futurecredential withinwindow
can enter Poe guard and succeedunchanged. Expiredguard failure becomes public
Integration.Authorization with statedmessage. Persist successfulreplacement onlyafter
success; failedrefresh itself doesn't change/delete storedcredential/removeconnection.
Source/sharedmechanisms, not literal Poe expiry observation.
END_POE_BROWSER_FACTS_V1

## Public projection contract

facts-v1: task,baseline,classification source_composed,literalPoeCompletionObserved false,
literalPoeExpiryObserved false,refreshHook expiry_guard,serverTokenRenewal source_not_applicable,
10{id,kind:K,statement,referenceIDs},authorities/reuse/familyRosterRef/publicRosterProjection/
limits,zero newOriginalRuns/newRuntimeTests,allwhole_r03/M032/epic_accepted false.
Literalprojection ROOT task,originAuthority,acceptanceAttempt8,runtimeAttempt7,
observation,publicOutcome,publicCallback,originalErrors,scope,newOriginalRuns0.
observation id AUTH_POE,scope_close_ms288,child_exit_code0,child_reaped/root_removed true;
record/result/parent{path,sha256};callback_endpoint{address:"127.0.0.1",family:4,port:33519}.
publicOutcome{_tag,attemptID,mode,authorizationURL,redirectURI}; publicCallback ROOTsibling
not nested: probe404status404,cancelStartedAt/cancelledAt,refusal.code ECONNREFUSED/errornull.
Probe/refusal startedAt/observedAt and samenumericendpoint, chronology preserved.
Historical33519 not futurefixedport requirement.
Consoleprojection originQualification/originAggregate,acceptanceAttempt7,cases exactly
OC05originAttempt5/executedInCurrentAttempt false; refsresult/parent/watch/inputBinding/
isolationProof/lifecycle,scopefailed-refresh retention,notLiteralPoeExpiryObservation true.
Rosterprojection originInventory{path,sha256},familyIDs14,nativeProfileIDs43,
retainedOtherFamilyIDs13,scope ID-only projection. Rawinventory HASHONLY, neverdecode.
Compatibilityprojection namespace OpenAICompatible,profileID provider:OpenAICompatible,
declaredID openai-compatible,catalogRouteID poe,originReference{path,sha256},
pointers{identity:"/rows/30",catalogRoute:"/rows/30/catalog_default_route_ids/111"},
scope source/catalogapplicability only,not dedicatedPoe namespace/nativeruntime.

## Authority hashes

specs/rust-m0r2-external-initial-qualification.json
ad3cd45ba1c8dfdf26046c068dab499908e639d4cd635fa6f44c329274119376
specs/rust-m0r1-auth-v15-qualification.json
12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0
specs/rust-m0r1-auth-public-contract.md
2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a
specs/rust-m0r3-opencode-device-qualification.json
d4b94ba1e5196776ec31ed317612e8b22f82f45e42b8c40abd63dd74be088eb3
specs/rust-m0r3-shared-key-env-qualification.json
fe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2
Compatibilityorigin specs/evidence/rust-m0r2-credential-discovery-reconciliation/profiles1.json
eff4b5098b70aad48699f4b60041e5cbdfa34f5097a385c8032e76b75a4e9cd5
