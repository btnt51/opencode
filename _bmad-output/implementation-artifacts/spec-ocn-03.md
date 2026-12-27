---
title: 'OCN-03 v1.1 · Правка проекта через официальный opencode-native'
type: 'feature'
created: '2026-12-27'
status: 'done'
route: 'dispatch'
baseline_commit: 'f2780eba0307e41a2aed3ab111c2ab708065f80f'
review_loop_iteration: 3
context: []
---

<frozen-after-approval reason="Явно выбранная история OCN-03">

## Intent

В неизменённом preview.9 через --server выполнить поиск, правку, проверку и обратимый откат в одном доверенном Git-проекте. Текущий V2 не принимает coding. Двойной Esc оставляет ошибку при подготовке отката.

## Boundaries & Constraints

Только продукт /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust, проверить epic-six. Реализация в cli/src/{serve,tui_api,agent}.rs, cli/src/agent/ и связанных модулях cli/src/, при необходимости bridge-host/snapshot.ts. Сохранить чужие изменения, JSONL, M4, OCN-01/02, sandbox и defaults. Другой агент пишет тесты. Не изменять тесты, брифы, журнал, настройки, клиент и TS-эталон. Без коммитов и самостоятельных запусков. Координатор ведёт бюджет и проверяет результат. Форматировать только изменённый код.

## I/O & Edge-Case Matrix

| ID | При каких условиях | Ожидается |
|---|---|---|
| OCN03-PROFILE | serve --tui-compat coding --tool-policy coding, logical, instructions v2, openai-chat, обязательный валидный permission-config | Без явного конфига INVALID_ARGUMENTS. Только read/write/edit/shell, tools=true, подпись coding. При глобальном deny shell скрыт и не исполняется. Сохранить отказ для on+coding, filesystem/network/formatter и неверных профилей до ready. |
| OCN03-FLOW | max-steps 4, два prompt в одной Session | Сначала shell grep -n '^old$' value.txt и финал SEARCH_DONE. Затем read, edit old→new, shell с проверкой файла и выводом CHECK_OK, финал CODING_DONE. Результаты поступают модели и в историю без дублей. |
| OCN03-PERMISSION | Правила ask и deny. Решение once, reject, прерывание запроса либо активного shell | До разрешения нет эффекта или продолжения. Отказ edit сохраняет исходные байты. Не выдавать отмену за успех. Не оставлять отложенный эффект, процесс или permission. Поздний ответ отклонён, следующий ввод работает. |
| OCN03-REVERT | POST /api/session/{S}/revert/stage с {messageID:U2,files:false} | 200 {data:{messageID:U2,files:[]}}, GET сессии отражает revert. До commit история цела. DELETE /revert отменяет staging. POST /revert/commit или следующий валидный prompt обрезает хвост включительно в проекции и контексте модели, сохраняет префикс и журнал. Повторные clear/commit 204. Запрос с ошибкой не должен обрезать историю. События session.revert.staged {sessionID,revert}, cleared {sessionID}, committed {sessionID,to}. Пустые 204. Malformed 400, SessionNotFoundError и MessageNotFoundError 404, SessionBusyError 409, auth 401. |
| OCN03-FILES | При --snapshots true, files:true или отсутствующем files | Штатное восстановление new→old. FileDiff {file,patch,additions,deletions,status}, clear возвращает new, commit сохраняет old. Состояние переживает restart. Сторонний файл, режимы, HEAD, индекс неизменны. При отключённых снимках для true и omitted 501 {_tag:"UnsupportedFilesError",code:"UNSUPPORTED_FILES",message}. Без слияния изменений того же файла. |
| OCN03-CLIENT | CLI plain/JSON, PTY и повторное открытие | Согласованные с V2 живые session.tool.input.started/ended, called, success/failed и блоки истории с настоящими id, именем, input, временем и результатом. data.sessionID/assistantMessageID/id. Терминальные durable version=2. В событии и состоянии shell metadata {exit:0,truncated:false,status:"completed"} при успехе. Сохранить модельную строку JSON и executed=false. |

</frozen-after-approval>

## Code Map

- `cli/src/serve.rs`, `cli/src/agent.rs` — проверка и передача режима. Не менять лимит шагов.
- `cli/src/agent/{logical,execution,session_transitions}.rs` — штатные полномочия, снимки, file_command, history, commit после валидации. Не создавать параллельный механизм. Откат files:false доступен и прежним профилям.
- `cli/src/tui_api.rs` — native_event, tool_assistant, admission, session_route. Согласовать ID и обе проекции. Отказ хранилища виден клиенту.
- Эталон 2.3.2 в управляющем дереве — packages/core/src/session/{session,revert,projector}.ts, packages/schema/src/{session-event,session-revert,file-diff}.ts. Существующий V2 JSONL ответ stage оставить совместимым.

## Tasks & Acceptance

- [x] `cli/src/` и при необходимости мост — выполнить матрицу.
- [x] `e2e/tests/native-client-coding/` — независимые [публичные проверки](../../specs/rust-ocn-03-tester-v1.1.md).
- [x] Координатор — проверить официальный клиент и сохранённые сценарии.

## Implementation Notes

Выбран явный профиль coding. Снимки хранятся вне каталога проекта. Переданный в V2 патч показывает переход от рабочей версии к восстановленной. При подтверждении отката сохраняется префикс перед выбранным сообщением. Повторный запуск с тем же профилем должен согласовать модельную историю и представление V2. В JSONL сборка истории сохраняет прежнюю форму.

Профиль клиента на уровне Low скрывает завершённые действия. В PTY проверяются карточки на уровне High и сводка на промежуточном уровне. Перед штатным перезапуском ждать завершения исполнения. Отдельно воспроизведён ранний shutdown между дельтой и завершением шага. Если ранняя остановка подтверждена сервером и нативный ответ уже сохранён с тем же идентификатором, отобразить его текст без фиктивной отметки завершения.

## Spec Change Log

v1.1 уточняет события V2, откат файлов, ограничения профиля и единый бюджет v1.0.

## Review Triage Log

| Проверка | Оценка | Основание |
|---|---|---|
| 1 · OCN03-PROFILE | high | При подключённом MCP адаптер убирал инструмент из списка, но выбор echo_echo и execute мог предшествовать фильтру coding. Проверить и объявление, и исполнение. |
| 1 · OCN03-PERMISSION и CLIENT | medium | Ожидание 204 после прерывания само по себе не доказывает результат следующего запроса. Для обоих видов прерывания нужна проверка ошибки инструмента и ответа следующего исполнения. |
| 1 · OCN03-REVERT | medium | До OCN-03 в JSONL явный commit управлял границей. Добавление автоподтверждения на общую ветку меняет семантику прежних операций. Сохранить согласованный контракт для существующих сценариев. |

В ответ на ревью №1 отключены подключение MCP к модели в coding, динамические инструменты и инструкции. Недоступные имена дают штатную ошибку. Автоподтверждение теперь ограничено внутренним запросом TUI для приёма нового ввода. Прерывания проверяются также по событиям, состоянию инструмента, новому запросу и его ответу.

Повторное ревью №2 закрыло три замечания. В регрессии FILES обнаружена отдельная потеря прав. При umask 077 восстановление содержимого заменяло режим 0644 на 0600. Обычным файлам, остающимся обычными, возвращаются исходные права. Проверка не должна разыменовывать симлинки или менять путь, который не восстанавливается.

Ревью №3 подтвердило исправление прав и соответствие публичного теста. Проверка типов и симлинков ограничена чтением изменений. Для переходов создания и удаления выполнен дополнительный прогон через неизменённый CLI.

## Verification

Rust fmt, Cargo, проверка типов при изменении моста, bun run check, публичные проверки, неизменённый preview.9 с PTY, повторное открытие и двойной Esc. Принятые акты M4 и OpenAI Chat, локальный потоковый провайдер без облачных вызовов.

[Итоговый акт](../../specs/evidence/rust-native/OCN-03/attempt-10.json) · [Наблюдения клиента](../../specs/evidence/rust-native/OCN-03/client.json) · [Как повторить](../specs/opencode-native/verification-ocn-03.md)

Принято на Linux ARM64 с попытки 10 из 14. Изменения в `epic-six` сохранены коммитом `b071c982e6754f6dc6e3d5d3c8ef2f316c6979a9`. Контрольные суммы проверенного и закоммиченного diff совпали. Прошли 83 интеграционных проверки, из них 17 новых, и 52 теста Rust. Пять сценариев фоновых задач, помеченных ignored в Cargo, пройдены в составе интеграционных проверок с сервером. Прошли rustfmt, Clippy, release-сборка, проверка типов моста и bun run check с 35 результатами из кеша. Приложение предупреждает о различии версий. Локальный провайдер эмулирует OpenAI Chat, внешних запросов к моделям не было.
