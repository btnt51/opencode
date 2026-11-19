# Implementation brief v1.0 — 1-124 / M0.43.r01

- **WC01**. Baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Bind app/server 2.0.16, Vite 8.2.2, Playwright 1.59.1, installed /usr/bin/chromium, Node and Bun 1.4.2. No downloads or external model requests.
- **WC02**. Reuse the accepted unchanged persistent native server entrypoint on loopback port0, owned root and synthetic password. HTTP POST /api/session creates ses_web_consumer, title WEB_CONSUMER_SEEDED and owned location. Require 200 and exact returned ID/title. No prompt.
- **WC03**. Launch stock pinned packages/app Vite config via public createServer and Node, configLoader runner, owned cacheDir, host 127.0.0.1, chosen strict port. Use VITE_OPENCODE_SERVER_HOST=127.0.0.1 plus actual native VITE_OPENCODE_SERVER_PORT. Fixture and server override modes are absent. Default native CORS permits this loopback app origin.
- **WC04**. Fresh Chromium en-US 1280×900, real navigation to /server/K/session/ses_web_consumer?auth_token=T. K is base64url without padding of native origin. T is URL-encoded base64 of synthetic basic credentials. The app consumes and clears auth_token.
- **WC05**. The browser's own authenticated GET /api/session or /api/session/ses_web_consumer returns HTTP200 and matching seed in data, and the page visibly displays the exact title. No mocks, private state injections or manual browser requests. Bind screenshot after token removal and sanitized network result.
- **WC06**. Owned loopback only, namespace/user profile/cache/state. Server readiness30s, Vite60s, browser60s, outer180s. Close context/browser, Vite and native server EOF ≤10s. Record process identities, natural reap, listener refusal, owned-root removal, unchanged input hashes, canonical and independent review.

Evidence writer owns only specs/evidence/rust-m0r1-web-consumer/ harness files. The test writer owns rust/e2e/tests/web-consumer/ and receives the public brief. No production code or package copies with modified semantics.
