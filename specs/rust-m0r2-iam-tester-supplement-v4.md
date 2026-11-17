# Public tester supplement v4 — IAM01–06

The 16-case/13-request oracle is unchanged. Readiness and runtime produce separate
immutable evidence under attempt<N>/readiness/ and attempt<N>/runtime/. Readiness
PASS stays available at runtime start. Require current matching PASS readiness and
input hashes; reject an existing runtime namespace or runtime artifacts. Never
delete evidence for eligibility or overwrite results. Exclusively create each
operation's namespace; common attempt directory may already contain readiness.
Record attempt ID and input hashes in both receipts.

Gate order: input snapshot; strict typecheck and real cleanup regression (or exact
passing input-bound reuse); current launcher AST/Bun parse/readiness; isolated raw
namespace/network proof; fresh runtime claim; finite operation; bounded cleanup and
evidence; canonical; review. First failure STOP. Reuse requires exact hashes for
all inputs covered by the receipt. Changed launcher needs current readiness; no
target work before preconditions pass. Next reserved attempt is4.
