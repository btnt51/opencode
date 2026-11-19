# Public acceptance brief v1.0 — 1-124 / M0.43.r01

- **WC01**. Use bound Chromium and pinned Playwright1.59.1. Validates the unchanged real web app against the real local authenticated server, both version 2.0.16.
- **WC02**. Coordinator seeds Session ses_web_consumer with exact title WEB_CONSUMER_SEEDED via native authenticated POST /api/session. Setup receipt expects HTTP200 with matching ID and title. The browser test only reads.
- **WC03**. App and API origins are separate HTTP origins with exact host 127.0.0.1 and assigned ports. The normal public browser flow exercises native CORS.
- **WC04**. Fresh en-US browser context at 1280×900. Navigate /server/K/session/ses_web_consumer?auth_token=T, where K is base64url without padding of API origin and T is URL-encoded base64 of opencode plus colon plus synthetic password. After bootstrap the URL must omit auth_token.
- **WC05**. Exact title must be visible. Capture a spontaneous authenticated GET /api/session or GET /api/session/ses_web_consumer with status200 and matching ID/title in data. Query parameters may vary. Separate this observation from setup. No mocks, route rewriting, page-side manual fetch or injected application state. Save screenshot only after token removal.
- **WC06**. Store sanitized receipt with case ID WC-SESSION-READ, final URL, title visibility, screenshot path, method/path/status, authorizationPresent boolean, and observed ID/title. Close context and browser. Never output secret-bearing URLs or credentials. Browser flow ≤60s. Coordinator handles lifecycle and verification.

Required test adapter path rust/e2e/tests/web-consumer/browser-read.mjs. CLI accepts app origin, API origin, chromium path, absolute pinned Playwright entry path, screenshot path. Credential from OPENCODE_PASSWORD only. Return one JSON observation on stdout and give sanitized diagnostics on failure.
