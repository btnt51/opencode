# Public artifact contract v1 — M0.32.r04

Candidate schemaVersion1/taskM0.32.r04/story_id1-007/baselinepinnedSHA;
dependency {task:M0.32.r03.closeout,path,sha256,accepted:true}; factsK10,
mechanisms5,acceptedCases7sanitized,retainedOwners, new_Original_runs0,
new_runtime_tests0,whole_M032_acceptedfalse,whole_epic_acceptedfalse,unchangedcounts.

RMK01: Core stored-account removal targets a credential ID.
RMK02: Removing an inactive account preserves the active account.
RMK03: Removing the active account selects the newest remaining same-integration
stored account; no remaining account means no stored replacement.
RMK04: Removing an unknown ID through the direct public service is a no-op; CLI
account selection can fail before removal.
RMK05: CLI matching supports exact credential ID or case-insensitive unique label;
ambiguous/missing labels fail.
RMK06: An environment-only connection requires unsetting its environment variable;
logout does not change that environment.
RMK07: Public HTTP removal is DELETE /api/credential/:credentialID, with NoContent
success; this is a source contract, not a new HTTP observation.
RMK08: The exposed OAuth implementation contract has authorization, optional refresh
and optional label behavior; no provider logout/revoke callback is exposed.
RMK09: The eight approved provider IDs react to stored-credential switching through
reload work; actual asynchronous completion is not established here.
RMK10: Native caller/default-chain authentication is separate from Core stored-account
ownership; no cloud revocation or SDK-cache clearing is qualified.
END RMK FACTS

Facts {id,statement,kind:K,refs:approvedpublicauthorities}.
Mechanisms {id,classification,caseIDs orproviderIDs orrosterRef}:
stored-removal/composed_K_N/S11,S12,I03;
selection-errors/composed_K_N/S13,S14,S16;
environment-ownership/composed_K_N/S15;
provider-reactions/source_K/exact8IDs azure,digitalocean,github-copilot,gitlab,modal,
opencode,openai,snowflake-cortex;
native-caller-ownership/source_K/ID-onlyrosterRef.
AcceptedcaseprojectionONLYID/publicoperation-outcome/kindN/genericsharedscope/provenance;
no rawfixturepaths/secrets/stacks/archivecontents. Originalarchivehashes/pointers HASHONLY.
S11 removeAthenB IDs=>Bthenempty;S12 removeBthenA caseinsensitivelabel=>Athenempty;
S13unknownfailunchanged;S14ambiguousfailunchanged;S15environmentauthunsetinstruction,
noenvdelete;S16nostoredfails;I03interactiveremoveactiveB=>A. No inferredfreshprocess
logoutpersist/revocation/catalogconvergence. Parentcounts/ownersretained.
