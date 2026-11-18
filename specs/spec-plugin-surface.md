# V2 public plugin surface

This reference covers the source contract of `@opencode/plugin@2.0.16` at commit `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a` for M0.53.r01. The public inventory identifies plugin entrypoints, exports and members. The [qualification record](rust-m0r1-plugin-surface-qualification.json) binds the accepted public artifacts and review results.

The source review found 63 effective public modules, 329 direct export occurrences and 355 occurrences after namespace expansion. The inventory has 5,151 entities, including 2,069 function or call signature entities and 10 objects with a call signature and separate properties. The 24 same-declaration groups identify documented relationships between facades. They count those groups rather than all methods.

Each entity ID has the form `v2.plugin/<surface>/<kind>/<path>`. Each path segment uses URI component encoding before joining with `/`. A literal hook key such as `http.request` occupies one segment. Promise, Effect, TUI, host and auxiliary surfaces retain their own identities. An export can share a declaration with another export, while each public facade retains its own occurrence and ID.

Signatures preserve generic parameters, constraints and defaults. The canonical declaration retains its type parameters. A projection records explicit arguments or the defaults used when arguments are omitted. A boundary entry identifies a type owned by another package and gives the applicable version information. Opaque evidence IDs tie public facts to the reviewed declarations.

Success cases, errors and ordering, effects and unchanged user plugin compatibility, and outcome reconciliation are the scope of M0.53.r02–r05. The r01 inventory passed all eight public tests and final review.
