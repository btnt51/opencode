# 4-062 v2.2. CC-R03/04

For the existing serve --tui-compat on + logical accounting profile, the wire model input after recovery contains the original user and the typed restart notice as role user. The native session.history representation of the same notice remains role system; the V2 projection retains its existing synthetic identity. Do not equate the two public representations. The incomplete assistant and partial marker remain excluded from the model input. Keep one restart notice, the previous completed tool-repair user notice, and all expectations of v2/v2.1.

The older physical accounting and native JSONL/HTTP-without-V2 profile retain their accepted system-role restart behavior. The public M3A regressions test_default_ten_recovery_attempts_are_exhausted_only_on_eleven and test_recovery_notice_exact_history_array_limit cover it.

Same test path/ownership. In focused case add explicit raw system record check and V2 synthetic notice ID preserved on terminal reopen. Continue to require exact role user on recovery wire. Root runs tests and existing regressions.
