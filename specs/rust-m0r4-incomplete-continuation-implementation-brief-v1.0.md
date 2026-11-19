# M0.45.r04 incomplete stream continuation accounting v1.0

Story 1-148. M0.45.r03 accepted. Two unchanged selected pinned Core runner tests, no new fixture.

- **IS01** Incomplete stream after visible Partial closes with provider.invalid-output, then synthetic continuation and a new completed assistant. Two requests and distinct assistant identities. Projection replay preserves context.
- **IS02** Combined transparent retry and partial continuation proves 11 physical calls, 10 retry events, six failed assistant records and five synthetic continuations. Transparent retries preserve assistant identity, post-output continuation starts a new assistant.
- **IS03** Public synthetic text: The previous response was interrupted. Continue from where you left off without repeating completed content. No description.
- **IS04** Scope is Step/Physical Attempt accounting. Selected scripted inputs carry no usage receipt, so nonzero partial token/cost accounting remains unobserved.
- **IS05** One bound Bun1.4.2 execution from pinned Core with exact two-case filter, 2 pass, 0 fail, owned loopback, scripted in-process fixture and virtual clock.
- **IS06** Stable input hashes, exact test/cwd/log receipts, exit/reap/root cleanup and canonical35/35. Independent review. No app/test source changes. Context rejection, restart and extra failure variants separate.
