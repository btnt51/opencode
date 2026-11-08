# M3B logical Steps and pre-output retries

2026-11-08: qualified experimental milestone. Contracts:
[implementation v1.3](rust-m3b-implementation-brief.md),
[public tester v1.3](rust-m3b-tester-brief.md),
[normative public contract v1.3](rust-m3b-public-contract.md).

Opt-in `--step-accounting logical` separates model-visible Steps from Physical
Attempts. Generic pre-output retries retain the Step and allowance, persist
counters/deadlines, and resume after managed restart. The full classifier
representable at the native HTTP/stream boundary is implemented. Physical
accounting remains the default; final-allowance logical requests disable tools
and carry the exact request-only baseline constraint. The Bun plugin bridge
remains in use.

## Qualification

| Gate | Actual result | Evidence |
| --- | --- | --- |
| Full retained M2/M3A behavior | 139 tests passed, 2013.900s, exit0 | `/tmp/m3b-retained-frozen-r2.log` |
| Full frozen M3B suite | 38 tests passed, 989.680s, exit0; no fail-fast | `/tmp/m3b-full-frozen-r3.log` |
| Rust 1.85.1 checks | fmt, locked/offline all-target check, all-target Clippy with warnings denied, workspace test and release passed | Coordinator command chain, session6217, exit0 |
| Built-in Rust unit tests | 0 tests; behavioral evidence is the Python suites above | Same Cargo test invocation |
| Canonical root Bun check | 35/35 tasks passed, cached, exit0 | `/tmp/m3b-bun-check.log` |
| Independent review | No confirmed production defects; final affected tests accepted | `m3b_review`, final frozen test identity below |

The independent public suite covers accounting/CLI compatibility, final-allowance
requests, classifier families/selectors/precedence, output gates, caller deadlines,
hints/jitter, retry and independent global budgets, interruption, drains, managed
recovery, discarded partial spans and old claimed profiles. Static review also
verified classifier distinctions with observationally equivalent public outcomes.

The producer fixture `rust/e2e/fixtures/m3b-m3a.sqlite` was created through the
qualified M3A public CLI, observed running, SIGKILLed/waited and copied opaquely.
No SQL inspection/editing was used. Routine tests copy the committed artifact;
they require no old executable. Fixture SHA-256:
`cc05fdc54386122ce3b1839d992a6bbd4d6e3362eb4d898f5216e7973bf2158d`.
Producer binary SHA-256:
`29ef70903c92dc60393901786679c8a8b6b133a3045c10efc5f540f10c3fa536`.

## Prior failures and disposition

The first retained run stopped after 130 cases on a timeout awaiting the original
near-body-limit `drain.started`, before crash/recovery. One isolated rerun and
three consecutive repeats passed; the complete 139-case rerun then passed without
a production change. Review found no causal regression; the original timing
failure remains unexplained. Initial log: `/tmp/m3b-retained-final.log`.

Early new-suite failures were fixture/assertion errors: incomplete expected MAX
text, requesting replay from live-only SSE, malformed argument-fragment completion,
request totals that omitted retries, and an extra promoted input beyond root plus 31
steers. The analyst rechecked unchanged v1.3 requirements; the tester audited the
entire suite and corrected phase isolation, gates, receipts and exact counters.
Affected review accepted the corrections without weakened requirements. The final
full 38 run supersedes earlier partial results. It emitted one provider-side
ConnectionResetError during crash testing; all 38 assertions still passed.

## Frozen SHA-256 identities

- `agent.rs`: `6d9efde321358f1fa96945abd387d2593820b64fac1fc42bd5a02c9f56d48d92`
- `serve.rs`: `7040833b4c171b7b0295efd87dd4b69386dbb3b4fed745fb1cb24cdd78f34bd7`
- `main.rs`: `9788ea2df87ee2ef26b7aac9b80bc334b48fd7e7a8ef711c89bfdcf2d7a2823f`
- `retry.rs`: `787f27a6026127a030439dbda042918b1497d69cb4d266356a031a41e4692630`
- `Cargo.lock`: `e68e63d7a21983e22f18cdd4f21b6f7f9d2652847a349c1509d3888d3972b425`
- CLI manifest: `d09578fa8806c4b62a68b2828dab7a6a02aa4ee6c36fd1b412ad9b95e692ed96`
- Public tests: `ebe1865ff58e5a2c0c79281d240dec72345dc2fc8dc4566a5c0cde293f797cec`
- Release: `9daa52a1492d5c689ac9635a73c5de0cb131eb5fbbd0d3bcb73291ebe8203599`

## Remaining migration scope

No paid calls, external providers or real user data were used for this stage.
The installed backend was not switched. M3B does not complete full M0/M2/M3 or the
Rust rewrite: broader agent configuration/allowance parity, plugin retry decisions,
SDK-only structured failures, continuation/compaction, instructions, same-Session
joining/coalesced wakes, jobs, broad tools/providers/plugins, wire/client parity,
real-data migration and release remain open. The next execution-coordination
contract is [M3C v1.1](rust-m3c-public-contract.md).
