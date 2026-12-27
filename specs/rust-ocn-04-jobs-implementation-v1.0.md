# OCN04-JOBS v1.0 · Реализация

Продукт `/home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust`, ветка epic-six. Разрешены только необходимые изменения production в cli/src. Тесты, брифы, клиент, учёт, настройки и TS-эталон не менять. Сборку и проверки проводит координатор. Допустим rustfmt --edition 2021 --config skip_children=true только для затронутых файлов. Без коммитов.

До записи требуется M6.01.r000 и резерв M6.01.r.experimental.job.list.GET.success-200. Приняты M3.18.r01–03 и OCN-01–03. 2.3.2@0cb1d0f04eade50562487292f53f5146cb07734d закрепляет packages/protocol/src/groups/{job,session}.ts, packages/schema/src/job.ts, packages/core/src/{job,job/list,session/background}.ts, packages/server/src/handlers/{job,session}.ts и packages/server/test/job.test.ts. Новый запуск Original не нужен.

- OJ01. В TUI on и coding расширить GET /api/experimental/job на пересечение любых допустимых параметров sessionID, kind=shell|subagent|image|codemode, status=running|completed|error|cancelled, descendants=true|false. Без sessionID параметр descendants не ограничивает список. Возвращать 200 с data, массивом фактических JobInfo.
- OJ02. Без descendants или с false отбирать прямого владельца. С true включить указанную сессию и настоящих потомков любой глубины по parentID. Не выводить родство из fork. Сохранить ошибки неполного владения и хранилища. Опора — job_route и raw_session в cli/src/tui_api.rs.
- OJ03. Через POST /api/session с parentID в TUI создать настоящую связь, наследовать расположение родителя, вернуть parentID также через GET после перезапуска. Проверить родителя до создания. Неверный тип или пустой ID дают 400, неизвестный родитель — 404. Не запускать дочернего агента или модель. Только вариант создания связи для этого сценария. Не объявлять весь session.create принятым.
- OJ04. Использовать текущие JobRuntime и job::list. Сохранить порядок и поля Shell JobInfo. Foreground невидим, terminal видим до явного подтверждения, чтение не подтверждает результат. Не создавать Job для ответа.
- OJ05. Сохранить 4-020 для Bearer, включая 501 на descendants=true. Для TUI сохранить Basic auth, 401, неизвестная сессия 404, неверные, повторные или неизвестные ключи 400 и прежние ошибки хранилища. Не расширять набор производителей.
- OJ06. Проверить root → child → grandchild, постороннюю сессию, активные и завершённые Job, рестарт сервера с живым владельцем и preview.9 с фильтром status=running.
- OJ07. Координатор проверяет форматирование, Clippy, release, новые тесты, 4-020, OCN-01 и неизменённый клиент. Другие HTTP-исходы и полный M6 отдельно.

### Уточнение границ 4-020 для OJ05

Расширенная выдача действует в TUI on и coding с Basic. Без TUI с Bearer descendants=true сохраняет 501. Исторический акт 4-020 сохраняется. Его прежняя граница TUI descendants намеренно расширена в OCN-04. Остальные гарантии жизненного цикла, обработки сбоев хранилища и подтверждения неизменны.
