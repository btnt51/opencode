# Implementation supplement v1a — OC01–OC06

Exact DTO/readiness appendix required before parallel writers. Resolve returns credential
material Credential.Value|undefined, not Info; undefined serializesnull. Expected begin
errors storedin attempt, valid/expiredresolution separately, explicit epochphasebounds.
Acquiredattempt immediately registers guaranteedcancelonce, includingterminalstatuses;
recordresult separately beforegraphdisposal. Noacquisition→allnullcleanup; cancellation
isnotcredentialremoval. Finalizermusthave never typederror: consume tryPromise with
Effect.result, retainmarkerfailure, returnvoid. Missingmarkerfailsvalidation.
Pinned baseline source hashes: opencode.ts f9867552252b9569e05a43ff600c52c7130bd745312f714f9d1c82d88dc53a27;
integration.ts f89817cd8ecf67cbb3b53ae4b84f979b03c1f8f70f0d56ba55ecd1729fac01f0;
credential.ts 86f79858c1d7642da62eab521ee5e102316603e23cfa12e693c8be39e4472537.
NativeOpenCodeZen isnotthisCorelifecycle. No production/helper edits ornewexecution.
