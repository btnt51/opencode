# Core XAI device lifecycle — bounded reference

Twelve K facts +eight bounded generic Auth/ownedConsole N. Source_composed, no new
Original/runtime, no literal XAIdevice/refresh observation. Native XAI caller-auth
source configuration separate from Core managed OAuth; browser migration remains
unaccepted. No EXTERNAL literal XAI case. Broader flags false.

- XDK01 (K): Core xai/device, label SuperGrok Subscription. Issuer https://auth.x.ai/oauth2, clientID b1a00492-073a-47ea-816f-4c329264a828. Native XAI separate; browser→device stored-credential migration not accepted here.
- XDK02 (K): POST <issuer>/device/code, form Content-Type, JSON Accept/application UA, client_id=<fixedID>,scope=openid profile email offline_access grok-cli:access api:access, referrer=opencode. Device schema strings device_code/user_code/verification_uri, optional string verification_uri_complete and numeric expires_in/interval.
- XDK03 (K): Mode auto, URL=verification_uri_complete??verification_uri, empty/nullish semantics preserved. Instructions Open <verification_uri> on any device and enter code: <user_code>. No extra verification-URL scheme validation declared.
- XDK04 (K): positiveSeconds uses finite numeric>0, else supplied fallback. Positive device expires_in gives expiresAt=authorization-created-time+lifetime*1000; absent/nonpositive omits expiresAt, leaves shared Core default attempt lifetime.
- XDK05 (K): Poll deadline=poll-start+positiveSeconds(device.expires_in,300)*1000. Before each request now>=deadline fails xAI device authorization timed out. Loop-boundary check, not fixed in-flight request timeout.
- XDK06 (K): First poll immediate. POST <issuer>/token same headers, grant_type=urn:ietf:params:oauth:grant-type:device_code,client_id=<fixedID>,device_code=<code>. Initial interval=max(positiveSeconds(device.interval,5)*1000,1000)ms.
- XDK07 (K): Successful HTTP polling decodes token schema. Non-success parses optional string error/error_description. authorization_pending sleeps interval+3000ms, keeps interval. slow_down increases interval5000ms and sleeps newinterval+3000ms, retaining increased interval. access_denied/authorization_denied: xAI device authorization was denied. expired_token: xAI device code expired - please re-run login. Other: xAI device token exchange failed (<status>), plus : <detail> if nullish-selected error_description/error truthy. HTTP200error body is not non-success polling branch.
- XDK08 (K): Device-init/refresh non-success xAI request failed (<status>), plus : <response text> if nonempty. Success JSON/schema decoded. No additional fixed invalid-response string.
- XDK09 (K): Token string access_token, optional string refresh_token/numeric expires_in. Refresh token uses nullish previous fallback; falsy selected value fails xAI token response is missing refresh_token. Refresh omission may reuse old token, explicit empty string fails; initial no previous fallback.
- XDK10 (K): OAuth/device access/selectedrefresh/calculatedexpiry; initial metadata absent, refresh preserves old metadata. Truthy expires_in: now+positiveSeconds(expires_in,3600)*1000. Else decode access-token middle-segment base64url JSON, truthy numeric exp*1000; absent/unusable/falsy exp defaults now+3600000ms. No signature verification/positive JWT expiry validation/general lifetime clamp established.
- XDK11 (K): Refresh POST <issuer>/token same headers, grant_type=refresh_token, refresh_token=<stored>,client_id=<fixedID>. Device methodID, selected refresh fallback, metadata retained. Core reuses OAuth strictly >now+300000ms; otherwise success persisted, failure retains previous stored value.
- XDK12 (K): Shared attempt expiry distinct from provider poll deadline. Auth O03 generic attempt-expiry N, not literal XAI deadline. Requests get cancellation signals; literal XAI init/poll/expiry/refresh unobserved. Browsermigration/transport/WebSocket/model separate.

Frozen artifacts:
- specs/evidence/rust-m0r3-xai-device/facts-v1.json SHA256 254163034d0a9477e8a13f0d3308167cf889f7e8cc67188a0a0047a9d4725ade
- specs/evidence/rust-m0r3-xai-device/source-proof1.json SHA256 1f0761071f5d84929cdd5b615d6d5d0a4347b377bed8b64b3e35dbcc546eb2a5
- specs/evidence/rust-m0r3-xai-device/accepted-shared-projection1.json SHA256 666421a21c918b43214e1377282e3420ffcbfdf7fb6de13a6849dac65c9c818f
- specs/evidence/rust-m0r3-xai-device/accepted-native-projection1.json SHA256 868870ee39cf04b1112159d0119adcfe7e639c1c4810e9fa28ec4c1280986023
- specs/evidence/rust-m0r3-xai-device/accepted-roster-ids1.json SHA256 933287a2cd1c2a4ede6b587c087822f559a6442ed4850a669de1dc72207d5466
