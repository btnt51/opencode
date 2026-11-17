# Public declared facts G01–G09

All nine facts are K, not new GitHub execution. Baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

G01: Form deploymentType github.com|enterprise; enterprise requires enterpriseUrl,
else Enterprise URL is required. Normalization strips a lowercase leading http://
or https://, then one trailing slash, case-sensitively. No general URL validation is implied.
G02: POST https://<domain>/login/device/code JSON
{"client_id":"Ov23li8tweQw6odWQebz","scope":"read:user"}. Default github.com;
JSON Accept/Content-Type and application User-Agent.
G03: Device fields verification_uri/user_code/device_code are strings, interval numeric.
Mode auto; URL=verification_uri; instructions Enter code: <user_code>. No provider
attempt expiry is supplied; shared Core governs it separately.
G04: POST https://<domain>/login/oauth/access_token JSON
{"client_id":"Ov23li8tweQw6odWQebz","device_code":"<device_code>",
"grant_type":"urn:ietf:params:oauth:grant-type:device_code"}.
First request is immediate. Initial wait=max(interval,1)*1000ms. Pending sleeps
wait+3000ms. slow_down uses positive returned interval*1000, otherwise wait+5000;
then sleeps next+3000 and retains next.
G05: Truthy access_token takes success precedence. Otherwise terminal error is
Device authorization failed, appending : <error> if truthy. Non-success HTTP gives
Request failed: <status>.
G06: Token success GET https://api.github.com/copilot_internal/user, or enterprise
https://api.<domain>/copilot_internal/user, bearer access, JSON Accept, application
User-Agent and X-GitHub-Api-Version:2025-04-01.
G07: Failed/malformed entitlement lookup does not deny login. Only explicit
chat_enabled=false denies. If can_signup_for_limited is truthy:
This GitHub account is not signed up for GitHub Copilot. Sign up for Copilot Free at https://github.com/features/copilot/plans and connect again.
Otherwise:
This GitHub account does not have GitHub Copilot access. It needs an active Copilot subscription or a seat assigned by an organization.
G08: OAuth method device, access=refresh=returned token, expires0. Enterprise metadata
has normalized enterpriseUrl. Strip all trailing slashes from endpoints.api, include
apiEndpoint only if the normalized result is nonempty. Metadata may be absent when
neither applies. Refresh field is not proof of a refresh-token grant.
G09: No primary Integration refresh hook; primaryIntegrationRefresh source_not_applicable.
This does not prove server token validity or qualify downstream subscription/model/
transport/dependency behavior. Those retain separate owners.

Expected public authorities:
- specs/rust-m0r1-auth-v15-qualification.json SHA12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0
- specs/rust-m0r1-auth-public-contract.md SHA2773290f51192567f790a60e12e27a8bca11ce12bafcb469088cadf3304c395a
- specs/rust-m0r3-opencode-device-qualification.json SHAd4b94ba1e5196776ec31ed317612e8b22f82f45e42b8c40abd63dd74be088eb3
- specs/evidence/rust-m0r3-opencode-device/runtime-aggregate7.json SHA67e4f4d675556a76997cae5c51ca01b8c48dba9f58d742f818827154b7ea2722
- specs/rust-m0r3-shared-key-env-qualification.json SHAfe06bea80a1ada576dda411d9c3b84a10736576d7b3d6c16ed692452331df7f2
