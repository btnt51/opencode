# Эталон 4-059

OpenCode 2.3.2 закреплён на `0cb1d0f04eade50562487292f53f5146cb07734d`.

| Критерий | Вид | Поведение и источник |
| --- | --- | --- |
| CP-R01 | К | `compactNatively` в `packages/core/src/session/compaction.ts` проверяет наличие контекста через `SessionRecentText.messageToText` до подготовки запроса и вызова хука. Сводка и системные инструкции сами по себе не дают нового контекста. `publish` связывает отказ ручного сжатия с управляющим запросом полем `inputID`. |
| CP-R02 | К | `packages/ai/src/protocols/open-responses.ts` и `shared.ts` нормализуют отчёт провайдера. `SessionUsage.record` в `packages/core/src/session/usage.ts` использует сообщённую стоимость, включая ноль. Профиль без тарифа и сообщённой стоимости записывает ноль. |
| CP-R03 | К+Н | `deliver` и `fromHook` используют результат хука до отправки провайдеру. Ранее исполненный тест Session Core проверяет подмену ответа штатным хуком. |
| CP-R04 | К+Н | `packages/core/src/session/history.ts` ограничивает зашифрованное окно парой провайдер и модель. `runner/to-llm-message.ts` кодирует текстовую сводку как сообщение пользователя и добавляет текст из `metadata.recent`, когда он присутствует. Проверка 4-055 зафиксировала воспроизведение совместимого зашифрованного окна после смены процесса. |
| CP-R05 | К | `spend` и `publish` в `packages/core/src/session/compaction.ts` записывают usage отдельно от итогового сообщения. `SessionUsage.add` определяет накопление токенов и стоимости. Повторный запуск Rust проверяет сохранность бухгалтерского результата на собственном хранилище. |

Повторный запуск Original не требуется. Сопоставимые наблюдения закреплены в [прогоне Session Core](../rust-m3-route-compaction/original-session-core.log.gz) и [проверке перезапуска 4-055](../rust-m3-native-window/reference-scope.md). Deprecated `providerState` сохраняет совместимость с ранее перенесёнными плагинами Rust.
