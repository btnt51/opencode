# Auth v1.5 result evidence

`manifest.json` binds78new/changed qualification-relative files in `result.tar.gz`
and the base history archive in `../rust-m0r1-auth-history`. Restore history first,
then overlay the result delta. Earlier checker snapshots, failed captures and
review findings remain separate, with their actual hashes and outcomes.

Result archive SHA256:
`de37fd8f03df415d6436c917dbe3def2c50de6e5f382c41e0e502d4c24ef4ec3`.
All members passed roundtrip hash/length/mode verification before both tree copies.
The archive includes runtime capture/audit, exact checker snapshots, actual test
results and code-review binding. Historical candidate/status files inside are
historical records; final acceptance is recorded by the repository qualification
document and final document review after archival verification.

See `../../rust-m0r1-auth-v15-replay.md` for boundaries and replay prerequisites.
