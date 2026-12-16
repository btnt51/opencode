# Реализация 6-020 v1.0

Достаточно подтвердить, что прежние механизмы в rust/target/seq-refactor-worktree соответствуют P01–P04. Изменения приложения и тестов не требуются. Эталон P02 берётся из specs/evidence/rust-m3-location-host/act.json, LH-R01–04, и rust-m3-session-location. Версия 2.3.2. Дополнительный запуск Original не нужен. При конкретном пробеле сообщить координатору. Проверки, акт, фиксация ревизии и хеша бинарника выполняются координатором.

## 6-020 / M5.19.r02 v1.0

**P01.** Два существующих публичных теста покрывают выбранную разрешённую Location. Сессия использует её модель и инструменты, повторное создание с тем же ID не переносит сессию. После повторного открытия выбор сохраняется. Относительное чтение и правила доступа относятся к выбранному каталогу. Результат инструмента и следующий запрос модели содержат метку разрешённой Location без метки другой. Оба файла сохраняются.

**P02.** Собственные временные каталоги A и B, БД, локальный провайдер и манифест. Пример профиля

```json
{"version":1,"locations":[{"directory":"ABS_A","model":"fixture-A","toolPolicy":"read"},{"directory":"ABS_B","model":"fixture-B","toolPolicy":"question"}]}
```

POST /experimental/m2/command с Bearer TOKEN и телом

```json
{"id":"create-B","op":"session.create","sessionID":"sB","location":{"directory":"ABS_B"}}
```

Ожидается HTTP 200 и {"id":"create-B","ok":true,"result":{"sessionID":"sB"}}. Далее существующие проверки prompt, awaitIdle, history и чтения. Поле workspaceID не передаётся.

**P03.** Из продуктового rust/e2e с абсолютными OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST

```sh
PYTHONPATH=tests/m3-location-host python3 -m unittest -v \
 test_location_host.LocationHostTests.test_configured_locations_route_model_and_survive_reopen \
 test_location_host.LocationHostTests.test_location_permissions_are_applied_to_their_own_directory
```

Требуются два выполненных теста и OK на текущем кандидате. Сбой подготовки успехом не считается. Существующие ожидания сохраняются.

**P04.** Перенос, его ошибки, очистка при ошибке, явный workspaceID и кластеризация вне этой приёмки. Сопутствующие проверки повторного открытия и разрешений не закрывают другие задачи.
