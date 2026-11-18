# Implementation brief v1 — M0.32.r06 / 1-009

One route: Alibaba native configured chat. Require accepted r05. Reconcile exact/alias history and reserve before work.

- MS01: Pin baseline, r05 metadata authority, Alibaba configuration authorities and accepted DIRECT9 evidence.
- MS02: `.model` aliases chat. Known `qwen3.8-max` retains ID/provider/chat route; explicit baseURL retains its full prefix.
- MS03: Native construction accepts `owned-unknown-model` without Core catalog lookup. This is descriptor K, not remote acceptance or Core selection.
- MS04: Preserve synchronous `ProviderConfiguration` provider/tag/exact messages for missing placement and unmapped region. Distinguish untyped JavaScript `{}` from valid typed Config.
- MS05: Reuse DIRECT9 AL01/AL08 first-auth outcomes with original inputs. Descriptor construction does not load credentials. Apply supplement v1a: AL01 serialized authorization is redacted; exact OPT belongs to the accepted oracle/in-memory assertion.
- MS06: Six finite source cases and two accepted N cases; zero new Original/runtime. Retain Core lookup/session selection, wire generation, remote unknown-model rejection, other routes/providers and broader acceptance limits.

Production/test/helper writes NONE. Coordinator owns `specs/rust-m0r6-alibaba-chat-*`, `specs/evidence/rust-m0r6-alibaba-chat/` and authorized tracker/ledger changes. LanguageModel construction brands strings; Core Model.Service.get is a separate API returning Info or undefined. No new observation is required for deterministic construction/error facts. Verify expected cases independently against source before public QA, then run canonical/format and final review. First required failure stops the attempt.
