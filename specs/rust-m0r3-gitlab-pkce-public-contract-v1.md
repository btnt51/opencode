# Public declared facts L01–L11

All facts are K, not new GitLab execution. Baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

L01: instanceUrl form default/placeholder is GITLAB_INSTANCE_URL when defined,
otherwise https://gitlab.com; pattern ^https?://\S+$. Trim a string answer and fall
back when empty. Parse URL; keep origin+pathname with trailing slashes removed,
discarding query/fragment.
L02: Each authorization captures trimmed GITLAB_OAUTH_CLIENT_ID once; otherwise
bundled client fd180700a8f9c5d5557aca231632dd0611a1135a3bb510a741d5a988a3394fa7.
Without override URL host must equal gitlab.com. Self-managed host requires its own
application with the exact redirect, api scope and public (not Confidential) client.
L03: Exact redirect http://127.0.0.1:8080/callback. Authorization URL <instance>/oauth/authorize
parameters client_id, redirect_uri, response_type=code, generated state, scope=api,
code_challenge=base64url SHA-256 of generated verifier, code_challenge_method=S256.
Mode auto; instructions: Complete authorization in your browser. This window will close automatically.
L04: Only GET /callback is callback, other combinations404. Error order: state mismatch
→ Invalid OAuth state; presence of error → error_description || error || Authorization denied;
missing/whitespace-only code → Missing authorization code. Invalid callback400 HTML and
failed authorization. Duplicate successful delivery409 OAuth callback already received.
L05: Successful callback POST <instance>/oauth/token, URL-form encoded grant_type=authorization_code,
code=<original received code>, redirect_uri=<exact redirect>, code_verifier=<captured verifier>,
client_id=<captured client>. Callback HTML200 after successful exchange/credential
construction; exchange failure400.
L06: Nonempty access_token and refresh_token, optional numeric expires_in. OAuth method
pkce, access/refresh from response, expiry=currentEpochMs+(expires_in??7200)*1000,
metadata {instanceUrl:<normalized instance>,clientID:<issuing client>}. No positive-lifetime
clamp. Default label is the host of credential instance URL.
L07: Refresh instance: truthy string metadata.instanceUrl, else default instance. Client:
truthy string metadata.clientID, else trimmed GITLAB_OAUTH_CLIENT_ID, else legacy
1d89f9fdb23ee96d4e603201f6861dab6e143c5c3c00469a018a2d94bdc03d4e.
Refresh POST URL-form grant_type=refresh_token, old refresh_token, exact redirect_uri,
selected client_id. Returned tokens replace access/refresh/expiry, retain instance/client metadata.
L08: Concurrent refreshes share an exchange by instance+old refresh token. On invocation,
entries whose until is strictly earlier than now are pruned. Success until=settledAt+60000ms;
failure removed so a later caller can retry. These are declared rules, not measured
concurrency, lifetime or cache performance.
L09: Transport failure: GitLab token exchange request failed. Invalid successful token
schema: Invalid GitLab token response.
L10: Decode error bodies with optional-string error/error_description fields. Failed body
read, malformed JSON or schema mismatch leaves no parsed error. Non-2xx detail is
truthy parsed error_description, else error, else HTTP <status>.
Only error invalid_grant/invalid_client adds diagnostics. In templates, \n denotes
a newline character. Grant template:
<detail>\n\nLikely causes:\n- <single-use/PKCE hint>\n- <redirect hint>\n- <client description>
Single-use/PKCE hint: the authorization code was already used, or came from an older login attempt. Codes are single-use and bound to one PKCE verifier, so a stale browser tab or a reloaded callback page fails here. Start a completely fresh login.
Redirect hint: redirect_uri sent: http://127.0.0.1:8080/callback — the application must register this exactly
Client description: client_id used: <first12characters>... (<source>) where source is
bundled default, opencode-gitlab-auth application, or from GITLAB_OAUTH_CLIENT_ID,
selected by equality with bundled/legacy IDs or otherwise.
For a non-bundled grant client append one more bullet:
confirm that application registers the redirect URI above, grants the `api` scope, and is NOT marked "Confidential" (PKCE requires a public client). Unset GITLAB_OAUTH_CLIENT_ID to fall back to the bundled application.
Refresh diagnostic template:
<detail>\n\nThe GitLab refresh token was revoked, expired, or issued to a different OAuth application (<client description>). Sign in to GitLab again.
These are source diagnostics, not an observed GitLab rejection. Verifier/code values
are not included in the diagnostic projection.
L11: EADDRINUSE listener error:
GitLab login needs local port 8080, but it is already in use. Stop the process using that port and try again.
Declared finalization closes callback resources. Accepted literal cancellation/refusal
is a separate N observation; no listener/cloud run is required for document QA.

Expected authority hashes:
EXTERNAL qual ad3cd45ba1c8dfdf26046c068dab499908e639d4cd635fa6f44c329274119376;
Auth-v15 qual12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0;
Auth contract2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a;
Console qual d4b94ba1e5196776ec31ed317612e8b22f82f45e42b8c40abd63dd74be088eb3;
shared qual fe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2.
EXTERNAL accepted8/runtime7 AUTH_GITLAB: 127.0.0.1/family4/8080, scope240ms, normal
exit/reap/root removal. Preserve exact record/result/parent refs and environment-only scope.
Console acceptance7 uses OC01 origin4 and OC05 origin5, not new executionin7.
