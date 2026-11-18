# Protocol identity and source capability inventory

Task M0.33.r01 / story 1-011 freezes the protocol identity inventory at Original revision `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Its dependency is accepted M0.31.r06 source closeout, attempt 2. This inventory describes source contracts; it does not establish observed wire behavior.

The universe contains 19 native semantic protocols and one delegated AI SDK bridge. Fifteen native definitions live in protocol modules; Groq, MiniMax, Moonshot and OpenRouter define four additional protocols in provider modules. The namespace index alone is insufficient to enumerate them. The bridge adapts SDK language models and does not imply a finite set of SDK vendors or parity across them.

Compatible chat reuses OpenAI Chat. Compatible Responses reuses Open Responses. Deployment route names are separate from protocol identities: the XAI Responses route is named `openai-responses` while selecting protocol `xai-responses`. Vertex Gemini and Vertex Messages replace body conversion while retaining the parent identity. OpenAI Responses checkpoint triggering is a compaction operation retaining its protocol identity.

The matrix has eleven source facets per identity: request/response text, tool calls/results, usage, cache, reasoning, provider errors, continuation, EOF and cancellation. Each of its 220 cells records its derivation, conditions, source references and downstream owner. Inheritance does not erase wrapper body changes, hosted-tool extensions or parser differences. A missing parser hook is not proof that an entire capability is unsupported.

EOF handling combines protocol-specific terminal predicates or normal-completion hooks with the native route's terminal-event guard. That guard accepts a finish or provider-error event. Normal stream completion without either is an incomplete-stream error. Normal-completion hooks are not cancellation finalizers. Native interruption depends on the selected executor and transport; the SDK bridge delegates its readable stream lifecycle. Actual cancellation, resource release and remote effects require later runtime evidence.

The 43 provider namespaces have 26 LLM-only, five mixed LLM/media, nine media-only and three evaluation-only dispositions. The 23 media identities are handed to M0.34 and excluded from the LLM matrix. The 67 protocol-related public subpaths are accounted for by primary records or 28 aggregation, framing, transport and helper dispositions. They do not create extra protocol identities.

The public oracle must be independently reviewed against pinned source before creating the candidate publication. Public QA validates the frozen artifact and meaningful malformed/negative cases without reading application source. Qualification records the actual source verification, unit and CLI results, canonical check and final review. Whole M0.33, M0 and Epic 1 remain unaccepted until their separate requirements are fulfilled.
