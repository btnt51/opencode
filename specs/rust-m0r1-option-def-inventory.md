# M0.29.r04 — конечный остаток параметров

Принято на попытке **3/14**: [акт](evidence/rust-m0r1-option-def-inventory/acceptance.json), публичная проверка PASS, ревью CLEAR. [Точный inventory](rust-m0r1-option-def-inventory.json): **76 параметров / 250 исходных вариантов**; d24/76, e35/117, f17/57.
Варианты развёрнуты в381 ограниченный вход для аудита. Для каждого указаны argv или типизированные подстановки, условия, пять измерений поведения, точные кандидаты доказательств и оставшийся вопрос.

Матрица сохраняется: **890 принято / 79 открыто / 969**. M0 — **28/65**, M0.29partial. Приёмка inventory не повышает статусы параметров.

## Следующая приёмка

**Семь параметров service get/set/unset, 21 вариант, 28 входов.** В принятом state-reference уже55service-сценариев/94дочерних вызова; дополнительно доступны принятые lifecycle-наблюдения. Поэтому эти записи идут перед первым API standalone из ledger: сначала переиспользуется доказанная конфигурационная область.

Точные ID и кандидаты stdout/stderr/exit/readback приведены в JSON. Нужно сопоставить scalar/env ветви, пустое/отсутствующее значение, guards и эффекты. У get возможны migration/password-generation; выбранный чистый getter-профиль заранее инициализирован. У set/unset возможна остановка сервиса до записи; автоматический restart не предполагается.

Новый Original-запуск назначается только после аудита, если останется конкретный обязательный наблюдаемый факт без подходящего принятого результата.

## Полный остаток

| Параметр | Группа | Исходных вариантов | Подготовленных входов |
|---|---|---|---|
| `remaining:cli:$:param:standalone` | e | 3 | 5 |
| `remaining:cli:$:param:server` | e | 3 | 4 |
| `remaining:cli:$:param:auto` | e | 3 | 5 |
| `remaining:cli:$:param:yolo` | e | 3 | 5 |
| `remaining:cli:$:param:dangerouslySkipPermissions` | e | 3 | 5 |
| `remaining:cli:$:param:directory` | e | 3 | 4 |
| `remaining:cli:$:param:continue` | e | 4 | 6 |
| `remaining:cli:$:param:session` | e | 4 | 5 |
| `remaining:cli:$:param:prompt` | e | 3 | 4 |
| `remaining:cli:api:param:standalone` | d | 3 | 5 |
| `remaining:cli:api:param:server` | d | 3 | 4 |
| `remaining:cli:api:param:request` | d | 4 | 8 |
| `remaining:cli:api:param:data` | d | 4 | 5 |
| `remaining:cli:api:param:header` | d | 5 | 10 |
| `remaining:cli:api:param:param` | d | 3 | 5 |
| `remaining:cli:mini:param:standalone` | e | 3 | 5 |
| `remaining:cli:mini:param:server` | e | 3 | 4 |
| `remaining:cli:mini:param:continue` | e | 4 | 6 |
| `remaining:cli:mini:param:session` | e | 4 | 5 |
| `remaining:cli:mini:param:fork` | e | 3 | 5 |
| `remaining:cli:mini:param:replay` | e | 3 | 5 |
| `remaining:cli:mini:param:replayLimit` | e | 3 | 6 |
| `remaining:cli:mini:param:model` | e | 4 | 5 |
| `remaining:cli:mini:param:agent` | e | 3 | 4 |
| `remaining:cli:mini:param:prompt` | e | 3 | 4 |
| `remaining:cli:mini:param:demo` | e | 3 | 5 |
| `remaining:cli:pair:param:url` | f | 3 | 4 |
| `remaining:cli:plugin/add:param:package` | f | 3 | 4 |
| `remaining:cli:plugin/check:param:target` | f | 3 | 4 |
| `remaining:cli:plugin/list:param:builtin` | f | 3 | 5 |
| `remaining:cli:plugin/remove:param:package` | f | 3 | 4 |
| `remaining:cli:plugin/update:param:target` | f | 3 | 4 |
| `remaining:cli:run:param:standalone` | e | 3 | 5 |
| `remaining:cli:run:param:server` | e | 3 | 4 |
| `remaining:cli:run:param:message` | e | 4 | 8 |
| `remaining:cli:run:param:continue` | e | 4 | 6 |
| `remaining:cli:run:param:session` | e | 4 | 5 |
| `remaining:cli:run:param:fork` | e | 3 | 5 |
| `remaining:cli:run:param:model` | e | 4 | 5 |
| `remaining:cli:run:param:agent` | e | 3 | 4 |
| `remaining:cli:run:param:format` | e | 4 | 5 |
| `remaining:cli:run:param:file` | e | 5 | 10 |
| `remaining:cli:run:param:title` | e | 3 | 4 |
| `remaining:cli:run:param:thinking` | e | 3 | 5 |
| `remaining:cli:run:param:auto` | e | 3 | 5 |
| `remaining:cli:run:param:yolo` | e | 3 | 5 |
| `remaining:cli:run:param:dangerouslySkipPermissions` | e | 3 | 5 |
| `remaining:cli:serve:param:hostname` | f | 3 | 4 |
| `remaining:cli:serve:param:port` | f | 3 | 6 |
| `remaining:cli:serve:param:cors` | f | 4 | 7 |
| `remaining:cli:serve:param:service` | f | 3 | 5 |
| `remaining:cli:serve:param:stdio` | f | 3 | 5 |
| `remaining:cli:service/get:param:key` | d | 3 | 4 |
| `remaining:cli:service/get:param:name` | d | 3 | 4 |
| `remaining:cli:service/set:param:key` | d | 3 | 4 |
| `remaining:cli:service/set:param:value` | d | 3 | 4 |
| `remaining:cli:service/set:param:nestedValue` | d | 3 | 4 |
| `remaining:cli:service/unset:param:key` | d | 3 | 4 |
| `remaining:cli:service/unset:param:name` | d | 3 | 4 |
| `remaining:cli:session/delete:param:standalone` | d | 3 | 5 |
| `remaining:cli:session/delete:param:server` | d | 3 | 4 |
| `remaining:cli:session/delete:param:sessionID` | d | 3 | 4 |
| `remaining:cli:session/export:param:standalone` | d | 3 | 5 |
| `remaining:cli:session/export:param:server` | d | 3 | 4 |
| `remaining:cli:session/export:param:session` | d | 3 | 4 |
| `remaining:cli:session/export:param:sanitize` | d | 3 | 5 |
| `remaining:cli:session/import:param:standalone` | d | 3 | 5 |
| `remaining:cli:session/import:param:server` | d | 3 | 4 |
| `remaining:cli:session/import:param:file` | d | 3 | 4 |
| `remaining:cli:session/import:param:directory` | d | 3 | 4 |
| `remaining:cli:uninstall:param:keepConfig` | f | 4 | 6 |
| `remaining:cli:uninstall:param:keepData` | f | 4 | 6 |
| `remaining:cli:uninstall:param:dryRun` | f | 3 | 5 |
| `remaining:cli:uninstall:param:force` | f | 4 | 6 |
| `remaining:cli:upgrade:param:target` | f | 3 | 4 |
| `remaining:cli:upgrade:param:method` | f | 5 | 11 |

Состояния K/source identity и candidate-unreconciled обозначают этап сопоставления. Ни один кандидат не объявлен новым выполненным сценарием; source-контракт и фактическое наблюдение проверяются отдельно по действующей [политике](rust-original-evidence-policy.md).
