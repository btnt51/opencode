# M0.02 — конечная матрица CLI-профилей

Статус: принят документационный результат; [акт](rust-m0r1-cli-matrix-status.md), [qualification](rust-m0r1-cli-matrix-qualification.json). Это инвентарь оставшихся работ, не приёмка CLI/Rust parity.

Машиночитаемый источник: [matrix JSON](rust-m0r1-cli-profile-matrix.json). Baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

## Итоги

- commands: **45**
- aliases: **1**
- parameters: **121**
- flags: **93**
- arguments: **28**
- declared_globals: **1**
- advertised_globals: **6**
- release_targets: **12**
- accepted_cases: **788**
- missing_cases: **181**
- cross_cutting_profiles: **10**
- whole_commands_accepted: **0**

Каждый параметр учитывается по ID владельца. Повторяющееся имя опции не объединяет разные команды. Help/parser cases отделены от handler observations. Принятые случаи имеют точные JSON pointers к архивным публичным отчётам и квалификациям; исходные pending-флаги producer не заменяют внешнюю приёмку.

## Команды и ближайшие владельцы

| ID | Help/parser | Принятые handler observations | Остаток |
| --- | ---: | ---: | --- |
| `cli:$` | 4 | 0 | M0.03 |
| `cli:acp` | 1 | 0 | M0.16 |
| `cli:api` | 5 | 0 | M0.15 |
| `cli:auth` | 1 | 1 | M0.24 |
| `cli:auth/list` | 2 | 13 | M0.24 |
| `cli:auth/login` | 2 | 53 | M0.24 |
| `cli:auth/logout` | 1 | 11 | M0.24 |
| `cli:auth/switch` | 1 | 15 | M0.24 |
| `cli:debug` | 1 | 1 | M0.27 |
| `cli:debug/agents` | 1 | 51 | M0.27 |
| `cli:debug/config` | 1 | 34 | M0.27 |
| `cli:debug/paths` | 2 | 31 | M0.27 |
| `cli:mcp` | 1 | 0 | M0.29 |
| `cli:mcp/add` | 4 | 0 | M0.04 |
| `cli:mcp/auth` | 2 | 0 | M0.05 |
| `cli:mcp/list` | 1 | 0 | M0.06 |
| `cli:mcp/logout` | 2 | 0 | M0.07 |
| `cli:mini` | 2 | 0 | M0.13 |
| `cli:models` | 1 | 0 | M0.17 |
| `cli:pair` | 7 | 0 | M0.18 |
| `cli:plugin` | 1 | 1 | M0.25 |
| `cli:plugin/add` | 2 | 25 | M0.26 |
| `cli:plugin/check` | 1 | 13 | M0.25 |
| `cli:plugin/list` | 1 | 14 | M0.25 |
| `cli:plugin/remove` | 2 | 6 | M0.26 |
| `cli:plugin/update` | 1 | 6 | M0.26 |
| `cli:reload` | 1 | 0 | M0.19 |
| `cli:run` | 3 | 0 | M0.12 |
| `cli:serve` | 3 | 1 | M0.14 |
| `cli:service` | 1 | 0 | M0.23 |
| `cli:service/get` | 1 | 147 | M0.23 |
| `cli:service/restart` | 1 | 4 | M0.23 |
| `cli:service/set` | 3 | 51 | M0.23 |
| `cli:service/start` | 1 | 51 | M0.23 |
| `cli:service/status` | 1 | 98 | M0.23 |
| `cli:service/stop` | 1 | 51 | M0.23 |
| `cli:service/unset` | 2 | 20 | M0.23 |
| `cli:session` | 1 | 0 | M0.29 |
| `cli:session/delete` | 2 | 0 | M0.11 |
| `cli:session/export` | 1 | 0 | M0.09 |
| `cli:session/import` | 2 | 0 | M0.10 |
| `cli:session/list` | 3 | 0 | M0.08 |
| `cli:stats` | 7 | 0 | M0.20 |
| `cli:uninstall` | 1 | 0 | M0.22 |
| `cli:upgrade` | 5 | 0 | M0.21 |

Namespace без собственных параметров также имеет строку dispatch/no-child. Число observations означает количество сохранённых CLI-вызовов в принятом профиле, а не количество функций. Ни одна команда целиком не объявлена принятой.

## Конечные общие профили

| ID | Владелец | Публичный случай |
| --- | --- | --- |
| `profile:option-rules` | M0.29 | Compare inherited root/global options before/after subcommand; boolean default/explicit/negation, optional vs required and repeated options using owner-specific declarations. |
| `profile:config-location` | M0.27 | Run debug config/agents and root with no config, global config, upward project config and explicit config path; compare config-dir override vs XDG fallback. |
| `profile:env-paths` | M0.27 | debug paths each declared selector with HOME/test-home and XDG fallback; OPENCODE_DB relative/absolute/:memory:/empty and DISABLE_CHANNEL_DB 0/1/false/true. |
| `profile:auth-config` | M0.24 | 16 observations: 3 password fallback/precedence, 3 stored+environment mutations, 2 config-root JSON lists, 8 compiled-channel JSON lists; no Cartesian multiplication. |
| `profile:service-channels` | M0.23 | service get/set/unset/status/start/restart/stop under eight declared build-channel fixture profiles; preserve accepted channel-specific sharing/collision/migration cases and fill only remaining lifecycle/field combinations. |
| `profile:plugin-cold` | M0.25 | plugin list/check before activation vs settled with owned package; retain existing settled fixtures. |
| `profile:plugin-remote` | M0.26 | plugin add/check/update/remove with controlled registry version, controlled Git ref and resolution failure; remote endpoints served locally. |
| `profile:connections` | M0.29 | For commands declaring --server/--standalone: valid explicit server vs unreachable/auth rejected, implicit discovery vs private server in owned environment; no command×platform multiplication. |
| `profile:platforms` | M0.36 | For each of the12 declared release target variants, specify executable/runtime support and CLI startup/path/PTY/service/install verification method; retain exact Linux aarch64 observations only. |
| `profile:runtime-build-inputs` | M0.28 | Compare root CLI name, --version, service channel filenames and artifact build identity using declared build inputs; source/local vs genuine compiled profile. |

Восемь service build channels: `latest`, `dev`, `beta`, `next`, `local`, `prod`, `feature/a`, `feature?a`. Их fixed config/migration cases не доказывают все lifecycle сочетания. Source/local и dev compiled fixtures учитываются ровно в своих принятых границах.

Двенадцать release target вариантов перечислены в JSON с OS/arch/ABI/AVX2. Они остаются открытыми под M0.36; Linux aarch64 runtime не распространяется на другие платформы.

## Как исполнять остаток

Выбирать следующий ID задачи плана и связанные missing cases. Сначала вычесть уже принятые exact fixtures, затем зафиксировать конечный brief с конкретными валидными sibling arguments. Для параметров сравниваются перечисленные варианты omission/default, explicit values, choices и type/cardinality errors; неподдерживаемая negation должна фиксироваться как диагностика, а не становиться новым требованием. Конфликтующие параметры проверяются раздельно и в конкретных конфликтных случаях, не полным декартовым произведением.

Missing-записи не задают придуманных ожидаемых outputs: их фиксирует baseline capture соответствующей задачи. Новые неизвестные границы относятся к существующему владельцу. Переход к M0.03 — после независимого аудита этой матрицы. Полные CLI/M0 и Rust parity остаются открытыми.

## После приёмки snapshot M0.02

[M0.03.a](rust-m0r1-root-tui-a-status.md) принят отдельно: explicit-server directory/early-error reference. Числа JSON выше относятся к исходному принятому snapshot M0.02; его evidence/hash не переписаны. Родитель M0.03 и remaining клетки не считаются закрытыми целиком. [M0.03.b](rust-m0r1-root-tui-b-status.md) принят для настроенного dev-runtime; failed clean-runtime observation сохранён. Очередь — M0.03.c.
