# Public acceptance brief v1.0 — 1-031 / M0.36.r02 D06

- **DP01**. Exact native Linux ARM64/glibc AppImage, Electron44.4.3, OpenCode2.0.16 with bound B01 CLI. Dev consumer evidence is separate.
- **DP02**. Verify SHA256 for actual stock package artifacts, build tools and bundled binary. Development wrapper is outside this qualification.
- **DP03**. Build exits0 and creates a nonempty opencode-desktop Linux ARM64 AppImage. Extracted packaged resource opencode-cli matches the approved binary, opencode-cli.version reads2.0.16.
- **DP04**. Missing required helper and setup failures remain explicit. Only real AppImage execution qualifies this target.
- **DP05**. In fresh owned display, app.isPackaged is true, app.getVersion returns2.0.16, process.versions.electron returns44.4.3, real window exists, and authenticated owned backend /api/info returns version2.0.16 and actual PID. Confirm the backend process uses the bundled binary. Use only test account state and credentials.
- **DP06**. Request app quit, require natural Electron exit0/reap, stop owned backend via public Service.stop, verify listener refusal and Xvfb reaped. Require bounded setup, process evidence, owned cleanup, canonical and independent review. Bounded native D06 row only.
