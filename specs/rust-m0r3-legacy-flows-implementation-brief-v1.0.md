# Implementation brief v1.0 — 1-079 / M0.54.r03

- **LF01**. Source e51fc3232e41bfaa73e7d324f0d40112337b04a0, Bun1.3.14, separately qualified legacy-lock-authoritative-undici726. Manifest-aligned failure stays separate.
- **LF02**. Select “user plugin overrides built-in github-copilot auth”. Actual local plugin method “Test Override Auth” and isolation from a plain scope. No OAuth exchange.
- **LF03**. Four unchanged SDK smoke cases use exported createOpencodeClient through in-process real server fetch. Session list, path get and config get return data, missing Session structured NotFoundError.
- **LF04**. Select “runs onDispose callbacks with aborted signal and is idempotent”. Real legacy TUI plugin file uses actual lifecycle and controlled host API/config, records callbacks/aborted signal and repeat disposal stability.
- **LF05**. New small evidence-only runtime uses the same real original local plugin host setup, which supplies the shell template tag. Observe exact interpolated text LF_SHELL space with no newline, actual owned pwd, nonzero exit7 under nothrow and empty streams. The initializer runs once. Do not import Bun shell in the plugin.
- **LF06**. Bind exact snapshots, six unchanged selected cases and separate shell result, pinned runtime and inputs, private loopback and owned cleanup, canonical and review. Test batches use 30s per case and 180s outer. Preserve observed lane and limits.

Scope is selected Original legacy auth registration, in-process SDK, TUI plugin lifecycle and plugin shell. Terminal rendering, SDK process constructors and other auth providers retain separate gaps.
