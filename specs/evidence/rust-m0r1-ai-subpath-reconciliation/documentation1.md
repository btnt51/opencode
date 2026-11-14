# Static pattern rule

Versioned primary documentation, Node.js v22.15.0:
[subpath patterns](https://nodejs.org/download/release/v22.15.0/docs/api/packages.html#subpath-patterns)
and [resolution algorithm](https://nodejs.org/download/release/v22.15.0/docs/api/esm.html#resolution-algorithm-specification).

Pattern substitution retains nested separators and does not search extensions.
Existing package files provide the finite target expansion. Exact declared keys
are considered before pattern matches.

This rule supports declaration analysis of the pinned manifest. It does not prove
Node/Bun execution, package publication, emitted contents or runtime imports.
