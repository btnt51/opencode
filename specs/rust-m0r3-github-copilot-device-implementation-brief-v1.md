# Implementation brief v1 — M0.32.r03.provider-github-copilot.device

GC01: Core github-copilot/device, absent from accepted43native namespaces; no inferred
native API or universal unsupported status.
GC02: Nine declared G01–G09 facts in the public contract cover forms, domains,
requests, immediate/pending/slow-down polling and errors.
GC03: Preserve exact entitlement and credential rules. Primary access=refresh=GitHub
access token, expires0; the field name does not prove a refresh-token grant.
GC04: Reuse Auth-v15 O01/O05/O02/O04/I07 only as generic synthetic persistence,
failure/cancel and command-method cross-invocation N. Console7 OC01/OC03/OC05 supplies
owned Console device/shared Core persistence/refresh N, origins4/4/5. Never relabel
these as GitHub execution. K+accepted shared N suffices bounded source_composed;
no unresolved question requiring new Original was identified.
GC05: Primary Integration method has no refresh hook: primary refresh source N/A.
Keep other subscription/model/transport/dependency behavior separately qualified. The
inspected selected Core path constructs its own OpenAI-compatible adapter and forwards
a bearer; do not invent a copilot_internal/v2/token exchange/cache in those bindings.
Alternate dependency behavior and model synchronization remain unobserved/separately owned.
GC06: Coordinator docs/evidence only rust-m0r3-github-copilot-device; production writes
NONE. Fresh public read-only QA, source reviewer, canonical/format; no new test code,
Original, cloud or fabricated SDK. Preserve14IDs/budgets/other obligations and false
whole-r03/M0.32/Epic flags.

Pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a source bindings:
- core/plugin/provider/github-copilot.ts SHA 5eb98dbb8d45d7eff29c34a99f6a4c0d28a9da43d25a016f9936fa292e47fcc3;
  schemas21–41, method46–72, authorize73–154, model169–204, SDK248–264,
  domains321–332, entitlement335–341, request359–367, bearer372–394.
- core/integration.ts SHA f89817cd8ecf67cbb3b53ae4b84f979b03c1f8f70f0d56ba55ecd1729fac01f0;
  resolve683–700 and shared OAuth settlement.
- core/github-copilot/models.ts SHA 718d69d3a6d5d9c3b181dfa714e5b79f8839971aeb1e571629210de05c5eebe0.
- core/github-copilot/copilot-provider.ts SHA 1fcae3a9f066bb48b72d6141b83c89c8f5b7646b855f251560b84b982136fda4;
  selected adapter construction52–82.

Paired supplement v1a clarifies lowercase prefix handling and normalized apiEndpoint
truthiness. No change to requirement IDs, scope or zero-new-Original decision.
