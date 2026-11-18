# Applicable phases and runtime provenance v1a

PR01–06 unchanged. phaseBindings is variable-length, with at least one justified applicable disposition per row. Additional phases only where applicable; don't fabricate source-N/A. Broader residuals may use parent owner M0.32; accepted r05/r06 are bounded references, not pending tasks. Preserve historical/downstream owner records.

Optional AuthorityCard.runtimeOrigins:Array<{attempt:positive integer|null,caseIDs:string[],ref:Ref,capture?:{captureID:string,archive:{path,sha256},member:string,memberSha256:string,pointer:string}}>. AcceptedAttempt and runtime origin remain separate. Null historical runtime attempt requires immutable capture provenance, never filename inference. K-only cards may omit runtimeOrigins. Exact IDs/references/scopes remain required; distinct inventory domains and shared IDs do not imply equivalent behavior. No new runtime/requirements/inventory expansion.
