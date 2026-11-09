# RETAINED-COMPAT cross-accounting — public tester addendum v1.3

Replaces only COMPAT05 in paired v1.2; all other requirements unchanged. Plan first.
Exercise independently on fresh temporary profiles:

| Stage | Direct crash | HTTP graceful close |
| --- | --- | --- |
| Initial launch | Logical accounting/managed recovery | Logical accounting/managed recovery |
| Work | Root request1 held; running steps1/physicalAttempts1 | Root request1 held; running steps1/physicalAttempts1 |
| Termination | SIGKILL actual JSONL agent, stdin open; await death | Send public close; correlated success; await shutdown |
| First reopen | Physical/off | Physical/off |
| History | interrupted/restart, counters1/1 | interrupted/shutdown, counters1/1 |
| Second reopen | Physical/managed | Physical/managed |
| History | Identical restart state/counters | Identical shutdown state/counters |

Exactly one provider request per complete sequence. Both reopens inert; off
relinquishes original logical claim. Retained physicalAttempts describes that
original execution; do not replace it with a new physical root. Reasons stay exact.
Preserve direct graceful close/EOF→managed recovery when no intermediate off
reopening consumed the claim.

Own only four M3A/B/C/D test modules. Preserve reviewed v1.2 cases. No production
inspection, SQL or opaque-fixture changes. Public operations, synthetic loopback
providers and bounded cleanup only. Coordinator supplies artifact and runs tests;
report observed histories/request counts and actual results.
