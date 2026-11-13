# M0.29.r02.Q-prompt — пропущенные и пустые аргументы auth

Принято на попытке **1/14**; [ревью CLEAR](evidence/rust-m0r1-option-auth-mcp/prompt-resolution/review1.json). [JSON с доказательствами](rust-m0r1-option-auth-mcp-prompt-resolution.json) дополняет неизменённую [карту80вопросов](rust-m0r1-option-auth-mcp-source-map.json). Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

## Установленное поведение

Для10случаев без target/credential или с пустой строкой в этих полях noninteractive guard завершает обработчик до создания клиента. При отсутствии обоих сначала проверяется target. Диагностика просит integration ID/name либо credential ID/label; exit1. Это контракт по закреплённым исходникам, подкреплённый принятыми N01–N05: exit1, пустой stderr, отсутствие timeout и неизменность7снимков файлов в каждом исходном случае. Пустые варианты выведены из того же truthiness-ветвления, не объявляются новыми наблюдениями.

Для2случаев method omission/empty правило одинаково: один загруженный метод выбирается автоматически, несколько требуют интерактивности, отсутствие методов даёт более раннюю ошибку. Fixture объявляет один owned-form method update, но это не наблюдение фактически загруженного каталога. F01 подтверждает form outcome с явным методом в старом окружении; успех двух новых вызовов не заявляется. Их catalogue/routing/account-state обязательства остаются в Q-route.

| Case ID | Решение | Свидетель | Остаток |
| --- | --- | --- | --- |
| auth-login-target-omitted | Noninteractive отказ до client, exit1 | N01, related; empty по source | Нет по этому вопросу |
| auth-login-target-empty | Noninteractive отказ до client, exit1 | N01, related; empty по source | Нет по этому вопросу |
| auth-login-method-omitted | Контракт выбора method установлен | F01, related | Q-route/catalogue/state |
| auth-login-method-empty | Контракт выбора method установлен | F01, related | Q-route/catalogue/state |
| auth-logout-target-omitted | Noninteractive отказ до client, exit1 | N02, related; empty по source | Нет по этому вопросу |
| auth-logout-target-empty | Noninteractive отказ до client, exit1 | N02, related; empty по source | Нет по этому вопросу |
| auth-logout-credential-omitted | Noninteractive отказ до client, exit1 | N04, related; empty по source | Нет по этому вопросу |
| auth-logout-credential-empty | Noninteractive отказ до client, exit1 | N04, related; empty по source | Нет по этому вопросу |
| auth-switch-target-omitted | Noninteractive отказ до client, exit1 | N03, related; empty по source | Нет по этому вопросу |
| auth-switch-target-empty | Noninteractive отказ до client, exit1 | N03, related; empty по source | Нет по этому вопросу |
| auth-switch-credential-omitted | Noninteractive отказ до client, exit1 | N05, related; empty по source | Нет по этому вопросу |
| auth-switch-credential-empty | Noninteractive отказ до client, exit1 | N05, related; empty по source | Нет по этому вопросу |

## Объём и проверки

12вопросов Q-prompt разрешены на уровне указанного контракта; у2method-случаев runtime-обязательства сохранены. После применения overlay остаётся42случая с runtime-вопросами вместо52.8exactreuse не меняются. Новых запусков0, повышений параметров0, M0 остаётся28/65.

Проверяются:12точныхIDs, source/архив/fixture hashes, фактические поля N01–N05, сохранение2обязательств, согласованность MD/JSON. [Механическая проверка](evidence/rust-m0r1-option-auth-mcp/prompt-resolution/mechanical-check1.json) PASS, ревью PROMPT01–04 CLEAR подтвердило достаточность доказательств в указанном объёме. Архивный cleanup не выдаётся за новый запуск. Старые checker findings не исправлены этим документом.
