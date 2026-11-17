# Core OpenAI headless lifecycle — bounded reference

Ten K facts +six generic Auth/two ownedConsole N; source_composed. No new Original/
runtime, no literal headless initiation/poll/exchange/refresh/timing, no browser N
promotion. Headless identity, exact status/interval/expiry and metadata rules below.
Native caller-auth remains separate. Whole family/M0.32/Epic flags false.

- OHK01 (K): Core openai/chatgpt-headless, label ChatGPT Pro/Plus (headless), issuer https://auth.openai.com, clientID app_EMoamEEZ73f0CkXaXp7hrann. No local callback listener. Native OpenAI and browser applicability remain separate.
- OHK02 (K): POST https://auth.openai.com/api/accounts/deviceauth/usercode with JSON Content-Type/application User-Agent and body {"client_id":"app_EMoamEEZ73f0CkXaXp7hrann"}. Uses device_auth_id,user_code,interval. Non-success Request failed: <status>. JSON parsed, no separately declared runtime device-response-schema diagnostic.
- OHK03 (K): Mode auto; URL https://auth.openai.com/codex/device; instructions Enter code: <user_code>. Interval=max(Number.parseInt(interval)||5,1)*1000ms, parseInt without explicit radix. Parsed0/failure uses5s, negative clamps1s.
- OHK04 (K): First poll immediate. POST https://auth.openai.com/api/accounts/deviceauth/token, JSON headers/User-Agent, body {"device_auth_id":"<device_auth_id>","user_code":"<user_code>"}. HTTP403/404 sleeps interval+3000ms then repeats. No JSON error-string pending or slow_down handling inferred.
- OHK05 (K): Other non-success polling HTTP fails Device authorization failed: <status>. Success parses authorization_code and code_verifier then separate exchange. No specific malformed-success-response diagnostic declared.
- OHK06 (K): POST https://auth.openai.com/oauth/token, form Content-Type/application UA; grant_type=authorization_code, code=<authorization_code>, redirect_uri=https://auth.openai.com/deviceauth/callback, client_id=<fixedID>, code_verifier=<returnedcode_verifier>. Non-success Request failed: <status>.
- OHK07 (K): OAuth method chatgpt-headless, access/refresh from access_token/refresh_token, expiry=currentEpochMs+(expires_in??3600)*1000, no positive-lifetime clamp. Metadata {accountID} only when extracted ID truthy.
- OHK08 (K): JWT middle segment base64url JSON decode, not signature verification. Within token nullish precedence top-level chatgpt_account_id, namespaced key https://api.openai.com/auth then property chatgpt_account_id, organizations[0].id. id_token extraction before access_token using nullish fallback. Empty-string versus absent values retain exact nullish semantics.
- OHK09 (K): Refresh POST same token endpoint/form headers: grant_type=refresh_token, refresh_token=<storedrefresh>, client_id=<fixedID>. Reconstruct headless method/access/ refresh/expiry. New metadata replaces old when present; otherwise old retained. Core reuses expiry strictly > now+300000ms; otherwise applicable successful refresh persisted after success; failure does not replace stored value.
- OHK10 (K): Method supplies no custom expiresAt or independent polling timeout. Shared Core created attempt default lifetime10minutes; pending/non-persisting expiry check expires<=now closes attempt scope, not exact wall-clock network timeout. Requests receive cancellation signals, no additional fixed HTTP timeout declared here. Auth O03 is generic attempt-expiry N, not literal headless timing/stored-token renewal.

Frozen artifacts:
- specs/evidence/rust-m0r3-openai-headless/facts-v1.json SHA256 80542f4c27e26ad2bfcfbd6b2714528a9af48b53ebce4df58413d269fee81f70
- specs/evidence/rust-m0r3-openai-headless/source-proof1.json SHA256 015594633097ae5e6f1ab59ffd2c34210f520909127367e250107074f9d76e94
- specs/evidence/rust-m0r3-openai-headless/accepted-shared-projection1.json SHA256 02dd634f61da570607ad1392616ccc95c41fe6b2d9d001eab122d0f161ec7af7
- specs/evidence/rust-m0r3-openai-headless/accepted-native-projection1.json SHA256 d9961ab72c0625ba26236325bbdc3dea0afd7a5f4f28d89eadf038f9d210b9fa
