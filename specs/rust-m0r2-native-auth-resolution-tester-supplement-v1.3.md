# Public tester operation supplement v1.3

Analyst `original_plan_contract`. DR01–DR06 and complete 78-case appendix unchanged.
After coordinator reserves attempt3:

- Correct owned syntax and operational defects; reading your standalone parser
  diagnostics is allowed. They contain only the owned input, without imports.
- Save immutable parse results with exact input hashes. Reuse only matching
  passing results between check and run; never reuse a failed result.
- Before native execution, prove required private namespace and loopback-only
  networking. The coordinator provides the isolated launch.
- Enforce target, overall and closure deadlines; terminate/reap only owned
  processes, remove owned root even on setup failure or termination.
- Record first failing case/stage and safe error category; record cleanup
  separately without replacing that failure.
- Execute actual 78-case operation only after readiness. Stop at first failure;
  report actual completed cases and cleanup by message.

No production reads, altered expectations, runtime retry or budget reset.
Allowed writes remain only `rust/e2e/tests/native-auth-resolution/`.
