# Legacy import and authorization contracts

The [catalog](evidence/rust-m0r4-legacy-import-auth/catalog.json) binds 24 operation and schema cards to the pinned Legacy source. They cover local file and Share import, the credential store, CLI providers commands, provider authorization and HTTP credential operations.

The pinned import parser accepts a lowercase HTTP or HTTPS Share URL ending in /share/ followed by a slug. A documentation example uses /s/. The pinned parser and its test reject that form. Share requests use the supplied URL origin and attach account headers only when the configured account origin matches. The selected plural data path can fall back to the singular path. The import mapping preserves message and part grouping and documents the three session placement fields updated on ID conflict.

Credential declarations cover API keys, OAuth and well-known records. The source applies different rules to the environment override and the file reader and different slash normalization to get, set and remove. The CLI OAuth callback can select the destination provider. The HTTP callback stores for the requested provider. The generated Legacy SDK omits the OAuth account ID and authorize inputs and advertises a narrower authorize result than the source HTTP handler.

The source and pinned test declarations establish these contracts. The stored shapes use placeholders. M0.54 owns observations of import, credential persistence, process or network activity and cleanup.
