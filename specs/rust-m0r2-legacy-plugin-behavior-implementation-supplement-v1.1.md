# Implementation supplement v1.1 — 1-078 / M0.54.r02

LH01 and LH03–LH06 keep the exact pinned source, Bun1.3.14, test names, observations and cleanup gates from v1.0. Attempt1 used manifest-aligned undici-real8.3.0 and stopped at undici initialization. Retain this failure.

LH02 adds a separate legacy-lock-authoritative-undici726 profile. Only the installed alias in a separate owned copy points to exact original lockfile undici7.26.0. Use the bound SHA-512 package archive and preserve both locked files and original manifest. Keep observed results scoped to this profile. A passing selected batch does not establish compatibility with manifest-aligned undici8.3.0 or full plugin coverage.
