# Core Poe browser lifecycle — bounded reference

Ten K facts +seven bounded reused N. Source_composed; no new Original/runtime,
no literal token completion/expiry. Refresh hook is expiry guard, server renewal
source N/A; no automatic credential/connection removal. Native generic catalog
applicability is separate from dedicated namespace/runtime. Broader flags false.

- POK01 (K): Core poe/browser, label Login with Poe (browser), issuer https://poe.com, clientID client_728290227fc048cc9262091a1ea197ea. No dedicated nativePoe namespace; source-derived generic compatibility applicability remains separate.
- POK02 (K): GeneratedPKCE verifier/challenge and independentstate. Bind127.0.0.1 ephemeral numericport; redirect http://127.0.0.1:<port>/callback. No numericaddress fails Missing OAuth callback port.
- POK03 (K): https://poe.com/oauth/authorize query response_type=code, client_id=<fixedID>, redirect_uri=<ownedredirect>, scope=apikey:create, code_challenge=<base64urlSHA256>, code_challenge_method=S256,state=<generatedstate>. Mode auto; instructions: Complete authorization in your browser. This window will close automatically.
- POK04 (K): Only GET /callback; others404. Validation order: statemismatch Invalid OAuth state; present iss unequal https://poe.com Invalid OAuth issuer; errorparameter truthy error_description/error/Authorization denied but detail containingstate replaced Poe authorization failed; otherwise missing/whitespace-onlycode Missing authorization code. Invalidcallback400HTML; duplicatevaliddelivery409 OAuth callback already received. Issuerparameter may be absent.
- POK05 (K): POST https://api.poe.com/token URL-form grant_type=authorization_code, client_id=<fixedID>,code=<originalreceivedcode>,redirect_uri=<same>,code_verifier=<captured>. Callback200HTML after successful exchange, exchangefailure400. Interrupted pending callback response released duringcleanup.
- POK06 (K): Transporterror Poe token exchange request failed. Non2xx truthyerror_description thenerror; if detailexists and containsneither code norverifier: Poe token exchange failed: <detail>; otherwise Poe token exchange failed (<status>). Invalidsuccessful token schema Invalid Poe token response.
- POK07 (K): api_key muststring, trimmed BEFORE nonempty/no-whitespace validation. api_key_expires_in absent/null or nonnegativeinteger. Surroundingwhitespace trimmed; emptyresult/internalwhitespace fails.
- POK08 (K): Absent/null lifetime expiry8640000000000000; else currentEpochMs+lifetime*1000, zero immediateexpiry. Require safeinteger<=8640000000000000 else Invalid Poe API key expiry. Credential oauth/browser,access=normalizedapi_key,refresh="".
- POK09 (K): Refreshhook makesno tokenrequest. expiry>currenttime returns samecredential; otherwise Poe API key expired. Log in with Poe again. Serverrenewal sourceN/A while expiryguardhook applicable; expiry0fails.
- POK10 (K): Core bypassesrefresh only expiry>now+300000ms. Futurecredential withinwindow can enter Poe guard and succeedunchanged. Expiredguard failure becomes public Integration.Authorization with statedmessage. Persist successfulreplacement onlyafter success; failedrefresh itself doesn't change/delete storedcredential/removeconnection. Source/sharedmechanisms, not literal Poe expiry observation.

Frozen artifacts:
- specs/evidence/rust-m0r3-poe-browser/facts-v1.json SHA256 48d3803428e394539287bf12ed3148fa8c04a87bca362206bb1c152e9543716d
- specs/evidence/rust-m0r3-poe-browser/source-proof1.json SHA256 b0cc9c32abec5c410c8a84e85e86fb03eb1dd027b1677fa07f53ec4fe18009e0
- specs/evidence/rust-m0r3-poe-browser/accepted-literal-projection1.json SHA256 058947ba873522343f05b108c59e41bb6e23a3e86a626b1622baa9d6fdce1862
- specs/evidence/rust-m0r3-poe-browser/accepted-console-projection1.json SHA256 3a8bc25ea6c8404b7f3ef1fe839a76ccd063091ce77ad9be6c462c3165f9d09f
- specs/evidence/rust-m0r3-poe-browser/accepted-compatibility-projection1.json SHA256 3310f19f56913b061d66a16e002fb47925fa5025e4d61cc8fd9c29987e93281f
- specs/evidence/rust-m0r3-poe-browser/accepted-roster-ids1.json SHA256 47b51bff04acb931f820ea0fd44b1c417966fd82c7e1b7018a5d5745b00a2489
