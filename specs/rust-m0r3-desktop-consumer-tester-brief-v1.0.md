# Public acceptance brief v1.0 — 1-126 / M0.43.r03

- **DL01**. Exercise actual bound Desktop2.0.16 on Electron44.4.3 ARM64 with Playwright1.59.1, stock compiled main, preload and renderer.
- **DL02**. Find its owned newly started backend only through public service discovery with the explicit supplied registration path and version2.0.16. Use public service headers. Coordinator verifies start and ownership.
- **DL03**. Separate supplied test display, owned profile and synthetic state. Keep user desktop, credentials and services untouched. No renderer fixtures or model network calls.
- **DL04**. Native HTTP setup creates ses_desktop_consumer with title DESKTOP_CONSUMER_SEEDED and owned workspace. After renderer reload, observe a browser-originated authorized GET to list or read Sessions with matching ID/title and HTTP200. Click the real Home Session entry and verify visible exact title. Save screenshot and distinguish setup and renderer requests.
- **DL05**. Use visible controls and normal Electron memory routing. No injected app state, route stubs or browser-side manual fetch. Quit normally. Coordinator stops the owned backend via public stop and verifies process/listener and display absence.
- **DL06**. Retain sanitized setup, call and render receipts and lifecycle/owned cleanup. Build≤300s, runtime ready≤90s, read flow≤60s, quit/stop≤20s independently, outer240s. No secret-bearing headers/URLs. Acceptance concerns this actual development Desktop profile.

Test implementation path rust/e2e/tests/desktop-consumer/. No source access required. Coordinator provides exact launch, owned display and public interface details.
