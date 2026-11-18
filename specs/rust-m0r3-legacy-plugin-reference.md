# Legacy plugin declaration inventory

The [catalog](evidence/rust-m0r3-legacy-plugin/catalog.json) records 35 public declaration leaves from the pinned Legacy package. They include 21 optional hooks, two option contracts, seven server and workspace entrypoints, and five tool declarations. The Legacy root and tool subpath expose the same tool identities.

The type graph retains nested authorization and provider callback declarations, the workspace adapter and target shapes, and tool context, result and attachment types. Plugin options form an open dictionary. Config accepts a plugin specifier or a tuple that carries the options.

Legacy loading supports structured default server modules and a function-export fallback. Structured modules have conditional ID requirements and cannot expose both server and TUI. The pinned implementation registers and dispatches generic hooks sequentially. Config, event and disposal each have their own path. The package root retains its declared SDK and SDK/v2 type references. The TUI subpath is a related lane, and the four V2 subpaths have their own declarations.

This source inventory records public signatures and loading constraints. It makes no claim about runtime dispatch coverage, plugin installation, tool permissions, cancellation, cleanup or unchanged-plugin compatibility.
