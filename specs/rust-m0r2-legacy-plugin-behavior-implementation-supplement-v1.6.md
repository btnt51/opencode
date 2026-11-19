# Legacy natural plugin lifecycle implementation supplement v1.6

1-078 / M0.54.r02, attempt7. Requirements NL01–NL06.

- **NL01.** Exact Legacy e51fc3232e41bfaa73e7d324f0d40112337b04a0, Bun1.3.14, legacy-lock-authoritative-undici726. Reuse accepted real plugin-loading Effect fixture and disable default plugins. Evidence-only fixture/runner; production paths none.
- **NL02.** Derived local file plugin and generated owned config model fixture/model. Record filtered config, event, and dispose callbacks to owned JSONL. Event selected type test.legacy.lifecycle records synchronously before Promise resolve; dispose waits 1ms before writing marker. No model execution.
- **NL03.** Real Plugin init twice, config observed once. Global EventV2 service remains live outside Instance scope; define nondurable test.legacy.lifecycle with text string, publish MATCH to exact owned directory, OTHER to a distinct owned directory, GLOBAL with no location. Actual returned publication IDs and values recorded. No workspace isolation inference.
- **NL04.** Real InstanceStore lifecycle disposal awaited. Repeat disposal, then publish same-directory AFTER with live publisher. Record unchanged selected trace and successful publication. Never call hooks manually.
- **NL05.** Ordered selected trace config(fixture/model), event(MATCH) whose ID/type/data match the publication, dispose. Four publications, one config/event/dispose each. Async dispose marker present when disposal returns.
- **NL06.** One case “observes loaded legacy plugin config event scoping and disposal”, 30s per test/180s wrapper. Bind generated test/plugin and all exercised source identities; actual case pass, natural process exit/reap/owned root absent and independent verification. Limit scope to these three exact natural lifecycle leaves.
