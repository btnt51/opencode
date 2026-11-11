# M0.21 public fixture resources v1.0.1

Only CONNECT opencode.ai:443 or registry.npmjs.org:443, no upstreamforwarding.
GET opencode.ai/update/api/dev/cli/npm?current=9.8.7 →200 JSON {"version":"9.8.8","metadata":{"package":"@opencode/cli"}}.
GET opencode.ai/v2/install →200 supplied opaque pinnedinstaller bytes, or503 body OWNED_INSTALLER_UNAVAILABLE+LF in installer503 mode.
GET registry.npmjs.org/@opencode%2fcli-linux-arm64/9.8.8 →200 body{}.
GET registry.npmjs.org/@opencode/cli-linux-arm64/-/cli-linux-arm64-9.8.8.tgz →200 suppliedgzip tar with executable regular package/bin/opencode=verifiedB; invalid_archive mode body INVALID_TAR_FIXTURE+LF.
Exact Content-Length, close responses, no redirects. Unknownroutes fail/record. Genuine installer performs installation. Root verifies both compiledCLI and curl HTTPS trust paths before finalGO. Keep probe traffic separate from case transcripts. Latest selection/install metadata request counts settled by capture.
