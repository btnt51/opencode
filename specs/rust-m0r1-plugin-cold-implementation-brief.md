# IMPLEMENTATION BRIEF — M0.25 v1.1.0

**Задача:** семь новых cold-plugin наблюдений на pinned Original; production writes **NONE**. Root владеет временным оператором, namespace transport, captures, audit, публичными artifacts, документацией и Git. Тестер владеет только `C/rust/e2e/tests/cli-plugin-cold/test_plugin_cold.py`.

**PCOLD01 — reuse.** Использовать accepted plugin v1.4 qualification SHA256 `98be718577d39a320d0885fece68977ddb0159fe36062ef0b8f0ccbb61be37a2`, report SHA256 `812a6c657277993ed2758ffe2ebc92508ddc7c9a33822ff1acf59eefb3aec80f`, fixture-manifest SHA256 `885b03c8589bbaf40ae904c64f1f73bdf4bfcdf634920724e42eaf8df2783c13`. Не повторять36 accepted cases; bare `plugin` reuse.

**PCOLD02 — dispatch.** Единственный новый dispatch capture: `P plugin m0r1-unknown-child`. Root замораживает точные публичные stdout/stderr/exit.

**PCOLD03 — finite corpus.** C01 `plugin list`; C02 `plugin list --builtin`; C03 `plugin check`. Каждый профиль независимо выполняет команду cold, затем settled: шесть captures. Итого семь, без retries/замены результатов.

**PCOLD04 — isolation/activation.** Использовать существующий persistent `unshare+bwrap` transport. Отдельный owned mapping `/sandbox` на профиль. Accepted S остаётся byte-identical: ID `fixture.server`, revision `42a3d88c973a2310aff6435f5e995610214bfa20`, repository `/sandbox/git/s`, marker `/sandbox/markers/s.json`, options `{}`. Cold CLI сам запускает managed service; никаких предварительных start/integration/plugin запросов. Initial cache/install/state свежие, marker отсутствует.

После cold capture — упорядоченные integration/plugin GET pairs с точным location `/sandbox/cwd`, до первого ready pair: total15s, request≤5s/remaining, interval50ms. Затем settled capture. Конфигурация/репозиторий сохраняют bytes/modes; только объявленные install/cache/marker эффекты разрешены.

**PCOLD05 — authentic evidence.** Root публикует immutable report, fixtures, oracle и bindings по схеме ниже; сохраняет полные originals отдельно private/hash-bound. CLI≤30s, service start≤150s, stop≤90s. Все фактические failure/partial/lifecycle данные сохраняются. Root независимо наблюдает обязательные процессы и проверяет отсутствие всех reported/discovered owned ресурсов. Cleanup стадии независимы.

Cold oracle — состояние/формат/инварианты, а не единственный race-dependent golden. Фактические cold bytes сохраняются; functional completeness оценивается отдельно. Settled S обязателен. Unexpected cold shape требует парного уточнения, не автоматического allowlist.

**PCOLD06 — closure.** Тестер проверяет saved public artifacts плюс meaningful negative mutations; Root проверяет исполнение/audit. Required: полный replay test, финальный affected review CLEAR. Закрываются dispatch/list/profile-cold residuals. Check-update handler остаётся M0.26; два parameter residuals — M0.29 с original_owner M0.25, прежними IDs/variants. Native/platform/remote/full-command parity не заявляются.
