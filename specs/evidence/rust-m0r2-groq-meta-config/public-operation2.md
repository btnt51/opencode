# Groq / Meta public documentary operation v1.1 — bounded reads

Same GM01–06 public contract; Groq/Meta each attempt2/14. Failed attempt1 is retained,
not accepted: public combined output was truncated, manifest was NOT run.
Read tester brief and this operation first; return plan, await READY.

Do not concatenate whole allowlisted files. Use separate sed -n line-range reads,
AT MOST140lines per read and at mostTWO such outputs per tool call. Set output budget
at least8000tokens for two blocks; if any output truncates STOP, do not silently retry.
No repository scripts, JSON validators, custom programs or introspection.

Read all1548lines of reference2.json in successive nonoverlapping <=140line blocks
(1–140,141–280,...,1401–1548). This is public metadata, not raw source.
Read checks2.json in <=140line blocks (389lines). Read projection2.json,
projection2.diff and projection-proof2.json individually (each<140lines).
Inspect EVERY diff hunk and all7per-file proofs; two newleafrows/notices only.
Read human reference and tester brief individually. Never cat allallowlist together.

Accepted-authority content reads ONLY these exact spans (no wholefile reads):
- field-index3.json at Alibaba config coverage:656–675, GenerationOptions/HttpOptions.
- coverage3.json there:479–598 then599–608, conditional Core claims only.
- Vertex children reference1.json:89–178 then179–289, Responses14/Anthropic shapes only.
- Anthropic config reference1.json:1–123, protocol/nested shapes only.
- Each THREE accepted qualification files listed below:1–40 for accepted/K status only.
These span restrictions override the broader file allowlist. Do not follow their links
into any other content. Compare exact nested public shapes and conditional scope;
authority reuse does not confer its provider endpoint/default/auth on Groq/Meta.

Independently GM01–06: exact LanguageModelOptions/Settings/options, routes/defaults/
compatibility, direct/Settings/media forwarding, deferred Groq prefix, Meta hostedtool
option/projection declarations, lazy bearer fallback and Core alias/loading boundaries.
Groq has no media/hostedtool exports in this scope; Meta-only GM04 is not a claim that
Groq implements them. All K/sourcecontracts, N/runtime unobserved; no API calls.
Preserve prior24profiles/history/11guards,parents43/58/92,M030/65,matrix968/1/969;
target26profiles only after independent gates. First failed check/read STOP affectedleaf;
sharedsetup both. File counts differ from hunkcounts.

Raw source/full catalog/typeindex/full original/proposed planning files HASH ONLY.
Read hash-only-inputs2.txt as metadata if needed. Run exactly ONCE:
`sha256sum --quiet --check /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/hash-only-inputs2.txt`
Report actual exitcode, independent GM01–06 PASS/FAIL, everyhunk/sevenproofs.
No contentread outside allowlist/spans, production search, implementation brief/helpers/
imports/config/effects/actualenv/credentials/.aws/recordings/network/models/apps/tests/edits.
Source semantic review and guarded integration separate. No strict OS isolation claim.

Exact public content-read allowlist (with stricter spans above):

- /home/btnt51/ai/opencode/specs/rust-m0r2-groq-meta-config-tester-brief.md
- /home/btnt51/ai/opencode/specs/rust-m0r2-groq-meta-config-reference.md
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/reference2.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/checks2.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/projection2.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/projection2.diff
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/projection-proof2.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/hash-only-inputs2.txt
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-groq-meta-config/public-operation2.md
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-alibaba-config-coverage/field-index3.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-alibaba-config-coverage/coverage3.json
- /home/btnt51/ai/opencode/specs/rust-m0r2-alibaba-config-coverage-qualification.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-vertex-children-config/reference1.json
- /home/btnt51/ai/opencode/specs/rust-m0r2-vertex-children-config-qualification.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r2-anthropic-config/reference1.json
- /home/btnt51/ai/opencode/specs/rust-m0r2-anthropic-config-qualification.json
