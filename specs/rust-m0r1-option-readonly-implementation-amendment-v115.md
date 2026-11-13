# IMPLEMENTATION amendment — M0.29.b v1.0.15

Bounded read-only recheck confirms an identity-model inconsistency: planned-case identity and historical-binding identity are complementary for reuse, not mutually exclusive. Public predicates legitimately contain both. All reuse-resolution paths must enforce the same mapping semantics below; do not bypass REUSE_SCOPE.

Audit covered the five published binding artifacts: legacy auth, parser reuse, value reuse, additional uses and owner refusals. They intentionally have different leaf schemas. Preserve those schemas; do not add fields, normalize unrelated scopes or rewrite frozen inputs.

Required outcome: all56 existing tests and meaningful guards remain; every one of150 normative predicates still resolves/evaluates exact owner/case/use/purpose. No Source/runtime changes. New operator window requires the tester public correction plan and stable handoff. Public identity semantics and counterexamples are specified in the paired tester amendment v1.0.15.
