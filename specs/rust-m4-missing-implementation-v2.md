# Задание на реализацию 5-002, версия 2

Заменяет v1. Кандидат `104b96996da9c0e5a73c2b0bb17f1e0212f8e665` в `epic-five`. Проверить сначала без правок со включённым профилем `--permission-config` и правилом allow на read. Исходный профиль Original явно разрешает действие. При воспроизводимом дефекте разрешено изменить только `rust/cli/src/agent/read.rs`.

- **MISS01**. Для отсутствующего `cases/missing-da77f4975c0049df84df93372a80f2f9.txt` в существующем каталоге без похожих файлов вернуть `isError:true` и `NOT_FOUND` c сообщением `File not found: cases/missing-da77f4975c0049df84df93372a80f2f9.txt`.
- **MISS02**. В режиме с разрешениями отправить провайдеру точную строку `{"error":{"type":"tool.execution","message":"File not found: cases/missing-da77f4975c0049df84df93372a80f2f9.txt"},"content":[]}`. Native event и tool history сохраняют тот же текст и call ID. Original HTTP history хранит структурированный error и исходное сообщение. Два запроса, результат `FILE_DONE`.
- **MISS03**. Свежий prompt в той же сессии приводит к `NEXT_DONE` и третьему запросу. Снимки совпадают, отсутствующий файл не возникает.
- **MISS04**. Сохранять safe observation до assertions. Подтвердить shutdown и закрытие ресурсов.

В 2.3.2 `packages/core/src/session/runner/to-llm-message.ts` превращает tool error в `{error,content}`, OpenAI compatible adapter сериализует это в JSON string. Обычный trusted-host профиль без включённых разрешений сохраняет прежний plain-text контракт. Публичный `rust-native-permission-test-operation.md` задаёт wrapper включённого профиля. Уточнить runtime exact string и хранить предыдущую попытку. Проверки — MISS01–04, канонический check и независимое ревью. При правке Rust дополнительно fmt/build/test/clippy.

## Уточнение v2.1

Для MISS04 сбой capture или записи наблюдения после cleanup завершает тест с failure. Если первичная ошибка уже есть, она сохраняется, а вторичная записывается или выводится диагностикой. Исправление принадлежит владельцу тестов, профиль и критерии MISS01–03 прежние.
