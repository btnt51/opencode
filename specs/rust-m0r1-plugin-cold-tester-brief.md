# PUBLIC TESTER BRIEF — M0.25 v1.1.0

**Задача:** проверить immutable public capture artifacts для **PCOLD01–06**. Plan first; один runnable stdlib unittest. Только AST/static execution тестером; Root запускает тест. Own only `rust/e2e/tests/cli-plugin-cold/test_plugin_cold.py`. Transport/application/helper sources не нужны и не разрешены для чтения.

**PCOLD01:** проверить hashes supplied accepted-bindings и opaque fixture inputs; accepted36 cases/bare-plugin reuse не повторять.

**PCOLD02–03:** report содержит ровно семь capture IDs в порядке:

```text
D01
C01-cold C01-settled
C02-cold C02-settled
C03-cold C03-settled
```

Exact argv suffixes: D01 `["plugin","m0r1-unknown-child"]`; C01 `["plugin","list"]`; C02 `["plugin","list","--builtin"]`; C03 `["plugin","check"]`. Никаких повторных target captures.

**PCOLD04:** три независимых namespaces; cwd `/sandbox/cwd`. S: ID `fixture.server`, full revision `42a3d88c973a2310aff6435f5e995610214bfa20`, exact bound target, options `{}`. До каждого cold capture marker отсутствует, cache/install/state свежие; нет server-start или activation HTTP операции.

Между cold и settled — GET `/api/integration`, затем GET `/api/plugin`, query:

```python
urllib.parse.urlencode({"location[directory]": "/sandbox/cwd"})
```

Basic `opencode:mcp-list-test-password`; секретные заголовки не публикуются. HTTP200:

```json
{"location":{"directory":"/sandbox/cwd"},"data":[]}
```

Extras разрешены. Integration data — array. Ready plugin data содержит active `opencode.plan` builtin и S с exact target/revision, `features.server:true`, `state.status:"active"`. Только valid-unready пары допускают retry50ms; total15s/request≤5s remaining. Ошибки чтения/transport/status/schema не стираются поздним успехом.

**PCOLD05:** проверить schema/order/digests/references, streams/oracles, lifecycle bounds, snapshots, readiness chronology и independently bound cleanup audit. Cold characterization и functional verdict разделены; missing S не functional PASS. Settled inventory обязателен. Проверки artifacts не доказывают независимое исполнение: Root supplies separate runtime/physical attestation.

Добавить negative mutations для отсутствующего capture, неверного argv/order/hash, warming-before-cold, неподтверждённого ready, mutation config, ложного natural result, пропущенного owned process/cleanup failure и неверного verdict.

**PCOLD06:** фиксированная область — семь captures; parameter breadth/M0.26/platform/native remain open.

Inputs: `ROOT_PLUGIN_COLD_REPORT_PATH`, `ROOT_PLUGIN_COLD_BINDINGS_PATH`, `ROOT_PLUGIN_COLD_FIXTURE_PATH`, `ROOT_PLUGIN_COLD_ORACLES_PATH`; все absolute regular JSON artifacts. Missing inputs fail. Safe command из `C/rust/e2e`:

```text
python3 -m unittest discover -s tests/cli-plugin-cold -p test_plugin_cold.py
```

Никаких приложений/namespace запусков из теста.
