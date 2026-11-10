# CLI Auth qualification history

This archive preserves completed preparation, failed attempts, discovery probes,
frozen input corpora, source snapshots, oracle snapshots and diagnostic recipes
before the v1.5/r4 result. It is not acceptance of Auth, native Rust or full M0.
The live v1.5/r4 runtime capture is explicitly excluded.

`manifest.json` records each of the 3867 archive members with its raw SHA256,
length and mode, and binds `history.tar.gz` by SHA256. Every member was read back
and verified before copying this archive to both working trees.

The whole v1.3/r2 capture is retained as rejected evidence: controlled server
shutdown and denied-health diagnostics disagreed with that frozen expectation
profile. Its report must never be rebound to newer expectations. Subsequent
owned positive-health and auxiliary-ancestry probes explain the v1.5 profile;
they do not replace its required full88-case run and independent adjudication.

All fixtures use synthetic accounts and local isolated endpoints. Replay inputs
retain their original absolute provenance paths; replay in another location
requires a new capture with separately frozen inputs, not mutation of old raw
reports or their manifests. No accepted native Rust parity is implied.
