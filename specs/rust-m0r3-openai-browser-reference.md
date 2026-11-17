# Core OpenAI browser lifecycle — bounded reference

Ten K facts preserve PKCE/listener/callback/claims and refresh semantics. Eight reused
N cases retain actual origins: literal begin/cancel only, five generic Auth cases,
Console replacement/failure-retention origins4/5 accepted7. Source_composed; no new
Original/runtime. Native OpenAI exists, supported caller auth remains separate from
Core managed OAuth. No literal OpenAI grant/refresh or headless/model/transport
qualification. No whole family/M0.32/Epic promotion.

- OBK01 (K): Core integration openai, method chatgpt-browser, label ChatGPT Pro/Plus (browser). Native namespace OpenAI exists; default managed-OAuth source N/A is separate and preserves supported explicit/custom-auth ownership.
- OBK02 (K): Issuer https://auth.openai.com; client ID app_EMoamEEZ73f0CkXaXp7hrann. Generated43character verifier, base64url SHA-256 PKCE challenge, independent state.
- OBK03 (K): Bind localhost primarily1455. Address-in-use causes best-effort local /cancel, retry and fallback1457: at most10total attempts on primary (initial1+retry9), then at most10total on fallback,200ms delays. Not forced IPv4. Final EADDRINUSE: OpenAI browser login needs local port 1455 or 1457, but both are already in use. Stop the processes using those ports or choose ChatGPT Pro/Plus (headless), then try again.
- OBK04 (K): Redirect http://localhost:<selectedPort>/auth/callback; issuer/oauth/authorize query response_type=code, client_id=<fixedID>, redirect_uri=<selectedredirect>, scope=openid profile email offline_access, code_challenge=<generatedchallenge>, code_challenge_method=S256, id_token_add_organizations=true, codex_cli_simplified_flow=true, state=<generatedstate>, originator=opencode. Mode auto; instructions: Complete authorization in your browser. This window will close automatically.
- OBK05 (K): Callback pathname /auth/callback without method restriction; others404 Not found. Select error_description ?? error, truthy selected error fails400HTML. Otherwise missing/ empty code yields Missing authorization code; code with wrong state Invalid OAuth state, also400. Valid code/state200HTML releases code BEFORE exchange;200does not prove exchange.
- OBK06 (K): POST https://auth.openai.com/oauth/token, form Content-Type and application User-Agent; grant_type=authorization_code, code=<callbackcode>, redirect_uri=<same>, client_id=<fixedID>, code_verifier=<same>. Non-success HTTP Request failed: <status>. Successful JSON parsed; no separate token-schema diagnostic is declared here.
- OBK07 (K): OAuth method chatgpt-browser; access/refresh from access_token/refresh_token, expiry=currentEpochMs+(expires_in??3600)*1000, no positive-lifetime clamp. Metadata {accountID} only for truthy extracted ID, otherwise omitted.
- OBK08 (K): Decode JWT middle segment as base64url JSON claims; not signature verification. Within token nullish precedence chatgpt_account_id, namespaced https://api.openai.com/auth.chatgpt_account_id (namespace key then property), organizations[0].id. id_token extraction then access_token extraction using nullish fallback. Empty string can block fallback while metadata omitted. Unusable claims supply no ID from that token.
- OBK09 (K): Refresh POST same endpoint/headers, grant_type=refresh_token, refresh_token=<storedrefresh>, client_id=<fixedID>. Rebuild browser method/access/ refresh/expiry. New metadata if present replaces old; otherwise retain old. No merge.
- OBK10 (K): Shared Core reuses OAuth when expiry strictly > now+300000ms; equality dispatches applicable refresh. Without a hook stored value returns before threshold comparison. Successful refresh is persisted after success; failure does not replace stored value. Literal OpenAI refresh unobserved; headless/model/transport obligations separate.

Frozen artifacts:
- specs/evidence/rust-m0r3-openai-browser/facts-v1.json SHA256 bd2cfd7b46f4df443b6e319b739aea6b1e2e1b547710f973dd0093a94c42b3e5
- specs/evidence/rust-m0r3-openai-browser/source-proof1.json SHA256 2f38321d85c54d118830cd9d37ad808c522083850d36e9342e6c855bba91f345
- specs/evidence/rust-m0r3-openai-browser/accepted-literal-projection1.json SHA256 df20729ed041f6969c5262d37717544b3de9f8e68ba0336f71a688851c7a7ab6
- specs/evidence/rust-m0r3-openai-browser/accepted-console-projection1.json SHA256 5a077c246eea41a855c0c0e3fe9dd4b0094b228c1295698f0944867a2059c82e
- specs/evidence/rust-m0r3-openai-browser/accepted-native-projection1.json SHA256 f530d84e9b8d09c888f2bf5640f947db78209ebdfbde2b083b9012e9bf7d05ee
